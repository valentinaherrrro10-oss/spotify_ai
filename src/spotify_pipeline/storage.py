"""Etapa 4: almacenamiento en SQLite.

Tres tablas:

- ``chart_entries``: los datos buenos. La restricción UNIQUE sobre
  (chart_date, region, chart, rank) hace la ingesta *idempotente*: correr el
  mismo archivo dos veces no duplica filas.
- ``rejected_records``: lo que no pasó validación, con el motivo. Nada se
  pierde en silencio.
- ``ingestion_runs``: una fila por ejecución, con sus métricas. Es la
  bitácora que después permitirá automatizar y auditar las cargas.
"""

import json
import sqlite3
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from .models import ChartEntry, RawRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS chart_entries (
    id          INTEGER PRIMARY KEY,
    title       TEXT    NOT NULL,
    artist      TEXT    NOT NULL,
    rank        INTEGER NOT NULL CHECK (rank >= 1),
    chart_date  TEXT    NOT NULL,              -- ISO 8601: YYYY-MM-DD
    region      TEXT    NOT NULL,
    chart       TEXT    NOT NULL CHECK (chart IN ('top200', 'viral50')),
    trend       TEXT    NOT NULL,
    streams     INTEGER CHECK (streams IS NULL OR streams >= 0),
    url         TEXT,
    run_id      INTEGER REFERENCES ingestion_runs(id),
    UNIQUE (chart_date, region, chart, rank)
);
CREATE INDEX IF NOT EXISTS idx_entries_region_date ON chart_entries (region, chart, chart_date);
CREATE INDEX IF NOT EXISTS idx_entries_artist ON chart_entries (artist);

CREATE TABLE IF NOT EXISTS rejected_records (
    id           INTEGER PRIMARY KEY,
    run_id       INTEGER NOT NULL REFERENCES ingestion_runs(id),
    line_number  INTEGER NOT NULL,
    raw_json     TEXT    NOT NULL,
    errors_json  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id               INTEGER PRIMARY KEY,
    source           TEXT    NOT NULL,
    started_at       TEXT    NOT NULL,
    finished_at      TEXT,
    status           TEXT    NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    rows_read        INTEGER NOT NULL DEFAULT 0,
    rows_skipped     INTEGER NOT NULL DEFAULT 0,
    rows_valid       INTEGER NOT NULL DEFAULT 0,
    rows_rejected    INTEGER NOT NULL DEFAULT 0,
    rows_inserted    INTEGER NOT NULL DEFAULT 0,
    rows_duplicated  INTEGER NOT NULL DEFAULT 0,
    error_message    TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ChartRepository:
    """Único punto del código que sabe SQL de escritura.

    Si mañana migramos a PostgreSQL, solo cambia esta clase.
    """

    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "ChartRepository":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # --- ingestion_runs -------------------------------------------------

    def start_run(self, source: str) -> int:
        with self.conn:
            cursor = self.conn.execute(
                "INSERT INTO ingestion_runs (source, started_at, status) VALUES (?, ?, 'running')",
                (source, _now()),
            )
        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        counts: dict[str, int],
        error_message: str | None = None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                UPDATE ingestion_runs
                   SET finished_at = ?, status = ?, error_message = ?,
                       rows_read = ?, rows_skipped = ?, rows_valid = ?,
                       rows_rejected = ?, rows_inserted = ?, rows_duplicated = ?
                 WHERE id = ?
                """,
                (
                    _now(),
                    status,
                    error_message,
                    counts.get("rows_read", 0),
                    counts.get("rows_skipped", 0),
                    counts.get("rows_valid", 0),
                    counts.get("rows_rejected", 0),
                    counts.get("rows_inserted", 0),
                    counts.get("rows_duplicated", 0),
                    run_id,
                ),
            )

    # --- datos ----------------------------------------------------------

    def save_batch(
        self,
        run_id: int,
        entries: Iterable[ChartEntry],
        rejects: Iterable[tuple[int, RawRecord, list[str]]],
    ) -> tuple[int, int]:
        """Guarda un lote en UNA transacción. Devuelve (insertadas, duplicadas).

        Si algo falla a mitad del lote, SQLite hace rollback y el lote entero
        queda sin aplicar: nunca quedan lotes a medias.
        """
        entry_rows = [
            (
                e.title,
                e.artist,
                e.rank,
                e.chart_date.isoformat(),
                e.region,
                e.chart.value,
                e.trend.value,
                e.streams,
                e.url,
                run_id,
            )
            for e in entries
        ]
        reject_rows = [
            (run_id, line, json.dumps(raw, ensure_ascii=False), json.dumps(errors, ensure_ascii=False))
            for line, raw, errors in rejects
        ]

        with self.conn:
            before = self.conn.total_changes
            self.conn.executemany(
                """
                INSERT OR IGNORE INTO chart_entries
                    (title, artist, rank, chart_date, region, chart, trend, streams, url, run_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                entry_rows,
            )
            inserted = self.conn.total_changes - before
            self.conn.executemany(
                "INSERT INTO rejected_records (run_id, line_number, raw_json, errors_json) "
                "VALUES (?, ?, ?, ?)",
                reject_rows,
            )
        return inserted, len(entry_rows) - inserted

    # --- consultas simples ----------------------------------------------

    def summary(self) -> list[tuple[str, str, int, str, str]]:
        """Filas por región y chart, con el rango de fechas cubierto."""
        return self.conn.execute(
            """
            SELECT region, chart, COUNT(*), MIN(chart_date), MAX(chart_date)
              FROM chart_entries
          GROUP BY region, chart
          ORDER BY region, chart
            """
        ).fetchall()
