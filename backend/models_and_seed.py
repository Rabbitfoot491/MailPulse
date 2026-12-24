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


class UserPreferences(BaseModel):
    ghosting_hours: int = Field(default=48, ge=1, le=720)
    vip_senders: list[str] = Field(default_factory=lambda: ['recruiting@northstar.example'])
    mode: Literal['mock', 'live'] = 'mock'


class AgentTraceStep(BaseModel):
    node: str
    detail: str
    at: datetime = Field(default_factory=utcnow)


class GhostThread(BaseModel):
    thread: SentThreadItem
    age_hours: float
    overdue: bool
    draft: FollowUpDraft


def seed_emails(now: datetime | None = None) -> list[EmailItem]:
    now = now or utcnow()
    rows = [
        ('deadline', 'maya@atlas.example', 'Maya Chen', 'Deadline moved to tomorrow',
         'Urgent: the client moved the launch review to tomorrow at 10:00 UTC. Please confirm today that the revised brief is ready.'),
        ('interview', 'recruiting@northstar.example', 'Northstar Recruiting', 'Internship interview follow-up',
         'Thanks for interviewing with us. Could you confirm your availability for a follow-up conversation next Tuesday at 14:00 UTC?'),
        ('weekly', 'leo@atlas.example', 'Leo Martin', 'Weekly sync notes',
         'Here are the routine notes from our weekly sync. The team shared progress and next steps. No action needed.'),
        ('sale', 'offers@shop.example', 'Studio Supply', 'FLASH SALE: urgent savings today',
         'Our promotional flash sale ends tonight. Shop discounted desk accessories while supplies last.'),
        ('limits', 'dev@atlas.example', 'Dev Patel', 'Staging API limits alert',
         'The staging API seems to be hitting limits again. Can someone check the request volume when they have a moment? Details are still unclear.'),
    ]
    return [EmailItem(id=i, sender=s, sender_name=n, subject=t, body=b,
                      received_at=now - timedelta(minutes=12 + j * 23), thread_id=f'thread-{i}')
            for j, (i, s, n, t, b) in enumerate(rows)]


def seed_sent(now: datetime | None = None) -> list[SentThreadItem]:
    now = now or utcnow()
    rows = [
        ('proposal', 'sam@atlas.example', 'Sam Rivera', 'Project proposal', 72, False),
        ('portfolio', 'jules@northstar.example', 'Jules Park', 'Portfolio review', 49, False),
        ('notes', 'leo@atlas.example', 'Leo Martin', 'Meeting notes', 24, False),
        ('receipt', 'maya@atlas.example', 'Maya Chen', 'Brief received', 96, True),
    ]
    return [SentThreadItem(id=i, recipient=e, recipient_name=n, subject=s,
                           sent_at=now - timedelta(hours=h), replied=r)
            for i, e, n, s, h, r in rows]
