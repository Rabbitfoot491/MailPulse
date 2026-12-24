"""Deterministic triage graph with resumable human approval."""
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .models_and_seed import (
    AgentTraceStep, CalendarAction, EmailItem, FollowUpDraft, PendingApproval,
    SentThreadItem, TriageResult, UserPreferences,
)
from . import tools_and_mcp as tools


class TriageState(TypedDict, total=False):
    email: dict
    sent: list[dict]
    preferences: dict
    context: dict
    result: dict
    approval: dict | None
    trace: list[dict]
    outcome: str


def step(state: TriageState, node: str, detail: str) -> list[dict]:
    return [*state.get('trace', []), AgentTraceStep(node=node, detail=detail).model_dump(mode='json')]


class MockLLM:
    def classify(self, email: EmailItem, prefs: UserPreferences) -> TriageResult:
        text = (email.subject + ' ' + email.body).lower()
        if 'sale' in text or 'promotional' in text:
            urgency, intent, summary = 'low', 'promotion', 'Promotional offer with no work action.'
        elif 'interview' in text:
            urgency, intent, summary = 'medium', 'interview', 'Confirm availability for a follow-up conversation.'
        elif 'deadline' in text or 'urgent' in text:
            urgency, intent, summary = 'high', 'deadline', 'Review the changed deadline and confirm readiness.'
        elif 'limits' in text:
            urgency, intent, summary = 'medium', 'operational', 'Request details about the staging limit alert.'
        else:
            urgency, intent, summary = 'low', 'informational', 'Routine information with no action requested.'
        if email.sender.lower() in [s.lower() for s in prefs.vip_senders] and intent != 'promotion':
            urgency = 'high'
        return TriageResult(email_id=email.id, urgency=urgency, intent=intent, summary=summary)

    def follow_up(self, name: str, subject: str) -> FollowUpDraft:
        return tools.draft_reply(f'Re: {subject}', f'Hi {name},\n\nJust following up on {subject}. Please let me know when you have an update.\n\nThanks!')


def build_graph():
    llm = MockLLM()

    def context(state: TriageState):
        email = EmailItem.model_validate(state['email'])
        sent = [SentThreadItem.model_validate(s) for s in state['sent']]
        data = tools.sender_history(email.sender, sent)
        return {'context': data, 'trace': step(state, 'sender_history', 'Loaded local sender history.')}

    def classify(state: TriageState):
        result = llm.classify(EmailItem.model_validate(state['email']),
                              UserPreferences.model_validate(state['preferences']))
        return {'result': result.model_dump(mode='json'),
                'trace': step(state, 'classify', f'{result.intent} · {result.urgency} urgency')}

    def route(state: TriageState):
        return {'deadline': 'alert', 'interview': 'calendar',
                'operational': 'draft'}.get(state['result']['intent'], 'finish')

    def propose(state: TriageState):
        email = EmailItem.model_validate(state['email'])
        intent = state['result']['intent']
        kind = {'deadline': 'alert', 'interview': 'calendar', 'operational': 'draft'}[intent]
        approval = PendingApproval(id=str(uuid4()), email_id=email.id, kind=kind,
                                   title={'alert': 'Send deadline alert', 'calendar': 'Add interview to calendar',
                                          'draft': 'Draft a clarification reply'}[kind])
        if kind == 'calendar':
            approval.calendar = tools.calendar_lookup(email.id, email.received_at)
        if kind == 'draft':
            approval.draft = tools.draft_reply(f'Re: {email.subject}',
                f'Hi {email.sender_name},\n\nCould you share the affected endpoint, timing, and observed request volume?\n\nThanks!')
        return {'approval': approval.model_dump(mode='json'),
                'trace': step(state, 'propose', f'Prepared {kind} for human review.')}

    def review(state: TriageState):
        decision = interrupt(state['approval'])
        approval = PendingApproval.model_validate(state['approval'])
        if decision['decision'] == 'dismiss':
            approval.status = 'dismissed'
        else:
            approval.status = 'approved'
            if decision.get('draft') and approval.kind == 'draft':
                approval.draft = FollowUpDraft.model_validate(decision['draft'])
        return {'approval': approval.model_dump(mode='json'),
                'trace': step(state, 'human_review', approval.status)}

    def execute(state: TriageState):
        approval = PendingApproval.model_validate(state['approval'])
        if approval.status != 'approved':
            return {'outcome': 'Dismissed without action.', 'trace': step(state, 'execute', 'No action taken.')}
        if approval.kind == 'alert':
            outcome = tools.send_alert(state['result']['summary'])
            tools.flag_thread(EmailItem.model_validate(state['email']).thread_id)
        elif approval.kind == 'draft':
            outcome = 'Reply draft saved locally.'
        else:
            outcome = 'Calendar event ready to download.'
        return {'outcome': outcome, 'trace': step(state, 'execute', outcome)}

    def finish(state: TriageState):
        return {'outcome': 'No action required.', 'trace': step(state, 'finish', 'No approval needed.')}

    graph = StateGraph(TriageState)
    for name, fn in [('context', context), ('classify', classify), ('propose', propose),
                     ('review', review), ('execute', execute), ('finish', finish)]:
        graph.add_node(name, fn)
    graph.add_edge(START, 'context')
    graph.add_edge('context', 'classify')
    graph.add_conditional_edges('classify', route, {'alert': 'propose', 'calendar': 'propose',
                                                   'draft': 'propose', 'finish': 'finish'})
    graph.add_edge('propose', 'review')
    graph.add_edge('review', 'execute')
    graph.add_edge('execute', END)
    graph.add_edge('finish', END)
    return graph.compile(checkpointer=InMemorySaver())
