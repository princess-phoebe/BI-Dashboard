"""Shared helpers for the dashboard framework.

Everything here is small, dependency-light plumbing used by ``layout.py`` and the
chart modules:

* cleaning values coming out of pandas (``NaN`` / ``inf`` / ``NaT`` -> ``None``),
* serialising data to JSON that is safe to embed inside an HTML ``<script>`` tag,
* escaping text for HTML,
* validating DataFrame inputs with clear error messages.

Only the Python Standard Library and pandas are used.
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence

import pandas as pd

#: Message shown by every component when there is nothing to draw.
EMPTY_MESSAGE = "אין נתונים להצגה בטווח שנבחר"
#: Value formats understood by the browser-side formatter (``Dash.fmt.format``).
VALUE_FORMATS = ("auto", "number", "decimal", "decimal2", "percent", "compact")

#: Date format used across the dashboard UI (day/month/year).
DATE_FORMAT = "%d/%m/%Y"


# --------------------------------------------------------------------------- #
# Value cleaning
# --------------------------------------------------------------------------- #
def clean_value(value: Any) -> Any:
    """Convert a single value into something JSON can represent safely.

    * ``None`` / ``NaN`` / ``NaT`` / ``pd.NA`` / ``+-inf`` -> ``None``
    * numpy scalars -> plain Python ``int`` / ``float`` / ``bool``
    * dates and timestamps -> ISO strings (``YYYY-MM-DD`` when there is no time part)
    * everything else is returned unchanged
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (pd.Timestamp, _dt.datetime)):
        if pd.isna(value):
            return None
        if value.hour == 0 and value.minute == 0 and value.second == 0:
            return value.strftime("%Y-%m-%d")
        return value.strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(value, _dt.date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, pd.Period):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return [clean_value(v) for v in value]
    if isinstance(value, dict):
        return {str(k): clean_value(v) for k, v in value.items()}

    # numpy scalars expose .item(); convert them to native Python first.
    item = getattr(value, "item", None)
    if callable(item):
        try:
            value = item()
        except (ValueError, TypeError):
            pass

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def clean_number(value: Any) -> Optional[float]:
    """Return ``value`` as a finite ``float``, or ``None`` if it is not a usable number."""
    value = clean_value(value)
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def safe_divide(numerator: Any, denominator: Any) -> Optional[float]:
    """Divide two numbers, returning ``None`` instead of raising on zero / missing input."""
    num = clean_number(numerator)
    den = clean_number(denominator)
    if num is None or den is None or den == 0:
        return None
    return num / den


def df_to_records(df: pd.DataFrame, columns: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    """Convert a DataFrame into a list of JSON-safe row dictionaries."""
    if df is None or len(df) == 0:
        return []
    cols = list(columns) if columns is not None else list(df.columns)
    records: List[Dict[str, Any]] = []
    for row in df[cols].itertuples(index=False, name=None):
        records.append({str(col): clean_value(val) for col, val in zip(cols, row)})
    return records


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def is_empty(df: Optional[pd.DataFrame]) -> bool:
    """``True`` when the DataFrame is ``None`` or has no rows."""
    return df is None or len(df) == 0


def require_columns(df: pd.DataFrame, columns: Iterable[Optional[str]], component: str) -> None:
    """Raise a clear ``ValueError`` when a DataFrame is missing required columns.

    ``None`` entries in ``columns`` are ignored, which makes it convenient to pass
    optional column parameters straight through.
    """
    if df is None:
        return
    if not isinstance(df, pd.DataFrame):
        raise TypeError(f"{component}: expected a pandas DataFrame, got {type(df).__name__}.")
    missing = [c for c in columns if c is not None and c not in df.columns]
    if missing:
        raise ValueError(
            f"{component}: missing column(s) {missing}. "
            f"Available columns: {list(df.columns)}."
        )


def validate_col_span(col_span: Any) -> int:
    """Validate a 12-column grid span and return it as ``int``."""
    if isinstance(col_span, bool) or not isinstance(col_span, int) or not 1 <= col_span <= 12:
        raise ValueError(
            f"col_span must be a whole number between 1 and 12 (got {col_span!r}). "
            "Examples: 12 = full width, 6 = half, 4 = third, 3 = quarter (KPI card)."
        )
    return col_span


# --------------------------------------------------------------------------- #
# HTML / JSON safety
# --------------------------------------------------------------------------- #
def escape(text: Any) -> str:
    """Escape text for safe use inside HTML content or attribute values."""
    if text is None:
        return ""
    return html.escape(str(text), quote=True)


def json_for_html(data: Any) -> str:
    """Serialise ``data`` to JSON that is safe inside an inline ``<script>`` tag.

    Real data may contain ``<``, ``>`` or ``&`` (or even ``</script>``); these are
    emitted as unicode escapes so they can never terminate the script block.
    Hebrew text is kept readable (``ensure_ascii=False``).
    """
    text = json.dumps(clean_value(data), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


# --------------------------------------------------------------------------- #
# Formatting (Python side: used for static text such as the dashboard header)
# --------------------------------------------------------------------------- #
def format_date(value: Any) -> str:
    """Format a date-like value as ``DD/MM/YYYY``; strings are returned unchanged."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, (pd.Timestamp, _dt.datetime, _dt.date)):
        return value.strftime(DATE_FORMAT)
    return str(value)


#: Hebrew month names for long dates ("8 בדצמבר 2026").
HEBREW_MONTHS = (
    "ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני",
    "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר",
)

# Unicode isolates: keep a left-to-right fragment (such as "1–30") in reading order
# inside right-to-left Hebrew text.
_LRI, _PDI = "\u2066", "\u2069"


def _as_date(value: Any) -> Optional[_dt.date]:
    """Return a ``date`` for date-like values; ``None`` for strings and missing values."""
    if value is None or isinstance(value, str):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (pd.Timestamp, _dt.datetime)):
        return value.date()
    if isinstance(value, _dt.date):
        return value
    return None


def format_date_long(value: Any) -> str:
    """Format a date as Hebrew prose: ``8 בדצמבר 2026``. Strings are returned unchanged."""
    day = _as_date(value)
    if day is None:
        return "" if value is None else str(value)
    return f"{day.day} ב{HEBREW_MONTHS[day.month - 1]} {day.year}"


def format_period(period: Any) -> str:
    """Format a data period for the page header.

    Accepts a ready-made string, or a ``(start, end)`` pair. Dates become Hebrew prose
    with an en dash: ``1–30 בנובמבר 2026`` / ``15 באוקטובר – 30 בנובמבר 2026``.
    """
    if period is None:
        return ""
    if isinstance(period, str):
        return period
    if isinstance(period, (list, tuple)) and len(period) == 2:
        start, end = _as_date(period[0]), _as_date(period[1])
        if start is None or end is None:
            left, right = format_date_long(period[0]), format_date_long(period[1])
            return f"{left} – {right}" if left and right else (left or right)
        if start == end:
            return format_date_long(start)
        if (start.year, start.month) == (end.year, end.month):
            return f"{_LRI}{start.day}–{end.day}{_PDI} ב{HEBREW_MONTHS[end.month - 1]} {end.year}"
        if start.year == end.year:
            return f"{start.day} ב{HEBREW_MONTHS[start.month - 1]} – {format_date_long(end)}"
        return f"{format_date_long(start)} – {format_date_long(end)}"
    return format_date_long(period)
