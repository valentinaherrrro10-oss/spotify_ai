import pytest


@pytest.fixture
def raw_record() -> dict[str, str]:
    """Un registro crudo válido, tal como lo entrega csv.DictReader."""
    return {
        "title": "Chantaje (feat. Maluma)",
        "rank": "1",
        "date": "2017-01-01",
        "artist": "Shakira",
        "url": "https://open.spotify.com/track/6mICuAdrwEjh6Y6lroV2Kg",
        "region": "Argentina",
        "chart": "top200",
        "trend": "SAME_POSITION",
        "streams": "253019",
    }
