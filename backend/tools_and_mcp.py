"""Local tool implementations and a deliberately disconnected MCP adapter."""
from datetime import datetime, timedelta, timezone

from .models_and_seed import CalendarAction, FollowUpDraft, SentThreadItem, UserPreferences


def sender_history(sender: str, sent: list[SentThreadItem]) -> dict:
    matches = [s for s in sent if s.recipient.lower() == sender.lower()]
    return {'sent_count': len(matches), 'replied_count': sum(s.replied for s in matches)}


