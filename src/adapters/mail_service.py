"""Selecția sursei de email."""
from src.adapters.mail_client import ImapMailClient
from src.adapters.mock_mail_provider import MockMailProvider
from src.backend.interfaces import MailProvider


def create_mail_provider(mode: str) -> MailProvider:
    # default_services validează MAIL_MODE înainte de construirea sursei.
    if mode == "real":
        return ImapMailClient()
    if mode == "mock":
        return MockMailProvider()
    raise ValueError(f"Mod email necunoscut: {mode}")
