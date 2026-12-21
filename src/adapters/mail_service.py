"""Selecția sursei și filtrarea locală a inboxului."""
import unicodedata
from collections.abc import Iterable

from src.adapters.mail_client import ImapMailClient
from src.adapters.mock_mail_provider import MockMailProvider
from src.backend.interfaces import MailProvider
from src.backend.schemas import EmailDetail, EmailFilter


def create_mail_provider(mode: str) -> MailProvider:
    # default_services validează MAIL_MODE înainte de construirea sursei.
    if mode == "real":
        return ImapMailClient()
    if mode == "mock":
        return MockMailProvider()
    raise ValueError(f"Mod email necunoscut: {mode}")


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
