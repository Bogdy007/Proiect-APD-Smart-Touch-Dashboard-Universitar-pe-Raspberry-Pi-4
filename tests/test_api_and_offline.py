"""Teste de integrare QA: contractul fiecărei rute API și comportamentul offline.

Responsabil: QA (Neculcea Sabin). ID-urile T-xx sunt scenariile din
docs/widget_specifications.md, secțiunea 9; planul complet e în docs/test_plan.md.

Fișierul are două părți.

1. Contractul API (rulează mereu, pe serviciile din mock_services.py):
   fiecare rută întoarce modelul din schemas.py, erorile au formatul
   ErrorResponse, iar previzualizările și setările cer PIN.

2. Lanțul complet, fără internet (markerii `chain` și `offline`):
   adaptoarele reale DATA-WN (Open-Meteo, RSS) primesc răspunsuri false prin
   httpx.MockTransport, datele trec prin cache-ul SQLite al modulului CACHE și
   ies prin API. Sursele sunt forțate pe timeout, HTTP 500 și HTTP 429, iar
   testele verifică faptul că API-ul servește datele din cache, cu
   `is_stale = true` și vârsta lor. Până când un modul ajunge în main, testele
   care depind de el sunt sărite, iar `pytest -ra` afișează motivul.

Rulare: `pytest tests/test_api_and_offline.py` sau doar scenariile offline: `pytest -m offline`.
"""

from __future__ import annotations

import asyncio
import contextlib
import email.policy
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from src.adapters.news_rss_adapter import RssNewsAdapter
from src.adapters.weather_adapter import DAILY_COUNT, HOURLY_COUNT, OpenMeteoWeatherAdapter
from src.backend.app import Services, create_app
from src.backend.interfaces import SourceError
from src.backend.mock_services import MockAuthService, MockMetricsProvider
from src.backend.schemas import (
    AuthStatus,
    DashboardConfig,
    DataSource,
    EmailDetail,
    EmailList,
    Envelope,
    ErrorResponse,
    HealthStatus,
    NewsList,
    NewsSource,
    SessionInfo,
    SystemMetrics,
    TelemetrySnapshot,
    WeatherCondition,
    WeatherData,
)

PIN = "4321"
REPO_ROOT = Path(__file__).resolve().parents[1]

CACHE_MODULE = "src.cache.cache_manager"
SCHEDULER_MODULE = "src.cache.scheduler"
MAIL_PARSER_MODULE = "src.adapters.mail_parser"
WAITING_FOR_CACHE = "modulul CACHE (src/cache/cache_manager.py) nu e încă în main"


def _validate(model, body):
    """Validează un răspuns JSON pe modelul din schemas.py (aruncă ValidationError dacă nu respectă)."""
    return TypeAdapter(model).validate_python(body)


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _auth(client: TestClient) -> dict[str, str]:
    r = client.post("/api/auth/unlock", json={"pin": PIN})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _no_html(text: str) -> bool:
    """True dacă textul nu conține taguri HTML (deci UI-ul îl poate afișa ca text simplu)."""
    return re.search(r"<\s*/?\s*[a-zA-Z!]", text) is None


# ===========================================================================
# Partea 1 — contractul API pe serviciile mock
# ===========================================================================

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PIN", PIN)
    monkeypatch.setenv("MAIL_MODE", "mock")
    with TestClient(create_app()) as c:
        yield c


# Fiecare rută /api din app.py trebuie să apară aici. Dacă adaugi o rută nouă,
# adaugă și un test de schemă pentru ea (test_every_api_route_is_covered pică altfel).
COVERED_ROUTES = {
    ("GET", "/api/health"),
    ("GET", "/api/email"),
    ("GET", "/api/email/{email_id}"),
    ("GET", "/api/weather"),
    ("GET", "/api/news"),
    ("GET", "/api/news/sources"),
    ("POST", "/api/news/sources"),
    ("PATCH", "/api/news/sources/{source_id}"),
    ("DELETE", "/api/news/sources/{source_id}"),
    ("POST", "/api/refresh/{widget}"),
    ("GET", "/api/config"),
    ("PUT", "/api/config"),
    ("GET", "/api/system/metrics"),
    ("GET", "/api/system/telemetry"),
    ("POST", "/api/auth/unlock"),
    ("POST", "/api/auth/lock"),
    ("GET", "/api/auth/status"),
}


def test_every_api_route_is_covered():
    app = create_app()
    actual = {
        (method, route.path)
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api")
        for method in route.methods - {"HEAD"}
    }
    missing = actual - COVERED_ROUTES
    assert not missing, f"Rute fără test de schemă în test_api_and_offline.py: {sorted(missing)}"


# (metodă, cale, cere PIN, corp JSON, status așteptat, model din schemas.py)
SCHEMA_CASES = [
    ("GET", "/api/health", False, None, 200, HealthStatus),
    ("GET", "/api/email", False, None, 200, Envelope[EmailList]),
    ("GET", "/api/email?filter=unread&limit=2", False, None, 200, Envelope[EmailList]),
    ("GET", "/api/email?filter=priority", False, None, 200, Envelope[EmailList]),
    ("GET", "/api/email/mock-1", True, None, 200, Envelope[EmailDetail]),
    ("GET", "/api/weather", False, None, 200, Envelope[WeatherData]),
    ("GET", "/api/news", False, None, 200, Envelope[NewsList]),
    ("GET", "/api/news?limit=1", False, None, 200, Envelope[NewsList]),
    ("GET", "/api/news/sources", False, None, 200, list[NewsSource]),
    ("POST", "/api/news/sources", True, {"name": "QA", "url": "https://example.org/qa.xml"}, 201, NewsSource),
    ("GET", "/api/config", False, None, 200, DashboardConfig),
    ("GET", "/api/system/metrics", False, None, 200, SystemMetrics),
    ("GET", "/api/system/telemetry", False, None, 200, TelemetrySnapshot),
    ("GET", "/api/auth/status", False, None, 200, AuthStatus),
    ("GET", "/api/auth/status", True, None, 200, AuthStatus),
    ("POST", "/api/auth/unlock", False, {"pin": PIN}, 200, SessionInfo),
]


@pytest.mark.parametrize(
    "method,path,needs_pin,body,status,model",
    SCHEMA_CASES,
    ids=[f"{c[0]} {c[1]}{' +PIN' if c[2] else ''}" for c in SCHEMA_CASES],
)
def test_route_returns_contract_schema(client, method, path, needs_pin, body, status, model):
    headers = _auth(client) if needs_pin else {}
    r = client.request(method, path, json=body, headers=headers)
    assert r.status_code == status, r.text
    _validate(model, r.json())


def test_put_config_returns_dashboard_config(client):
    h = _auth(client)
    cfg = client.get("/api/config").json()
    r = client.put("/api/config", json=cfg, headers=h)
    assert r.status_code == 200
    assert _validate(DashboardConfig, r.json()) == _validate(DashboardConfig, cfg)


def test_patch_and_delete_news_source_contract(client):
    h = _auth(client)
    sid = client.get("/api/news/sources").json()[0]["id"]
    r = client.patch(f"/api/news/sources/{sid}", json={"enabled": False}, headers=h)
    assert r.status_code == 200
    assert _validate(NewsSource, r.json()).enabled is False
    r = client.delete(f"/api/news/sources/{sid}", headers=h)
    assert r.status_code == 204 and r.content == b""


def test_lock_returns_204_and_closes_session(client):
    h = _auth(client)
    r = client.post("/api/auth/lock", headers=h)
    assert r.status_code == 204 and r.content == b""
    assert client.get("/api/email/mock-1", headers=h).status_code == 401


@pytest.mark.parametrize("widget", ["email", "weather", "news", "system"])
def test_refresh_accepts_every_widget(client, widget):
    r = client.post(f"/api/refresh/{widget}")
    assert r.status_code == 202 and r.json() == {"accepted": True}


def test_refresh_rejects_unknown_widget(client):
    assert client.post("/api/refresh/calendar").status_code == 422


# Erorile au mereu formatul ErrorResponse {code, message}, fără detalii tehnice (spec. 1.2).
ERROR_CASES = [
    ("GET", "/api/email/mock-1", False, None, 401, "AUTH_REQUIRED"),
    ("GET", "/api/email/nu-exista", True, None, 404, "NOT_FOUND"),
    ("POST", "/api/news/sources", False, {"name": "X", "url": "https://example.org/x.xml"}, 401, "AUTH_REQUIRED"),
    ("PATCH", "/api/news/sources/nu-exista", False, {"enabled": False}, 401, "AUTH_REQUIRED"),
    ("PATCH", "/api/news/sources/nu-exista", True, {"enabled": False}, 404, "NOT_FOUND"),
    ("DELETE", "/api/news/sources/nu-exista", False, None, 401, "AUTH_REQUIRED"),
    ("DELETE", "/api/news/sources/nu-exista", True, None, 404, "NOT_FOUND"),
    ("POST", "/api/auth/unlock", False, {"pin": "0000"}, 401, "INVALID_PIN"),
]


@pytest.mark.parametrize(
    "method,path,needs_pin,body,status,code",
    ERROR_CASES,
    ids=[f"{c[0]} {c[1]}{' +PIN' if c[2] else ''} -> {c[4]}" for c in ERROR_CASES],
)
def test_errors_use_error_response(client, method, path, needs_pin, body, status, code):
    headers = _auth(client) if needs_pin else {}
    r = client.request(method, path, json=body, headers=headers)
    assert r.status_code == status
    err = _validate(ErrorResponse, r.json())
    assert err.code == code
    assert "Traceback" not in r.text


def test_config_changes_require_pin_and_reject_duplicates(client):
    cfg = client.get("/api/config").json()
    r = client.put("/api/config", json=cfg)
    assert r.status_code == 401 and r.json()["code"] == "AUTH_REQUIRED"
    cfg["widgets"].append(dict(cfg["widgets"][0]))
    r = client.put("/api/config", json=cfg, headers=_auth(client))
    assert r.status_code == 422
    assert _validate(ErrorResponse, r.json()).code == "INVALID_CONFIG"


# ---------------------------------------------------------------------------
# Scenariile din secțiunea 9, pe serviciile mock
# ---------------------------------------------------------------------------

def test_t03_email_list_fields_order_and_unread_badge(client):
    body = client.get("/api/email?limit=100").json()
    env = _validate(Envelope[EmailList], body)
    items = env.data.items
    assert items, "lista de emailuri nu trebuie să fie goală în modul mock"
    for e in items:
        assert e.sender_name.strip() and e.subject.strip()
    # Lista nu expune corpul mesajului: previzualizarea cere PIN (C4).
    assert all("preview" not in raw for raw in body["data"]["items"])
    times = [e.received_at for e in items]
    assert times == sorted(times, reverse=True), "cele mai noi emailuri trebuie să fie primele"
    assert env.data.unread_count == sum(not e.is_read for e in items)


def test_t04_email_filters(client):
    def get(f):
        return _validate(Envelope[EmailList], client.get(f"/api/email?filter={f}&limit=100").json()).data

    all_, unread, prio = get("all"), get("unread"), get("priority")
    assert {e.id for e in unread.items} == {e.id for e in all_.items if not e.is_read}
    assert {e.id for e in prio.items} == {e.id for e in all_.items if e.is_priority}
    # Insigna de necitite din antet nu depinde de filtrul ales.
    assert all_.unread_count == unread.unread_count == prio.unread_count


def test_t04_email_limit(client):
    items = client.get("/api/email?limit=2").json()["data"]["items"]
    assert len(items) <= 2
    assert client.get("/api/email?limit=0").status_code == 422
    assert client.get("/api/email?filter=urgent").status_code == 422


def test_t05_preview_requires_pin_then_marks_read(client):
    before = _validate(Envelope[EmailList], client.get("/api/email?limit=100").json()).data
    target = next(e for e in before.items if not e.is_read)

    r = client.get(f"/api/email/{target.id}")
    assert r.status_code == 401 and r.json()["code"] == "AUTH_REQUIRED"
    # O încercare fără PIN nu are voie să marcheze emailul ca citit.
    still = _validate(Envelope[EmailList], client.get("/api/email?limit=100").json()).data
    assert still.unread_count == before.unread_count

    r = client.get(f"/api/email/{target.id}", headers=_auth(client))
    assert r.status_code == 200
    detail = _validate(Envelope[EmailDetail], r.json()).data
    assert detail.id == target.id
    assert detail.preview.strip() and len(detail.preview) <= 500
    assert detail.sender_address

    after = _validate(Envelope[EmailList], client.get("/api/email?limit=100").json()).data
    assert next(e for e in after.items if e.id == target.id).is_read is True
    assert after.unread_count == before.unread_count - 1


@pytest.mark.parametrize("mode", ["mock", "real"])
def test_t06_health_reports_mail_mode(monkeypatch, mode):
    monkeypatch.setenv("MAIL_MODE", mode)
    with TestClient(create_app()) as c:
        health = _validate(HealthStatus, c.get("/api/health").json())
    assert health.mail_mode == mode


def test_t07_weather_for_configured_location(client):
    cfg = _validate(DashboardConfig, client.get("/api/config").json())
    weather = _validate(Envelope[WeatherData], client.get("/api/weather").json()).data
    assert weather.location_name == cfg.location_name == "Brașov"
    assert (weather.latitude, weather.longitude) == (cfg.latitude, cfg.longitude)
    assert weather.hourly and weather.daily
    assert [p.time for p in weather.hourly] == sorted(p.time for p in weather.hourly)


def test_t08_news_sorted_unique_and_filtered_by_source(client):
    news = _validate(Envelope[NewsList], client.get("/api/news?limit=100").json()).data.items
    assert news
    assert [n.published_at for n in news] == sorted((n.published_at for n in news), reverse=True)
    assert len({n.id for n in news}) == len(news), "știri duplicate în listă"
    assert len({n.source_id for n in news}) >= 2, "știrile trebuie să vină din mai multe surse"

    sid = news[0].source_id
    only = _validate(Envelope[NewsList], client.get(f"/api/news?source_id={sid}").json()).data.items
    assert only and all(n.source_id == sid for n in only)


def test_t08_disabled_source_disappears_from_news(client):
    sid = client.get("/api/news/sources").json()[0]["id"]
    client.patch(f"/api/news/sources/{sid}", json={"enabled": False}, headers=_auth(client))
    news = client.get("/api/news?limit=100").json()["data"]["items"]
    assert news and all(n["source_id"] != sid for n in news)


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Sursă", "url": "nu-e-un-url"},
        {"name": "Sursă", "url": "ftp://example.org/feed.xml"},
        {"name": "Sursă", "url": "javascript:alert(1)"},
        {"name": "", "url": "https://example.org/feed.xml"},
        {"name": "x" * 81, "url": "https://example.org/feed.xml"},
    ],
    ids=["url-invalid", "ftp", "javascript", "nume-gol", "nume-81-caractere"],
)
def test_t10_invalid_rss_source_is_rejected_and_not_saved(client, payload):
    before = client.get("/api/news/sources").json()
    r = client.post("/api/news/sources", json=payload, headers=_auth(client))
    assert r.status_code == 422
    assert client.get("/api/news/sources").json() == before


def test_t11_widget_config_change_is_applied(client):
    h = _auth(client)
    cfg = client.get("/api/config").json()
    for w in cfg["widgets"]:
        if w["type"] == "news":
            w["enabled"] = False
    order = [w["type"] for w in sorted(cfg["widgets"], key=lambda w: w["position"]) if w["type"] != "weather"]
    for pos, t in enumerate(order + ["weather"]):
        next(w for w in cfg["widgets"] if w["type"] == t)["position"] = pos

    with client.websocket_connect("/ws") as ws:
        assert client.put("/api/config", json=cfg, headers=h).status_code == 200
        assert _receive_event(ws, "config_updated")

    saved = _validate(DashboardConfig, client.get("/api/config").json())
    by_type = {w.type: w for w in saved.widgets}
    assert by_type["news"].enabled is False
    assert by_type["weather"].position == max(w.position for w in saved.widgets)


@pytest.mark.parametrize("interval,status", [(29, 422), (30, 200), (3600, 200), (3601, 422)])
def test_t12_refresh_interval_limits(client, interval, status):
    cfg = client.get("/api/config").json()
    cfg["widgets"][0]["refresh_interval_s"] = interval
    assert client.put("/api/config", json=cfg, headers=_auth(client)).status_code == status


def test_t17_wrong_pin_counts_attempts_then_locks_out(client):
    for attempt in range(1, 5):
        r = client.post("/api/auth/unlock", json={"pin": "0000"})
        assert r.status_code == 401 and r.json()["code"] == "INVALID_PIN"
        status = _validate(AuthStatus, client.get("/api/auth/status").json())
        assert status.failed_attempts == attempt and status.unlocked is False

    assert client.post("/api/auth/unlock", json={"pin": "0000"}).status_code == 401
    r = client.post("/api/auth/unlock", json={"pin": PIN})
    assert r.status_code == 429 and r.json()["code"] == "LOCKED_OUT"
    status = _validate(AuthStatus, client.get("/api/auth/status").json())
    assert status.locked_out_until is not None
    assert status.locked_out_until > datetime.now(timezone.utc)


@pytest.mark.parametrize("pin", ["12", "123456789", "12ab", ""])
def test_t17_malformed_pin_is_rejected(client, pin):
    assert client.post("/api/auth/unlock", json={"pin": pin}).status_code == 422


def test_t18_manual_lock_broadcasts_auth_locked(client):
    h = _auth(client)
    with client.websocket_connect("/ws") as ws:
        client.post("/api/auth/lock", headers=h)
        assert _receive_event(ws, "auth_locked")
    assert client.get("/api/auth/status", headers=h).json()["unlocked"] is False


def _receive_event(ws, event_type: str, max_messages: int = 5) -> bool:
    """Citește evenimente WebSocket până găsește tipul cerut (sare peste `metrics`)."""
    for _ in range(max_messages):
        if ws.receive_json()["type"] == event_type:
            return True
    return False


SENSITIVE_KEY = re.compile(r"(PIN|PASSWORD|PASS|SECRET|TOKEN|API_KEY|USERNAME|CLIENT_ID)", re.IGNORECASE)
SECRET_PATTERNS = {
    "cheie privată": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |)PRIVATE KEY-----"),
    "token GitHub": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "cheie AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "parolă scrisă în cod": re.compile(r"(password|passwd|parola)\s*=\s*[\"'][^\"'\s]{4,}[\"']", re.IGNORECASE),
}
SCANNED_SUFFIXES = {".py", ".md", ".yml", ".yaml", ".json", ".js", ".jsx", ".sh", ".service", ".toml", ".ini", ".txt"}


def _tracked_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True, timeout=30
        ).stdout
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git nu e disponibil sau folderul nu e un repo git")
    return [line for line in out.splitlines() if line]


def test_t19_env_file_is_not_committed_and_example_has_no_secrets():
    files = _tracked_files()
    assert ".env" not in files, ".env conține secrete și nu are voie să fie în Git"
    example = REPO_ROOT / ".env.example"
    assert example.is_file(), ".env.example lipsește"
    leaked = []
    for line in example.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if SENSITIVE_KEY.search(key) and value:
            leaked.append(key)
    assert not leaked, f".env.example conține valori pentru chei sensibile: {leaked}"


def test_t19_no_secrets_in_tracked_files():
    findings = []
    for rel in _tracked_files():
        path = REPO_ROOT / rel
        if rel.startswith("tests/") or path.suffix not in SCANNED_SUFFIXES or path.name == "package-lock.json":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        findings += [f"{rel}: {label}" for label, rx in SECRET_PATTERNS.items() if rx.search(text)]
    assert not findings, f"Posibile secrete în Git: {findings}"


# ===========================================================================
# Partea 2 — lanțul complet adaptor -> cache SQLite -> API, fără internet
# ===========================================================================

FAULTS = ["timeout", "http500", "http429"]
# Ce trebuie să conțină meta.error pentru fiecare defect injectat.
FAULT_TOKEN = {"timeout": "timeout", "http500": "500", "http429": "429"}
RETRY_AFTER_S = 120

DATA_PATH = {"email": "/api/email?limit=100", "weather": "/api/weather", "news": "/api/news?limit=100"}
DATA_MODEL = {"email": Envelope[EmailList], "weather": Envelope[WeatherData], "news": Envelope[NewsList]}

WEATHER_TEMP_MARKER = 3.4  # temperatura din răspunsul fals Open-Meteo, ca să recunoaștem datele


class FaultyHttpSource:
    """Server extern fals pentru httpx.MockTransport.

    `fault` alege comportamentul: "ok", "timeout", "http500", "http429" (cu Retry-After)
    sau "hang" (răspunsul nu vine `hang_s` secunde, apoi timeout).
    """

    def __init__(self, ok_response) -> None:
        self._ok_response = ok_response
        self.fault = "ok"
        self.calls = 0
        self.hang_s = 2.0

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.fault == "timeout":
            raise httpx.ReadTimeout("timeout simulat de QA", request=request)
        if self.fault == "http500":
            return httpx.Response(500, text="Internal Server Error")
        if self.fault == "http429":
            return httpx.Response(429, headers={"Retry-After": str(RETRY_AFTER_S)}, text="Too Many Requests")
        if self.fault == "hang":
            await asyncio.sleep(self.hang_s)
            raise httpx.ReadTimeout("sursa nu a răspuns", request=request)
        return self._ok_response(request)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)


def _open_meteo_response(request: httpx.Request) -> httpx.Response:
    """Răspuns în formatul real Open-Meteo (current + hourly + daily, ore UTC fără offset)."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hours = [now + timedelta(hours=h) for h in range(-6, 42)]
    days = [now.date() + timedelta(days=d) for d in range(DAILY_COUNT + 2)]
    payload = {
        "latitude": float(request.url.params.get("latitude", 45.64)),
        "longitude": float(request.url.params.get("longitude", 25.59)),
        "current": {
            "time": now.strftime("%Y-%m-%dT%H:%M"),
            "temperature_2m": WEATHER_TEMP_MARKER,
            "relative_humidity_2m": 81,
            "apparent_temperature": 0.9,
            "weather_code": 61,
            "wind_speed_10m": 14.0,
        },
        "hourly": {
            "time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
            "temperature_2m": [round(2 + i * 0.1, 1) for i in range(len(hours))],
            "weather_code": [3] * len(hours),
            "precipitation_probability": [40] * len(hours),
        },
        "daily": {
            "time": [d.isoformat() for d in days],
            "weather_code": [61] * len(days),
            "temperature_2m_max": [6.0 + d for d in range(len(days))],
            "temperature_2m_min": [-1.0 + d for d in range(len(days))],
            "precipitation_probability_max": [60] * len(days),
        },
    }
    return httpx.Response(200, json=payload)


SHARED_LINK = "https://stiri-comune.example.org/aceeasi-stire"


def _rss_response(request: httpx.Request) -> httpx.Response:
    """Flux RSS 2.0 pentru orice gazdă: două știri proprii, una comună tuturor surselor și una cu HTML periculos."""
    host = request.url.host
    now = datetime.now(timezone.utc)
    offset = len(host) % 7  # surse diferite -> ore diferite, ca să se vadă ordonarea
    items = [
        (f"{host}: anunțul {i}", f"https://{host}/articol-{i}", now - timedelta(hours=i, minutes=offset),
         f"<p>Rezumat <b>{i}</b> de la {host}</p>")
        for i in (1, 2)
    ]
    items.append(("Știre preluată de mai multe surse", SHARED_LINK, now - timedelta(minutes=30 + offset),
                  "<p>Aceeași știre în mai multe fluxuri</p>"))
    items.append((f"{host}: <b>titlu</b> cu <script>alert('t')</script>HTML", f"https://{host}/xss",
                  now - timedelta(hours=3), "<script>alert('xss')</script><img src=x onerror=alert(1)>Text sigur"))
    body = "".join(
        f"<item><title>{xml_escape(t)}</title><link>{xml_escape(link)}</link>"
        f"<description>{xml_escape(d)}</description><pubDate>{format_datetime(p, usegmt=True)}</pubDate></item>"
        for t, link, p, d in items
    )
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{host}</title>'
           f"<link>https://{host}/</link><description>flux QA</description>{body}</channel></rss>")
    return httpx.Response(200, content=xml.encode("utf-8"), headers={"Content-Type": "application/rss+xml"})


def _demo_inbox() -> list[EmailDetail]:
    now = datetime.now(timezone.utc)
    rows = [
        ("Secretariat FIESC", "secretariat@unitbv.ro", "Orarul examenelor", 10, False, True),
        ("Dragoș Bratu", "dragos.bratu@unitbv.ro", "APD — demo intermediar", 40, False, True),
        ("e-Learning", "noreply@elearning.unitbv.ro", "Material nou la APD", 120, False, False),
        ("Biblioteca", "biblioteca@unitbv.ro", "Program de sărbători", 600, True, False),
        ("Burse", "burse@unitbv.ro", "Lista bursierilor", 1500, True, False),
    ]
    return [
        EmailDetail(id=f"qa-{i}", sender_name=n, sender_address=a, subject=s,
                    preview=f"Previzualizare pentru „{s}”.", received_at=now - timedelta(minutes=m),
                    is_read=r, is_priority=p)
        for i, (n, a, s, m, r, p) in enumerate(rows, start=1)
    ]


class FakeMailProvider:
    """MailProvider în modul mock, cu aceleași defecte ca sursele HTTP (MAIL-2 simulează la fel)."""

    mode = "mock"

    def __init__(self) -> None:
        self.fault = "ok"
        self.calls = 0
        self.hang_s = 2.0
        self.inbox: list[EmailDetail] = _demo_inbox()

    async def fetch_inbox(self, limit: int = 50) -> list[EmailDetail]:
        self.calls += 1
        if self.fault == "timeout":
            raise SourceError("email", "timeout la serverul de email")
        if self.fault == "http500":
            raise SourceError("email", "HTTP 500 de la serverul de email")
        if self.fault == "http429":
            raise SourceError("email", "HTTP 429 de la serverul de email", retry_after_s=RETRY_AFTER_S)
        if self.fault == "hang":
            await asyncio.sleep(self.hang_s)
            raise SourceError("email", "timeout la serverul de email")
        return self.inbox[:limit]


@dataclass
class Stack:
    """Serviciile reale legate între ele: ConfigStore + Cache SQLite + adaptoarele cu defecte injectabile."""

    config: object
    cache: object
    weather: FaultyHttpSource
    news: FaultyHttpSource
    mail: FakeMailProvider

    def source(self, widget: str):
        return {"weather": self.weather, "news": self.news, "email": self.mail}[widget]

    def set_fault(self, fault: str) -> None:
        for src in (self.weather, self.news, self.mail):
            src.fault = fault


def _build_stack(db_path: Path, *, min_refresh_s: float = 0.0) -> Stack:
    """Construiește lanțul real. E singurul loc care știe constructorii modulului CACHE."""
    cm = pytest.importorskip(CACHE_MODULE, reason=WAITING_FOR_CACHE)
    weather, news, mail = FaultyHttpSource(_open_meteo_response), FaultyHttpSource(_rss_response), FakeMailProvider()
    config = cm.SQLiteConfigStore(db_path)
    cache = cm.SQLiteCacheManager(
        config,
        db=config.db,
        mail_provider=mail,
        weather_provider=OpenMeteoWeatherAdapter(client=httpx.AsyncClient(transport=weather.transport())),
        news_provider=RssNewsAdapter(client=httpx.AsyncClient(transport=news.transport())),
        min_manual_refresh_interval_s=min_refresh_s,
    )
    return Stack(config=config, cache=cache, weather=weather, news=news, mail=mail)


@dataclass
class Chain:
    client: TestClient
    stack: Stack

    def source(self, widget: str):
        return self.stack.source(widget)

    def get(self, widget: str) -> dict:
        r = self.client.get(DATA_PATH[widget])
        assert r.status_code == 200, f"{DATA_PATH[widget]} -> {r.status_code}: {r.text}"
        body = r.json()
        _validate(DATA_MODEL[widget], body)
        return body

    def refresh(self, widget: str) -> None:
        assert self.client.post(f"/api/refresh/{widget}").status_code == 202

    def prime(self, widget: str) -> dict:
        """Aduce date proaspete în cache (sursa merge) și întoarce răspunsul API."""
        self.refresh(widget)
        body = self.get(widget)
        assert body["meta"]["is_stale"] is False, body["meta"]
        return body

    def telemetry(self, widget: str) -> dict:
        snap = self.client.get("/api/system/telemetry").json()
        _validate(TelemetrySnapshot, snap)
        return next(s for s in snap["sources"] if s["source"] == widget)


@contextlib.contextmanager
def _chain(db_path: Path, monkeypatch, *, min_refresh_s: float = 0.0):
    monkeypatch.setenv("DASHBOARD_PIN", PIN)
    stack = _build_stack(db_path, min_refresh_s=min_refresh_s)
    services = Services(cache=stack.cache, config=stack.config, auth=MockAuthService(),
                        metrics=MockMetricsProvider(), mail_mode="mock")
    try:
        with TestClient(create_app(services)) as client:
            yield Chain(client=client, stack=stack)
    finally:
        stack.cache.close()
        stack.config.close()


@pytest.fixture
def chain(tmp_path, monkeypatch):
    with _chain(tmp_path / "qa_cache.db", monkeypatch) as c:
        yield c


def _age_now(meta: dict) -> float:
    return (datetime.now(timezone.utc) - _parse_dt(meta["fetched_at"])).total_seconds()


# ---------------------------------------------------------------------------
# Sursele merg: datele reale ajung corect până la API
# ---------------------------------------------------------------------------

@pytest.mark.chain
def test_chain_t07_weather_from_real_adapter(chain):
    body = chain.prime("weather")
    weather = _validate(Envelope[WeatherData], body)
    assert weather.meta.source == DataSource.LIVE
    assert weather.data.location_name == "Brașov"
    assert weather.data.current.temperature_c == WEATHER_TEMP_MARKER
    assert len(weather.data.hourly) == HOURLY_COUNT  # spec. 4: următoarele 12 ore
    assert len(weather.data.daily) == DAILY_COUNT    # spec. 4: următoarele 5 zile
    first_hour = weather.data.hourly[0].time
    assert first_hour >= datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)


@pytest.mark.chain
def test_chain_t08_news_merged_sorted_and_deduplicated(chain):
    items = _validate(Envelope[NewsList], chain.prime("news")).data.items
    assert len({n.source_name for n in items}) >= 2, "știrile trebuie să vină din toate sursele active"
    assert [n.published_at for n in items] == sorted((n.published_at for n in items), reverse=True)
    assert len({n.id for n in items}) == len(items)
    assert sum(1 for n in items if str(n.link) == SHARED_LINK) == 1, "știrea comună trebuie să apară o singură dată"


@pytest.mark.chain
def test_chain_t20_rss_html_reaches_api_as_plain_text(chain):
    items = _validate(Envelope[NewsList], chain.prime("news")).data.items
    assert items
    for n in items:
        for text in (n.title, n.summary):
            assert _no_html(text), f"HTML rămas în știre: {text!r}"
            assert "alert(" not in text and "onerror" not in text.lower()
    assert any("Text sigur" in n.summary for n in items), "textul legitim de lângă script trebuie păstrat"


@pytest.mark.chain
def test_chain_t03_t06_email_from_provider_marked_mock(chain):
    body = chain.prime("email")
    env = _validate(Envelope[EmailList], body)
    assert env.meta.source == DataSource.MOCK, "în MAIL_MODE=mock datele trebuie marcate „mock”"
    assert env.data.unread_count == sum(not e.is_read for e in chain.stack.mail.inbox)
    assert all("preview" not in raw for raw in body["data"]["items"])


# ---------------------------------------------------------------------------
# T-16: sursa externă cade -> API-ul servește cache-ul cu vârsta datelor
# ---------------------------------------------------------------------------

@pytest.mark.chain
@pytest.mark.offline
@pytest.mark.parametrize("fault", FAULTS)
@pytest.mark.parametrize("widget", ["weather", "news", "email"])
def test_t16_failing_source_serves_cache_with_age(chain, widget, fault):
    primed = chain.prime(widget)

    chain.source(widget).fault = fault
    chain.refresh(widget)  # încercarea de actualizare eșuează
    body = chain.get(widget)  # ...dar API-ul răspunde 200, cu schema corectă
    meta = body["meta"]

    assert meta["is_stale"] is True, "datele din cache trebuie marcate ca vechi (indicator Offline)"
    assert meta["source"] == DataSource.CACHE.value
    assert body["data"] == primed["data"], "se servesc ultimele date valide, nu date goale"
    assert meta["fetched_at"] == primed["meta"]["fetched_at"], "fetched_at rămâne momentul ultimei achiziții reușite"
    assert abs(meta["age_seconds"] - _age_now(meta)) <= 2, "age_seconds trebuie să fie vârsta reală a datelor"
    assert meta["error"] and FAULT_TOKEN[fault] in meta["error"].lower()


@pytest.mark.chain
@pytest.mark.offline
def test_t16_age_keeps_growing_while_source_is_down(chain):
    chain.prime("weather")
    chain.source("weather").fault = "timeout"
    chain.refresh("weather")
    first = chain.get("weather")["meta"]
    time.sleep(1.2)
    second = chain.get("weather")["meta"]
    assert second["is_stale"] is True
    assert second["age_seconds"] >= first["age_seconds"] + 1, "eticheta „acum X min” trebuie să crească offline"


@pytest.mark.chain
@pytest.mark.offline
def test_t16_down_source_is_not_called_on_every_read(tmp_path, monkeypatch):
    """Backoff: o sursă căzută nu se reîncearcă la fiecare citire a ecranului.

    Throttle-ul pentru refresh-ul manual e setat foarte jos (0,2 s), ca testul să
    verifice backoff-ul după eșecuri, nu doar limita de refresh manual.
    """
    with _chain(tmp_path / "qa_cache.db", monkeypatch, min_refresh_s=0.2) as chain:
        chain.prime("weather")
        src = chain.source("weather")
        src.fault = "http500"
        time.sleep(0.25)
        chain.refresh("weather")
        calls_after_failure = src.calls
        for _ in range(15):  # ~1,5 s de citiri, ca un ecran care se reîmprospătează des
            assert chain.get("weather")["meta"]["is_stale"] is True
            time.sleep(0.1)
        extra = src.calls - calls_after_failure
    assert extra <= 1, f"sursa căzută a fost apelată de {extra} ori în 1,5 s de citiri (backoff nerespectat)"


@pytest.mark.chain
@pytest.mark.offline
def test_t16_failures_are_visible_in_telemetry(chain):
    chain.prime("weather")
    for _ in range(3):
        chain.get("weather")
    tel = chain.telemetry("weather")
    assert tel["cache_hits"] >= 3
    assert tel["avg_latency_ms"] is not None and tel["last_success_at"] is not None
    assert tel["consecutive_failures"] == 0

    chain.source("weather").fault = "http500"
    chain.refresh("weather")
    assert chain.telemetry("weather")["consecutive_failures"] >= 1


# ---------------------------------------------------------------------------
# T-15: prima pornire fără internet (cache gol)
# ---------------------------------------------------------------------------

@pytest.mark.chain
@pytest.mark.offline
@pytest.mark.parametrize("fault", FAULTS)
def test_t15_first_boot_offline_returns_empty_stale_data(chain, fault):
    chain.stack.set_fault(fault)

    email = _validate(Envelope[EmailList], chain.get("email"))
    news = _validate(Envelope[NewsList], chain.get("news"))
    weather = _validate(Envelope[WeatherData], chain.get("weather"))

    for env in (email, news, weather):
        assert env.meta.is_stale is True, "fără date, widget-ul arată „Date indisponibile — se reîncearcă”"
    assert email.data.items == [] and email.data.unread_count == 0
    assert news.data.items == []
    # Spec. 4.1: la vreme, „Fără date” = is_stale + hourly și daily goale; `current` e doar o valoare de rezervă.
    assert weather.data.hourly == [] and weather.data.daily == [], "nu se inventează prognoză fără date"
    current = weather.data.current
    assert current.condition == WeatherCondition.UNKNOWN
    assert current.description == "Date indisponibile"
    assert (current.temperature_c, current.feels_like_c, current.humidity_pct, current.wind_kmh) == (0, 0, 0, 0)
    assert weather.data.location_name == "Brașov", "widget-ul afișează numele locației și fără date"

    assert chain.client.get("/api/health").status_code == 200
    r = chain.client.get("/api/email/qa-1", headers=_auth(chain.client))
    assert r.status_code == 404 and r.json()["code"] == "NOT_FOUND"


@pytest.mark.chain
@pytest.mark.offline
@pytest.mark.parametrize("widget", ["weather", "news", "email"])
def test_t15_first_boot_with_hanging_source_answers_immediately(chain, widget):
    """Cache gol + sursă care nu răspunde: API-ul nu are voie să aștepte timeout-ul sursei."""
    chain.stack.set_fault("hang")  # sursa tace 2 s
    start = time.perf_counter()
    meta = chain.get(widget)["meta"]
    elapsed = time.perf_counter() - start
    assert meta["is_stale"] is True
    assert elapsed < 1.0, f"GET {DATA_PATH[widget]} a așteptat sursa {elapsed:.2f} s pe cache gol"


# ---------------------------------------------------------------------------
# T-14: revenirea rețelei
# ---------------------------------------------------------------------------

@pytest.mark.chain
@pytest.mark.offline
@pytest.mark.parametrize("widget", ["weather", "news", "email"])
def test_t14_recovery_after_outage(chain, widget):
    old = chain.prime(widget)["meta"]
    chain.source(widget).fault = "timeout"
    chain.refresh(widget)
    assert chain.get(widget)["meta"]["is_stale"] is True

    chain.source(widget).fault = "ok"
    time.sleep(0.05)  # fetched_at nou trebuie să fie strict după cel vechi
    chain.refresh(widget)
    meta = chain.get(widget)["meta"]
    assert meta["is_stale"] is False and meta["error"] is None
    assert meta["source"] != DataSource.CACHE.value
    assert _parse_dt(meta["fetched_at"]) > _parse_dt(old["fetched_at"])
    assert chain.telemetry(widget)["consecutive_failures"] == 0


@pytest.mark.chain
@pytest.mark.offline
def test_t14_scheduler_honours_retry_after_and_resyncs(tmp_path):
    """HTTP 429 cu Retry-After: 120 -> scheduler-ul așteaptă; la revenirea rețelei resincronizează singur."""
    sched_mod = pytest.importorskip(SCHEDULER_MODULE, reason="src/cache/scheduler.py nu e încă în main")

    async def scenario():
        stack = _build_stack(tmp_path / "qa_sched.db")
        updated: list[str] = []

        async def on_updated(widget: str) -> None:
            updated.append(widget)

        stack.weather.fault = "http429"
        scheduler = sched_mod.CacheScheduler(stack.cache, stack.config, on_data_updated=on_updated,
                                             backoff_base_s=1.0, jitter_ratio=0.0)
        await scheduler.start()
        try:
            await _wait_until(lambda: scheduler.get_state("weather").consecutive_failures >= 1)
            state = scheduler.get_state("weather")
            wait_s = (state.next_run_at - datetime.now(timezone.utc)).total_seconds()
            assert wait_s >= RETRY_AFTER_S - 5, f"Retry-After ignorat: următoarea încercare peste {wait_s:.0f} s"

            calls = stack.weather.calls
            await asyncio.sleep(0.3)
            assert stack.weather.calls == calls, "sursa a fost reîncercată înainte de Retry-After"

            stack.weather.fault = "ok"
            await scheduler.on_connectivity_restored()
            await _wait_until(lambda: "weather" in updated)
            env = await stack.cache.get_weather()
            assert env.meta.is_stale is False and env.meta.source == DataSource.LIVE
        finally:
            await scheduler.stop()
            await stack.cache.aclose()
            stack.config.close()

    asyncio.run(scenario())


async def _wait_until(predicate, timeout_s: float = 3.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("condiția nu s-a îndeplinit în timp util")
        await asyncio.sleep(0.02)


# ---------------------------------------------------------------------------
# Email offline, surse RSS noi și persistența configurației
# ---------------------------------------------------------------------------

@pytest.mark.chain
@pytest.mark.offline
def test_t05_offline_preview_still_needs_pin_and_works(chain):
    chain.prime("email")
    chain.source("email").fault = "timeout"
    chain.refresh("email")

    listing = _validate(Envelope[EmailList], chain.get("email"))
    assert listing.meta.is_stale is True
    target = next(e for e in listing.data.items if not e.is_read)

    assert chain.client.get(f"/api/email/{target.id}").status_code == 401
    r = chain.client.get(f"/api/email/{target.id}", headers=_auth(chain.client))
    assert r.status_code == 200
    assert _validate(Envelope[EmailDetail], r.json()).data.preview

    after = _validate(Envelope[EmailList], chain.get("email")).data
    assert next(e for e in after.items if e.id == target.id).is_read is True
    assert after.unread_count == listing.data.unread_count - 1


@pytest.mark.chain
def test_t09_t10_new_rss_source_validated_and_fetched(chain):
    h = _auth(chain.client)
    before = chain.client.get("/api/news/sources").json()
    bad = chain.client.post("/api/news/sources", json={"name": "Greșit", "url": "nu-e-url"}, headers=h)
    assert bad.status_code == 422
    assert chain.client.get("/api/news/sources").json() == before

    r = chain.client.post("/api/news/sources", json={"name": "Știri QA", "url": "https://stiri-qa.example.org/rss"},
                          headers=h)
    assert r.status_code == 201
    sid = r.json()["id"]
    assert sid in {s["id"] for s in chain.client.get("/api/news/sources").json()}

    items = chain.client.get(f"/api/news?source_id={sid}&limit=100").json()["data"]["items"]
    assert items, "știrile sursei noi trebuie să apară după refresh"
    assert all(n["source_name"] == "Știri QA" for n in items)


@pytest.mark.chain
def test_t11_widget_config_persists_after_restart(tmp_path, monkeypatch):
    db = tmp_path / "qa_restart.db"
    with _chain(db, monkeypatch) as first:
        h = _auth(first.client)
        cfg = first.client.get("/api/config").json()
        for w in cfg["widgets"]:
            if w["type"] == "news":
                w["enabled"] = False
        types = [w["type"] for w in sorted(cfg["widgets"], key=lambda w: w["position"]) if w["type"] != "weather"]
        for pos, t in enumerate(types + ["weather"]):
            next(w for w in cfg["widgets"] if w["type"] == t)["position"] = pos
        cfg["auto_lock_minutes"] = 7
        saved = first.client.put("/api/config", json=cfg, headers=h)
        assert saved.status_code == 200
        added = first.client.post("/api/news/sources", json={"name": "Persistă", "url": "https://p.example.org/rss"},
                                  headers=h).json()

    with _chain(db, monkeypatch) as second:  # „repornirea plăcii”: proces nou, aceeași bază SQLite
        after = _validate(DashboardConfig, second.client.get("/api/config").json())
        expected = _validate(DashboardConfig, saved.json())
        # Ordinea din listă nu contează; contează `position` și restul câmpurilor.
        assert sorted(after.widgets, key=lambda w: w.type) == sorted(expected.widgets, key=lambda w: w.type)
        assert after.model_dump(exclude={"widgets"}) == expected.model_dump(exclude={"widgets"})
        assert added["id"] in {s["id"] for s in second.client.get("/api/news/sources").json()}


# ---------------------------------------------------------------------------
# T-20 pe email: parserul MAIL-1 -> cache -> API
# ---------------------------------------------------------------------------

def _raw_html_email() -> bytes:
    msg = EmailMessage(policy=email.policy.SMTP)
    msg["From"] = "Secretariatul Facultății <secretariat@unitbv.ro>"
    msg["To"] = "student@student.unitbv.ro"
    msg["Subject"] = "Bursă de merit — lista finală"
    msg["Date"] = format_datetime(datetime.now(timezone.utc) - timedelta(hours=1))
    msg.set_content(
        "<html><body><p>Lista <b>finală</b> a burselor e afișată.</p>"
        "<script>alert('xss')</script><img src=x onerror=\"alert(1)\"></body></html>",
        subtype="html",
    )
    return msg.as_bytes()


@pytest.mark.chain
def test_chain_t20_email_html_reaches_api_as_plain_text(chain):
    parser = pytest.importorskip(MAIL_PARSER_MODULE, reason="src/adapters/mail_parser.py (MAIL-1) nu e încă în main")
    parsed = parser.parse_raw_email(_raw_html_email(), uid="qa-xss")
    chain.stack.mail.inbox = [parsed]
    chain.prime("email")

    summary = chain.get("email")["data"]["items"][0]
    assert summary["subject"] == "Bursă de merit — lista finală", "diacriticele din antetul MIME trebuie decodate"
    assert summary["sender_name"] == "Secretariatul Facultății"

    r = chain.client.get("/api/email/qa-xss", headers=_auth(chain.client))
    preview = _validate(Envelope[EmailDetail], r.json()).data.preview
    assert _no_html(preview), f"HTML rămas în previzualizare: {preview!r}"
    assert "alert(" not in preview and "onerror" not in preview.lower()
    assert "Lista finală a burselor" in preview
