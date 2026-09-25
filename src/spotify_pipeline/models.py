"""Modelos de datos del pipeline.

Hay dos "formas" de un registro a lo largo del pipeline:

- ``RawRecord``: el diccionario tal como sale del CSV. Todo es texto (o None)
  y no se puede confiar en ningún valor.
- ``ChartEntry``: el registro ya limpio, validado y con tipos reales
  (int, date, Enum). Es lo único que llega a la base de datos.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

RawRecord = dict[str, str | None]

REQUIRED_FIELDS = ("title", "artist", "rank", "date", "region", "chart", "trend")
OPTIONAL_FIELDS = ("url", "streams")
ALL_FIELDS = REQUIRED_FIELDS + OPTIONAL_FIELDS


class Chart(StrEnum):
    TOP200 = "top200"
    VIRAL50 = "viral50"

    @property
    def max_rank(self) -> int:
        return 200 if self is Chart.TOP200 else 50


class Trend(StrEnum):
    SAME_POSITION = "SAME_POSITION"
    MOVE_UP = "MOVE_UP"
    MOVE_DOWN = "MOVE_DOWN"
    NEW_ENTRY = "NEW_ENTRY"


@dataclass(frozen=True, slots=True)
class ChartEntry:
    title: str
    artist: str
    rank: int
    chart_date: date
    region: str
    chart: Chart
    trend: Trend
    streams: int | None
    url: str | None
