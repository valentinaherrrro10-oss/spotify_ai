"""Interfaz de línea de comandos.

Ejemplos:
    python -m spotify_pipeline ingest data/sample_charts.csv --db data/charts.db
    python -m spotify_pipeline ingest data/charts.csv --region Colombia --region Global
    python -m spotify_pipeline summary --db data/charts.db
"""

import argparse
import sys

from .logging_config import setup_logging
from .pipeline import DEFAULT_BATCH_SIZE, run_pipeline
from .reader import SourceSchemaError
from .storage import ChartRepository

DEFAULT_DB = "data/charts.db"


def build_parser() -> argparse.ArgumentParser:
    # Opciones comunes: se aceptan después del subcomando (``ingest ... --log-level DEBUG``).
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    common.add_argument("--log-file", help="además de consola, escribir logs en este archivo")

    parser = argparse.ArgumentParser(prog="spotify-pipeline", description="Spotify AI Trend Intelligence Pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", parents=[common], help="cargar un CSV de charts en SQLite")
    ingest.add_argument("source", help="ruta al CSV (formato del dataset de Kaggle)")
    ingest.add_argument("--db", default=DEFAULT_DB)
    ingest.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    ingest.add_argument("--region", action="append", help="solo esta región (repetible)")
    ingest.add_argument("--chart", action="append", choices=["top200", "viral50"], help="solo este chart (repetible)")

    summary = sub.add_parser("summary", parents=[common], help="resumen de lo que hay en la base")
    summary.add_argument("--db", default=DEFAULT_DB)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.log_level, args.log_file)

    if args.command == "ingest":
        try:
            report = run_pipeline(
                args.source,
                args.db,
                batch_size=args.batch_size,
                regions=args.region,
                charts=args.chart,
            )
        except (OSError, SourceSchemaError):
            # El pipeline ya registró el error y marcó el run como 'failed'.
            return 1
        print(
            f"Run {report.run_id}: leídas={report.rows_read} omitidas={report.rows_skipped} "
            f"válidas={report.rows_valid} rechazadas={report.rows_rejected} "
            f"insertadas={report.rows_inserted} duplicadas={report.rows_duplicated}"
        )
        return 0

    if args.command == "summary":
        with ChartRepository(args.db) as repo:
            rows = repo.summary()
        if not rows:
            print("La base está vacía.")
        for region, chart, count, first, last in rows:
            print(f"{region:<20} {chart:<8} {count:>10,} filas  {first} → {last}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
