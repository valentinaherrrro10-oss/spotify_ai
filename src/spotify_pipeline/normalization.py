"""Etapa 3: normalización / conversión de tipos.

Convierte un registro limpio y *ya validado* en un ``ChartEntry`` tipado.
A partir de aquí el resto del sistema trabaja con int, date y Enum, nunca
con strings sueltos.
"""

from .models import Chart, ChartEntry, RawRecord, Trend
from .parsing import parse_date, parse_int


def normalize_record(cleaned: RawRecord) -> ChartEntry:
    """Construye el ``ChartEntry``.

    Asume que ``validate_record`` ya devolvió una lista vacía. Si se llama con
    un registro inválido lanza ``ValueError``/``KeyError``/``TypeError`` en
    lugar de guardar basura silenciosamente.
    """
    streams = cleaned.get("streams")
    return ChartEntry(
        title=_required(cleaned, "title"),
        artist=_required(cleaned, "artist"),
        rank=parse_int(_required(cleaned, "rank")),
        chart_date=parse_date(_required(cleaned, "date")),
        region=_required(cleaned, "region"),
        chart=Chart(_required(cleaned, "chart")),
        trend=Trend(_required(cleaned, "trend")),
        streams=parse_int(streams) if streams is not None else None,
        url=cleaned.get("url"),
    )


def _required(cleaned: RawRecord, field: str) -> str:
    value = cleaned.get(field)
    if value is None:
        raise ValueError(f"{field} es obligatorio; ¿se validó el registro antes?")
    return value
