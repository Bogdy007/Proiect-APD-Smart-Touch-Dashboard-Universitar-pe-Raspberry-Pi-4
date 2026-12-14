"""Teste pentru scripts/report_generator.py (livrabil PM)."""

from __future__ import annotations

import csv
import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.cache.cache_manager import SQLiteDatabase

_SPEC = importlib.util.spec_from_file_location(
    "report_generator", Path(__file__).resolve().parent.parent / "scripts" / "report_generator.py"
)
rg = importlib.util.module_from_spec(_SPEC)
sys.modules["report_generator"] = rg  # necesar pentru @dataclass
_SPEC.loader.exec_module(rg)

T0 = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)


def _make_db(tmp_path: Path, rows: list[tuple]) -> Path:
    """Creează baza cu schema reală a cache-ului și inserează rânduri de telemetrie."""
    path = tmp_path / "cache.db"
    db = SQLiteDatabase(path)

    def _op(conn):
        conn.executemany(
            "INSERT INTO telemetry (source, operation, latency_ms, cache_hit, status, error, recorded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()

    db.execute_sync(_op)
    db.close()
    return path


def _fetch(source, ms, status="ok", error=None, minute=0):
    return (source, "source_fetch", ms, 0, status, error, (T0 + timedelta(minutes=minute)).isoformat())


def _read(source, ms, hit=True, status="ok", minute=0):
    return (source, "cache_read", ms, int(hit), status, None, (T0 + timedelta(minutes=minute)).isoformat())


def test_percentile_nearest_rank():
    values = list(range(1, 101))
    assert rg.percentile(values, 50) == 50
    assert rg.percentile(values, 95) == 95
    assert rg.percentile([7.0], 95) == 7.0
    with pytest.raises(ValueError):
        rg.percentile([], 50)


def test_statistici_pe_sursa(tmp_path):
    rows = (
        [_fetch("weather", 200.0), _fetch("weather", 400.0), _fetch("weather", 0, "error", "timeout")]
        + [_read("weather", 2.0), _read("weather", 4.0), _read("weather", 3.0, hit=False, status="miss")]
        + [_read("weather", 5.0, status="stale")]
    )
    report = rg.build_report(rg.load_rows(_make_db(tmp_path, rows), None, None))
    (w,) = report.sources

    assert w.fetch_total == 3 and w.fetch_ok == 2 and w.fetch_errors == 1
    assert w.availability_pct == pytest.approx(66.667, abs=0.01)
    assert w.fetch_latency.mean == 300.0  # erorile nu intră în latența sursei
    assert w.reads_total == 4 and w.reads_hit == 3 and w.reads_stale == 1
    assert w.hit_rate_pct == 75.0
    assert w.read_latency.mean == 3.5
    assert w.speedup == pytest.approx(300 / 3.5)
    assert w.top_errors == [("timeout", 1)]


def test_ordinea_surselor_si_surse_lipsa(tmp_path):
    rows = [_read("news", 1.0), _read("email", 1.0)]
    report = rg.build_report(rg.load_rows(_make_db(tmp_path, rows), None, None))
    assert [r.source for r in report.sources] == ["email", "news"]
    email = report.sources[0]
    assert email.fetch_total == 0
    assert email.availability_pct is None and email.speedup is None


def test_filtru_pe_interval(tmp_path):
    rows = [_read("news", 1.0, minute=0), _read("news", 2.0, minute=30), _read("news", 3.0, minute=90)]
    db = _make_db(tmp_path, rows)
    since, until = T0 + timedelta(minutes=10), T0 + timedelta(minutes=60)
    (news,) = rg.build_report(rg.load_rows(db, since, until)).sources
    assert news.reads_total == 1 and news.read_latency.mean == 2.0


def test_markdown_si_avertizare_esantion_mic(tmp_path):
    rows = [_fetch("weather", 150.0), _read("weather", 1.5)]
    md = rg.to_markdown(rg.build_report(rg.load_rows(_make_db(tmp_path, rows), None, None)))
    assert "| weather | Sursă externă (reușite) | 1 | 150.0 |" in md
    assert "100×" in md
    assert "eșantion insuficient" in md


def test_fara_telemetrie(tmp_path):
    md = rg.to_markdown(rg.build_report(rg.load_rows(_make_db(tmp_path, []), None, None)))
    assert "Nu există înregistrări" in md


def test_csv(tmp_path):
    rows = [_fetch("news", 100.0), _read("news", 2.0)]
    db = _make_db(tmp_path, rows)
    out = tmp_path / "out" / "r.csv"
    rg.write_csv(rg.build_report(rg.load_rows(db, None, None)), out)
    with out.open(encoding="utf-8") as f:
        (row,) = list(csv.DictReader(f))
    assert row["source"] == "news"
    assert float(row["availability_pct"]) == 100.0
    assert float(row["speedup"]) == 50.0


def test_cli_scrie_fisierele(tmp_path, capsys):
    db = _make_db(tmp_path, [_fetch("email", 80.0), _read("email", 1.0)])
    md, cs = tmp_path / "r.md", tmp_path / "r.csv"
    assert rg.main(["--db", str(db), "--md", str(md), "--csv", str(cs)]) == 0
    assert md.read_text(encoding="utf-8").startswith("# Raport latență")
    assert cs.exists()


def test_cli_baza_lipsa(tmp_path, capsys):
    assert rg.main(["--db", str(tmp_path / "nu-exista.db")]) == 1
    assert "nu există" in capsys.readouterr().err


def test_raportul_nu_modifica_baza(tmp_path):
    db = _make_db(tmp_path, [_read("news", 1.0)])
    before = db.read_bytes()
    rg.main(["--db", str(db), "--csv", str(tmp_path / "x.csv")])
    assert db.read_bytes() == before
