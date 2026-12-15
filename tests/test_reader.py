import pytest

from spotify_pipeline.reader import SourceSchemaError, batched, read_raw_records


def test_batched_splits_in_fixed_sizes():
    assert list(batched(range(7), 3)) == [[0, 1, 2], [3, 4, 5], [6]]


def test_batched_rejects_invalid_size():
    with pytest.raises(ValueError):
        list(batched([1], 0))


def test_read_raw_records_yields_file_line_numbers(tmp_path):
    csv_file = tmp_path / "charts.csv"
    csv_file.write_text(
        "title,rank,date,artist,region,chart,trend,streams\n"
        "A,1,2017-01-01,X,Global,top200,NEW_ENTRY,10\n"
        "B,2,2017-01-01,Y,Global,top200,NEW_ENTRY,5\n",
        encoding="utf-8",
    )
    rows = list(read_raw_records(csv_file))
    assert [line for line, _ in rows] == [2, 3]
    assert rows[0][1]["title"] == "A"


def test_read_raw_records_checks_required_columns(tmp_path):
    csv_file = tmp_path / "charts.csv"
    csv_file.write_text("title,rank\nA,1\n", encoding="utf-8")
    with pytest.raises(SourceSchemaError, match="date"):
        list(read_raw_records(csv_file))
