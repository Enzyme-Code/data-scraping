import pytest

from utils.parsers import row_get, safe_float, safe_int


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("42", 42),
        ("42.8", 42),
        (10, 10),
        (" 7 ", 7),
        (None, None),
        ("", None),
        ("-", None),
        ("ND", None),
        ("abc", None),
        (True, None),
    ],
)
def test_safe_int(raw, expected):
    assert safe_int(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("12.5", 12.5),
        (3, 3.0),
        (" 0.4 ", 0.4),
        (None, None),
        ("", None),
        ("-", None),
        ("N/A", None),
        ("abc", None),
        (False, None),
    ],
)
def test_safe_float(raw, expected):
    assert safe_float(raw) == expected


def test_row_get_handles_dict_and_tuple():
    assert row_get({"id": 9, "geocode": "6300100"}, "geocode", 1) == "6300100"
    assert row_get((9, "6300100"), "geocode", 1) == "6300100"
