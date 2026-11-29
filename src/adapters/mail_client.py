"""Conector IMAP peste SSL pentru citirea emailurilor reale."""

from __future__ import annotations

import asyncio
import imaplib
import os
import re
import socket
from dataclasses import dataclass

from src.adapters.mail_parser import parse_raw_email, to_email_summary
from src.backend.schemas import EmailDetail, EmailFilter, EmailList


class MailSourceUnavailableError(Exception):
    """Ridicată când serverul IMAP nu răspunde sau autentificarea eșuează."""


@dataclass(frozen=True)
class ImapConfig:
    host: str
    port: int
    username: str
    password: str
    mailbox: str = "INBOX"
    timeout_s: float = 10.0

    @classmethod
    def from_env(cls) -> ImapConfig:
        """Încarcă configurația IMAP din variabilele de mediu (.env)."""
        host = os.getenv("IMAP_HOST", "student.unitbv.ro").strip()
        port = int(os.getenv("IMAP_PORT", "993"))
        username = os.getenv("IMAP_USERNAME", "").strip()
        password = os.getenv("IMAP_PASSWORD", "").strip()
        mailbox = os.getenv("IMAP_MAILBOX", "INBOX").strip()
        timeout_s = float(os.getenv("IMAP_TIMEOUT_S", "10.0"))
        return cls(
            host=host,
            port=port,
            username=username,
            password=password,
            mailbox=mailbox,
            timeout_s=timeout_s,
        )


_FLAGS_RE = re.compile(rb"FLAGS\s*\(([^)]*)\)", re.IGNORECASE)


def _has_seen_flag(meta_bytes: bytes) -> bool:
    match = _FLAGS_RE.search(meta_bytes)
    if not match:
        return False
    flags = match.group(1).lower().split()
    return b"\\seen" in flags


class ImapMailClient:
    """Client IMAP SSL thread-safe care expune metode sincrone și asincrone."""

    def __init__(self, config: ImapConfig | None = None) -> None:
        self.config = config or ImapConfig.from_env()

    def _connect(self) -> imaplib.IMAP4_SSL:
        if not self.config.username or not self.config.password:
            raise MailSourceUnavailableError(
                "Credențialele IMAP (IMAP_USERNAME / IMAP_PASSWORD) lipsesc din configurare."
            )
        try:
            conn = imaplib.IMAP4_SSL(
                host=self.config.host,
                port=self.config.port,
                timeout=self.config.timeout_s,
            )
            conn.login(self.config.username, self.config.password)
            status, _ = conn.select(self.config.mailbox, readonly=True)
            if status != "OK":
                conn.logout()
                raise MailSourceUnavailableError(
                    f"Folderul '{self.config.mailbox}' nu a putut fi deschis."
                )
            return conn
        except (imaplib.IMAP4.error, socket.timeout, OSError) as exc:
            raise MailSourceUnavailableError(f"Eroare conectare IMAP: {exc}") from exc

    def fetch_recent_sync(
        self,
        limit: int = 20,
        email_filter: EmailFilter = EmailFilter.ALL,
    ) -> list[EmailDetail]:
        """Descarcă ultimele `limit` mesaje din INBOX folosind BODY.PEEK[] (nu schimbă starea citit)."""
        conn = self._connect()
        try:
            status, data = conn.uid("search", None, "ALL")
            if status != "OK" or not data or not data[0]:
                return []

            all_uids = data[0].split()
            recent_uids = list(reversed(all_uids[-limit:]))

            results: list[EmailDetail] = []
            for uid_bytes in recent_uids:
                uid_str = uid_bytes.decode("ascii")
                fetch_status, msg_data = conn.uid("fetch", uid_bytes, "(FLAGS BODY.PEEK[])")
                if fetch_status != "OK" or not msg_data:
                    continue

                raw_email: bytes | None = None
                is_read = False
                for item in msg_data:
                    if isinstance(item, tuple):
                        is_read = _has_seen_flag(item[0])
                        raw_email = item[1]
                        break

                if not raw_email:
                    continue

                parsed = parse_raw_email(raw_email, uid=uid_str, is_read=is_read)

                if email_filter == EmailFilter.UNREAD and parsed.is_read:
                    continue
                if email_filter == EmailFilter.PRIORITY and not parsed.is_priority:
                    continue

                results.append(parsed)

            return results
        except (imaplib.IMAP4.error, socket.timeout, OSError) as exc:
            raise MailSourceUnavailableError(f"Eroare la citirea mesajelor IMAP: {exc}") from exc
        finally:
            try:
                conn.close()
                conn.logout()
            except Exception:
                pass

    def fetch_by_id_sync(self, email_id: str) -> EmailDetail | None:
        """Aduce detaliile complete (inclusiv preview) pentru un singur mesaj după UID."""
        conn = self._connect()
        try:
            fetch_status, msg_data = conn.uid("fetch", email_id.encode("ascii"), "(FLAGS BODY.PEEK[])")
            if fetch_status != "OK" or not msg_data:
                return None

            for item in msg_data:
                if isinstance(item, tuple):
                    is_read = _has_seen_flag(item[0])
                    return parse_raw_email(item[1], uid=email_id, is_read=is_read)
            return None
        except (imaplib.IMAP4.error, socket.timeout, OSError) as exc:
            raise MailSourceUnavailableError(f"Eroare la citirea mesajului {email_id}: {exc}") from exc
        finally:
            try:
                conn.close()
                conn.logout()
            except Exception:
                pass

    async def fetch_email_list(
        self,
        limit: int = 20,
        email_filter: EmailFilter = EmailFilter.ALL,
    ) -> EmailList:
        """Versiune asincronă pentru FastAPI: întoarce `EmailList` cu `EmailSummary`."""
        details = await asyncio.to_thread(self.fetch_recent_sync, limit, email_filter)
        summaries = [to_email_summary(item) for item in details]
        unread_count = sum(1 for item in details if not item.is_read)
        return EmailList(items=summaries, unread_count=unread_count)

    async def fetch_email_detail(self, email_id: str) -> EmailDetail | None:
        """Versiune asincronă pentru FastAPI: întoarce `EmailDetail` complet."""
        return await asyncio.to_thread(self.fetch_by_id_sync, email_id)