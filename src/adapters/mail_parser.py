"""Parser și sanitizator pentru mesajele email brute (RFC 5322 / MIME)."""

from __future__ import annotations

import email
import html
import re
from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parseaddr, parsedate_to_datetime

from src.backend.schemas import EmailDetail, EmailSummary

# Cuvinte-cheie pentru detectarea automată a emailurilor prioritare (domeniu universitar)
PRIORITY_KEYWORDS = (
    "urgent",
    "important",
    "restanta",
    "restanță",
    "examen",
    "colocviu",
    "bursa",
    "bursă",
    "secretariat",
    "termen",
    "deadline",
    "avertisment",
)

_SCRIPT_STYLE_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")


def decode_mime_header(raw_value: str | None) -> str:
    """Decodează antete MIME (UTF-8, ISO-8859-2, quoted-printable, base64)."""
    if not raw_value:
        return ""
    try:
        decoded = str(make_header(decode_header(raw_value)))
        return _WHITESPACE_RE.sub(" ", decoded).strip()
    except Exception:
        return raw_value.strip()


def sanitize_html_to_text(raw_html: str) -> str:
    """Elimină complet tag-urile HTML/scripturile și normalizează spațiile (protecție XSS)."""
    if not raw_html:
        return ""
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw_html)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def truncate_preview(text: str, max_length: int = 500) -> str:
    """Trunchiază textul la maximum `max_length` caractere fără a tăia cuvinte la jumătate."""
    cleaned = _WHITESPACE_RE.sub(" ", text).strip()
    if len(cleaned) <= max_length:
        return cleaned

    cut = cleaned[: max_length - 1]
    last_space = cut.rfind(" ")
    if last_space > max_length // 2:
        cut = cut[:last_space]
    return f"{cut.rstrip()}…"


def parse_email_date(raw_date: str | None) -> datetime:
    """Convertește data din antet într-un obiect `datetime` cu fus orar UTC."""
    if not raw_date:
        return datetime.now(timezone.utc)
    try:
        dt = parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _decode_part_payload(part: Message) -> str:
    """Extrage și decodează conținutul text al unei părți MIME."""
    payload = part.get_payload(decode=True)
    if payload is None:
        raw = part.get_payload()
        return raw if isinstance(raw, str) else ""

    charset = part.get_content_charset() or "utf-8"
    for enc in (charset, "utf-8", "iso-8859-2", "latin-1"):
        try:
            return payload.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return payload.decode("utf-8", errors="replace")


def extract_body_text(msg: Message) -> str:
    """Extrage corpul mesajului preferând text/plain, cu fallback sanitizat pe text/html."""
    plain_parts: list[str] = []
    html_parts: list[str] = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disposition:
                continue
            if content_type == "text/plain":
                plain_parts.append(_decode_part_payload(part))
            elif content_type == "text/html":
                html_parts.append(_decode_part_payload(part))
    else:
        content_type = msg.get_content_type()
        text = _decode_part_payload(msg)
        if content_type == "text/html":
            html_parts.append(text)
        else:
            plain_parts.append(text)

    if plain_parts:
        raw_text = "\n".join(plain_parts)
        return sanitize_html_to_text(raw_text)
    if html_parts:
        return sanitize_html_to_text("\n".join(html_parts))
    return ""


def _detect_priority(subject: str, sender_address: str, raw_importance: str | None) -> bool:
    """Determină dacă un mesaj trebuie marcat ca prioritar."""
    if raw_importance and raw_importance.strip().lower() in ("high", "1", "urgent"):
        return True
    subject_lower = subject.lower()
    if any(kw in subject_lower for kw in PRIORITY_KEYWORDS):
        return True
    if "secretariat" in sender_address.lower():
        return True
    return False


def parse_raw_email(
    raw_bytes: bytes,
    uid: str,
    is_read: bool = False,
) -> EmailDetail:
    """Parsează un mesaj RFC 5322 brut și întoarce modelul `EmailDetail` validat."""
    msg = email.message_from_bytes(raw_bytes)

    raw_from = decode_mime_header(msg.get("From"))
    display_name, address = parseaddr(raw_from)
    sender_address = address.strip() or "necunoscut@necunoscut"
    sender_name = display_name.strip() or sender_address.split("@")[0]

    subject = decode_mime_header(msg.get("Subject")) or "(Fără subiect)"
    received_at = parse_email_date(msg.get("Date"))
    importance = decode_mime_header(msg.get("Importance") or msg.get("X-Priority"))
    is_priority = _detect_priority(subject, sender_address, importance)

    clean_body = extract_body_text(msg)
    preview = truncate_preview(clean_body, max_length=500)

    return EmailDetail(
        id=str(uid),
        sender_name=sender_name,
        sender_address=sender_address,
        subject=subject,
        received_at=received_at,
        is_read=is_read,
        is_priority=is_priority,
        preview=preview,
    )


def to_email_summary(detail: EmailDetail) -> EmailSummary:
    """Convertește un `EmailDetail` în `EmailSummary` (fără preview, pentru afișare blocată)."""
    return EmailSummary(
        id=detail.id,
        sender_name=detail.sender_name,
        sender_address=detail.sender_address,
        subject=detail.subject,
        received_at=detail.received_at,
        is_read=detail.is_read,
        is_priority=detail.is_priority,
    )