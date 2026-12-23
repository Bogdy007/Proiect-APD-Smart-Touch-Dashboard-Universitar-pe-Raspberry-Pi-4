"""Filtrarea locală a inboxului."""
import unicodedata
from collections.abc import Iterable

from src.backend.schemas import EmailDetail, EmailFilter


def _normalize(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold())
                   if not unicodedata.combining(c))


def filter_emails(emails: Iterable[EmailDetail], kind: EmailFilter, q: str = "") -> list[EmailDetail]:
    """Caută doar în câmpurile publice, înainte de aplicarea limitei."""
    query = _normalize(q.strip())
    result = []
    for item in emails:
        if kind == EmailFilter.UNREAD and item.is_read:
            continue
        if kind == EmailFilter.PRIORITY and not item.is_priority:
            continue
        fields = (item.subject, item.sender_name, item.sender_address)
        if query and not any(query in _normalize(value) for value in fields):
            continue
        result.append(item)
    return sorted(result, key=lambda item: item.received_at, reverse=True)
