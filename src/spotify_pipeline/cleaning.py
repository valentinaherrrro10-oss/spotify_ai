"""Etapa 1: limpieza básica.

Solo arregla problemas *cosméticos* que no cambian el significado del dato:
espacios sobrantes, strings vacíos y mayúsculas/minúsculas en campos
categóricos. No decide si un registro es válido ni convierte tipos: eso
es trabajo de las etapas siguientes.
"""

from .models import ALL_FIELDS, RawRecord

# Campos categóricos cuyo casing canónico conocemos.
_LOWERCASE_FIELDS = {"chart"}
_UPPERCASE_FIELDS = {"trend"}


def clean_value(value: object) -> str | None:
    """Recorta espacios, colapsa espacios internos y convierte vacío en None."""
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None


def clean_record(raw: RawRecord) -> RawRecord:
    """Devuelve una copia limpia del registro crudo.

    - Normaliza los nombres de columna (``" Rank "`` -> ``"rank"``).
    - Descarta columnas que el pipeline no conoce.
    - Garantiza que todas las columnas esperadas existan (con None si faltan).
    """
    by_key = {str(key).strip().lower(): value for key, value in raw.items() if key is not None}

    cleaned: RawRecord = {}
    for field in ALL_FIELDS:
        value = clean_value(by_key.get(field))
        if value is not None and field in _LOWERCASE_FIELDS:
            value = value.lower()
        elif value is not None and field in _UPPERCASE_FIELDS:
            value = value.upper()
        cleaned[field] = value
    return cleaned
