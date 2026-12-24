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


