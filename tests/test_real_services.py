"""default_services() leagă modulele reale: adaptoare -> cache SQLite -> API (issue #54).

Adaptoarele sunt înlocuite cu dubluri, deci testele nu au nevoie de internet.
"""

import asyncio
import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.adapters import mail_service
from src.backend import app as app_module
from src.backend.interfaces import SourceError
from src.backend.mock_services import MockCacheService, _demo_weather
from src.backend.schemas import NewsItem
from src.cache.cache_manager import SQLiteCacheManager, SQLiteConfigStore


class FakeWeather:
    down = False
    delay_s = 0.0

    async def fetch(self, latitude, longitude, location_name):
        await asyncio.sleep(self.delay_s)
        if self.down:
            raise SourceError("weather", "fără internet")
        return _demo_weather().model_copy(update={"latitude": latitude, "longitude": longitude})


class FakeNews:
    async def fetch(self, sources):
        return [
            NewsItem(id=s.id, source_id=s.id, source_name=s.name, title=f"Știre {s.name}",
                     link="https://example.com/1", published_at=datetime.now(timezone.utc))
            for s in sources
        ]

    async def validate_feed(self, url):
        return None


class FakeImap:
    mode = "real"

    async def fetch_inbox(self, limit=50):
        raise SourceError("email", "IMAP indisponibil")


@pytest.fixture
def real(tmp_path, monkeypatch):
    """Mediul pentru modul real; întoarce clasa meteo, ca testul să poată opri sursa."""
    weather = type("Weather", (FakeWeather,), {})
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("CACHE_DB_PATH", str(tmp_path / "data" / "cache.db"))
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path / "fara-dist"))
    for name in ("MAIL_MODE", "WEATHER_LAT", "WEATHER_LON"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app_module, "OpenMeteoWeatherAdapter", weather)
    monkeypatch.setattr(app_module, "RssNewsAdapter", FakeNews)
    monkeypatch.setattr(mail_service, "ImapMailClient", FakeImap)
    return weather


def _wait_for(client, path, ready, timeout_s=3.0):
    """Primul răspuns poate fi gol: cache-ul aduce datele în fundal."""
    deadline = time.monotonic() + timeout_s
    while True:
        body = client.get(path).json()
        if ready(body) or time.monotonic() > deadline:
            return body
        time.sleep(0.02)


def _live(body):
    return body["meta"]["source"] == "live"


def test_real_is_the_default(real, monkeypatch):
    monkeypatch.delenv("DATA_MODE")
    with TestClient(app_module.create_app()) as c:
        services = c.app.state.services
        assert isinstance(services.cache, SQLiteCacheManager)
        assert isinstance(services.config, SQLiteConfigStore)


def test_mock_mode_creates_no_database(real, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    with TestClient(app_module.create_app()) as c:
        assert isinstance(c.app.state.services.cache, MockCacheService)
        assert c.get("/api/weather").json()["meta"]["source"] == "mock"
    assert not (tmp_path / "data").exists()


def test_weather_and_news_are_live(real):
    with TestClient(app_module.create_app()) as c:
        weather = _wait_for(c, "/api/weather", _live)
        news = _wait_for(c, "/api/news", _live)
    assert weather["meta"]["source"] == "live" and weather["meta"]["is_stale"] is False
    assert news["meta"]["source"] == "live" and len(news["data"]["items"]) == 2


def test_mock_emails_stay_marked_as_mock(real):
    with TestClient(app_module.create_app()) as c:
        body = _wait_for(c, "/api/email", lambda b: b["data"]["items"])
        assert body["meta"]["source"] == "mock" and len(body["data"]["items"]) == 20
        assert len(c.get("/api/email?limit=100").json()["data"]["items"]) == 30
        assert "preview" not in body["data"]["items"][0]


def test_startup_does_not_wait_for_slow_sources(real):
    real.delay_s = 30
    started = time.monotonic()
    with TestClient(app_module.create_app()) as c:
        assert c.get("/api/weather").status_code == 200
    assert time.monotonic() - started < 5


def test_restart_without_internet_serves_saved_data(real):
    with TestClient(app_module.create_app()) as c:
        first = _wait_for(c, "/api/weather", _live)
    real.down = True
    with TestClient(app_module.create_app()) as c:
        c.post("/api/refresh/weather")
        body = c.get("/api/weather").json()
    assert body["meta"]["is_stale"] is True and body["meta"]["source"] == "cache"
    assert body["data"] == first["data"]


def test_background_update_is_announced_on_websocket(real):
    real.delay_s = 0.3
    with TestClient(app_module.create_app()) as c, c.websocket_connect("/ws") as ws:
        widgets = []
        for _ in range(6):
            event = ws.receive_json()
            if event["type"] == "data_updated":
                widgets.append(event["payload"]["widget"])
                if "weather" in widgets:
                    break
    assert "weather" in widgets


@pytest.mark.parametrize("first, second", [("mock", "real"), ("real", "mock")])
def test_emails_are_not_mixed_between_modes(real, monkeypatch, first, second):
    """După schimbarea MAIL_MODE nu se mai văd emailurile din celălalt mod."""

    class WorkingImap(FakeImap):
        async def fetch_inbox(self, limit=50):
            from src.backend.mock_services import _demo_emails
            return [e.model_copy(update={"id": "real-1"}) for e in _demo_emails()[:1]]

    class BrokenMock(FakeImap):
        mode = "mock"

    if first == "real":
        monkeypatch.setattr(mail_service, "ImapMailClient", WorkingImap)
    monkeypatch.setenv("MAIL_MODE", first)
    with TestClient(app_module.create_app()) as c:
        assert _wait_for(c, "/api/email", lambda b: b["data"]["items"])["data"]["items"]

    monkeypatch.setattr(mail_service, "ImapMailClient", FakeImap)
    monkeypatch.setattr(mail_service, "MockMailProvider", BrokenMock)
    monkeypatch.setenv("MAIL_MODE", second)
    with TestClient(app_module.create_app()) as c:
        c.post("/api/refresh/email")
        assert c.get("/api/email").json()["data"]["items"] == []


@pytest.mark.parametrize("raw", ["abc", "45.6427   # Brașov", "nan", "inf", "900", ""])
def test_invalid_location_does_not_stop_the_backend(real, monkeypatch, raw):
    """Restul defectului D-03 (#46): WEATHER_LAT invalid oprea SQLiteConfigStore."""
    monkeypatch.setenv("WEATHER_LAT", raw)
    with TestClient(app_module.create_app()) as c:
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/config").json()["latitude"] == 45.6427


def test_configuration_survives_restart(real):
    with TestClient(app_module.create_app()) as c:
        token = c.post("/api/auth/unlock", json={"pin": c.app.state.services.auth._pin}).json()["token"]
        cfg = c.get("/api/config").json() | {"location_name": "Sibiu"}
        assert c.put("/api/config", json=cfg, headers={"Authorization": f"Bearer {token}"}).status_code == 200
    with TestClient(app_module.create_app()) as c:
        assert c.get("/api/config").json()["location_name"] == "Sibiu"


class CheckedNews(FakeNews):
    """Validatorul acceptă doar adrese care se termină în .xml."""

    async def validate_feed(self, url):
        if not url.endswith(".xml"):
            raise SourceError("news", f"'{url}' nu a returnat un flux RSS/Atom valid")


def _unlock(c):
    token = c.post("/api/auth/unlock", json={"pin": c.app.state.services.auth._pin}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_invalid_feed_is_rejected_and_not_saved(real, monkeypatch):
    monkeypatch.setattr(app_module, "RssNewsAdapter", CheckedNews)
    with TestClient(app_module.create_app()) as c:
        before = c.get("/api/news/sources").json()
        r = c.post("/api/news/sources", json={"name": "Pagina", "url": "https://example.com/"}, headers=_unlock(c))
        assert r.status_code == 422
        assert r.json() == {"code": "INVALID_FEED",
                            "message": "Adresa nu este un flux RSS/Atom care poate fi citit."}
        assert c.get("/api/news/sources").json() == before


def test_valid_feed_is_saved(real, monkeypatch):
    monkeypatch.setattr(app_module, "RssNewsAdapter", CheckedNews)
    with TestClient(app_module.create_app()) as c:
        r = c.post("/api/news/sources", json={"name": "Flux", "url": "https://example.com/rss.xml"},
                   headers=_unlock(c))
        assert r.status_code == 201
        assert "Flux" in [s["name"] for s in c.get("/api/news/sources").json()]


def test_validation_needs_an_unlocked_session(real, monkeypatch):
    """Fără PIN nu se face nicio cerere către adresa trimisă."""
    calls = []

    class Spy(CheckedNews):
        async def validate_feed(self, url):
            calls.append(url)

    monkeypatch.setattr(app_module, "RssNewsAdapter", Spy)
    with TestClient(app_module.create_app()) as c:
        r = c.post("/api/news/sources", json={"name": "X", "url": "http://127.0.0.1:22/"})
        assert r.status_code == 401
    assert calls == []


def test_mail_search_and_persistent_read_state(real, monkeypatch):
    monkeypatch.setenv("DASHBOARD_PIN", "4321")
    with TestClient(app_module.create_app()) as c:
        path = "/api/email?q=optionale&filter=priority&limit=1"
        data = _wait_for(c, path, lambda b: b["data"]["items"])["data"]
        target, = data["items"]
        assert target["id"] == "mock-28" and "preview" not in target
        assert c.get("/api/email?q=preferinte").json()["data"]["items"] == []
        token = c.post("/api/auth/unlock", json={"pin": "4321"}).json()["token"]
        detail = c.get("/api/email/mock-28", headers={"Authorization": f"Bearer {token}"})
        assert detail.json()["data"]["is_read"] is True

    with TestClient(app_module.create_app()) as c:
        c.portal.call(c.app.state.services.cache.refresh, "email")
        after = c.get(path).json()["data"]
        assert after["items"][0]["is_read"]
        assert after["unread_count"] == data["unread_count"] - 1
        assert not c.get("/api/email?q=optionale&filter=unread").json()["data"]["items"]


def test_invalid_mail_rate_keeps_health_available(real, monkeypatch):
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "abc")
    with TestClient(app_module.create_app()) as client:
        assert client.get("/api/health").status_code == 200
        assert _wait_for(client, "/api/email", lambda b: b["data"]["items"])["data"]["items"]
