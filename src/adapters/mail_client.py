"""Conector IMAP peste SSL pentru citirea emailurilor reale (implementează MailProvider)."""

from __future__ import annotations

import asyncio
import imaplib
import os
import re
import socket
import ssl
from dataclasses import dataclass
from typing import Callable

from src.adapters.mail_parser import parse_raw_email, to_email_summary
from src.backend.interfaces import SourceError
from src.backend.schemas import EmailDetail, EmailFilter, EmailList

SOURCE_NAME = "email"
MAX_FETCH_BYTES = 65536  # 64 KB: antete + începutul corpului, fără atașamente mari


def _env_clean(name: str, default: str) -> str:
    """Citește o variabilă de mediu eliminând eventuale comentarii inline (`# ...`)."""
    return os.getenv(name, default).split("#", 1)[0].strip()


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
        host = _env_clean("IMAP_HOST", "student.unitbv.ro")
        port_raw = _env_clean("IMAP_PORT", "993")
        username = _env_clean("IMAP_USERNAME", "")
        password = _env_clean("IMAP_PASSWORD", "")
        mailbox = _env_clean("IMAP_MAILBOX", "INBOX")
        timeout_raw = _env_clean("IMAP_TIMEOUT_S", "10.0")
        try:
            port = int(port_raw)
            timeout_s = float(timeout_raw)
        except ValueError as exc:
            raise SourceError(SOURCE_NAME, f"Configurare IMAP invalidă în mediu: {exc}") from exc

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


def validate_email_id(email_id: str) -> str:
    """Validează că UID-ul mesajului conține exclusiv cifre (protecție împotriva injecției IMAP)."""
    cleaned = str(email_id).strip()
    if not cleaned or not cleaned.isdigit():
        raise ValueError(f"Identificator email invalid (trebuie să conțină doar cifre): {email_id!r}")
    return cleaned


class ImapMailClient:
    """Implementare reală a protocolului `MailProvider` peste IMAP SSL."""

    mode: str = "real"

    def __init__(
        self,
        config: ImapConfig | None = None,
        *,
        imap_factory: Callable[..., imaplib.IMAP4_SSL] | None = None,
    ) -> None:
        self._config = config
        self._imap_factory = imap_factory or imaplib.IMAP4_SSL

    def _get_config(self) -> ImapConfig:
        return self._config if self._config is not None else ImapConfig.from_env()

    def _connect(self) -> imaplib.IMAP4_SSL:
        cfg = self._get_config()
        if not cfg.username or not cfg.password:
            raise SourceError(
                SOURCE_NAME,
                "Credențialele IMAP (IMAP_USERNAME / IMAP_PASSWORD) lipsesc din configurare.",
            )
        try:
            ssl_context = ssl.create_default_context()
            conn = self._imap_factory(
                cfg.host,
                cfg.port,
                ssl_context=ssl_context,
                timeout=cfg.timeout_s,
            )
            conn.login(cfg.username, cfg.password)
            status, _ = conn.select(cfg.mailbox, readonly=True)
            if status != "OK":
                conn.logout()
                raise SourceError(
                    SOURCE_NAME,
                    f"Folderul '{cfg.mailbox}' nu a putut fi deschis.",
                )
            return conn
        except SourceError:
            raise
        except (imaplib.IMAP4.error, ssl.SSLError, socket.timeout, OSError) as exc:
            raise SourceError(SOURCE_NAME, f"Eroare conectare IMAP: {exc}") from exc

    def fetch_inbox_sync(
        self,
        limit: int = 50,
        email_filter: EmailFilter = EmailFilter.ALL,
    ) -> list[EmailDetail]:
        """Descarcă ultimele `limit` mesaje din INBOX (antete + primii 64 KB din corp)."""
        if limit <= 0:
            return []

        conn = self._connect()
        try:
            status, data = conn.uid("search", None, "ALL")
            if status != "OK" or not data or not data[0]:
                return []

            all_uids = data[0].split()
            recent_uids = list(reversed(all_uids[-limit:]))

            results: list[EmailDetail] = []
            fetch_spec = f"(FLAGS BODY.PEEK[]<0.{MAX_FETCH_BYTES}>)"

            for uid_bytes in recent_uids:
                uid_str = uid_bytes.decode("ascii")
                fetch_status, msg_data = conn.uid("fetch", uid_bytes, fetch_spec)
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
        except SourceError:
            raise
        except (imaplib.IMAP4.error, ssl.SSLError, socket.timeout, OSError) as exc:
            raise SourceError(SOURCE_NAME, f"Eroare la citirea mesajelor IMAP: {exc}") from exc
        finally:
            try:
                conn.close()
                conn.logout()
            except Exception:
                pass

    def fetch_by_id_sync(self, email_id: str) -> EmailDetail | None:
        """Aduce detaliile complete (inclusiv preview) pentru un singur mesaj după UID."""
        valid_uid = validate_email_id(email_id)
        conn = self._connect()
        try:
            fetch_spec = f"(FLAGS BODY.PEEK[]<0.{MAX_FETCH_BYTES}>)"
            fetch_status, msg_data = conn.uid("fetch", valid_uid.encode("ascii"), fetch_spec)
            if fetch_status != "OK" or not msg_data:
                return None

            for item in msg_data:
                if isinstance(item, tuple):
                    is_read = _has_seen_flag(item[0])
                    return parse_raw_email(item[1], uid=valid_uid, is_read=is_read)
            return None
        except SourceError:
            raise
        except (imaplib.IMAP4.error, ssl.SSLError, socket.timeout, OSError) as exc:
            raise SourceError(SOURCE_NAME, f"Eroare la citirea mesajului {valid_uid}: {exc}") from exc
        finally:
            try:
                conn.close()
                conn.logout()
            except Exception:
                pass

    async def fetch_inbox(self, limit: int = 50) -> list[EmailDetail]:
        """Metoda din contractul `MailProvider`: întoarce ultimele `limit` mesaje."""
        return await asyncio.to_thread(self.fetch_inbox_sync, limit, EmailFilter.ALL)

    async def fetch_email_list(
        self,
        limit: int = 50,
        email_filter: EmailFilter = EmailFilter.ALL,
    ) -> EmailList:
        """Întoarce `EmailList` cu elemente `EmailSummary` (fără preview)."""
        details = await asyncio.to_thread(self.fetch_inbox_sync, limit, email_filter)
        summaries = [to_email_summary(item) for item in details]
        unread_count = sum(1 for item in details if not item.is_read)
        return EmailList(items=summaries, unread_count=unread_count)

    async def fetch_email_detail(self, email_id: str) -> EmailDetail | None:
        """Întoarce `EmailDetail` complet pentru un mesaj."""
        return await asyncio.to_thread(self.fetch_by_id_sync, email_id)