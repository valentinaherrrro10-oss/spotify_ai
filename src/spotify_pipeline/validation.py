"""Etapa 2: validación.

Recibe un registro *limpio* (todavía texto) y responde: ¿se puede confiar en él?
Devuelve la lista completa de errores en lugar de fallar en el primero, para
que el reporte de rechazos diga todo lo que está mal de una vez.
"""

from .models import REQUIRED_FIELDS, Chart, RawRecord, Trend
from .parsing import parse_date, parse_int

_VALID_CHARTS = {c.value for c in Chart}
_VALID_TRENDS = {t.value for t in Trend}


def validate_record(cleaned: RawRecord) -> list[str]:
    """Devuelve una lista de errores. Lista vacía = registro válido."""
    errors: list[str] = []

    for field in REQUIRED_FIELDS:
        if cleaned.get(field) is None:
            errors.append(f"{field}: campo obligatorio vacío")

    chart_value = cleaned.get("chart")
    chart: Chart | None = None
    if chart_value is not None:
        if chart_value in _VALID_CHARTS:
            chart = Chart(chart_value)
        else:
            errors.append(f"chart: valor desconocido {chart_value!r}")

    trend = cleaned.get("trend")
    if trend is not None and trend not in _VALID_TRENDS:
        errors.append(f"trend: valor desconocido {trend!r}")

    rank = cleaned.get("rank")
    if rank is not None:
        try:
            rank_int = parse_int(rank)
        except ValueError:
            errors.append(f"rank: no es un entero ({rank!r})")
        else:
            max_rank = chart.max_rank if chart else 200
            if not 1 <= rank_int <= max_rank:
                errors.append(f"rank: {rank_int} fuera de rango 1-{max_rank}")

    date_value = cleaned.get("date")
    if date_value is not None:
        try:
            parse_date(date_value)
        except ValueError:
            errors.append(f"date: formato inválido, se esperaba YYYY-MM-DD ({date_value!r})")

    streams = cleaned.get("streams")
    if streams is None:
        # El chart viral50 no publica streams; top200 siempre los trae.
        if chart is Chart.TOP200:
            errors.append("streams: obligatorio para top200")
    else:
        try:
            if parse_int(streams) < 0:
                errors.append(f"streams: no puede ser negativo ({streams!r})")
        except ValueError:
            errors.append(f"streams: no es un entero ({streams!r})")

    return errors
