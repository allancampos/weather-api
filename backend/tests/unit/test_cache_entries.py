import pytest

from app.cache.entries import current_entry, forecast_entry, place_name_entry, search_entry
from app.domain.weather import Coordinates

DUBLIN = Coordinates(53.3498, -6.2603)


def test_keys_name_the_format_version_the_place_and_the_units() -> None:
    assert current_entry(DUBLIN, "metric").key == "atmos:v1:current:53.3498:-6.2603:metric"
    assert current_entry(DUBLIN, "imperial").key == "atmos:v1:current:53.3498:-6.2603:imperial"
    assert forecast_entry(DUBLIN, "metric").key == "atmos:v1:forecast:53.3498:-6.2603:metric"
    assert place_name_entry(DUBLIN).key == "atmos:v1:geo:reverse:53.3498:-6.2603"
    assert search_entry("Dublin").key == "atmos:v1:geo:search:dublin"


@pytest.mark.parametrize(
    ("text", "same_as"),
    [
        ("DUBLIN", "dublin"),
        ("Dublin , IE", "dublin,ie"),
        ("New   York", "new york"),
        # One letter with an accent, or a letter followed by an accent: they look the same.
        ("Málaga", "ma\N{COMBINING ACUTE ACCENT}laga"),
    ],
)
def test_spellings_of_one_search_share_a_key(text: str, same_as: str) -> None:
    assert search_entry(text).key == search_entry(same_as).key


def test_different_searches_have_different_keys() -> None:
    texts = ["Dublin", "Dublin,IE", "Dublin,US", "Malaga", "Málaga", "York", "New York"]

    assert len({search_entry(text).key for text in texts}) == len(texts)
