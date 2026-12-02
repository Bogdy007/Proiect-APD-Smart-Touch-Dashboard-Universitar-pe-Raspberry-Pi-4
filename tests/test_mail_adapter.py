"""Teste unitare pentru mail_parser.py și mail_client.py (MAIL-1)."""

from __future__ import annotations

import asyncio
import base64
import imaplib
import ssl
from datetime import datetime, timezone

import pytest

from src.adapters.mail_client import ImapConfig, ImapMailClient, validate_email_id
from src.adapters.mail_parser import parse_raw_email, sanitize_html_to_text, to_email_summary
from src.backend.interfaces import SourceError


# ---------------------------------------------------------------------------
# Teste pentru parser (.eml cu diacritice, multipart, HTML, fără dată)
# ---------------------------------------------------------------------------

def test_parse_eml_utf8_diacritics_and_priority():
    raw_eml = (
        b"From: =?UTF-8?B?U2VjcmV0YXJpYXQgSUVTQyAtIFVOSVRCVg==?= <secretariat@unitbv.ro>\r\n"
        b"Subject: =?UTF-8?Q?Anun=C8=9B_important:_programare_restan=C8=9Be_2026?=\r\n"
        b"Date: Wed, 02 Dec 2026 14:30:00 +0200\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"Bun\xc4\x83 ziua,\r\n"
        b"V\xc4\x83 inform\xc4\x83m c\xc4\x83 examenul are loc luni la ora 10:00.\r\n"
    )

    detail = parse_raw_email(raw_eml, uid="101", is_read=False)

    assert detail.id == "101"
    assert detail.sender_name == "Secretariat IESC - UNITBV"
    assert detail.sender_address == "secretariat@unitbv.ro"
    assert detail.subject == "Anunț important: programare restanțe 2026"
    assert detail.received_at == datetime(2026, 12, 2, 12, 30, tzinfo=timezone.utc)
    assert detail.is_read is False
    assert detail.is_priority is True
    assert "Bună ziua," in detail.preview
    assert "examenul are loc luni" in detail.preview


def test_parse_eml_multipart_and_base64():
    body_text = "Salutare! Atașat găsiți rezultatele parțiale la APD."
    encoded_body = base64.b64encode(body_text.encode("utf-8")).decode("ascii")

    raw_eml = (
        f"From: Prof. Popescu <popescu@unitbv.ro>\r\n"
        f"Subject: Note laborator APD\r\n"
        f"Date: Tue, 01 Dec 2026 09:00:00 +0000\r\n"
        f"MIME-Version: 1.0\r\n"
        f'Content-Type: multipart/mixed; boundary="BOUNDARY123"\r\n'
        f"\r\n"
        f"--BOUNDARY123\r\n"
        f"Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Transfer-Encoding: base64\r\n"
        f"\r\n"
        f"{encoded_body}\r\n"
        f"--BOUNDARY123\r\n"
        f'Content-Type: application/pdf; name="note.pdf"\r\n'
        f'Content-Disposition: attachment; filename="note.pdf"\r\n'
        f"\r\n"
        f"%PDF-1.4 fake binary content\r\n"
        f"--BOUNDARY123--\r\n"
    ).encode("utf-8")

    detail = parse_raw_email(raw_eml, uid="202", is_read=True)

    assert detail.is_read is True
    assert detail.is_priority is False
    assert detail.preview == body_text
    assert "%PDF" not in detail.preview


def test_parse_eml_html_xss_double_escaped():
    raw_eml = (
        b"From: Test <test@student.unitbv.ro>\r\n"
        b"Subject: &lt;script&gt;alert(1)&lt;/script&gt; Mesaj HTML\r\n"
        b"Date: Mon, 30 Nov 2026 10:00:00 +0000\r\n"
        b"Content-Type: text/html; charset=utf-8\r\n"
        b"\r\n"
        b"<html><body><p>Salut <b>Ioana</b>!</p>"
        b"<script>stealCookies()</script>"
        b"&amp;lt;script&amp;gt;evil()&amp;lt;/script&amp;gt;"
        b"</body></html>\r\n"
    )

    detail = parse_raw_email(raw_eml, uid="303")

    assert "<script>" not in detail.subject
    assert "<script>" not in detail.preview
    assert "stealCookies" not in detail.preview
    assert "evil()" not in detail.preview
    assert "Salut Ioana !" in detail.preview or "Salut Ioana!" in detail.preview


def test_parse_eml_missing_date_fallback_utc():
    raw_eml = (
        b"From: coleg@student.unitbv.ro\r\n"
        b"Subject: Fara data\r\n"
        b"\r\n"
        b"Text simplu.\r\n"
    )

    detail = parse_raw_email(raw_eml, uid="404")

    assert detail.received_at.tzinfo == timezone.utc
    assert detail.sender_name == "coleg"

    summary = to_email_summary(detail)
    assert not hasattr(summary, "preview")


def test_sanitize_html_reuses_clean_html():
    assert sanitize_html_to_text("&amp;lt;script&amp;gt;x&amp;lt;/script&amp;gt;OK") == "OK"


# ---------------------------------------------------------------------------
# Teste pentru clientul IMAP simulat (sincrone, cu asyncio.run — fără pytest-asyncio)
# ---------------------------------------------------------------------------

class FakeImapServer:
    """Server IMAP4_SSL simulat pentru testarea clientului fără rețea."""

    def __init__(self, messages: dict[bytes, tuple[bytes, bytes]], fail_login: bool = False):
        self.messages = messages
        self.fail_login = fail_login
        self.closed = False
        self.logged_out = False
        self.last_fetch_spec: str | None = None

    def login(self, user: str, password: str):
        if self.fail_login:
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        return "OK", [b"Logged in"]

    def select(self, mailbox: str, readonly: bool = True):
        return "OK", [str(len(self.messages)).encode("ascii")]

    def uid(self, command: str, *args):
        cmd = command.upper()
        if cmd == "SEARCH":
            uids = b" ".join(self.messages.keys())
            return "OK", [uids]
        if cmd == "FETCH":
            uid_bytes, spec = args[0], args[1]
            self.last_fetch_spec = spec
            if uid_bytes not in self.messages:
                return "OK", [None]
            flags_meta, raw_body = self.messages[uid_bytes]
            return "OK", [(flags_meta, raw_body)]
        return "NO", []

    def close(self):
        self.closed = True

    def logout(self):
        self.logged_out = True


def test_imap_client_fetch_inbox_uses_ssl_context_and_partial_peek():
    sample_eml = (
        b"From: Profesor <prof@unitbv.ro>\r\n"
        b"Subject: Curs APD\r\n"
        b"Date: Wed, 02 Dec 2026 10:00:00 +0000\r\n"
        b"\r\n"
        b"Materialul pentru laborator.\r\n"
    )
    fake_server = FakeImapServer(
        {
            b"10": (b"10 (UID 10 FLAGS (\\Seen) BODY[]<0> {120}", sample_eml),
            b"11": (b"11 (UID 11 FLAGS () BODY[]<0> {120}", sample_eml),
        }
    )
    captured_kwargs: dict = {}

    def factory(host, port, **kwargs):
        captured_kwargs["host"] = host
        captured_kwargs["port"] = port
        captured_kwargs.update(kwargs)
        return fake_server

    cfg = ImapConfig(host="student.unitbv.ro", port=993, username="u", password="p")
    client = ImapMailClient(cfg, imap_factory=factory)

    assert client.mode == "real"
    emails = asyncio.run(client.fetch_inbox(limit=10))

    assert isinstance(captured_kwargs.get("ssl_context"), ssl.SSLContext)
    assert fake_server.last_fetch_spec == "(FLAGS BODY.PEEK[]<0.65536>)"
    assert len(emails) == 2
    # Ordinea e descrescătoare (UID 11 primul)
    assert emails[0].id == "11"
    assert emails[0].is_read is False
    assert emails[1].id == "10"
    assert emails[1].is_read is True
    assert fake_server.logged_out is True


def test_imap_client_raises_source_error_on_auth_failure():
    fake_server = FakeImapServer({}, fail_login=True)
    cfg = ImapConfig(host="student.unitbv.ro", port=993, username="u", password="wrong")
    client = ImapMailClient(cfg, imap_factory=lambda *a, **kw: fake_server)

    with pytest.raises(SourceError) as exc_info:
        asyncio.run(client.fetch_inbox(limit=5))

    assert exc_info.value.source == "email"


def test_validate_email_id_rejects_non_digits():
    assert validate_email_id("12345") == "12345"
    with pytest.raises(ValueError):
        validate_email_id("123; DELETE")
    with pytest.raises(ValueError):
        validate_email_id("../etc/passwd")