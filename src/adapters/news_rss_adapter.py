"""Adaptorul de știri DATA-WN: agregator RSS/Atom cu feedparser.

Implementează NewsProvider din src/backend/interfaces.py:

    async def fetch(sources: list[NewsSource]) -> list[NewsItem]

Pentru fiecare sursă activă descarcă fluxul cu httpx.AsyncClient (timeout
explicit, fără chei API), îl parsează cu feedparser (RSS 2.0 și Atom) și
normalizează articolele în NewsItem:
  - id = sha1(link) — stabil, pentru deduplicare
  - summary = text simplu, fără HTML/scripturi, maximum 600 caractere
  - deduplicare după link, ordonare descrescătoare după published_at (UTC)

La eșecul tuturor surselor ridică SourceError; dacă măcar o sursă merge,
întoarce știrile ei (erorile parțiale se loghează). Un flux valid, dar gol,
nenucontează ca eroare. Adaptorul nu face retry și nu cunoaște cache-ul.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import io
import logging
import math
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

import feedparser
import httpx
from pydantic import HttpUrl, ValidationError

from src.backend.interfaces import SourceError
from src.backend.schemas import NewsItem, NewsSource

log = logging.getLogger(__name__)

SOURCE_NAME = "news"
DEFAULT_TIMEOUT_S = 10.0
SUMMARY_MAX_CHARS = 600
# Retry-After este transmis către CACHE; îl limităm ca să nu blocheze schedulerul
MAX_RETRY_AFTER_S = 3600.0
# Unele feed-uri (ex. phys.org) resping cererile fără User-Agent
USER_AGENT = "SmartTouchDashboard/1.0 (educational project; Raspberry Pi)"

# Elimină blocurile <script> și <style> înainte de a curăța tagurile
_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
# Tag HTML real: < urmat de literă, '!', '?' sau '/'+literă (ex. <b>, </p>, <!-- -->).
# „<” urmat de spațiu sau cifră e text obișnuit („5 < 6") și NU se elimină.
_TAG_RE = re.compile(r"</?[a-zA-Z!?][^>]*>")
_WHITESPACE_RE = re.compile(r"\s+")

# Fluxuri RSS/Atom verificate (răspund 200 cu XML valid, noiembrie 2026).
# Pot fi folosite ca surse implicite în ConfigStore (CACHE).
VERIFIED_FEEDS: tuple[tuple[str, str, str], ...] = (
    # (id, nume, url)
    ("ars-technica", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
    ("phys-org", "Phys.org", "https://phys.org/rss-feed/"),
    ("sciencedaily", "ScienceDaily", "https://www.sciencedaily.com/rss/all.xml"),
    ("unitbv-stiri", "UNITBV — Știri și evenimente",
     "https://unitbv.ro/?option=com_content&view=category&id=176&format=feed&type=rss"),
)


def _strip_markup(text: str) -> str:
    """Elimină blocurile script/style și toate tagurile HTML."""
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    return _TAG_RE.sub(" ", text)


def clean_html(raw: str | None) -> str:
    """Convertește conținutul HTML din RSS în text simplu sigur.

    Entitățile HTML pot fi codificate de mai multe ori (ex. `&amp;lt;`).
    De aceea facem două trepte de decodificare, fiecare urmată de eliminarea
    markup-ului: orice tag rezultat din decodificare e eliminat înainte să
    ajungă în output. Ce rămâne sunt exclusiv entități neverificabile ca
    markup — text inofensiv.
    """
    if not raw:
        return ""
    text = html.unescape(raw)
    text = _strip_markup(text)
    text = _strip_markup(html.unescape(text))
    text = _WHITESPACE_RE.sub(" ", text).strip()
    if len(text) > SUMMARY_MAX_CHARS:
        text = text[: SUMMARY_MAX_CHARS - 1].rstrip() + "…"
    return text


def _parse_published(entry: dict[str, Any]) -> datetime | None:
    """Extrage published_at dintr-un entry feedparser, ca datetime UTC.

    Acceptă published_parsed / updated_parsed / dc:date. Intrările fără dată
    validă întorc None și sunt excluse (nu inventăm o dată).
    """
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = entry.get(key)
        if parsed is None:
            # unele fluxuri pun data doar ca string — feedparser o parsează deja
            continue
        try:
            return datetime(*parsed[:6], tzinfo=timezone.utc)
        except (TypeError, ValueError):
            continue

    for key in ("published", "updated", "created", "dc_date"):
        raw = entry.get(key)
        if not isinstance(raw, str) or not raw.strip():
            continue
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            # RSS date format: "Sun, 22 Nov 2026 10:15:00 +0200"
            try:
                dt = parsedate_to_datetime(raw)
            except (TypeError, ValueError):
                continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def _entry_summary(entry: dict[str, Any]) -> str:
    """Alege cel mai bun câmp de sumar: content:encoded > summary > description."""
    content = entry.get("content")
    if isinstance(content, list) and content:
        value = content[0].get("value") if isinstance(content[0], dict) else None
        if value:
            return clean_html(str(value))
    return clean_html(entry.get("summary") or entry.get("description"))


def _entry_id(link: str) -> str:
    return hashlib.sha1(link.encode("utf-8")).hexdigest()


class RssNewsAdapter:
    """NewsProvider pe RSS/Atom cu feedparser.

    Parametri:
        client: httpx.AsyncClient opțional (injectabil în teste cu MockTransport).
        timeout_s: timeout explicit per request.
    """

    def __init__(self, client: httpx.AsyncClient | None = None, *, timeout_s: float = DEFAULT_TIMEOUT_S) -> None:
        self._client = client
        self._timeout = httpx.Timeout(timeout_s)

    async def fetch(self, sources: list[NewsSource]) -> list[NewsItem]:
        active = [s for s in sources if s.enabled]
        if not active:
            return []

        async with self._maybe_client() as client:
            results = await asyncio.gather(
                *(self._fetch_source(client, source) for source in active),
                return_exceptions=True,
            )

        items: list[NewsItem] = []
        errors: list[str] = []
        for source, result in zip(active, results):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, SourceError):
                errors.append(str(result))
                log.warning("Sursa RSS '%s' a eșuat: %s", source.name, result)
            elif isinstance(result, BaseException):
                errors.append(f"{source.name}: {result!r}")
                log.warning("Eroare neașteptată la sursa '%s': %r", source.name, result)
            else:
                items.extend(result)

        # Nu ascundem erorile de rețea: dacă NICI o sursă nu a mers, ridicăm SourceError.
        # O singură sursă eșuată -> reluăm eroarea ei (păstrează retry_after_s la 429).
        if not items:
            if len(errors) == 1 and isinstance(results[0], SourceError):
                raise results[0]
            if errors:
                raise SourceError(SOURCE_NAME, "; ".join(errors))

        return self._deduplicate_and_sort(items)

    async def validate_feed(self, url: str) -> None:
        """Verifică că `url` returnează un flux RSS/Atom valid, înainte de salvare.

        HTTP 200 nu este suficient: conținutul trebuie să fie un flux RSS 2.0
        sau Atom pe care feedparser îl recunoaște. Un feed valid dar gol este
        acceptat. La orice problemă ridică SourceError (inclusiv retry_after_s
        la HTTP 429), fără să salveze nimic — persistența aparține CACHE-ului.
        """
        url_str = str(url).strip()
        if not url_str:
            raise SourceError(SOURCE_NAME, "URL-ul sursei este gol")
        if urlsplit(url_str).scheme.lower() not in ("http", "https"):
            raise SourceError(SOURCE_NAME, f"protocol neacceptat pentru sursa nouă: {url_str!r}")

        async with self._maybe_client() as client:
            feed = await self._download_feed(client, url_str, label=url_str)

        if not getattr(feed, "version", ""):
            raise SourceError(
                SOURCE_NAME,
                f"'{url_str}' nu a returnat un flux RSS/Atom valid",
            )
        # bozo = XML strict stricat; feedparser poate extrage 'articole' fantomă
        # din el. Acceptăm bozo doar dacă măcar un entry produce un NewsItem valid,
        # exact ca în fetch(); altfel fluxul e inutilizabil -> respingem.
        if getattr(feed, "bozo", 0) and feed.entries:
            probe = NewsSource(id="validation", name=url_str, url=url_str, enabled=True)
            if not any(self._to_news_item(probe, e) is not None for e in feed.entries):
                raise SourceError(
                    SOURCE_NAME,
                    f"flux invalid la '{url_str}': {feed.bozo_exception}",
                )
        elif getattr(feed, "bozo", 0):
            raise SourceError(
                SOURCE_NAME,
                f"flux invalid la '{url_str}': {feed.bozo_exception}",
            )

    # ------------------------------------------------------------------
    # Descărcare și parsare per sursă
    # ------------------------------------------------------------------

    async def _download_feed(self, client: httpx.AsyncClient, url: str, *, label: str) -> Any:
        """Descarcă `url` și îl parsează cu feedparser. Ridică SourceError la eșec."""
        try:
            response = await client.get(
                url,
                headers={"User-Agent": USER_AGENT},
                follow_redirects=True,
            )
            response.raise_for_status()
        except httpx.TimeoutException as e:
            raise SourceError(SOURCE_NAME, f"timeout la '{label}' ({url})") from e
        except httpx.HTTPStatusError as e:
            retry_after = self._retry_after_s(e.response)
            raise SourceError(
                SOURCE_NAME,
                f"HTTP {e.response.status_code} la '{label}' ({url})",
                retry_after_s=retry_after,
            ) from e
        except httpx.HTTPError as e:
            raise SourceError(SOURCE_NAME, f"eroare de rețea la '{label}': {e}") from e

        # feedparser e sincron; îl rulăm în thread ca să nu blocheze bucla de evenimente.
        # BytesIO e obligatoriu: altfel feedparser tratează bytes scurți ca
        # nume de fișier/cale locală și poate citi fișiere de pe disc.
        return await asyncio.to_thread(feedparser.parse, io.BytesIO(response.content))

    async def _fetch_source(self, client: httpx.AsyncClient, source: NewsSource) -> list[NewsItem]:
        url = str(source.url)
        feed = await self._download_feed(client, url, label=source.name)

        if not feed.entries:
            # bozo = XML stricat; version gol = conținut care nu e deloc RSS/Atom (ex. HTML)
            if getattr(feed, "bozo", 0) and feed.bozo_exception:
                raise SourceError(
                    SOURCE_NAME,
                    f"flux invalid la '{source.name}': {feed.bozo_exception}",
                )
            if not getattr(feed, "version", ""):
                raise SourceError(
                    SOURCE_NAME,
                    f"'{source.name}' nu a returnat un flux RSS/Atom valid",
                )
            return []  # flux valid, dar fără articole

        items = []
        for entry in feed.entries:
            item = self._to_news_item(source, entry)
            if item is not None:
                items.append(item)

        # feedparser e iertător: poate extrage 'articole' din XML rupt.
        # Dacă bozo e setat și nu a rămas nimic valid, tratăm fluxul ca invalid.
        if not items and getattr(feed, "bozo", 0):
            raise SourceError(
                SOURCE_NAME,
                f"flux invalid la '{source.name}': {feed.bozo_exception}",
            )
        return items

    def _to_news_item(self, source: NewsSource, entry: Any) -> NewsItem | None:
        title = entry.get("title")
        link = entry.get("link")
        published_at = _parse_published(entry)

        # Nu generăm știri fictive: titlul, un link valid și o dată sunt obligatorii
        if not title or not link or published_at is None:
            return None

        try:
            link_url = HttpUrl(link)
        except ValidationError:
            return None

        return NewsItem(
            id=_entry_id(str(link_url)),
            source_id=source.id,
            source_name=source.name,
            title=clean_html(str(title)),
            summary=_entry_summary(entry),
            link=link_url,
            published_at=published_at,
        )

    @staticmethod
    def _deduplicate_and_sort(items: list[NewsItem]) -> list[NewsItem]:
        """Deduplicare după id (= sha1(link)); la link lipsă itemul a fost deja exclus.

        Păstrează apariția cu data cea mai nouă, apoi ordonează descrescător.
        """
        by_id: dict[str, NewsItem] = {}
        for item in items:
            existing = by_id.get(item.id)
            if existing is None or item.published_at > existing.published_at:
                by_id[item.id] = item
        return sorted(by_id.values(), key=lambda n: n.published_at, reverse=True)

    @staticmethod
    def _retry_after_s(response: httpx.Response) -> float | None:
        """Extrage Retry-After la HTTP 429: secunde sau HTTP-date (RFC 9110).

        Returnează întotdeauna o valoare finită în [0, MAX_RETRY_AFTER_S]
        sau None dacă header-ul lipsește / e invalid. Adaptorul nu face retry;
        doar transmite indicația către CACHE prin SourceError.retry_after_s.
        """
        if response.status_code != 429:
            return None
        raw = response.headers.get("Retry-After")
        if raw is None:
            return None
        value = raw.strip()
        if not value:
            return None

        try:
            seconds = float(value)
        except ValueError:
            seconds = None
        if seconds is not None:
            # NaN / ±Infinity / negative sunt invalide pentru backoff
            if not math.isfinite(seconds) or seconds < 0:
                return None
            return min(MAX_RETRY_AFTER_S, seconds)

        # Format HTTP-date: "Wed, 21 Oct 2015 07:28:00 GMT"
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        delta = (retry_at - datetime.now(timezone.utc)).total_seconds()
        # Dată expirată -> 0 (se poate reîncerca imediat), nu valoare negativă
        return min(MAX_RETRY_AFTER_S, max(0.0, delta))

    # ------------------------------------------------------------------
    # Gestionarea clientului httpx (injectabil pentru teste)
    # ------------------------------------------------------------------

    def _maybe_client(self):
        if self._client is not None:
            return _SharedClient(self._client)
        return httpx.AsyncClient(timeout=self._timeout)


class _SharedClient:
    """Context manager care NU închide un client injectat extern."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def __aenter__(self) -> httpx.AsyncClient:
        return self._client

    async def __aexit__(self, *exc) -> None:
        return None
