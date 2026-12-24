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


