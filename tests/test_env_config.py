"""Configurarea din mediu nu are voie să strice backend-ul (defectul QA D-03).

Pe Raspberry Pi, systemd (EnvironmentFile) păstrează comentariile de pe același
rând ca parte din valoare, ex. `MAIL_MODE=mock  # mock | real`.
"""

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.backend.app import create_app

ENV_EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("mock            # mock | real", "mock"),
        ("real  # mock | real", "real"),
        (" REAL ", "real"),
        ("ceva-gresit", "mock"),
        ("", "mock"),
    ],
)
def test_mail_mode_is_normalized_and_health_works(monkeypatch, raw, expected):
    monkeypatch.setenv("MAIL_MODE", raw)
    with TestClient(create_app()) as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        assert r.json()["mail_mode"] == expected


@pytest.mark.parametrize(
    "raw, minutes",
    [
        ("5   # minute", 5),
        ("abc", 5),
        ("0", 1),
        ("999", 60),
        ("15", 15),
    ],
)
def test_session_timeout_is_parsed_safely(monkeypatch, raw, minutes):
    monkeypatch.setenv("SESSION_TIMEOUT_MIN", raw)
    app = create_app()
    assert app.state.services.auth._session == timedelta(minutes=minutes)


def test_env_example_has_no_inline_comments():
    for n, line in enumerate(ENV_EXAMPLE.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert "#" not in stripped, f".env.example:{n} are comentariu pe același rând: {line!r}"
