"""Local tool implementations and a deliberately disconnected MCP adapter."""
from datetime import datetime, timedelta, timezone

from .models_and_seed import CalendarAction, FollowUpDraft, SentThreadItem, UserPreferences


def sender_history(sender: str, sent: list[SentThreadItem]) -> dict:
    matches = [s for s in sent if s.recipient.lower() == sender.lower()]
    return {'sent_count': len(matches), 'replied_count': sum(s.replied for s in matches)}


def calendar_lookup(email_id: str, received_at: datetime) -> CalendarAction:
    day = received_at.astimezone(timezone.utc)
    days = (1 - day.weekday()) % 7 or 7
    start = (day + timedelta(days=days)).replace(hour=14, minute=0, second=0, microsecond=0)
    return CalendarAction(id=f'cal-{email_id}', title='Internship follow-up',
                          start=start, end=start + timedelta(minutes=30),
                          description='Proposed conversation with Northstar Recruiting.')


def flag_thread(thread_id: str) -> str:
    return f'Flagged {thread_id} in mock inbox'


def send_alert(message: str) -> str:
    return f'Mock alert recorded: {message}'


def draft_reply(subject: str, body: str) -> FollowUpDraft:
    return FollowUpDraft(subject=subject, body=body)


def user_preferences(preferences: UserPreferences) -> UserPreferences:
    return preferences.model_copy(deep=True)


def pdf_to_ics(_pdf_bytes: bytes) -> str:
    raise NotImplementedError('pymupdf4llm integration is a stub in this prototype')


def calendar_ics(action: CalendarAction) -> str:
    def escape(value: str) -> str:
        return value.replace('\\', '\\\\').replace('\n', '\\n').replace(';', '\\;').replace(',', '\\,')

    def stamp(value: datetime) -> str:
        return value.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')

    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//MailPulse AI//EN',
             'BEGIN:VEVENT', f'UID:{action.id}@mailpulse.example',
             f'DTSTAMP:{stamp(action.start)}', f'DTSTART:{stamp(action.start)}',
             f'DTEND:{stamp(action.end)}', f'SUMMARY:{escape(action.title)}',
             f'DESCRIPTION:{escape(action.description)}', 'END:VEVENT', 'END:VCALENDAR']
    return '\r\n'.join(lines) + '\r\n'


class MCPAdapter:
    """Integration seam for Gmail, Calendar and Telegram MCP servers."""

    services = ('gmail', 'calendar', 'telegram')

    def __init__(self, service: str):
        if service not in self.services:
            raise ValueError('Unknown MCP service')
        self.service = service

    def call(self, tool: str, **arguments):
        raise NotImplementedError(f'{self.service} MCP is not connected: {tool}')
