"""Advanced dashboard components: pie / donut, funnel, funnel comparison, waterfall,
cohort heatmap, treemap, box plot and the A/B experiment card.

Like ``charts_basic``, every function takes a ``pandas.DataFrame`` and returns a
``layout.Component``. Everything that can be computed ahead of time (shares, step
conversion, running totals, quartiles, the statistics of an experiment) is computed
here, so the browser only draws and never receives raw rows.
"""
from __future__ import annotations

import math
import warnings
from statistics import NormalDist
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from charts_basic import DEFAULT_HEIGHT, MAX_SERIES, OTHER_LABEL, _check_format, _empty
from layout import Component
from utils import clean_number, clean_value, is_empty, require_columns, safe_divide

__all__ = [
    "pie_chart",
    "funnel_chart",
    "funnel_compare_chart",
    "waterfall_chart",
    "cohort_heatmap",
    "treemap_chart",
    "box_plot",
    "ab_test_card",
]

TOTAL_LABEL = "סך הכול"
NO_DETAIL_LABEL = "ללא שיוך"      # rows of a drill-down pie whose detail is missing
START_LABEL = "נקודת פתיחה"
PREVIOUS_PERIOD_LABEL = "תקופה קודמת"
CURRENT_PERIOD_LABEL = "תקופה נוכחית"
#: How the bars of ``funnel_compare_chart`` are sized.
FUNNEL_SCALES = ("share", "value")

#: Verdict of an A/B experiment (``ab_test_card``): key -> (badge text, one-line meaning).
AB_VERDICTS: Dict[str, Tuple[str, str]] = {
    "better": ("מובהק: הניסוי עדיף", "ההפרש גדול מספיק כדי שלא יהיה מקרי."),
    "worse": ("מובהק: הניסוי פחות טוב", "ההפרש גדול מספיק כדי שלא יהיה מקרי."),
    "inconclusive": ("עדיין לא מובהק", "הפרש כזה יכול להיות מקרי. צריך עוד נתונים כדי להכריע."),
    "small": ("מדגם קטן מדי", "כדי להסיק מסקנה צריך בכל קבוצה לפחות {n} משתמשים שהמירו ו-{n} שלא המירו."),
}
AB_CONTROL_LABEL = "ביקורת"
AB_VARIANT_LABEL = "ניסוי"
AB_METRIC_LABEL = "שיעור המרה"


def _percent(part: Any, whole: Any) -> Optional[float]:
    """``part / whole`` in percent units, ``None`` when it cannot be computed."""
    ratio = safe_divide(part, whole)
    return None if ratio is None else round(ratio * 100, 2)


def _slices(pairs: List[Tuple[str, Optional[float]]], max_slices: int) -> List[Tuple[str, float]]:
    """Positive values, largest first; beyond ``max_slices`` the rest is summed into "אחר"."""
    kept = [(name, float(v)) for name, v in pairs if v is not None and v > 0]
    kept.sort(key=lambda pair: -pair[1])
    if len(kept) > max_slices:
        kept = kept[: max_slices - 1] + [(OTHER_LABEL, float(sum(v for _, v in kept[max_slices - 1:])))]
    return kept


def _breakdown(slices: List[Tuple[str, float]]) -> Dict[str, Any]:
    """The slices of one drill-down level: names, values and shares of that level's total."""
    total = float(sum(v for _, v in slices))
    return {
        "labels": [name for name, _ in slices],
        "values": [v for _, v in slices],
        "shares": [_percent(v, total) for _, v in slices],
        "total": total,
    }


def _labelled_values(df: pd.DataFrame, label: str, value: str, agg: str) -> pd.Series:
    """One value per label, in the order the labels first appear. Missing labels are dropped."""
    work = df[df[label].notna()]
    grouped = work.groupby(label, sort=False)[value]
    return grouped.sum(min_count=1) if agg == "sum" else grouped.agg(agg)


# --------------------------------------------------------------------------- #
# 1. Pie / donut
# --------------------------------------------------------------------------- #
def pie_chart(
    df: pd.DataFrame,
    category: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    donut: bool = True,
    max_slices: int = MAX_SERIES,
    show_values: bool = False,
    center_label: str = TOTAL_LABEL,
    category_label: Optional[str] = None,
    value_label: Optional[str] = None,
    agg: str = "sum",
    col_span: int = 4,
    detail: Optional[str] = None,
    detail_label: Optional[str] = None,
) -> Component:
    """Parts of one whole, as a donut (default) or a full pie.

    With ``detail``, the chart drills down: clicking a slice (or its legend row)
    replaces the chart with the breakdown of that slice, e.g. a department into its
    teams, and a "back" button returns to the full picture. The "אחר" slice opens into
    the categories that were summed into it.

    Slices are ordered from the largest down. At most five slices are drawn (the
    design system has five colours): the largest ``max_slices - 1`` categories, and the
    rest summed into "אחר". Zero, negative and missing values are left out.

    Args:
        df: One row (or more: combined with ``agg``) per category.
        category: Column with the slice names.
        value: Column with the raw values (counts, amounts). Shares are computed here.
        title: What is being measured.
        subtitle: How it is calculated (unit and period).
        value_format: Format of the raw values in the tooltip and the centre.
        donut: ``True`` (default) draws a ring with the total in the middle;
            ``False`` draws a full pie.
        max_slices: 2 to 5.
        show_values: Write the raw value next to each slice's share in the legend
            (the shares are always shown).
        center_label: Small caption under the total in the middle of a donut.
        category_label / value_label: Column headers for the Excel export.
        agg: How duplicate rows of the same category are combined.
        col_span: Width on the 12-column grid.
        detail: Optional column with the sub-category of each row (one row per
            category and sub-category). Enables the drill-down described above. Each
            breakdown follows the same rules as the chart: largest first, at most
            ``max_slices`` slices, the rest summed into "אחר".
        detail_label: Column header of ``detail`` for the Excel export.
    """
    _check_format(value_format, "pie_chart")
    if isinstance(max_slices, bool) or not isinstance(max_slices, int) or not 2 <= max_slices <= MAX_SERIES:
        raise ValueError(f"pie_chart: max_slices must be a whole number from 2 to {MAX_SERIES} (got {max_slices!r}).")
    if is_empty(df):
        return _empty("pie", title, subtitle, col_span)
    require_columns(df, [category, value] + ([detail] if detail else []), "pie_chart")

    values = _labelled_values(df, category, value, agg)
    every = [(str(name), clean_number(v)) for name, v in values.items()]
    if any(v is not None and v < 0 for _, v in every):
        warnings.warn(f"pie_chart '{title}': negative values cannot be shown as slices and were left out.", stacklevel=2)
    every = [(name, v) for name, v in every if v is not None and v > 0]
    if not every:
        return _empty("pie", title, subtitle, col_span)
    every.sort(key=lambda pair: -pair[1])
    pairs = _slices(every, max_slices)
    folded = every[max_slices - 1:] if len(every) > max_slices else []   # what "אחר" is made of

    total = float(sum(v for _, v in pairs))
    data = {
        "labels": [name for name, _ in pairs],
        "values": [v for _, v in pairs],
        "shares": [_percent(v, total) for _, v in pairs],
        "total": total,
        "format": value_format,
        "donut": bool(donut),
        "show_values": bool(show_values),
        "center_label": center_label,
        "value_label": value_label or str(value),
    }
    export = {
        "sheet": title or "נתונים",
        "columns": [
            {"label": category_label or str(category), "type": "text"},
            {"label": value_label or str(value), "type": "number"},
            {"label": "חלק מהסך הכול", "type": "percent"},
        ],
        "rows": [[name, v, share] for (name, v), share in zip(pairs, data["shares"])],
    }
    search_terms = list(data["labels"])

    if detail:
        # One breakdown per slice, in the order of the slices; None = nothing to open.
        work = df[df[category].notna()].copy()
        work[detail] = work[detail].astype(object).where(work[detail].notna(), NO_DETAIL_LABEL)
        by_category: Dict[str, List[Tuple[str, float]]] = {}
        for name, group in work.groupby(work[category].astype(str), sort=False):
            parts = _labelled_values(group, detail, value, agg)
            by_category[str(name)] = [
                (str(part), float(v)) for part, v in ((p, clean_number(x)) for p, x in parts.items())
                if v is not None and v > 0
            ]
        details: List[Optional[Dict[str, Any]]] = []
        for position, (name, _) in enumerate(pairs):
            if folded and position == len(pairs) - 1:
                parts_list = _slices(list(folded), max_slices)      # the categories inside "אחר"
            else:
                parts_list = _slices(list(by_category.get(name, [])), max_slices)
            details.append(_breakdown(parts_list) if parts_list else None)
            search_terms.extend(label for label, _ in parts_list if label != OTHER_LABEL)
        data["details"] = details
        # Excel gets the full breakdown, nothing folded: one row per category and detail.
        rows: List[List[Any]] = []
        for name, category_total in every:
            for part, v in sorted(by_category.get(name, []), key=lambda pair: -pair[1]):
                rows.append([name, part, v, _percent(v, category_total), _percent(v, total)])
        export["columns"] = [
            {"label": category_label or str(category), "type": "text"},
            {"label": detail_label or str(detail), "type": "text"},
            {"label": value_label or str(value), "type": "number"},
            {"label": f"חלק מתוך {category_label or str(category)}", "type": "percent"},
            {"label": "חלק מהסך הכול", "type": "percent"},
        ]
        export["rows"] = rows

    return Component(
        kind="pie", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=search_terms, export=export,
    )


# --------------------------------------------------------------------------- #
# 2. Funnel
# --------------------------------------------------------------------------- #
def funnel_chart(
    df: pd.DataFrame,
    stage: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    show_values: bool = True,
    stage_label: Optional[str] = None,
    value_label: Optional[str] = None,
    agg: str = "sum",
    col_span: int = 6,
) -> Component:
    """A conversion funnel: how many continue from each stage to the next.

    The stages are drawn top to bottom in the order of the DataFrame's rows. For every
    stage the function computes the share that continued from the previous stage and
    the share out of the first stage; a division by zero shows as a missing value.

    Args:
        df: One row per stage, already in funnel order.
        stage: Column with the stage names.
        value: Column with the number of users (or events) that reached the stage.
        title, subtitle: What is measured, and how.
        value_format: Format of the stage values.
        show_values: Write each stage's value at the end of its bar and the share that
            continued between the bars. False keeps them in the tooltip only.
        stage_label / value_label: Column headers for the Excel export and the tooltip.
        agg: How duplicate rows of the same stage are combined.
        col_span: Width on the 12-column grid.
    """
    _check_format(value_format, "funnel_chart")
    if is_empty(df):
        return _empty("funnel", title, subtitle, col_span)
    require_columns(df, [stage, value], "funnel_chart")

    values = _labelled_values(df, stage, value, agg)
    labels = [str(name) for name in values.index]
    numbers = [clean_number(v) for v in values.tolist()]
    if not labels or all(v is None for v in numbers):
        return _empty("funnel", title, subtitle, col_span)
    if any(v is not None and v < 0 for v in numbers):
        raise ValueError("funnel_chart: stage values cannot be negative.")

    first = numbers[0]
    of_first = [_percent(v, first) for v in numbers]
    of_previous: List[Optional[float]] = [None] + [
        _percent(numbers[i], numbers[i - 1]) for i in range(1, len(numbers))
    ]
    data = {
        "labels": labels,
        "values": numbers,
        "of_first": of_first,
        "of_previous": of_previous,
        "format": value_format,
        "show_values": bool(show_values),
        "value_label": value_label or str(value),
    }
    export = {
        "sheet": title or "נתונים",
        "columns": [
            {"label": stage_label or str(stage), "type": "text"},
            {"label": value_label or str(value), "type": "number"},
            {"label": "מתוך השלב הקודם", "type": "percent"},
            {"label": "מתוך השלב הראשון", "type": "percent"},
        ],
        "rows": [[labels[i], numbers[i], of_previous[i], of_first[i]] for i in range(len(labels))],
    }
    return Component(
        kind="funnel", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=labels, export=export,
    )


def _funnel_numbers(
    df: pd.DataFrame, stage: str, value: str, agg: str, stages: Optional[List[str]], component: str
) -> Tuple[List[str], List[Optional[float]]]:
    """Stage names and one value per stage. With ``stages``, the values follow that order."""
    if is_empty(df):
        return list(stages or []), [None] * len(stages or [])
    require_columns(df, [stage, value], component)
    totals = _labelled_values(df, stage, value, agg)
    found = {str(name): clean_number(v) for name, v in totals.items()}
    names = list(found) if stages is None else stages
    numbers = [found.get(name) for name in names]
    if any(v is not None and v < 0 for v in numbers):
        raise ValueError(f"{component}: stage values cannot be negative.")
    return names, numbers


def _funnel_rates(numbers: List[Optional[float]]) -> Tuple[List[Optional[float]], List[Optional[float]]]:
    """``(share of the first stage, share of the previous stage)`` for every stage, in percent."""
    first = numbers[0] if numbers else None
    of_first = [_percent(v, first) for v in numbers]
    of_previous: List[Optional[float]] = [None] + [
        _percent(numbers[i], numbers[i - 1]) for i in range(1, len(numbers))
    ]
    return of_first, of_previous


def _difference(new: Optional[float], old: Optional[float]) -> Optional[float]:
    return None if new is None or old is None else round(new - old, 2)


def funnel_compare_chart(
    previous_df: pd.DataFrame,
    current_df: pd.DataFrame,
    stage: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    previous_label: str = PREVIOUS_PERIOD_LABEL,
    current_label: str = CURRENT_PERIOD_LABEL,
    scale: str = "share",
    show_values: bool = True,
    stage_label: Optional[str] = None,
    value_label: Optional[str] = None,
    agg: str = "sum",
    col_span: int = 6,
) -> Component:
    """Two conversion funnels side by side: an earlier period against a later one.

    Each stage gets two bars, one per period. Between the stages the chart shows the
    share that continued from the previous stage in both periods and the change, in
    percentage points; the last line compares the conversion from the first stage to
    the last one. Everything is computed here::

        continued from the previous stage = stage value / previous stage value
        out of the first stage            = stage value / first stage value
        change in conversion              = current rate - previous rate   (percentage points)
        change in volume                  = (current value - previous value) / previous value

    Args:
        previous_df: The earlier period. One row per stage, in funnel order.
        current_df: The later period, with the same two columns. Its row order is the
            order of the stages on the chart.
        stage: Column with the stage names (the same names in both tables).
        value: Column with the number of users (or events) that reached the stage.
        title, subtitle: What is measured, and how.
        value_format: Format of the stage values.
        previous_label / current_label: Names of the two periods (legend, tooltip, Excel).
        scale: ``"share"`` (default) sizes every bar as the share of its own period's
            first stage, so two periods with different traffic, or of different lengths,
            compare by conversion. ``"value"`` sizes the bars by the values themselves.
        show_values: Write the values, the conversion between stages and the change on
            the chart. False keeps them in the tooltip only.
        stage_label / value_label: Column headers for the Excel export and the tooltip.
        agg: How duplicate rows of the same stage are combined.
        col_span: Width on the 12-column grid.

    A stage that exists only in ``current_df`` is drawn without a previous value. A
    stage that exists only in ``previous_df`` is left out, with a warning.
    """
    component = "funnel_compare_chart"
    _check_format(value_format, component)
    if scale not in FUNNEL_SCALES:
        raise ValueError(f"{component}: scale must be one of {list(FUNNEL_SCALES)} (got {scale!r}).")
    for name, label in (("previous_label", previous_label), ("current_label", current_label)):
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"{component}: '{name}' must be a non-empty string.")
    if previous_label.strip() == current_label.strip():
        raise ValueError(f"{component}: the two periods need different labels.")
    if is_empty(previous_df) and is_empty(current_df):
        return _empty("funnel_compare", title, subtitle, col_span)

    if is_empty(current_df):
        labels, old = _funnel_numbers(previous_df, stage, value, agg, None, component)
        new: List[Optional[float]] = [None] * len(labels)
    else:
        labels, new = _funnel_numbers(current_df, stage, value, agg, None, component)
        if not is_empty(previous_df):
            only_before, _ = _funnel_numbers(previous_df, stage, value, agg, None, component)
            dropped = [name for name in only_before if name not in labels]
            if dropped:
                warnings.warn(
                    f"{component} '{title}': stages that exist only in previous_df are not shown: {dropped}.",
                    stacklevel=2,
                )
        _, old = _funnel_numbers(previous_df, stage, value, agg, labels, component)
    if not labels or all(v is None for v in old + new):
        return _empty("funnel_compare", title, subtitle, col_span)

    old_of_first, old_of_previous = _funnel_rates(old)
    new_of_first, new_of_previous = _funnel_rates(new)
    count = len(labels)
    change = {
        # Relative change of the stage's volume, in percent.
        "values": [
            None if old[i] is None or new[i] is None else _percent(new[i] - old[i], old[i]) for i in range(count)
        ],
        # Changes of the two rates, in percentage points.
        "of_previous": [_difference(new_of_previous[i], old_of_previous[i]) for i in range(count)],
        "of_first": [_difference(new_of_first[i], old_of_first[i]) for i in range(count)],
    }
    overall = {
        "previous": old_of_first[-1] if count > 1 else None,
        "current": new_of_first[-1] if count > 1 else None,
    }
    overall["change"] = _difference(overall["current"], overall["previous"])

    measure = value_label or str(value)
    data = {
        "labels": labels,
        "periods": [
            {"role": "previous", "label": previous_label.strip(), "values": old,
             "of_first": old_of_first, "of_previous": old_of_previous},
            {"role": "current", "label": current_label.strip(), "values": new,
             "of_first": new_of_first, "of_previous": new_of_previous},
        ],
        "change": change,
        "overall": overall,
        "scale": scale,
        "format": value_format,
        "show_values": bool(show_values),
        "value_label": measure,
    }
    before, after = previous_label.strip(), current_label.strip()
    export = {
        "sheet": title or "נתונים",
        "columns": [
            {"label": stage_label or str(stage), "type": "text"},
            {"label": f"{measure}: {before}", "type": "number"},
            {"label": f"{measure}: {after}", "type": "number"},
            {"label": "שינוי בכמות", "type": "percent"},
            {"label": f"מתוך השלב הקודם: {before}", "type": "percent"},
            {"label": f"מתוך השלב הקודם: {after}", "type": "percent"},
            {"label": "שינוי בהמרה מהשלב הקודם (נקודות אחוז)", "type": "number"},
            {"label": f"מתוך השלב הראשון: {before}", "type": "percent"},
            {"label": f"מתוך השלב הראשון: {after}", "type": "percent"},
            {"label": "שינוי בהמרה מהשלב הראשון (נקודות אחוז)", "type": "number"},
        ],
        "rows": [
            [labels[i], old[i], new[i], change["values"][i],
             old_of_previous[i], new_of_previous[i], change["of_previous"][i],
             old_of_first[i], new_of_first[i], change["of_first"][i]]
            for i in range(count)
        ],
    }
    return Component(
        kind="funnel_compare", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=labels + [before, after], export=export,
    )


# --------------------------------------------------------------------------- #
# 3. Waterfall
# --------------------------------------------------------------------------- #
def waterfall_chart(
    df: pd.DataFrame,
    label: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    start_value: Optional[float] = None,
    start_label: str = START_LABEL,
    total_label: Optional[str] = TOTAL_LABEL,
    show_values: bool = True,
    label_header: Optional[str] = None,
    height: int = 220,
    col_span: int = 6,
) -> Component:
    """A waterfall: how a series of increases and decreases builds up a total.

    Every row of the DataFrame is one change (positive or negative), drawn in row
    order. The running total is computed here.

    Args:
        df: One row per change, in the order to draw them.
        label: Column with the name of each change.
        value: Column with the size of each change (negative for a decrease).
        title, subtitle: What is measured, and how.
        value_format: Format of the values.
        start_value: Optional opening total, drawn as the first bar (``start_label``).
        start_label: Name of the opening bar.
        total_label: Name of the closing bar with the final total. ``None`` hides it.
        show_values: Write each change above its bar (a waterfall is hard to read
            without them). ``False`` leaves the values to the tooltip.
        label_header: Header of the label column in the Excel export.
        height: Chart height in pixels.
        col_span: Width on the 12-column grid.
    """
    _check_format(value_format, "waterfall_chart")
    if is_empty(df):
        return _empty("waterfall", title, subtitle, col_span)
    require_columns(df, [label, value], "waterfall_chart")

    work = df[df[label].notna()]
    steps: List[Dict[str, Any]] = []
    running = 0.0
    opening = clean_number(start_value)
    if opening is not None:
        steps.append({"label": start_label, "kind": "total", "value": opening, "start": 0.0, "end": opening})
        running = opening
    changes = 0
    for name, raw in zip(work[label].tolist(), work[value].tolist()):
        change = clean_number(raw)
        if change is None:
            continue                      # a missing change neither moves the total nor gets a bar
        end = running + change
        steps.append({
            "label": str(name),
            "kind": "up" if change >= 0 else "down",
            "value": change,
            "start": running,
            "end": end,
        })
        running = end
        changes += 1
    if not changes:
        return _empty("waterfall", title, subtitle, col_span)
    if total_label:
        steps.append({"label": total_label, "kind": "total", "value": running, "start": 0.0, "end": running})

    data = {"steps": steps, "format": value_format, "show_values": bool(show_values), "height": int(height)}
    export = {
        "sheet": title or "נתונים",
        "columns": [
            {"label": label_header or str(label), "type": "text"},
            {"label": "שינוי", "type": "number"},
            {"label": "סך מצטבר", "type": "number"},
        ],
        "rows": [[s["label"], None if s["kind"] == "total" else s["value"], s["end"]] for s in steps],
    }
    return Component(
        kind="waterfall", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=[s["label"] for s in steps], export=export,
    )


# --------------------------------------------------------------------------- #
# 4. Cohort heatmap
# --------------------------------------------------------------------------- #
def cohort_heatmap(
    df: pd.DataFrame,
    cohort: str,
    period: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "percent",
    size: Optional[str] = None,
    period_prefix: str = "שבוע",
    cohort_label: str = "קוהורט",
    size_label: str = "גודל",
    show_values: bool = True,
    agg: str = "mean",
    col_span: int = 12,
) -> Component:
    """A cohort table coloured by value: one row per cohort, one column per period.

    The usual use is retention: the share of each sign-up week that was still active
    1, 2, 3 ... weeks later. Darker cells are higher values.

    Args:
        df: Long format, one row per cohort and period.
        cohort: Column that names the cohort (a date such as the sign-up week, or text).
        period: Column with the period index (0, 1, 2 ...).
        value: Column with the value of the cell (for retention: percent units).
        title, subtitle: What is measured, and how.
        value_format: Format of the cell values.
        size: Optional column with the cohort size, shown next to the cohort name.
        period_prefix: Word before the period number in the column headers ("שבוע 3").
        cohort_label / size_label: Headers of the first columns (also in Excel).
        show_values: Write the value inside every cell that is wide enough.
        agg: How duplicate rows of the same cell are combined.
        col_span: Width on the 12-column grid (a heatmap needs room: 8 to 12).

    The colour scale ignores the first period when it is a constant 100%, so the
    differences between the later periods stay visible.
    """
    _check_format(value_format, "cohort_heatmap")
    if is_empty(df):
        return _empty("heatmap", title, subtitle, col_span)
    require_columns(df, [cohort, period, value, size], "cohort_heatmap")

    work = df[df[cohort].notna() & df[period].notna()]
    if work.empty:
        return _empty("heatmap", title, subtitle, col_span)
    table = work.pivot_table(index=cohort, columns=period, values=value, aggfunc=agg, dropna=False)
    table = table.sort_index(axis=0).sort_index(axis=1)
    values = [[clean_number(v) for v in row] for row in table.values.tolist()]
    flat = [v for row in values for v in row if v is not None]
    if not flat:
        return _empty("heatmap", title, subtitle, col_span)
    if len(table.index) > 30 or len(table.columns) > 26:
        warnings.warn(
            f"cohort_heatmap '{title}': {len(table.index)} x {len(table.columns)} cells. "
            "Consider fewer cohorts or coarser periods.",
            stacklevel=2,
        )

    # Colour scale: leave out a first column that is the same everywhere (retention's 100%).
    scale_values = flat
    if len(table.columns) > 1:
        first = [row[0] for row in values if row[0] is not None]
        if first and max(first) - min(first) < 1e-9:
            later = [v for row in values for v in row[1:] if v is not None]
            scale_values = later or flat
    is_date = pd.api.types.is_datetime64_any_dtype(table.index)
    sizes: Optional[List[Optional[float]]] = None
    if size is not None:
        first_size = work.groupby(cohort)[size].first()
        sizes = [clean_number(first_size.get(key)) for key in table.index]

    def period_name(key: Any) -> str:
        number = clean_number(key)
        if number is not None and float(number).is_integer():
            return f"{period_prefix} {int(number)}".strip()
        return str(key)

    cohorts = [clean_value(key) if is_date else str(key) for key in table.index]
    periods = [period_name(key) for key in table.columns]
    data = {
        "cohorts": cohorts,
        "cohort_type": "date" if is_date else "category",
        "periods": periods,
        "period_keys": [str(clean_value(key)) for key in table.columns],
        "values": values,
        "sizes": sizes,
        "format": value_format,
        "domain": [min(scale_values), max(scale_values)],
        "show_values": bool(show_values),
        "cohort_label": cohort_label,
        "size_label": size_label,
    }
    cell_type = "percent" if value_format == "percent" else "number"
    export = {
        "sheet": title or "נתונים",
        "columns": [{"label": cohort_label, "type": "date" if is_date else "text"}]
        + ([{"label": size_label, "type": "number"}] if sizes is not None else [])
        + [{"label": name, "type": cell_type} for name in periods],
        "rows": [
            [cohorts[i]] + ([sizes[i]] if sizes is not None else []) + values[i] for i in range(len(cohorts))
        ],
    }
    return Component(
        kind="heatmap", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=[] if is_date else list(cohorts), export=export,
    )


# --------------------------------------------------------------------------- #
# 5. Treemap
# --------------------------------------------------------------------------- #
def treemap_chart(
    df: pd.DataFrame,
    label: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "number",
    group: Optional[str] = None,
    top_n: Optional[int] = 12,
    show_values: bool = True,
    label_header: Optional[str] = None,
    value_label: Optional[str] = None,
    group_label: Optional[str] = None,
    agg: str = "sum",
    height: int = 260,
    col_span: int = 6,
) -> Component:
    """Rectangles sized by value: how a total splits into many parts.

    Args:
        df: One row (or more: combined with ``agg``) per item.
        label: Column with the item names.
        value: Column with the raw values. Zero, negative and missing values are left out.
        title, subtitle: What is measured, and how.
        value_format: Format of the values.
        group: Optional column that groups the items. Each group gets one of the five
            colours and its items sit together; a sixth group and beyond share "אחר".
        top_n: Keep the largest items (per group when grouped) and sum the rest into one
            "אחר" tile. ``None`` keeps everything.
        show_values: Write the value and share under the name, in tiles with room.
        label_header / value_label / group_label: Headers for the tooltip and Excel.
        agg: How duplicate rows of the same item are combined.
        height: Chart height in pixels.
        col_span: Width on the 12-column grid.
    """
    _check_format(value_format, "treemap_chart")
    if top_n is not None and (isinstance(top_n, bool) or not isinstance(top_n, int) or top_n < 1):
        raise ValueError(f"treemap_chart: top_n must be a positive whole number or None (got {top_n!r}).")
    if is_empty(df):
        return _empty("treemap", title, subtitle, col_span)
    require_columns(df, [label, value, group], "treemap_chart")

    work = df[df[label].notna()]
    keys = [group, label] if group is not None else [label]
    if group is not None:
        work = work[work[group].notna()]
    grouped = work.groupby(keys, sort=False)[value]
    totals = grouped.sum(min_count=1) if agg == "sum" else grouped.agg(agg)

    by_group: Dict[str, List[Tuple[str, float]]] = {}
    for key, raw in totals.items():
        number = clean_number(raw)
        if number is None or number <= 0:
            continue
        group_name, item_name = (str(key[0]), str(key[1])) if group is not None else ("", str(key))
        by_group.setdefault(group_name, []).append((item_name, number))
    if not by_group:
        return _empty("treemap", title, subtitle, col_span)

    # Largest groups first; a sixth group and beyond are merged into one "אחר" group.
    ordered = sorted(by_group.items(), key=lambda pair: -sum(v for _, v in pair[1]))
    if len(ordered) > MAX_SERIES:
        merged: List[Tuple[str, float]] = []
        for _, members in ordered[MAX_SERIES - 1:]:
            merged.extend(members)
        ordered = ordered[: MAX_SERIES - 1] + [(OTHER_LABEL, merged)]

    grand_total = float(sum(v for _, members in ordered for _, v in members))
    groups: List[Dict[str, Any]] = []
    for slot, (group_name, members) in enumerate(ordered, start=1):
        members = sorted(members, key=lambda pair: -pair[1])
        if top_n is not None and len(members) > top_n:
            rest = float(sum(v for _, v in members[top_n:]))
            members = members[:top_n] + [(OTHER_LABEL, rest)]
        groups.append({
            "name": group_name,
            "slot": slot,
            "total": float(sum(v for _, v in members)),
            "items": [{"label": name, "value": v, "share": _percent(v, grand_total)} for name, v in members],
        })

    data = {
        "groups": groups,
        "grouped": group is not None,
        "show_values": bool(show_values),
        "total": grand_total,
        "format": value_format,
        "value_label": value_label or str(value),
        "height": int(height),
    }
    columns = [{"label": label_header or str(label), "type": "text"}]
    if group is not None:
        columns.insert(0, {"label": group_label or str(group), "type": "text"})
    columns += [{"label": value_label or str(value), "type": "number"}, {"label": "חלק מהסך הכול", "type": "percent"}]
    rows = []
    for g in groups:
        for item in g["items"]:
            row = [item["label"], item["value"], item["share"]]
            rows.append(([g["name"]] if group is not None else []) + row)
    export = {"sheet": title or "נתונים", "columns": columns, "rows": rows}
    search_terms = [item["label"] for g in groups for item in g["items"]] + [g["name"] for g in groups if g["name"]]
    return Component(
        kind="treemap", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=search_terms, export=export,
    )


# --------------------------------------------------------------------------- #
# 6. Box plot
# --------------------------------------------------------------------------- #
def box_plot(
    df: pd.DataFrame,
    category: str,
    value: str,
    title: str = "",
    subtitle: str = "",
    value_format: str = "decimal",
    max_outliers: int = 30,
    show_values: bool = False,
    category_label: Optional[str] = None,
    value_label: Optional[str] = None,
    height: int = 220,
    col_span: int = 6,
) -> Component:
    """Distribution of a measure per category: median, quartiles, whiskers, outliers.

    The raw rows never reach the HTML. For every category this function computes the
    five summary numbers in pandas: the median, the quartiles (Q1, Q3) and the whiskers,
    which reach to the furthest value within 1.5 x IQR of the box. Values beyond the
    whiskers are outliers; only the ``max_outliers`` most extreme ones per category are
    sent to the browser (the tooltip still reports how many there are in total).

    Args:
        df: Raw observations, one row each (for example one row per request).
        category: Column that splits the observations (platform, plan ...).
        value: Numeric column to summarise.
        title, subtitle: What is measured, and how.
        value_format: Format of the values.
        max_outliers: Cap on the outlier points drawn per category.
        show_values: Write the median next to each box.
        category_label / value_label: Headers for the tooltip and Excel.
        height: Chart height in pixels.
        col_span: Width on the 12-column grid.
    """
    _check_format(value_format, "box_plot")
    if isinstance(max_outliers, bool) or not isinstance(max_outliers, int) or max_outliers < 0:
        raise ValueError(f"box_plot: max_outliers must be a whole number, 0 or more (got {max_outliers!r}).")
    if is_empty(df):
        return _empty("box", title, subtitle, col_span)
    require_columns(df, [category, value], "box_plot")

    work = df[df[category].notna()].copy()
    work[value] = pd.to_numeric(work[value], errors="coerce")
    work = work[work[value].notna()]
    labels: List[str] = []
    boxes: List[Dict[str, Any]] = []
    for name, numbers in work.groupby(category, sort=False)[value]:
        if numbers.empty:
            continue
        q1, median, q3 = (float(numbers.quantile(q)) for q in (0.25, 0.5, 0.75))
        iqr = q3 - q1
        inside = numbers[(numbers >= q1 - 1.5 * iqr) & (numbers <= q3 + 1.5 * iqr)]
        outside = numbers[(numbers < q1 - 1.5 * iqr) | (numbers > q3 + 1.5 * iqr)]
        # Keep the most extreme outliers when there are more than the cap.
        kept = outside.loc[(outside - median).abs().sort_values(ascending=False).index[:max_outliers]]
        labels.append(str(name))
        boxes.append({
            "n": int(numbers.size),
            "min": round(float(numbers.min()), 4),
            "low": round(float(inside.min()), 4),
            "q1": round(q1, 4),
            "median": round(median, 4),
            "q3": round(q3, 4),
            "high": round(float(inside.max()), 4),
            "max": round(float(numbers.max()), 4),
            "mean": round(float(numbers.mean()), 4),
            "outliers": sorted(round(float(v), 4) for v in kept.tolist()),
            "outlier_count": int(outside.size),
        })
    if not boxes:
        return _empty("box", title, subtitle, col_span)
    if len(boxes) > 12:
        warnings.warn(f"box_plot '{title}': {len(boxes)} categories. Consider showing fewer.", stacklevel=2)

    data = {
        "labels": labels,
        "boxes": boxes,
        "format": value_format,
        "show_values": bool(show_values),
        "value_label": value_label or str(value),
        "height": int(height),
    }
    stat_columns = [
        ("מספר תצפיות", "n"), ("מינימום", "min"), ("שפם תחתון", "low"), ("רבעון תחתון", "q1"),
        ("חציון", "median"), ("רבעון עליון", "q3"), ("שפם עליון", "high"), ("מקסימום", "max"),
        ("ממוצע", "mean"), ("חריגים", "outlier_count"),
    ]
    export = {
        "sheet": title or "נתונים",
        "columns": [{"label": category_label or str(category), "type": "text"}]
        + [{"label": header, "type": "number"} for header, _ in stat_columns],
        "rows": [[labels[i]] + [boxes[i][key] for _, key in stat_columns] for i in range(len(labels))],
    }
    return Component(
        kind="box", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=labels, export=export,
    )


def _whole(value: Any, what: str) -> int:
    """A count that must be a whole number, 0 or more (pandas sums arrive as floats)."""
    number = clean_number(value)
    if number is None or number < 0 or number != int(number):
        raise ValueError(f"ab_test_card: {what} must be a whole number, 0 or more (got {value!r}).")
    return int(number)


def ab_test_card(
    df: pd.DataFrame,
    group: str,
    users: str,
    conversions: str,
    control: Any,
    variant: Any,
    title: str = "",
    subtitle: str = "",
    metric_label: str = AB_METRIC_LABEL,
    control_label: str = AB_CONTROL_LABEL,
    variant_label: str = AB_VARIANT_LABEL,
    confidence: float = 0.95,
    higher_is_better: bool = True,
    min_conversions: int = 10,
    col_span: int = 6,
) -> Component:
    """Result of an A/B experiment on a rate: did the variant really beat the control?

    The card answers the question a product manager asks ("is the difference real?")
    with a verdict, the relative change, the difference in percentage points with its
    confidence interval, and the two rates side by side.

    The statistics are computed here, with the standard library only:

    * rate of each group = conversions / users;
    * difference = variant rate - control rate, in percentage points;
    * standard error of the difference = ``sqrt(p1(1-p1)/n1 + p2(1-p2)/n2)``;
    * confidence interval = difference +/- z x standard error (normal approximation);
    * p-value: two-sided z-test of the difference with the same standard error.

    The verdict is "significant" when the p-value is below ``1 - confidence``, which
    is exactly when the confidence interval does not contain zero, so the verdict and
    the interval drawn on the card always agree. The
    normal approximation needs enough data, so a group with fewer than
    ``min_conversions`` users who converted, or fewer than ``min_conversions`` who did
    not, gives the verdict "sample too small" and no interval.

    Args:
        df: One row per group, or several (for example one per day and group): the
            ``users`` and ``conversions`` columns are summed per group.
        group: Column that names the experiment group.
        users: Column with the number of users exposed.
        conversions: Column with the number of those users who converted.
        control: Value of ``group`` for the control (the existing experience).
        variant: Value of ``group`` for the variant (the change being tested).
        title, subtitle: What was tested, and on whom.
        metric_label: Name of the rate ("שיעור המרה", "שיעור נטישה" ...).
        control_label / variant_label: Names shown for the two groups.
        confidence: Confidence level, above 0.5 and below 1 (0.95 is the usual choice).
        higher_is_better: False for rates that should go down (churn, errors).
        min_conversions: Smallest number of converting and of non-converting users a
            group needs before a verdict is given.
        col_span: Width on the 12-column grid.
    """
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0.5 < confidence < 1:
        raise ValueError(f"ab_test_card: confidence must be above 0.5 and below 1, for example 0.95 (got {confidence!r}).")
    if isinstance(min_conversions, bool) or not isinstance(min_conversions, int) or min_conversions < 1:
        raise ValueError(f"ab_test_card: min_conversions must be a whole number, 1 or more (got {min_conversions!r}).")
    if control == variant:
        raise ValueError("ab_test_card: control and variant must be two different groups.")
    if is_empty(df):
        return _empty("ab_test", title, subtitle, col_span)
    require_columns(df, [group, users, conversions], "ab_test_card")

    work = df[[group, users, conversions]].copy()
    for column in (users, conversions):
        work[column] = pd.to_numeric(work[column], errors="coerce")
    totals = work.groupby(group, sort=False)[[users, conversions]].sum()
    for name in (control, variant):
        if name not in totals.index:
            raise ValueError(f"ab_test_card: group {name!r} is not in column '{group}'. Groups found: {list(totals.index)}.")
    n_c, x_c = _whole(totals.loc[control, users], "users"), _whole(totals.loc[control, conversions], "conversions")
    n_v, x_v = _whole(totals.loc[variant, users], "users"), _whole(totals.loc[variant, conversions], "conversions")
    if x_c > n_c or x_v > n_v:
        raise ValueError("ab_test_card: a group has more conversions than users.")
    if n_c == 0 or n_v == 0:
        return _empty("ab_test", title, subtitle, col_span)

    p_c, p_v = x_c / n_c, x_v / n_v
    diff = p_v - p_c
    se_diff = math.sqrt(p_c * (1 - p_c) / n_c + p_v * (1 - p_v) / n_v)
    enough = min(x_c, n_c - x_c, x_v, n_v - x_v) >= min_conversions

    p_value: Optional[float] = None
    interval: Optional[List[float]] = None
    if enough and se_diff > 0:
        normal = NormalDist()
        p_value = 2 * (1 - normal.cdf(abs(diff) / se_diff))
        z = normal.inv_cdf(1 - (1 - confidence) / 2)
        interval = [round((diff - z * se_diff) * 100, 4), round((diff + z * se_diff) * 100, 4)]
        if p_value < 1 - confidence:
            verdict = "better" if (diff > 0) == bool(higher_is_better) else "worse"
        else:
            verdict = "inconclusive"
    else:
        verdict = "small"
    uplift = safe_divide(diff, p_c)

    groups = [
        {"role": "control", "label": str(control_label), "users": n_c, "conversions": x_c, "rate": round(p_c * 100, 4)},
        {"role": "variant", "label": str(variant_label), "users": n_v, "conversions": x_v, "rate": round(p_v * 100, 4)},
    ]
    data = {
        "metric_label": str(metric_label),
        "groups": groups,
        "diff": round(diff * 100, 4),
        "uplift": None if uplift is None else round(uplift * 100, 4),
        "interval": interval,
        "p_value": None if p_value is None else round(p_value, 6),
        "confidence": round(float(confidence) * 100, 4),
        "verdict": verdict,
        "verdict_label": AB_VERDICTS[verdict][0],
        "verdict_text": AB_VERDICTS[verdict][1].format(n=min_conversions),
        "higher_is_better": bool(higher_is_better),
        "min_conversions": int(min_conversions),
    }
    low, high = interval if interval else (None, None)
    export = {
        "sheet": title or "ניסוי",
        "columns": [
            {"label": "קבוצה", "type": "text"}, {"label": "משתמשים", "type": "number"},
            {"label": "המרות", "type": "number"}, {"label": f"{metric_label} (%)", "type": "number"},
            {"label": "הפרש (נק׳ אחוז)", "type": "number"}, {"label": "שינוי יחסי (%)", "type": "number"},
            {"label": "רווח סמך: גבול תחתון", "type": "number"}, {"label": "רווח סמך: גבול עליון", "type": "number"},
            {"label": "p-value", "type": "number"}, {"label": "מסקנה", "type": "text"},
        ],
        "rows": [
            [groups[0]["label"], n_c, x_c, groups[0]["rate"], None, None, None, None, None, None],
            [groups[1]["label"], n_v, x_v, groups[1]["rate"], data["diff"], data["uplift"], low, high,
             data["p_value"], data["verdict_label"]],
        ],
    }
    return Component(
        kind="ab_test", title=title, subtitle=subtitle, data=data, col_span=col_span,
        search_terms=[str(control_label), str(variant_label), str(metric_label), data["verdict_label"]],
        export=export,
    )
