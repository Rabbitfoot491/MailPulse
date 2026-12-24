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

