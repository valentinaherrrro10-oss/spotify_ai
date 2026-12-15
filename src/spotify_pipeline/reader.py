"""Lectura del CSV crudo, en streaming y por lotes.

El dataset completo de Kaggle tiene ~26 millones de filas (~3.5 GB). Cargarlo
entero en memoria no es opción, así que se lee fila a fila con un generador
y se agrupa en lotes de tamaño fijo.
"""

import csv
from collections.abc import Iterable, Iterator
from itertools import islice
from pathlib import Path
from typing import TypeVar

from .models import REQUIRED_FIELDS, RawRecord

T = TypeVar("T")


class SourceSchemaError(Exception):
    """El archivo no tiene las columnas mínimas; no tiene sentido procesarlo."""


def read_raw_records(path: str | Path) -> Iterator[tuple[int, RawRecord]]:
    """Genera ``(numero_de_linea, registro_crudo)`` para cada fila del CSV.

    El número de línea es el del archivo (la cabecera es la línea 1), para
    poder ubicar un registro rechazado directamente en el archivo original.
    """
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = {(name or "").strip().lower() for name in reader.fieldnames or []}
        missing = [field for field in REQUIRED_FIELDS if field not in header]
        if missing:
            raise SourceSchemaError(f"{path}: faltan columnas obligatorias {missing}")

        for row in reader:
            yield reader.line_num, row


def batched(items: Iterable[T], size: int) -> Iterator[list[T]]:
    """Agrupa un iterable en listas de ``size`` elementos (la última puede ser menor)."""
    if size < 1:
        raise ValueError("size debe ser >= 1")
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch
