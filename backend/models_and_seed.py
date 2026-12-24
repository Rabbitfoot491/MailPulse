from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EmailItem(BaseModel):
    id: str
    sender: str
    sender_name: str
    subject: str
    body: str
    received_at: datetime
    thread_id: str


class SentThreadItem(BaseModel):
    id: str
    recipient: str
    recipient_name: str
    subject: str
    sent_at: datetime
    replied: bool = False


class TriageResult(BaseModel):
    email_id: str
    urgency: Literal['high', 'medium', 'low']
    intent: str
    summary: str


class FollowUpDraft(BaseModel):
    subject: str
    body: str


class CalendarAction(BaseModel):
    id: str
    title: str
    start: datetime
    end: datetime
    description: str = ''


class PendingApproval(BaseModel):
    id: str
    email_id: str
    kind: Literal['alert', 'draft', 'calendar']
    title: str
    draft: FollowUpDraft | None = None
    calendar: CalendarAction | None = None
    status: Literal['pending', 'approved', 'dismissed'] = 'pending'


