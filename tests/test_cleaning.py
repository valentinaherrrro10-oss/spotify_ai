from spotify_pipeline.cleaning import clean_record, clean_value


def test_clean_value_strips_and_collapses_whitespace():
    assert clean_value("  J   Balvin ") == "J Balvin"


def test_clean_value_turns_blank_into_none():
    assert clean_value("") is None
    assert clean_value("   ") is None
    assert clean_value(None) is None


def test_clean_record_normalizes_categorical_casing(raw_record):
    raw_record["chart"] = " TOP200 "
    raw_record["trend"] = "move_up"
    cleaned = clean_record(raw_record)
    assert cleaned["chart"] == "top200"
    assert cleaned["trend"] == "MOVE_UP"


def test_clean_record_normalizes_keys_and_drops_unknown_columns(raw_record):
    raw = {f" {k.upper()} ": v for k, v in raw_record.items()}
    raw["extra"] = "ignorar"
    cleaned = clean_record(raw)
    assert cleaned["title"] == "Chantaje (feat. Maluma)"
    assert "extra" not in cleaned


def test_clean_record_fills_missing_columns_with_none():
    cleaned = clean_record({"title": "Solo título"})
    assert cleaned["title"] == "Solo título"
    assert cleaned["streams"] is None
    assert cleaned["rank"] is None


def test_clean_record_does_not_convert_types(raw_record):
    cleaned = clean_record(raw_record)
    assert cleaned["rank"] == "1"
    assert cleaned["streams"] == "253019"


def test_clean_record_does_not_mutate_input(raw_record):
    raw_record["title"] = "  espacios  "
    clean_record(raw_record)
    assert raw_record["title"] == "  espacios  "
