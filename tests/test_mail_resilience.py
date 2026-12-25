"""T-15/T-16: MockMailProvider → SQLite → FastAPI, fără cont sau rețea."""
import pytest
from fastapi.testclient import TestClient

from src.adapters.mail_service import create_mail_provider
from src.backend.app import Services, create_app
from src.backend.mock_services import MockAuthService, MockMetricsProvider
from src.cache.cache_manager import SQLiteCacheManager, SQLiteConfigStore


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "0")
    monkeypatch.delenv("MAIL_MOCK_ERROR_KIND", raising=False)
    config = SQLiteConfigStore(tmp_path / "mail.db")
    cache = SQLiteCacheManager(config, db=config.db, mail_provider=create_mail_provider("mock"),
                               min_manual_refresh_interval_s=0)
    services = Services(cache=cache, config=config, auth=MockAuthService(), metrics=MockMetricsProvider())
    try:
        with TestClient(create_app(services)) as client:
            yield client, cache
    finally:
        cache.close()
        config.close()


@pytest.mark.parametrize("kind,message,retry", [
    ("timeout", "Timeout", None),
    ("auth", "Autentificare eșuată", None),
    ("http500", "HTTP 500", None),
    ("http429", "HTTP 429", 120),
])
@pytest.mark.parametrize("warm", [False, True], ids=["cold", "cached"])
def test_mail_outage_and_recovery(inbox, monkeypatch, kind, message, retry, warm):
    client, cache = inbox

    def read():
        response = client.get("/api/email?limit=100")
        assert response.status_code == 200
        return response.json()

    def refresh():
        return client.portal.call(cache.refresh_with_status, "email")

    if warm:
        assert refresh().success
        client.portal.call(cache.mark_read, "mock-1")
        before = read()
        assert before["data"]["items"][0]["is_read"]

    monkeypatch.setenv("MAIL_MOCK_ERROR_KIND", kind)
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "1")
    cache.set_providers(mail_provider=create_mail_provider("mock"))
    failed = refresh()
    assert not failed.success and message in failed.error
    assert failed.retry_after_s == retry
    offline = read()
    assert offline["meta"]["source"] == "cache"
    assert offline["meta"]["is_stale"]
    if warm:
        assert offline["data"] == before["data"]
        assert offline["meta"]["fetched_at"] == before["meta"]["fetched_at"]
        assert offline["meta"]["age_seconds"] >= before["meta"]["age_seconds"]
        assert message in offline["meta"]["error"]
    else:
        assert offline["data"] == {"items": [], "unread_count": 0}

    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "0")
    cache.set_providers(mail_provider=create_mail_provider("mock"))
    assert refresh().success
    recovered = read()
    assert recovered["meta"]["source"] == "mock"
    assert not recovered["meta"]["is_stale"]
    assert not recovered["meta"].get("error")
    assert len(recovered["data"]["items"]) == 30
    assert recovered["data"]["items"][0]["is_read"] is warm


def test_invalid_kind_warns_and_keeps_inbox_available(monkeypatch, caplog):
    monkeypatch.setenv("MAIL_MOCK_ERROR_KIND", "typo")
    monkeypatch.setenv("MAIL_MOCK_ERROR_RATE", "0")
    provider = create_mail_provider("mock")
    assert "MAIL_MOCK_ERROR_KIND" in caplog.text
    assert provider.error_kind == "random"
