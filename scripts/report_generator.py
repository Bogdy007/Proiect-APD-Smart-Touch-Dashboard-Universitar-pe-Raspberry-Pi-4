#!/usr/bin/env python3
"""Raport de latență și disponibilitate a surselor de date (livrabil PM).

Citește tabelul `telemetry` din baza SQLite a cache-ului (src/cache/cache_manager.py)
și calculează, pe fiecare sursă (email, weather, news):

- cereri către sursa externă (`source_fetch`): număr, reușite, erori,
  disponibilitate %, latență medie / p50 / p95 / min / max;
- citiri din cache (`cache_read`): număr, hit rate %, latență medie / p50 / p95 / min / max;
- de câte ori e mai rapid cache-ul decât sursa (media latențelor).

Folosire:
    python scripts/report_generator.py
    python scripts/report_generator.py --db data/dashboard_cache.db --minutes 60 \
        --md docs/management/latency_report.md --csv docs/management/latency_report.csv

Fără dependențe externe: doar biblioteca standard.
"""

from __future__ import annotations

import argparse
import csv
import math
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_DB = Path("data/dashboard_cache.db")
SOURCES_ORDER = ("email", "weather", "news")
MIN_SAMPLES = 50  # cerința din PDF, secțiunea 14.1


# ---------------------------------------------------------------------------
# Statistici
# ---------------------------------------------------------------------------

def percentile(values: list[float], p: float) -> float:
    """Percentila p (0–100) prin metoda nearest-rank. Lista nu trebuie să fie goală."""
    if not values:
        raise ValueError("lista de valori e goală")
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


@dataclass
class LatencyStats:
    count: int = 0
    mean: float | None = None
    p50: float | None = None
    p95: float | None = None
    min: float | None = None
    max: float | None = None

    @classmethod
    def of(cls, values: list[float]) -> "LatencyStats":
        if not values:
            return cls()
        return cls(
            count=len(values),
            mean=sum(values) / len(values),
            p50=percentile(values, 50),
            p95=percentile(values, 95),
            min=min(values),
            max=max(values),
        )


@dataclass
class SourceReport:
    source: str
    fetch_total: int = 0
    fetch_ok: int = 0
    fetch_errors: int = 0
    fetch_latency: LatencyStats = field(default_factory=LatencyStats)
    reads_total: int = 0
    reads_hit: int = 0
    reads_stale: int = 0
    read_latency: LatencyStats = field(default_factory=LatencyStats)
    top_errors: list[tuple[str, int]] = field(default_factory=list)

    @property
    def availability_pct(self) -> float | None:
        return 100 * self.fetch_ok / self.fetch_total if self.fetch_total else None

    @property
    def hit_rate_pct(self) -> float | None:
        return 100 * self.reads_hit / self.reads_total if self.reads_total else None

    @property
    def speedup(self) -> float | None:
        src, cache = self.fetch_latency.mean, self.read_latency.mean
        if src is None or cache is None or cache <= 0:
            return None
        return src / cache


@dataclass
class Report:
    db_path: str
    generated_at: datetime
    window_start: datetime | None
    window_end: datetime | None
    first_record: datetime | None
    last_record: datetime | None
    sources: list[SourceReport]


# ---------------------------------------------------------------------------
# Citirea datelor
# ---------------------------------------------------------------------------

def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def load_rows(db_path: Path, since: datetime | None, until: datetime | None) -> list[sqlite3.Row]:
    if not db_path.exists():
        raise FileNotFoundError(f"Baza de date nu există: {db_path}")
    # Deschidere doar pentru citire: raportul nu modifică niciodată cache-ul.
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        has_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='telemetry'"
        ).fetchone()
        if not has_table:
            raise RuntimeError(f"Tabelul 'telemetry' lipsește din {db_path}")
        rows = conn.execute(
            "SELECT source, operation, latency_ms, cache_hit, status, error, recorded_at "
            "FROM telemetry ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    # Filtrarea pe timp se face în Python, pe datetime, ca să nu depindem de formatul exact al textului ISO.
    result = []
    for row in rows:
        ts = _parse_ts(row["recorded_at"])
        if since and ts and ts < since:
            continue
        if until and ts and ts > until:
            continue
        result.append(row)
    return result


def build_report(
    rows: list[sqlite3.Row],
    *,
    db_path: str = "",
    since: datetime | None = None,
    until: datetime | None = None,
) -> Report:
    by_source: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        by_source.setdefault(row["source"], []).append(row)

    names = [s for s in SOURCES_ORDER if s in by_source] + sorted(
        s for s in by_source if s not in SOURCES_ORDER
    )
    reports = []
    for name in names:
        r = SourceReport(source=name)
        fetch_lat, read_lat, errors = [], [], {}
        for row in by_source[name]:
            if row["operation"] == "source_fetch":
                r.fetch_total += 1
                if row["status"] == "ok":
                    r.fetch_ok += 1
                    fetch_lat.append(float(row["latency_ms"]))
                else:
                    r.fetch_errors += 1
                    key = (row["error"] or row["status"] or "necunoscută").strip()[:80]
                    errors[key] = errors.get(key, 0) + 1
            elif row["operation"] == "cache_read":
                r.reads_total += 1
                read_lat.append(float(row["latency_ms"]))
                if row["cache_hit"]:
                    r.reads_hit += 1
                if row["status"] == "stale":
                    r.reads_stale += 1
        r.fetch_latency = LatencyStats.of(fetch_lat)
        r.read_latency = LatencyStats.of(read_lat)
        r.top_errors = sorted(errors.items(), key=lambda kv: -kv[1])[:3]
        reports.append(r)

    stamps = [ts for ts in (_parse_ts(row["recorded_at"]) for row in rows) if ts]
    return Report(
        db_path=db_path,
        generated_at=datetime.now(timezone.utc),
        window_start=since,
        window_end=until,
        first_record=min(stamps) if stamps else None,
        last_record=max(stamps) if stamps else None,
        sources=reports,
    )


# ---------------------------------------------------------------------------
# Ieșiri: Markdown și CSV
# ---------------------------------------------------------------------------

def _ms(v: float | None) -> str:
    return "—" if v is None else f"{v:.1f}"


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:.1f}%"


def _ts(v: datetime | None) -> str:
    return "—" if v is None else v.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def to_markdown(report: Report) -> str:
    lines = [
        "# Raport latență și disponibilitate — surse de date",
        "",
        f"- Generat: {_ts(report.generated_at)}",
        f"- Baza de date: `{report.db_path}`",
        f"- Interval date: {_ts(report.first_record)} → {_ts(report.last_record)}",
    ]
    if report.window_start or report.window_end:
        lines.append(f"- Filtru: {_ts(report.window_start)} → {_ts(report.window_end)}")
    lines.append("")

    if not report.sources:
        lines += ["Nu există înregistrări de telemetrie în intervalul ales.", ""]
        return "\n".join(lines)

    lines += [
        "## Sursa externă vs. cache local (ms)",
        "",
        "| Sursă | Operație | Cereri | Medie | p50 | p95 | Min | Max |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in report.sources:
        for label, st in (("Sursă externă (reușite)", r.fetch_latency), ("Cache local", r.read_latency)):
            lines.append(
                f"| {r.source} | {label} | {st.count} | {_ms(st.mean)} | {_ms(st.p50)} | "
                f"{_ms(st.p95)} | {_ms(st.min)} | {_ms(st.max)} |"
            )

    lines += [
        "",
        "## Disponibilitate și eficiența cache-ului",
        "",
        "| Sursă | Cereri sursă | Reușite | Erori | Disponibilitate | Citiri cache | Hit rate | Servite stale | Cache mai rapid de |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in report.sources:
        speed = "—" if r.speedup is None else f"{r.speedup:.0f}×"
        lines.append(
            f"| {r.source} | {r.fetch_total} | {r.fetch_ok} | {r.fetch_errors} | "
            f"{_pct(r.availability_pct)} | {r.reads_total} | {_pct(r.hit_rate_pct)} | "
            f"{r.reads_stale} | {speed} |"
        )

    warnings = [
        f"- `{r.source}`: doar {r.fetch_total} cereri către sursă și {r.reads_total} citiri din cache "
        f"(cerința: minimum {MIN_SAMPLES})."
        for r in report.sources
        if r.fetch_total < MIN_SAMPLES or r.reads_total < MIN_SAMPLES
    ]
    if warnings:
        lines += ["", "## Atenție: eșantion insuficient", ""] + warnings

    error_lines = [
        f"- `{r.source}`: " + "; ".join(f"{msg} (×{n})" for msg, n in r.top_errors)
        for r in report.sources
        if r.top_errors
    ]
    if error_lines:
        lines += ["", "## Cele mai frecvente erori", ""] + error_lines

    lines.append("")
    return "\n".join(lines)


CSV_COLUMNS = (
    "source",
    "fetch_total", "fetch_ok", "fetch_errors", "availability_pct",
    "fetch_mean_ms", "fetch_p50_ms", "fetch_p95_ms", "fetch_min_ms", "fetch_max_ms",
    "reads_total", "reads_hit", "reads_stale", "hit_rate_pct",
    "read_mean_ms", "read_p50_ms", "read_p95_ms", "read_min_ms", "read_max_ms",
    "speedup",
)


def _num(v: float | None) -> str:
    return "" if v is None else f"{v:.3f}"


def write_csv(report: Report, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for r in report.sources:
            fl, rl = r.fetch_latency, r.read_latency
            w.writerow([
                r.source,
                r.fetch_total, r.fetch_ok, r.fetch_errors, _num(r.availability_pct),
                _num(fl.mean), _num(fl.p50), _num(fl.p95), _num(fl.min), _num(fl.max),
                r.reads_total, r.reads_hit, r.reads_stale, _num(r.hit_rate_pct),
                _num(rl.mean), _num(rl.p50), _num(rl.p95), _num(rl.min), _num(rl.max),
                _num(r.speedup),
            ])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_cli_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Raport de latență și disponibilitate din telemetria cache-ului.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB, help=f"baza SQLite a cache-ului (implicit {DEFAULT_DB})")
    ap.add_argument("--minutes", type=int, help="doar ultimele N minute (ex. 60 pentru testul de o oră)")
    ap.add_argument("--since", type=_parse_cli_time, help="început interval, ISO 8601 (UTC dacă lipsește fusul)")
    ap.add_argument("--until", type=_parse_cli_time, help="sfârșit interval, ISO 8601")
    ap.add_argument("--md", type=Path, help="scrie raportul Markdown în acest fișier")
    ap.add_argument("--csv", type=Path, help="scrie tabelul CSV în acest fișier")
    args = ap.parse_args(argv)

    since = args.since
    if args.minutes is not None:
        if args.minutes <= 0:
            ap.error("--minutes trebuie să fie pozitiv")
        since = datetime.now(timezone.utc) - timedelta(minutes=args.minutes)

    try:
        rows = load_rows(args.db, since, args.until)
    except (FileNotFoundError, RuntimeError, sqlite3.Error) as e:
        print(f"Eroare: {e}", file=sys.stderr)
        return 1

    report = build_report(rows, db_path=str(args.db), since=since, until=args.until)
    md = to_markdown(report)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(md, encoding="utf-8")
        print(f"Raport Markdown: {args.md}")
    if args.csv:
        write_csv(report, args.csv)
        print(f"Tabel CSV: {args.csv}")
    if not args.md and not args.csv:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
