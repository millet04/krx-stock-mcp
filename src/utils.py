from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s - %(message)s")
LOGGER = logging.getLogger("krx-stock-mcp")
KST = ZoneInfo("Asia/Seoul")
API_MIN_DATE = date(2020, 1, 2)
RESULT_LIMIT = 9999


class FutureDateError(ValueError):
    pass


def latest_available_weekday(today: date | None = None) -> date:
    current = today or datetime.now(KST).date()
    if current.weekday() == 0:
        return current - timedelta(days=3)
    if current.weekday() >= 5:
        return current - timedelta(days=current.weekday() - 4)
    return current - timedelta(days=1)


def normalize_date(value: str, today: date | None = None) -> tuple[date, date]:
    current = today or datetime.now(KST).date()
    if len(value) == 8:
        parsed = datetime.strptime(value, "%Y%m%d").date()
        return parsed, parsed
    if len(value) == 6:
        year = int(value[:4])
        month = int(value[4:])
        start = date(year, month, 1)
        end = _month_end(start)
        return start, end
    if len(value) == 4:
        month_day = datetime.strptime(value, "%m%d").date()
        year = current.year if (month_day.month, month_day.day) <= (current.month, current.day) else current.year - 1
        parsed = date(year, month_day.month, month_day.day)
        return parsed, parsed
    month = int(value)
    year = current.year if month <= current.month else current.year - 1
    start = date(year, month, 1)
    return start, _month_end(start)


def _month_end(start: date) -> date:
    if start.month == 12:
        return date(start.year, 12, 31)
    return date(start.year, start.month + 1, 1) - timedelta(days=1)


def normalize_date_range(begin_date: str | None, end_date: str | None) -> tuple[str, str]:
    if begin_date is None and end_date is None:
        latest = latest_available_weekday()
        return _format_date(latest), _format_date(latest)

    latest = latest_available_weekday()
    begin_start, begin_end = normalize_date(begin_date) if begin_date else (API_MIN_DATE, API_MIN_DATE)
    end_start, end_end = normalize_date(end_date) if end_date else (latest, latest)
    today = datetime.now(KST).date()
    if begin_date and len(begin_date) == 8 and begin_start == today:
        begin_start = begin_end = latest
    if end_date and len(end_date) == 8 and end_end == today:
        end_start = end_end = latest
    if begin_date and len(begin_date) == 8 and begin_start > latest:
        raise FutureDateError("future date is not available")
    if end_date and len(end_date) == 8 and end_end > latest:
        raise FutureDateError("future date is not available")
    begin = begin_start
    end = end_end
    if begin > end:
        begin, end = end, begin
    begin = max(begin, API_MIN_DATE)
    end = min(end, latest)
    if begin > end:
        raise ValueError("requested date range is outside the available API range")
    return _format_date(begin), _format_date(end)


def _format_date(value: date) -> str:
    return value.strftime("%Y%m%d")
