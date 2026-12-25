from datetime import date, datetime, timedelta, timezone
from typing import Optional, Union

TAIPEI_TZ = timezone(timedelta(hours=8))

_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y%m%d%H%M%S",
)

_DATE_ONLY_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y%m%d",
)


def to_iso_date(value: Union[str, date, datetime, None]) -> Optional[str]:
    """
    Normalize a date/datetime value of any common shape into an ISO-style
    string. The date portion is always normalized to YYYY-MM-DD; any
    existing time-of-day is preserved (as "YYYY-MM-DD HH:MM:SS") rather
    than discarded. Returns None if value is empty or unparseable.
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")

    if isinstance(value, date):
        return value.isoformat()

    text = str(value).strip()
    if not text:
        return None

    normalized = text.replace("T", " ").split("+")[0].split(".")[0].strip()

    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(normalized, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue

    for fmt in _DATE_ONLY_FORMATS:
        try:
            return datetime.strptime(normalized, fmt).date().isoformat()
        except ValueError:
            continue

    return None


def parse_taipei_datetime(
    value: Union[str, datetime, None],
    log=None,
) -> Optional[datetime]:
    """
    Parse an ISO-8601 or common Taiwan open-data datetime string into a
    timezone-aware datetime normalized to Asia/Taipei (UTC+08:00).

    - Strings carrying an explicit offset (e.g. '2026-12-25T18:00:00+08:00' or 'Z')
      preserve their instant and are converted to UTC+8.
    - Naive strings (e.g. '2026-12-25 18:00:00', '2026/12/25 18:00') are assumed
      to already be in Asia/Taipei local time.
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=TAIPEI_TZ)
        return value.astimezone(TAIPEI_TZ)

    text = str(value).strip()
    if not text:
        return None

    # 1. Try standard ISO-8601 (handles offsets like +08:00 or trailing Z in Python 3.11+)
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=TAIPEI_TZ)
        return parsed.astimezone(TAIPEI_TZ)
    except ValueError:
        pass

    # 2. Fallback to common non-ISO open-data formats (e.g. YYYY/MM/DD HH:MM)
    cleaned = text.replace("T", " ").split(".")[0].strip()
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=TAIPEI_TZ)
        except ValueError:
            continue

    if log is not None:
        log.warning(f"時間格式解析失敗: {value}")
    return None
