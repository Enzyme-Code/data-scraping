from typing import Any, Optional

_EMPTY_SENTINELS = {"", "-", "--", "ND", "nd", "N/A", "n/a", "null", "None"}


def safe_int(value: Any) -> Optional[int]:
    """Convert raw API value to int, returning None for empty or invalid sentinels."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip()
        if value in _EMPTY_SENTINELS:
            return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def safe_float(value: Any) -> Optional[float]:
    """Convert raw API value to float, returning None for empty or invalid sentinels."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.strip()
        if value in _EMPTY_SENTINELS:
            return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def row_get(row: Any, key: str, index: int) -> Any:
    """Safely read a column from either a dict row or a tuple/sequence row."""
    if isinstance(row, dict):
        return row.get(key)
    return row[index]
