import asyncio

import pytest

from src.adapters import mock_mail_provider as mock
from src.adapters.mail_client import ImapMailClient
from src.adapters.mail_parser import truncate_preview
from src.adapters.mail_filter import filter_emails
from src.adapters.mail_service import create_mail_provider
from src.backend.interfaces import SourceError
from src.backend.schemas import EmailFilter


def test_mock_arrivals(monkeypatch):
    monkeypatch.setattr(mock.random, "uniform", lambda a, b: 125)
    provider = mock.MockMailProvider(0)
    initial = asyncio.run(provider.fetch_inbox())
    assert len({m.id for m in initial}) == 30
    assert asyncio.run(provider.fetch_inbox(2)) == initial[:2]
    provider._next = 0
    updated = asyncio.run(provider.fetch_inbox())
    assert updated[1:] == initial
    assert updated[0].received_at >= initial[0].received_at
    assert not updated[0].is_read
    assert asyncio.run(provider.fetch_inbox()) == updated


@pytest.mark.parametrize("index,reason", [(0, "Timeout"), (1, "Autentificare"), (2, "500")])
def test_mock_failures(monkeypatch, index, reason):
    monkeypatch.setenv("MAIL_MOCK_ERROR_KIND", "random")
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "1")
    monkeypatch.setattr(mock.random, "choice", lambda options: options[index])
    with pytest.raises(SourceError, match=reason) as exc:
        asyncio.run(create_mail_provider("mock").fetch_inbox())
    assert exc.value.source == "email"


def test_modes(monkeypatch):
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "0")
    assert isinstance(create_mail_provider("mock"), mock.MockMailProvider)
    assert isinstance(create_mail_provider("real"), ImapMailClient)
    with pytest.raises(ValueError):
        create_mail_provider("other")


def test_filters():
    items = asyncio.run(mock.MockMailProvider(0).fetch_inbox())
    assert filter_emails(items, EmailFilter.UNREAD) == [m for m in items if not m.is_read]
    assert filter_emails(items, EmailFilter.PRIORITY) == [m for m in items if m.is_priority]
    assert filter_emails(items, EmailFilter.ALL, "  INSCRIERE ") == items[:1]
    assert filter_emails(items, EmailFilter.ALL, "secretariat@") == [
        m for m in items if m.sender_name == "Secretariat"]
    assert not filter_emails(items, EmailFilter.ALL, items[0].preview)


@pytest.mark.parametrize("text,size,expected", [
    ("  două   cuvinte ", 12, "două cuvinte"),
    ("azi examen", 7, "azi…"),
    ("azi examen", 4, "azi…"),
    ("x" * 501, 500, "…"),
    ("test", 0, ""),
])
def test_preview(text, size, expected):
    assert truncate_preview(text, size) == expected


@pytest.mark.parametrize("raw", ["abc", "nan", "2", "-0.1", "inf"])
def test_invalid_mock_error_rate(monkeypatch, caplog, raw):
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", raw)
    provider = mock.MockMailProvider()
    assert provider.error_rate == 0
    assert any(r.levelname == "WARNING" and "MAIL_MOCK_ERROR_RATE" in r.message
               for r in caplog.records)
    assert asyncio.run(provider.fetch_inbox(1))


@pytest.mark.parametrize("raw, expected", [("", 0), ("0", 0), ("0.25 # demo", 0.25), ("1", 1)])
def test_mock_error_rate_config(monkeypatch, caplog, raw, expected):
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", raw)
    assert mock.MockMailProvider().error_rate == expected
    assert "MAIL_MOCK_ERROR_RATE" not in caplog.text
