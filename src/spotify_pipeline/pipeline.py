"""Orquestación: crudo -> limpieza -> validación -> normalización -> almacenamiento.

Cada etapa vive en su propio módulo y es una función pura (salvo el
almacenamiento). Este módulo solo las encadena, cuenta y registra.
"""

import logging
from collections.abc import Collection
from dataclasses import asdict, dataclass
from pathlib import Path

from .cleaning import clean_record
from .models import ChartEntry, RawRecord
from .normalization import normalize_record
from .reader import SourceSchemaError, batched, read_raw_records
from .storage import ChartRepository
from .validation import validate_record

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 5_000


@dataclass
class PipelineReport:
    run_id: int = 0
    rows_read: int = 0
    rows_skipped: int = 0  # filtradas por región/chart; no son errores
    rows_valid: int = 0
    rows_rejected: int = 0
    rows_inserted: int = 0
    rows_duplicated: int = 0


@dataclass(frozen=True)
class RecordResult:
    """Resultado de procesar un registro: o bien ``entry`` o bien ``errors``."""

    cleaned: RawRecord
    entry: ChartEntry | None
    errors: list[str]


def process_record(raw: RawRecord) -> RecordResult:
    """Aplica las tres etapas puras a un único registro."""
    cleaned = clean_record(raw)
    errors = validate_record(cleaned)
    if errors:
        return RecordResult(cleaned, None, errors)
    return RecordResult(cleaned, normalize_record(cleaned), [])


def run_pipeline(
    source: str | Path,
    db_path: str | Path,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    regions: Collection[str] | None = None,
    charts: Collection[str] | None = None,
) -> PipelineReport:
    """Ingiere ``source`` en la base SQLite ``db_path``.

    ``regions`` y ``charts`` permiten cargar solo un subconjunto (p. ej.
    Colombia y Global), útil porque el dataset completo es enorme.
    """
    region_filter = {r.lower() for r in regions} if regions else None
    chart_filter = {c.lower() for c in charts} if charts else None
    report = PipelineReport()

    with ChartRepository(db_path) as repo:
        report.run_id = repo.start_run(str(source))
        logger.info("Run %s: ingiriendo %s -> %s", report.run_id, source, db_path)

        try:
            for batch_number, batch in enumerate(batched(read_raw_records(source), batch_size), 1):
                entries: list[ChartEntry] = []
                rejects: list[tuple[int, RawRecord, list[str]]] = []

                for line_number, raw in batch:
                    report.rows_read += 1
                    result = process_record(raw)

                    if _is_filtered_out(result.cleaned, region_filter, chart_filter):
                        report.rows_skipped += 1
                    elif result.entry is not None:
                        entries.append(result.entry)
                    else:
                        rejects.append((line_number, raw, result.errors))
                        logger.debug("Línea %s rechazada: %s", line_number, "; ".join(result.errors))

                inserted, duplicated = repo.save_batch(report.run_id, entries, rejects)
                report.rows_valid += len(entries)
                report.rows_rejected += len(rejects)
                report.rows_inserted += inserted
                report.rows_duplicated += duplicated
                logger.info(
                    "Lote %s: %s válidas (%s nuevas, %s duplicadas), %s rechazadas",
                    batch_number, len(entries), inserted, duplicated, len(rejects),
                )
        except Exception as exc:
            # Errores esperables (archivo inexistente, columnas faltantes) se registran
            # sin traceback; cualquier otra cosa es un bug y merece el traceback completo.
            expected = isinstance(exc, (OSError, SourceSchemaError))
            logger.error(
                "Run %s falló tras leer %s filas: %s",
                report.run_id, report.rows_read, exc,
                exc_info=not expected,
            )
            repo.finish_run(report.run_id, status="failed", counts=_counts(report), error_message=str(exc))
            raise

        repo.finish_run(report.run_id, status="success", counts=_counts(report))

    logger.info("Run %s terminado: %s", report.run_id, _counts(report))
    return report


def _is_filtered_out(
    cleaned: RawRecord,
    region_filter: set[str] | None,
    chart_filter: set[str] | None,
) -> bool:
    region = (cleaned.get("region") or "").lower()
    chart = (cleaned.get("chart") or "").lower()
    if region_filter is not None and region not in region_filter:
        return True
    if chart_filter is not None and chart not in chart_filter:
        return True
    return False


def _counts(report: PipelineReport) -> dict[str, int]:
    counts = asdict(report)
    counts.pop("run_id")
    return counts
