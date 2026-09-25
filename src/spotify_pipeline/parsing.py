"""Funciones de parseo compartidas por validación y normalización.

Validación pregunta "¿se puede convertir?" y normalización hace la conversión.
Si cada una tuviera su propia lógica, tarde o temprano dirían cosas distintas
(p. ej. validación acepta "210943.0" pero normalización revienta). Por eso
ambas usan estas mismas funciones.
"""

from datetime import date, datetime

DATE_FORMAT = "%Y-%m-%d"


def parse_int(value: str) -> int:
    """Convierte texto a int aceptando la forma "123.0" que deja pandas.

    Kaggle exportó ``streams`` como float cuando la columna tenía nulos,
    así que "210943.0" es válido pero "210943.5" no lo es.

    Raises:
        ValueError: si el valor no representa un entero exacto.
    """
    text = value.strip()
    if text.endswith(".0"):
        text = text[:-2]
    if not text.lstrip("-").isdigit():
        raise ValueError(f"no es un entero: {value!r}")
    return int(text)


def parse_date(value: str) -> date:
    """Convierte 'YYYY-MM-DD' a ``date``. Rechaza cualquier otro formato."""
    return datetime.strptime(value, DATE_FORMAT).date()
