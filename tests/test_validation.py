import pytest

from spotify_pipeline.cleaning import clean_record
from spotify_pipeline.validation import validate_record


def errors_for(raw, **overrides):
    return validate_record(clean_record({**raw, **overrides}))


def test_valid_record_has_no_errors(raw_record):
    assert errors_for(raw_record) == []


@pytest.mark.parametrize("field", ["title", "artist", "rank", "date", "region", "chart", "trend"])
def test_required_fields(raw_record, field):
    errors = errors_for(raw_record, **{field: "  "})
    assert any(e.startswith(f"{field}:") for e in errors)


@pytest.mark.parametrize("rank", ["abc", "1.5", "0", "201", "-3"])
def test_invalid_rank(raw_record, rank):
    assert any(e.startswith("rank:") for e in errors_for(raw_record, rank=rank))


def test_rank_limit_depends_on_chart(raw_record):
    assert errors_for(raw_record, chart="viral50", rank="50", streams="") == []
    assert any("1-50" in e for e in errors_for(raw_record, chart="viral50", rank="51", streams=""))


@pytest.mark.parametrize("value", ["2017-13-01", "2017-02-30", "01/01/2017", "20170101"])
def test_invalid_date(raw_record, value):
    assert any(e.startswith("date:") for e in errors_for(raw_record, date=value))


def test_unknown_chart_and_trend(raw_record):
    errors = errors_for(raw_record, chart="top100", trend="GOING_SIDEWAYS")
    assert any(e.startswith("chart:") for e in errors)
    assert any(e.startswith("trend:") for e in errors)


def test_streams_required_for_top200_only(raw_record):
    assert errors_for(raw_record, streams="") == ["streams: obligatorio para top200"]
    assert errors_for(raw_record, chart="viral50", streams="") == []


@pytest.mark.parametrize("value", ["253019.0", "0"])
def test_streams_accepts_integer_like_values(raw_record, value):
    assert errors_for(raw_record, streams=value) == []


@pytest.mark.parametrize("value", ["253019.5", "mucho", "-10"])
def test_invalid_streams(raw_record, value):
    assert any(e.startswith("streams:") for e in errors_for(raw_record, streams=value))


def test_reports_all_errors_at_once(raw_record):
    errors = errors_for(raw_record, title="", rank="abc", date="ayer")
    assert len(errors) == 3
