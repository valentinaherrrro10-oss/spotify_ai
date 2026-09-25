from datetime import date

import pytest

from spotify_pipeline.cleaning import clean_record
from spotify_pipeline.models import Chart, ChartEntry, Trend
from spotify_pipeline.normalization import normalize_record


def test_converts_types(raw_record):
    entry = normalize_record(clean_record(raw_record))
    assert entry == ChartEntry(
        title="Chantaje (feat. Maluma)",
        artist="Shakira",
        rank=1,
        chart_date=date(2017, 1, 1),
        region="Argentina",
        chart=Chart.TOP200,
        trend=Trend.SAME_POSITION,
        streams=253019,
        url="https://open.spotify.com/track/6mICuAdrwEjh6Y6lroV2Kg",
    )


def test_float_like_streams_become_int(raw_record):
    raw_record["streams"] = "210943.0"
    entry = normalize_record(clean_record(raw_record))
    assert entry.streams == 210943
    assert isinstance(entry.streams, int)


def test_missing_streams_become_none(raw_record):
    raw_record.update(chart="viral50", streams="")
    assert normalize_record(clean_record(raw_record)).streams is None


def test_refuses_unvalidated_record(raw_record):
    raw_record["title"] = ""
    with pytest.raises(ValueError):
        normalize_record(clean_record(raw_record))
