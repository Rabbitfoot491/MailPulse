from pathlib import Path
from threading import RLock
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from langgraph.types import Command
from pydantic import BaseModel

from .graph import MockLLM, build_graph
from .models_and_seed import (
    CalendarAction, FollowUpDraft, GhostThread, PendingApproval, UserPreferences,
    seed_emails, seed_sent, utcnow,
)
from .tools_and_mcp import calendar_ics

ROOT = Path(__file__).resolve().parent.parent


class Resolution(BaseModel):
    decision: str
    draft: FollowUpDraft | None = None


class MailPulse:
    def __init__(self):
        self.emails = {e.id: e for e in seed_emails()}
        self.sent = seed_sent()
        self.preferences = UserPreferences()
        self.graph = build_graph()
        self.runs: dict[str, dict] = {}
        self.approvals: dict[str, tuple[str, str]] = {}
        self.actions: dict[str, CalendarAction] = {}
        self.lock = RLock()

    def capture(self, email_id: str, state: dict):
        clean = {k: v for k, v in state.items() if not k.startswith('__')}
        self.runs[email_id] = clean
        approval = clean.get('approval')
        if approval:
            if approval['status'] == 'pending':
                self.approvals[approval['id']] = (email_id, self.thread_ids[email_id])
            elif approval['kind'] == 'calendar' and approval['status'] == 'approved':
                action = CalendarAction.model_validate(approval['calendar'])
                self.actions[action.id] = action
        return clean

    def triage(self, email_id: str):
        with self.lock:
            if email_id not in self.emails:
                raise HTTPException(404, 'Email not found')
            if self.preferences.mode == 'live':
                raise HTTPException(503, 'Live integrations are not connected. Select mock mode in Preferences.')
            if email_id in self.runs:
                return self.runs[email_id]
            if not hasattr(self, 'thread_ids'):
                self.thread_ids = {}
            self.thread_ids[email_id] = str(uuid4())
            config = {'configurable': {'thread_id': self.thread_ids[email_id]}}
            state = self.graph.invoke({
                'email': self.emails[email_id].model_dump(mode='json'),
                'sent': [s.model_dump(mode='json') for s in self.sent],
                'preferences': self.preferences.model_dump(mode='json'), 'trace': [],
            }, config)
            return self.capture(email_id, state)

    def resolve(self, approval_id: str, resolution: Resolution):
        with self.lock:
            if resolution.decision not in ('approve', 'dismiss'):
                raise HTTPException(422, 'Decision must be approve or dismiss')
            if approval_id not in self.approvals:
                raise HTTPException(404, 'Pending approval not found')
            email_id, thread_id = self.approvals[approval_id]
            approval = self.runs[email_id]['approval']
            if resolution.draft and approval['kind'] != 'draft':
                raise HTTPException(422, 'Only reply drafts can be edited')
            payload = resolution.model_dump(mode='json')
            state = self.graph.invoke(Command(resume=payload),
                                      {'configurable': {'thread_id': thread_id}})
            result = self.capture(email_id, state)
            del self.approvals[approval_id]
            return result


def create_app() -> FastAPI:
    app = FastAPI(title='MailPulse AI')
    service = MailPulse()
    app.state.mailpulse = service

    @app.get('/')
    def home():
        return FileResponse(ROOT / 'frontend' / 'index.html')

    @app.get('/api/emails')
    def emails():
        llm = MockLLM()
        return [{**e.model_dump(mode='json'),
                 'preview': llm.classify(e, service.preferences).model_dump(mode='json'),
                 'run': service.runs.get(e.id)} for e in service.emails.values()]

    @app.post('/api/emails/{email_id}/triage')
    def triage(email_id: str):
        return service.triage(email_id)

    @app.get('/api/approvals')
    def approvals():
        return [service.runs[e]['approval'] for e, _ in service.approvals.values()]

    @app.post('/api/approvals/{approval_id}/resolve')
    def resolve(approval_id: str, resolution: Resolution):
        return service.resolve(approval_id, resolution)

    @app.get('/api/ghosting')
    def ghosting():
        now = utcnow()
        items = []
        for thread in service.sent:
            if thread.replied:
                continue
            hours = (now - thread.sent_at).total_seconds() / 3600
            if hours >= service.preferences.ghosting_hours:
                items.append(GhostThread(thread=thread, age_hours=round(hours, 1), overdue=True,
                    draft=MockLLM().follow_up(thread.recipient_name, thread.subject)))
        return items

    @app.get('/api/calendar/{action_id}.ics')
    def calendar(action_id: str):
        if action_id not in service.actions:
            raise HTTPException(404, 'Approved calendar action not found')
        return Response(calendar_ics(service.actions[action_id]), media_type='text/calendar',
                        headers={'Content-Disposition': f'attachment; filename="{action_id}.ics"'})

    @app.get('/api/preferences')
    def get_preferences():
        return service.preferences

    @app.put('/api/preferences')
    def put_preferences(preferences: UserPreferences):
        service.preferences = preferences
        return preferences

    return app


app = create_app()
