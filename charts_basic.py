"""Basic dashboard components: KPI cards, data tables, line charts and bar charts.

Bar charts come in five variants: ``bar_chart`` (one series), ``grouped_bar_chart``,
``stacked_bar_chart``, ``stacked_bar_100_chart`` and ``horizontal_bar_chart``.

Every function takes a ``pandas.DataFrame`` or plain values and returns a
``layout.Component`` that is placed with ``section.add(component, col_span=...)``.

All aggregation happens here, in pandas, before anything reaches the HTML: the
browser only receives the final points it needs to draw. Empty DataFrames, ``NaN``
and division by zero never raise; the component shows the standard
"אין נתונים להצגה בטווח שנבחר" message instead.
"""
from __future__ import annotations

import warnings
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import pandas as pd

from layout import Component, empty_state_html
from utils import VALUE_FORMATS, clean_number, clean_value, is_empty, require_columns, safe_divide

__all__ = [
    "kpi_card",
    "data_table",
    "line_chart",
    "bar_chart",
    "grouped_bar_chart",
    "stacked_bar_chart",
    "stacked_bar_100_chart",
    "horizontal_bar_chart",
]

#: The design system defines five categorical colours; further series fold into this one.
MAX_SERIES = 5
OTHER_LABEL = "אחר"
#: Soft limits that keep the generated file small.
MAX_POINTS = 400
MAX_TABLE_ROWS = 300
#: Above this many bars a chart stops being readable; the functions warn.
MAX_BARS = 40
#: Default height of a chart's drawing area, in pixels (pass height=... for a taller one).
DEFAULT_HEIGHT = 200
TARGET_LABEL = "יעד"
SORT_ORDERS = (None, "desc", "asc")


def _check_format(value_format: str, component: str) -> str:
    if value_format not in VALUE_FORMATS:
        raise ValueError(
            f"{component}: unknown value_format {value_format!r}. Use one of {list(VALUE_FORMATS)}."
        )
    return value_format


def _target(target: Any, target_label: str, component: str) -> Optional[Dict[str, Any]]:
    """Validate a target value for a KPI card or a chart: ``None`` when no target is set."""
    if target is None:
        return None
    if isinstance(target, bool) or not isinstance(target, (int, float)):
        raise ValueError(f"{component}: target must be a number (got {target!r}).")
    value = clean_number(target)
    if value is None:
        return None
    if not isinstance(target_label, str) or not target_label.strip():
        raise ValueError(f"{component}: target_label must be a non-empty string.")
    return {"value": value, "label": target_label.strip()}


def _empty(kind: str, title: str, subtitle: str, col_span: int) -> Component:
    """A card that shows the standard "no data" message."""
    return Component(kind=kind, title=title, subtitle=subtitle, col_span=col_span, html=empty_state_html())


# --------------------------------------------------------------------------- #
# 1. KPI card
# --------------------------------------------------------------------------- #
def kpi_card(
    title: str,
    value: Union[int, float, str, None],
    previous_value: Optional[float] = None,
    delta: Optional[float] = None,
    delta_type: str = "percent",
    value_format: str = "auto",
    prefix: str = "",
    suffix: str = "",
    compared_to: str = "התקופה הקודמת",
    higher_is_better: bool = True,
    subtitle: str = "",
    featured: bool = False,
    col_span: int = 3,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """A KPI card: current value, period-over-period change and a trend indicator.

    Args:
        title: Metric name (short noun phrase).
        value: Current value. A number is formatted by ``value_format``; a string is
            shown as-is; ``None`` / ``NaN`` shows the "no data" state.
        previous_value: Value in the comparison period. When given (and ``delta`` is
            not), the change is calculated from it. A zero or missing previous value
            simply hides the change instead of dividing by zero.
        delta: The change itself, if already calculated, in the units of ``delta_type``.
        delta_type: ``"percent"`` (relative change, e.g. 3.4 means +3.4%),
            ``"points"`` (difference between two percentages, in percentage points) or
            ``"absolute"`` (difference in the metric's own units).
        value_format: ``"auto"`` (full number up to 9,999, abbreviated above: 10.4K),
            ``"number"``, ``"decimal"``, ``"decimal2"``, ``"percent"`` or ``"compact"``.
            Percent values are passed in percent units: ``14.2`` means 14.2%.
        prefix: Text before the number, e.g. ``"₪"``.
        suffix: Text after the number, e.g. ``" שנ׳"``.
        compared_to: The comparison period, with the definite article, used in the
            phrase under the value: "עלייה מהשבוע הקודם" -> ``compared_to="השבוע הקודם"``.
        higher_is_better: ``False`` for metrics where a rise is bad (churn, errors,
            response time): the colours flip, the arrow still shows the real direction.
        subtitle: One sentence on how the metric is calculated.
        featured: Highlight this card with the primary colour's gradient. Use it for
            the first KPI of a row only.
        col_span: Width on the 12-column grid (3 = four cards per row).
        target: The goal for this metric, in the same units as ``value``. The card then
            shows a progress bar, the target, and either "הושג" or the gap that is left.
            With ``higher_is_better=False`` the target is a ceiling: it is met when the
            value is at or below it.
        target_label: The word shown before the target ("יעד" by default).
    """
    _check_format(value_format, "kpi_card")
    if delta_type not in ("percent", "points", "absolute"):
        raise ValueError("kpi_card: delta_type must be 'percent', 'points' or 'absolute'.")

    text: Optional[str] = None
    number: Optional[float] = None
    if isinstance(value, str):
        text = value.strip() or None
    else:
        number = clean_number(value)

    change = clean_number(delta)
    previous = clean_number(previous_value)
    if change is None and number is not None and previous is not None:
        if delta_type == "percent":
            ratio = safe_divide(number - previous, abs(previous))
            change = None if ratio is None else ratio * 100
        else:
            change = number - previous

    direction: Optional[str] = None
    sentiment = "neutral"
    phrase = ""        # full wording, e.g. "עלייה בנקודות אחוז מהשבוע הקודם" (tooltip)
    short_phrase = ""  # shown on the card next to the chip, where the chip carries the unit
    if change is not None:
        if abs(change) < 0.05:  # rounds to 0.0: report it as "no change"
            direction, phrase = "flat", f"ללא שינוי מ{compared_to}"
            short_phrase = phrase
        else:
            rising = change > 0
            direction = "up" if rising else "down"
            sentiment = "good" if rising == higher_is_better else "bad"
            word = "עלייה" if rising else "ירידה"
            unit = " בנקודות אחוז" if delta_type == "points" else ""
            phrase = f"{word}{unit} מ{compared_to}"
            short_phrase = f"{word} מ{compared_to}"

    goal = _target(target, target_label, "kpi_card")
    if goal is not None and number is not None:
        aim = goal["value"]
        goal["reached"] = number >= aim if higher_is_better else number <= aim
        goal["gap"] = abs(aim - number)
        # Share of the way to the target, for the bar. Only meaningful for positive numbers.
        ratio = safe_divide(number, aim) if higher_is_better else safe_divide(aim, number)
        goal["progress"] = None if ratio is None or number < 0 or aim < 0 else max(0.0, min(1.0, ratio))
    else:
        goal = None

    data: Dict[str, Any] = {
        "value": number,
        "text": text,
        "format": value_format,
        "prefix": prefix,
        "suffix": suffix,
        "delta": change,
        "delta_format": {"percent": "percent", "points": "points", "absolute": "value"}[delta_type],
        "direction": direction,
        "sentiment": sentiment,
        "phrase": phrase,
        "phrase_short": short_phrase,
        "target": goal,
    }
    return Component(
        kind="kpi",
        title=title,
        subtitle=subtitle,
        data=data,
        col_span=col_span,
        card_class="bi-stat bi-stat--featured" if featured else "bi-stat",
        show_header=False,  # the KPI renderer draws its own title
    )


# --------------------------------------------------------------------------- #
# 2. Data table
# --------------------------------------------------------------------------- #
def _column_kind(series: pd.Series) -> Tuple[str, str]:
    """Infer ``(type, default format)`` for a table column from its dtype."""
    if pd.api.types.is_bool_dtype(series):
        return "text", "text"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date", "date"
    if pd.api.types.is_integer_dtype(series):
        return "number", "number"
    if pd.api.types.is_numeric_dtype(series):
        return "number", "decimal"
    return "text", "text"


def data_table(
    df: pd.DataFrame,
    title: str,
    subtitle: str = "",
    columns: Optional[Sequence[str]] = None,
    labels: Optional[Mapping[str, str]] = None,
    formats: Optional[Mapping[str, str]] = None,
    sort_by: Optional[str] = None,
    sort_desc: bool = True,
    page_size: int = 10,
    filterable: bool = True,
    max_rows: int = MAX_TABLE_ROWS,
    col_span: int = 12,
) -> Component:
    """A sortable, filterable table built from a DataFrame.

    Args:
        df: The data. One row per table row, already aggregated.
        title: Table title.
        subtitle: One sentence on what the rows are.
        columns: Columns to show, in display order. Defaults to all columns.
        labels: Hebrew header per column, e.g. ``{"segment": "סגמנט"}``.
        formats: Number format per column, e.g. ``{"rate": "percent"}``. Options:
            ``"number"``, ``"decimal"``, ``"decimal2"``, ``"percent"``, ``"compact"``,
            ``"date"``, ``"text"``. Unlisted columns are formatted by their dtype.
        sort_by: Column the table is sorted by when it opens (optional).
        sort_desc: Initial sort direction for ``sort_by``.
        page_size: Rows per page; longer tables get "previous / next" buttons.
        filterable: Show the row filter box (tables with more than five rows).
        max_rows: Safety limit on the rows embedded in the file. Extra rows are
            dropped with a warning and a note under the table.
        col_span: Width on the 12-column grid (12 = full width).
    """
    if is_empty(df):
        return _empty("table", title, subtitle, col_span)
    cols = list(columns) if columns is not None else [str(c) for c in df.columns]
    require_columns(df, list(columns or []) + [sort_by], "data_table")
    labels = dict(labels or {})
    formats = dict(formats or {})
    unknown = [c for c in list(labels) + list(formats) if c not in df.columns]
    if unknown:
        raise ValueError(f"data_table: labels/formats refer to unknown column(s) {sorted(set(unknown))}.")

    work = df
    if sort_by is not None:
        work = df.sort_values(sort_by, ascending=not sort_desc, na_position="last", kind="stable")
    total = len(work)
    note = ""
    if total > max_rows:
        warnings.warn(
            f"data_table '{title}': {total} rows, only the first {max_rows} are embedded. "
            "Aggregate further or raise max_rows.",
            stacklevel=2,
        )
        work = work.head(max_rows)
        note = f"מוצגות {max_rows:,} השורות הראשונות מתוך {total:,}."

    specs: List[Dict[str, str]] = []
    for col in cols:
        kind, default_format = _column_kind(work[col])
        fmt = formats.get(col, default_format)
        if fmt not in VALUE_FORMATS + ("date", "text"):
            raise ValueError(f"data_table: unknown format {fmt!r} for column {col!r}.")
        specs.append({"label": str(labels.get(col, col)), "type": kind, "format": fmt})

    rows = [[clean_value(v) for v in row] for row in work[cols].itertuples(index=False, name=None)]
    search_terms = sorted({str(v) for row in rows for v in row if isinstance(v, str)})[:400]
    export_types = {"percent": "percent", "date": "date"}
    export = {
        "sheet": title,
        "columns": [
            {"label": s["label"], "type": export_types.get(s["format"], "number" if s["type"] == "number" else "text")}
            for s in specs
        ],
        "rows": rows,
    }
    data = {
        "columns": specs,
        "rows": rows,
        "page_size": int(page_size),
        "filterable": bool(filterable),
        "sort": {"index": cols.index(sort_by), "desc": bool(sort_desc)} if sort_by in cols else None,
        "note": note,
    }
    return Component(
        kind="table", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=search_terms, export=export,
    )


# --------------------------------------------------------------------------- #
# 3. Line chart
# --------------------------------------------------------------------------- #
def _normalise_events(events: Any) -> List[Dict[str, Any]]:
    """Accept events as dicts, ``(x, label)`` pairs or a DataFrame with x/label columns."""
    if events is None:
        return []
    if isinstance(events, pd.DataFrame):
        if is_empty(events):
            return []
        x_col = "date" if "date" in events.columns else events.columns[0]
        label_col = "label" if "label" in events.columns else events.columns[1]
        pairs = list(zip(events[x_col], events[label_col]))
    else:
        pairs = []
        for event in events:
            if isinstance(event, Mapping):
                pairs.append((event.get("date", event.get("x")), event.get("label", "")))
            else:
                pairs.append((event[0], event[1]))
    result = []
    for x_value, label in pairs:
        try:
            x_clean = clean_value(pd.Timestamp(x_value).normalize())
        except (ValueError, TypeError):
            # Not a date: keep it as a category label (matched against the x values).
            x_clean = x_value if isinstance(x_value, str) else None
        if x_clean is not None and str(label).strip():
            result.append({"x": x_clean, "label": str(label).strip()})
    return result


def _pivot_series(
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str],
    series_labels: Optional[Mapping[str, str]],
    agg: str,
    foldable: bool,
    component: str,
) -> Tuple[List[Any], List[Dict[str, Any]]]:
    """Aggregate to one value per (x, series) and return ``(x values, series list)``.

    ``y`` may be one column (optionally split by a ``series`` column: long format) or
    several columns (each becomes a series: wide format). Series keep the order in
    which they first appear, so the same data always gets the same colours.
    """
    labels = dict(series_labels or {})
    work = df[df[x].notna()]

    def combine(grouped: Any) -> Any:
        # A plain sum turns "all values missing" into 0; min_count keeps it missing,
        # so a day without data shows as a gap in the line rather than a drop to zero.
        return grouped.sum(min_count=1) if agg == "sum" else grouped.agg(agg)

    if isinstance(y, str) and series is not None:
        work = work[work[series].notna()]
        order = list(pd.unique(work[series]))
        table = combine(work.groupby([x, series], sort=True)[y]).unstack(series)
        table = table.reindex(columns=order)
    else:
        y_cols = [y] if isinstance(y, str) else list(y)
        table = combine(work.groupby(x, sort=True)[y_cols])
    if not pd.api.types.is_datetime64_any_dtype(df[x]) and not pd.api.types.is_numeric_dtype(df[x]):
        table = table.reindex(pd.unique(work[x]))  # keep the given order of category labels

    names = list(table.columns)
    if len(names) > MAX_SERIES:
        if foldable:
            keep = names[: MAX_SERIES - 1]
            other = table[names[MAX_SERIES - 1:]].sum(axis=1, min_count=1)
            table = table[keep].copy()
            table[OTHER_LABEL] = other
        else:
            warnings.warn(
                f"{component}: {len(names)} series, only the first {MAX_SERIES} are shown "
                "(values of this format cannot be summed into 'אחר').",
                stacklevel=3,
            )
            table = table[names[:MAX_SERIES]]

    x_values = [clean_value(v) for v in table.index]
    result = []
    for slot, name in enumerate(table.columns, start=1):
        result.append({
            "name": str(labels.get(name, name)),
            "slot": slot,
            "values": [clean_number(v) for v in table[name].tolist()],
        })
    return x_values, result


def line_chart(
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str] = None,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    x_label: Optional[str] = None,
    series_labels: Optional[Mapping[str, str]] = None,
    events: Any = None,
    y_from_zero: bool = True,
    show_values: bool = False,
    agg: str = "sum",
    height: int = DEFAULT_HEIGHT,
    col_span: int = 6,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """A line chart of one or more series over time (or over ordered categories).

    Args:
        df: The data, in either shape:
            long: ``x``, ``y`` and a ``series`` column (one row per date and series);
            wide: ``x`` and several value columns passed as ``y=[...]``.
        x: Column for the horizontal axis. Dates are placed on a true time scale and
            always run left to right.
        y: Value column, or a list of value columns (one line each).
        series: Column that splits ``y`` into several lines (long format).
        title: What is being measured.
        subtitle: How it is calculated (unit and period).
        value_format: ``"number"``, ``"decimal"``, ``"decimal2"``, ``"percent"``
            (values in percent units) or ``"compact"``.
        x_label: Header of the x column in the Excel export (defaults to "תאריך").
        series_labels: Display names, e.g. ``{"ios": "iOS", "dau": "משתמשים פעילים"}``.
        events: Markers for launches and other dated events: a list of
            ``{"date": ..., "label": ...}`` dicts or ``(date, label)`` pairs.
        y_from_zero: Start the value axis at zero (recommended, avoids exaggeration).
        show_values: Write the values on the chart itself: the latest point of every
            line, and as many earlier points as fit without overlapping. By default
            values appear in the tooltip only.
        agg: How duplicate (x, series) rows are combined: ``"sum"``, ``"mean"`` ...
        height: Chart height in pixels (200 by default, e.g. 280 for a tall chart).
        col_span: Width on the 12-column grid.
        target: A goal for the measure, in the units of ``y``: drawn as a dashed
            horizontal line with its label. The value axis always includes it.
        target_label: The word written next to the target line ("יעד" by default).

    More than five series are folded: the first four are kept and the rest are summed
    into "אחר" (for percentages, which cannot be summed, the first five are kept).
    """
    _check_format(value_format, "line_chart")
    goal = _target(target, target_label, "line_chart")
    if is_empty(df):
        return _empty("line", title, subtitle, col_span)
    y_cols = [y] if isinstance(y, str) else list(y)
    require_columns(df, [x, series] + y_cols, "line_chart")
    if series is not None and len(y_cols) > 1:
        raise ValueError("line_chart: pass either a 'series' column or several 'y' columns, not both.")

    x_values, series_list = _pivot_series(
        df, x, y, series, series_labels, agg, foldable=value_format != "percent", component="line_chart"
    )
    if not x_values or all(v is None for s in series_list for v in s["values"]):
        return _empty("line", title, subtitle, col_span)
    if len(x_values) > MAX_POINTS:
        warnings.warn(
            f"line_chart '{title}': {len(x_values)} points on the x axis. Consider aggregating "
            f"(e.g. by week) to keep the file small and the chart readable.",
            stacklevel=2,
        )

    is_date = pd.api.types.is_datetime64_any_dtype(df[x])
    head = x_label or ("תאריך" if is_date else str(x))
    export = {
        "sheet": title or "נתונים",
        "columns": [{"label": head, "type": "date" if is_date else "text"}]
        + [{"label": s["name"], "type": "percent" if value_format == "percent" else "number"} for s in series_list],
        "rows": [
            [x_value] + [s["values"][i] for s in series_list] for i, x_value in enumerate(x_values)
        ],
    }
    data = {
        "x_type": "date" if is_date else "category",
        "x": x_values,
        "series": series_list,
        "format": value_format,
        "events": _normalise_events(events),
        "y_zero": bool(y_from_zero),
        "show_values": bool(show_values),
        "height": int(height),
        "target": goal,
    }
    search_terms = [s["name"] for s in series_list] + [e["label"] for e in data["events"]]
    if goal:
        search_terms.append(goal["label"])
    return Component(
        kind="line", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=search_terms, export=export,
    )


# --------------------------------------------------------------------------- #
# 4. Bar charts
# --------------------------------------------------------------------------- #
def _row_totals(series_list: List[Dict[str, Any]], count: int) -> List[Optional[float]]:
    """Sum of all series per category; ``None`` where every series is missing."""
    totals: List[Optional[float]] = []
    for i in range(count):
        present = [s["values"][i] for s in series_list if s["values"][i] is not None]
        totals.append(float(sum(present)) if present else None)
    return totals


def _arrange(
    x_values: List[Any],
    series_list: List[Dict[str, Any]],
    sort: Optional[str],
    top_n: Optional[int],
    foldable: bool,
    component: str,
) -> Tuple[List[Any], List[Dict[str, Any]]]:
    """Sort the categories by their total and keep the ``top_n`` largest.

    The categories that fall outside ``top_n`` are summed into one "אחר" bar at the
    end. Percentages cannot be summed, so for them the rest is dropped with a warning.
    """
    if sort not in SORT_ORDERS:
        raise ValueError(f"{component}: sort must be None, 'desc' or 'asc' (got {sort!r}).")
    if top_n is not None and (isinstance(top_n, bool) or not isinstance(top_n, int) or top_n < 1):
        raise ValueError(f"{component}: top_n must be a positive whole number (got {top_n!r}).")
    order = list(range(len(x_values)))
    totals = _row_totals(series_list, len(x_values))
    if sort is not None or top_n is not None:
        descending = sort != "asc"
        # Categories without any value always go last.
        order.sort(key=lambda i: (totals[i] is None, -(totals[i] or 0.0) if descending else (totals[i] or 0.0)))
    rest: List[int] = []
    if top_n is not None and len(order) > top_n:
        if sort == "asc":
            warnings.warn(f"{component}: top_n keeps the largest values, so sort='asc' shows them smallest first.", stacklevel=3)
            largest = sorted(order, key=lambda i: (totals[i] is None, -(totals[i] or 0.0)))[:top_n]
            rest = [i for i in order if i not in largest]
            order = [i for i in order if i in largest]
        else:
            order, rest = order[:top_n], order[top_n:]
    new_x = [x_values[i] for i in order]
    new_series = [dict(s, values=[s["values"][i] for i in order]) for s in series_list]
    if rest:
        if foldable:
            new_x.append(OTHER_LABEL)
            for new, old in zip(new_series, series_list):
                present = [old["values"][i] for i in rest if old["values"][i] is not None]
                new["values"].append(float(sum(present)) if present else None)
        else:
            warnings.warn(
                f"{component}: {len(rest)} categories beyond top_n were left out "
                "(values of this format cannot be summed into 'אחר').",
                stacklevel=3,
            )
    return new_x, new_series


def _bars(
    kind: str,
    component: str,
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str],
    title: str,
    subtitle: str,
    value_format: str,
    x_label: Optional[str],
    series_labels: Optional[Mapping[str, str]],
    sort: Optional[str],
    top_n: Optional[int],
    show_values: bool,
    agg: str,
    height: int,
    col_span: int,
    show_share: bool = False,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """Shared preparation for every bar chart variant."""
    _check_format(value_format, component)
    goal = _target(target, target_label, component)
    if sort not in SORT_ORDERS:
        raise ValueError(f"{component}: sort must be None, 'desc' or 'asc' (got {sort!r}).")
    if is_empty(df):
        return _empty(kind, title, subtitle, col_span)
    y_cols = [y] if isinstance(y, str) else list(y)
    require_columns(df, [x, series] + y_cols, component)
    if series is not None and len(y_cols) > 1:
        raise ValueError(f"{component}: pass either a 'series' column or several 'y' columns, not both.")
    stacked = kind in ("stacked_bar", "stacked_bar_100")
    single = kind in ("bar", "horizontal_bar")
    if single and (series is not None or len(y_cols) > 1):
        raise ValueError(f"{component}: takes one value column. Use grouped_bar_chart or stacked_bar_chart for several series.")

    # Shares of a whole are computed from the raw values, so folding into "אחר" is always allowed there.
    foldable = value_format != "percent" or kind == "stacked_bar_100"
    x_values, series_list = _pivot_series(df, x, y, series, series_labels, agg, foldable=foldable, component=component)
    is_date = pd.api.types.is_datetime64_any_dtype(df[x])
    if not is_date:
        x_values = [str(v) for v in x_values]
        x_values, series_list = _arrange(x_values, series_list, sort, top_n, foldable, component)
    elif sort is not None or top_n is not None:
        warnings.warn(f"{component}: sort / top_n are ignored on a date axis (dates stay in order).", stacklevel=3)

    if stacked:
        negatives = False
        for s in series_list:
            cleaned = []
            for v in s["values"]:
                if v is not None and v < 0:
                    negatives = True
                    v = 0.0
                cleaned.append(v)
            s["values"] = cleaned
        if negatives:
            warnings.warn(f"{component} '{title}': negative values cannot be stacked and are drawn as 0.", stacklevel=3)

    if not x_values or all(v is None for s in series_list for v in s["values"]):
        return _empty(kind, title, subtitle, col_span)
    if len(x_values) > MAX_BARS:
        warnings.warn(
            f"{component} '{title}': {len(x_values)} bars. Consider top_n or a coarser grouping "
            "to keep the chart readable.",
            stacklevel=3,
        )

    head = x_label or ("תאריך" if is_date else str(x))
    raw_type = "percent" if value_format == "percent" else "number"
    export = {
        "sheet": title or "נתונים",
        "columns": [{"label": head, "type": "date" if is_date else "text"}]
        + [{"label": s["name"], "type": raw_type} for s in series_list],
        "rows": [[x_value] + [s["values"][i] for s in series_list] for i, x_value in enumerate(x_values)],
    }
    data: Dict[str, Any] = {
        "x_type": "date" if is_date else "category",
        "x": x_values,
        "series": series_list,
        "format": value_format,
        "show_values": bool(show_values),
        "height": int(height),
        "target": goal,
    }
    if kind == "stacked_bar":
        # Each segment's share of its bar, for the tooltip ("27,765 (34.8%)").
        totals = _row_totals(series_list, len(x_values))
        for s in series_list:
            s["shares"] = [
                None if v is None or not totals[i] else round((safe_divide(v, totals[i]) or 0.0) * 100, 2)
                for i, v in enumerate(s["values"])
            ]
    if single and show_share:
        # Each bar's share of the sum of all bars. Only meaningful for values that add up.
        only = series_list[0]
        grand_total = sum(v for v in only["values"] if v is not None and v > 0)
        only["shares"] = [
            None if v is None or v < 0 or not grand_total else round(v / grand_total * 100, 2)
            for v in only["values"]
        ]
        export["columns"].append({"label": "חלק מהסך הכול", "type": "percent"})
        for row, share in zip(export["rows"], only["shares"]):
            row.append(share)
    if kind == "stacked_bar_100":
        # Shares are computed here, in pandas terms, never in the browser.
        totals = _row_totals(series_list, len(x_values))
        for s in series_list:
            s["raw"] = s["values"]
            s["values"] = [
                None if v is None or not totals[i] else round((safe_divide(v, totals[i]) or 0.0) * 100, 2)
                for i, v in enumerate(s["raw"])
            ]
        data["format"] = "percent"
        data["raw_format"] = value_format
    search_terms = [s["name"] for s in series_list] + ([] if is_date else [str(v) for v in x_values])
    if goal:
        search_terms.append(goal["label"])
    return Component(
        kind=kind, title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=search_terms, export=export,
    )


def bar_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    sort: Optional[str] = None,
    top_n: Optional[int] = None,
    show_values: bool = False,
    show_share: bool = False,
    x_label: Optional[str] = None,
    value_label: Optional[str] = None,
    agg: str = "sum",
    height: int = DEFAULT_HEIGHT,
    col_span: int = 6,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """Vertical bars for one measure across categories or dates.

    Args:
        df: One row (or more: they are combined with ``agg``) per category.
        x: Category or date column. Categories keep the DataFrame's order unless
            ``sort`` is given; dates always run left to right.
        y: Value column.
        title: What is being measured.
        subtitle: How it is calculated (unit and period).
        value_format: ``"number"``, ``"decimal"``, ``"decimal2"``, ``"percent"``
            (values in percent units) or ``"compact"``.
        sort: ``"desc"`` / ``"asc"`` orders the categories by value.
        top_n: Keep the largest ``top_n`` categories and sum the rest into "אחר".
        show_values: Write each value above its bar. By default values appear in the
            tooltip only, as the design system specifies.
        show_share: Add each bar's share of the total to the tooltip and the Excel
            export. Use it for values that add up to a whole (counts, amounts).
        x_label: Header of the category column in the Excel export.
        value_label: Name of the measure in the tooltip and the Excel export
            (defaults to the column name).
        agg: How duplicate rows of the same category are combined.
        height: Chart height in pixels.
        col_span: Width on the 12-column grid.

    ``target`` draws a dashed horizontal line at the goal, labelled ``target_label``
    ("יעד" by default); the value axis always includes it.
    """
    labels = {y: value_label} if value_label else None
    return _bars("bar", "bar_chart", df, x, y, None, title, subtitle, value_format, x_label,
                 labels, sort, top_n, show_values, agg, height, col_span, show_share=show_share,
                 target=target, target_label=target_label)


def grouped_bar_chart(
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str] = None,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    series_labels: Optional[Mapping[str, str]] = None,
    sort: Optional[str] = None,
    top_n: Optional[int] = None,
    show_values: bool = False,
    x_label: Optional[str] = None,
    agg: str = "sum",
    height: int = DEFAULT_HEIGHT,
    col_span: int = 6,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """Side-by-side bars: compares a few series inside each category.

    The data takes the same two shapes as ``line_chart``: long (``y`` plus a ``series``
    column) or wide (``y=[col_a, col_b]``). Best with two to four series; beyond five
    the rest is summed into "אחר". ``sort`` and ``top_n`` use each category's total.
    ``show_values=True`` writes each value above its bar.

    ``target`` draws a dashed horizontal line at the goal, labelled ``target_label``
    ("יעד" by default); the value axis always includes it.
    """
    return _bars("grouped_bar", "grouped_bar_chart", df, x, y, series, title, subtitle, value_format,
                 x_label, series_labels, sort, top_n, show_values, agg, height, col_span,
                 target=target, target_label=target_label)


def stacked_bar_chart(
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str] = None,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    series_labels: Optional[Mapping[str, str]] = None,
    sort: Optional[str] = None,
    top_n: Optional[int] = None,
    show_values: bool = False,
    x_label: Optional[str] = None,
    agg: str = "sum",
    height: int = DEFAULT_HEIGHT,
    col_span: int = 6,
    target: Optional[float] = None,
    target_label: str = TARGET_LABEL,
) -> Component:
    """Stacked bars: the total per category, and how the series make it up.

    Same data shapes as ``grouped_bar_chart``. Use it for values that add up to a
    meaningful total (users by platform), not for rates. The tooltip shows each
    amount with its share of the bar. ``show_values=True`` writes the amounts inside
    the segments that have room, and the total above each bar.

    ``target`` draws a dashed horizontal line at the goal, labelled ``target_label``
    ("יעד" by default); the value axis always includes it.
    """
    return _bars("stacked_bar", "stacked_bar_chart", df, x, y, series, title, subtitle, value_format,
                 x_label, series_labels, sort, top_n, show_values, agg, height, col_span,
                 target=target, target_label=target_label)


def stacked_bar_100_chart(
    df: pd.DataFrame,
    x: str,
    y: Union[str, Sequence[str]],
    series: Optional[str] = None,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    series_labels: Optional[Mapping[str, str]] = None,
    sort: Optional[str] = None,
    top_n: Optional[int] = None,
    show_values: bool = False,
    x_label: Optional[str] = None,
    agg: str = "sum",
    height: int = DEFAULT_HEIGHT,
    col_span: int = 6,
) -> Component:
    """100% stacked bars: the mix inside each category, every bar the same height.

    Pass the raw values (counts, amounts): the shares are computed here. The tooltip
    shows the share and the raw value (formatted with ``value_format``); the Excel
    export holds the raw values. ``show_values=True`` writes the shares inside the
    segments that have room.
    """
    return _bars("stacked_bar_100", "stacked_bar_100_chart", df, x, y, series, title, subtitle,
                 value_format, x_label, series_labels, sort, top_n, show_values, agg, height, col_span)


def horizontal_bar_chart(
    df: pd.DataFrame,
    category: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    sort: Optional[str] = "desc",
    top_n: Optional[int] = None,
    show_values: bool = True,
    show_share: bool = False,
    category_label: Optional[str] = None,
    value_label: Optional[str] = None,
    agg: str = "sum",
    col_span: int = 6,
) -> Component:
    """Horizontal bars: a ranking, with room for long category names.

    Sorted from the largest value down by default. ``top_n`` keeps the largest
    categories and sums the rest into "אחר". Each value is written at the end of its
    bar (``show_values=False`` leaves values to the tooltip and adds an axis instead).
    ``show_share=True`` adds each bar's share of the total to the tooltip and to Excel.
    The chart's height follows the number of bars.
    """
    labels = {value: value_label} if value_label else None
    return _bars("horizontal_bar", "horizontal_bar_chart", df, category, value, None, title, subtitle,
                 value_format, category_label, labels, sort, top_n, show_values, agg, 0, col_span,
                 show_share=show_share)
