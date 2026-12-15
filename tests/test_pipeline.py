import sqlite3
from pathlib import Path

import pytest

from spotify_pipeline.cli import main
from spotify_pipeline.pipeline import process_record, run_pipeline

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_charts.csv"


def query(db, sql):
    with sqlite3.connect(db) as conn:
        return conn.execute(sql).fetchall()


def test_process_record_valid(raw_record):
    result = process_record(raw_record)
    assert result.errors == []
    assert result.entry is not None and result.entry.rank == 1


def test_process_record_invalid(raw_record):
    raw_record["rank"] = "abc"
    result = process_record(raw_record)
    assert result.entry is None
    assert result.errors


def test_sample_file_end_to_end(tmp_path):
    db = tmp_path / "charts.db"
    report = run_pipeline(SAMPLE, db, batch_size=4)

    assert report.rows_read == 14
    assert report.rows_rejected == 5
    assert report.rows_valid == 9
    assert report.rows_inserted == 8
    assert report.rows_duplicated == 1  # la última línea repite la primera

    assert query(db, "SELECT COUNT(*) FROM chart_entries") == [(8,)]
    assert query(db, "SELECT COUNT(*) FROM rejected_records") == [(5,)]
    # La limpieza se aplicó antes de guardar.
    assert query(db, "SELECT title, artist, trend FROM chart_entries WHERE artist LIKE '%Balvin%'") == [
        ("Safari", "J Balvin", "MOVE_UP")
    ]
    assert query(db, "SELECT status FROM ingestion_runs") == [("success",)]


def test_ingestion_is_idempotent(tmp_path):
    db = tmp_path / "charts.db"
    run_pipeline(SAMPLE, db)
    second = run_pipeline(SAMPLE, db)

    assert second.rows_inserted == 0
    assert second.rows_duplicated == 9
    assert query(db, "SELECT COUNT(*) FROM chart_entries") == [(8,)]


def test_region_filter(tmp_path):
    db = tmp_path / "charts.db"
    report = run_pipeline(SAMPLE, db, regions=["colombia", "GLOBAL"])

    assert report.rows_inserted == 4
    assert query(db, "SELECT DISTINCT region FROM chart_entries ORDER BY region") == [("Colombia",), ("Global",)]


def test_failed_run_is_recorded(tmp_path):
    db = tmp_path / "charts.db"
    with pytest.raises(FileNotFoundError):
        run_pipeline(tmp_path / "no_existe.csv", db)
    assert query(db, "SELECT status FROM ingestion_runs") == [("failed",)]


def test_cli_ingest_and_summary(tmp_path, capsys):
    db = tmp_path / "charts.db"
    assert main(["ingest", str(SAMPLE), "--db", str(db), "--log-level", "WARNING"]) == 0
    assert "insertadas=8" in capsys.readouterr().out

    assert main(["summary", "--db", str(db)]) == 0
    assert "Colombia" in capsys.readouterr().out


def test_cli_returns_error_code_for_missing_file(tmp_path):
    assert main(["ingest", str(tmp_path / "x.csv"), "--db", str(tmp_path / "c.db")]) == 1
