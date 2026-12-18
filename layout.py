"""Dashboard layout engine.

``DashboardBuilder`` assembles a complete, self-contained, right-to-left HTML
dashboard. The look follows the "BI Dashboard" design system: the markup and CSS
classes (``bi-frame``, ``bi-sidebar``, ``bi-topbar``, ``bi-well``, ``bi-card`` ...)
are ported from its ``dashboard-shell.html``.

Structure of a dashboard::

    DashboardBuilder
      └── Category        (a measurement area: a menu entry and, by default, its own page)
            └── Section   (a sub-heading in the menu; owns a 12-column grid)
                  └── Component   (a KPI card, table or chart, with a col_span)

An optional overview page (``DashboardBuilder.add_overview``) opens the dashboard: the
executive summary, the cards you add to it, and one card per category that leads to it.

Typical use::

    dash = DashboardBuilder("Feature X", subtitle="What this dashboard measures.")
    cat = dash.add_category("Onboarding", icon="funnel")
    sec = cat.add_section("Conversion", takeaways={"positive": "...", "next_step": "..."})
    sec.add(some_chart, col_span=6)      # components appear in the order they are added
    dash.save("output/feature_x.html")

The CSS and JavaScript live in the ``assets`` folder next to this file. At build
time they are read and pasted into the output, so the result is always ONE
``.html`` file with no external links, fonts or network calls.
"""
from __future__ import annotations

import base64
import datetime as _dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from utils import (
    EMPTY_MESSAGE,
    VALUE_FORMATS,
    clean_number,
    escape,
    format_date_long,
    format_period,
    json_for_html,
    validate_col_span,
)

__all__ = [
    "DashboardBuilder",
    "Category",
    "Section",
    "Component",
    "placeholder",
    "switchable",
    "empty_state_html",
    "ICON_NAMES",
]

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONT_DIR = ASSETS_DIR / "fonts"
# The design system's typeface (Heebo, SIL Open Font License), embedded into the HTML so the
# dashboard looks the same on every computer, with no installation and no network.
# Each entry: (file in assets/fonts, the characters that file covers).
FONT_FAMILY = "Heebo"
FONT_FILES = (
    (
        "heebo-hebrew-wght-normal.woff2",
        "U+0307-0308,U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F",
    ),
    (
        "heebo-latin-wght-normal.woff2",
        "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,"
        "U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    ),
)
CSS_FILES: Tuple[str, ...] = ("dashboard.css", "charts.css")
#: JS files are inlined in this order; files that do not exist yet are skipped.
JS_FILES: Tuple[str, ...] = ("core.js", "chart_kit.js", "charts_basic.js", "charts_advanced.js", "backdrop.js")

#: Backgrounds behind the dashboard's frame: DashboardBuilder(backdrop=...).
BACKDROPS: Tuple[str, ...] = ("water", "plain")

# The primary colours a dashboard can be built in: DashboardBuilder(palette=...).
# "green" is the design system's own colour; the others are defined in part 1c of
# assets/dashboard.css as the same ramp in another hue.
PALETTES: Tuple[str, ...] = ("green", "pink", "purple", "orange", "teal", "blue")

TakeawayValue = Union[str, Sequence[str], None]
Takeaways = Mapping[str, TakeawayValue]

#: key -> (Hebrew tag label, icon name, badge variant). The order here is the display order.
TAKEAWAY_TAGS: Dict[str, Tuple[str, str, str]] = {
    "positive": ("מגמה חיובית", "trending-up", "success"),
    "attention": ("דורש תשומת לב", "alert", "danger"),
    "next_step": ("הצעד הבא", "arrow-left", "info"),
}

#: Greeting shown above the user name, chosen in the browser by the viewer's clock:
#: morning 05:00-11:59, noon 12:00-16:59, evening the rest of the day.
GREETINGS: Dict[str, str] = {
    "morning": "בוקר טוב",
    "noon": "צהריים טובים",
    "evening": "ערב טוב (הגיע הזמן ללכת הביתה)",
}
ANONYMOUS_USER = "אנונימי"

# The "how is this calculated" note on a card (Component.explain).
INFO_LABEL = "איך זה מחושב"
INFO_SOURCE_LABEL = "מקור הנתונים"
INFO_NOTES_LABEL = "חשוב לדעת"

_IMAGE_MIME: Dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}

_ANCHOR_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
_TOKEN_NAME_RE = re.compile(r"^--[a-z0-9-]+$")
_TOKEN_VALUE_RE = re.compile(r"^[^;{}<>]+$")

# Lucide icons as inline SVG (24x24 viewBox; stroke width and colour come from .bi-ico).
# "virus" and "smartphone" are drawn for this project in the same line style. No icon fonts and no external files.
_ICONS: Dict[str, str] = {
    "info": '<circle cx="12" cy="12" r="10"></circle><path d="M12 16v-4"></path><path d="M12 8h.01"></path>',
    "file-down": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"></path>'
                 '<path d="M14 2v4a2 2 0 0 0 2 2h4"></path><path d="M12 18v-6"></path><path d="m9 15 3 3 3-3"></path>',
    # --- category icons (see ICON_NAMES) ---
    "dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"></rect><rect width="7" height="5" x="14" y="3" rx="1"></rect>'
                 '<rect width="7" height="9" x="14" y="12" rx="1"></rect><rect width="7" height="5" x="3" y="16" rx="1"></rect>',
    "report": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"></path>'
              '<path d="M14 2v4a2 2 0 0 0 2 2h4"></path><path d="M16 13H8"></path><path d="M16 17H8"></path>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path>',
    "package": '<path d="m7.5 4.27 9 5.15"></path><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73'
               'l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"></path><path d="m3.3 7 8.7 5 8.7-5"></path><path d="M12 22V12"></path>',
    "chart": '<path d="M3 3v16a2 2 0 0 0 2 2h16"></path><path d="M18 17V9"></path><path d="M13 17V5"></path><path d="M8 17v-3"></path>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0'
                'l-2.35 8.36A2 2 0 0 1 4.49 12H2"></path>',
    "funnel": '<path d="M22 3H2l8 9.46V19l4 2v-8.54L22 3z"></path>',
    "gauge": '<path d="m12 14 4-4"></path><path d="M3.34 19a10 10 0 1 1 17.32 0"></path>',
    "target": '<circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle>',
    "clock": '<circle cx="12" cy="12" r="10"></circle><path d="M12 6v6l4 2"></path>',
    "calendar": '<path d="M8 2v4"></path><path d="M16 2v4"></path><rect width="18" height="18" x="3" y="4" rx="2"></rect>'
                '<path d="M3 10h18"></path>',
    "search": '<circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path>',
    "home": '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"></path>'
            '<path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0'
            ' 1-2 2H5a2 2 0 0 1-2-2z"></path>',
    "headphones": '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0'
                  ' 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"></path>',
    "document": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"></path>'
                '<path d="M14 2v4a2 2 0 0 0 2 2h4"></path>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79'
             ' 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0'
             ' 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2'
             ' 0 0 1 22 16.92z"></path>',
    "smartphone": '<rect width="12" height="20" x="6" y="2" rx="3"></rect><path d="M11 5.5h2"></path>',
    "sound": '<path d="M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1'
             ' 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z"></path>'
             '<path d="M16 9a5 5 0 0 1 0 6"></path><path d="M19.364 18.364a9 9 0 0 0 0-12.728"></path>',
    "fault": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91'
             ' 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"></path>',
    "microphone": '<path d="M12 19v3"></path><path d="M19 10v2a7 7 0 0 1-14 0v-2"></path>'
                  '<rect x="9" y="2" width="6" height="13" rx="3"></rect>',
    "singer_mic": '<path d="m11 7.601-5.994 8.19a1 1 0 0 0 .1 1.298l.817.818a1 1 0 0 0 1.314.087L15.09 12"></path>'
                  '<path d="M16.5 21.174C15.5 20.5 14.372 20 13 20c-2.058 0-3.928 2.356-6 2-2.072-.356-2.775-3.369'
                  '-1.5-4.5"></path><circle cx="16" cy="7" r="5"></circle>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>',
    "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"></rect><circle cx="9" cy="9" r="2">'
             '</circle><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"></path>',
    "gallery": '<path d="M18 22H4a2 2 0 0 1-2-2V6"></path><path d="m22 13-1.296-1.296a2.41 2.41 0 0 0-3.408'
               ' 0L11 18"></path><circle cx="12" cy="8" r="2"></circle>'
               '<rect width="16" height="16" x="6" y="2" rx="2"></rect>',
    "virus": '<circle cx="12" cy="12" r="5"></circle><path d="M17 12L22 12M22 10.5L22 13.5M15.54 15.54L18.08'
             ' 18.08M12 17L12 22M13.5 22L10.5 22M8.46 15.54L5.92 18.08M7 12L2 12M2 13.5L2 10.5M8.46 8.46L5.92'
             ' 5.92M12 7L12 2M10.5 2L13.5 2M15.54 8.46L18.08 5.92"></path><path d="M10.5 11h.01"></path>'
             '<path d="M13.5 13.5h.01"></path>',
    # --- interface icons ---
    "x": '<path d="M18 6 6 18"></path><path d="m6 6 12 12"></path>',
    "more": '<circle cx="12" cy="12" r="1"></circle><circle cx="19" cy="12" r="1"></circle>'
            '<circle cx="5" cy="12" r="1"></circle>',
    "chevron-left": '<path d="m15 18-6-6 6-6"></path>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle>',
    "moon": '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"></path>',
    "sun": '<circle cx="12" cy="12" r="4"></circle><path d="M12 2v2"></path><path d="M12 20v2"></path>'
           '<path d="m4.93 4.93 1.41 1.41"></path><path d="m17.66 17.66 1.41 1.41"></path><path d="M2 12h2"></path>'
           '<path d="M20 12h2"></path><path d="m6.34 17.66-1.41 1.41"></path><path d="m19.07 4.93-1.41 1.41"></path>',
    "trending-up": '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"></path><path d="M16 7h6v6"></path>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"></path>'
             '<path d="M12 9v4"></path><path d="M12 17h.01"></path>',
    "arrow-left": '<path d="m12 19-7-7 7-7"></path><path d="M19 12H5"></path>',
}

#: Icon names accepted by ``DashboardBuilder.add_category(icon=...)``.
ICON_NAMES: Tuple[str, ...] = (
    "chart", "dashboard", "report", "users", "package", "activity",
    "funnel", "gauge", "target", "clock", "search",
    "home", "headphones", "document", "phone", "smartphone", "sound", "fault",
    "microphone", "singer_mic", "message", "image", "gallery", "virus",
)


def _icon(name: str, extra_class: str = "") -> str:
    cls = f"bi-ico {extra_class}".strip()
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{_ICONS[name]}</svg>'


# --------------------------------------------------------------------------- #
# Components
# --------------------------------------------------------------------------- #
@dataclass
class Component:
    """One card in the grid. Chart functions return ``Component`` objects.

    Attributes:
        kind: Renderer name (e.g. ``"kpi"``, ``"line"``). The JavaScript renderer
            registered under the same name draws the component from ``data``.
        title: Card title: *what* is being measured (a short noun phrase).
        subtitle: Card subtitle: *how* it is calculated (unit and period).
        data: JSON-serialisable payload for the JavaScript renderer. Must already be
            aggregated (tens to a few hundred points, never raw rows).
        col_span: Default width on the 12-column grid (can be overridden in ``Section.add``).
        html: Optional static HTML for the card body (used when no JS rendering is needed).
        search_terms: Extra text the global search should match for this card, for
            example full category names that are truncated on a chart axis.
        export: Optional table behind the component, offered as an Excel download:
            ``{"sheet": str, "columns": [{"label": str, "type": "text|number|percent|date"}],
            "rows": [[...], ...]}``.
        card_class: Extra CSS classes for the card element (e.g. ``"bi-stat"``).
        show_header: Set to ``False`` for components that draw their own title (KPI cards).
        info: The "how is this calculated" note behind the card's info button. Set it
            with :meth:`explain`.
    """

    kind: str
    title: str = ""
    subtitle: str = ""
    data: Optional[Dict[str, Any]] = None
    col_span: int = 6
    html: str = ""
    search_terms: List[str] = field(default_factory=list)
    export: Optional[Dict[str, Any]] = None
    card_class: str = ""
    show_header: bool = True
    info: Optional[Dict[str, Any]] = None

    def explain(
        self,
        definition: str,
        source: str = "",
        notes: Union[str, Sequence[str], None] = None,
    ) -> "Component":
        """Add an info button to the card that explains how the number is calculated.

        The explanation opens when the pointer rests on the button, and closes when the
        pointer moves away.

        Works on every component and returns the component, so it can be chained::

            section.add(kpi_card("שיעור אימוץ", 14.2, value_format="percent").explain(
                "משתמשים שחיפשו לפחות פעם אחת, חלקי כלל המשתמשים הפעילים בשבוע.",
                source="טבלת אירועי החיפוש, מתעדכנת כל לילה.",
                notes=["משתמשי בדיקה אינם נספרים."],
            ))

        Args:
            definition: What the metric is and how it is calculated, in a sentence or two.
            source: Where the data comes from (optional).
            notes: Caveats the reader should keep in mind: one string or a list (optional).
        """
        if not isinstance(definition, str) or not definition.strip():
            raise ValueError("explain: 'definition' must be a non-empty string.")
        if not isinstance(source, str):
            raise ValueError("explain: 'source' must be a string.")
        if notes is None:
            note_list: List[str] = []
        elif isinstance(notes, str):
            note_list = [notes]
        else:
            note_list = list(notes)
        if any(not isinstance(note, str) for note in note_list):
            raise ValueError("explain: 'notes' must be a string or a list of strings.")
        self.info = {
            "definition": definition.strip(),
            "source": source.strip(),
            "notes": [note.strip() for note in note_list if note.strip()],
        }
        return self


def empty_state_html(message: str = EMPTY_MESSAGE) -> str:
    """Static HTML for the standard "no data" message."""
    return f'<div class="bi-slot bi-slot--auto">{escape(message)}</div>'


def placeholder(title: str, subtitle: str = "", col_span: int = 6, height: int = 240) -> Component:
    """A labelled empty slot, for sketching a dashboard layout before the data is ready."""
    body = (
        f'<div class="bi-slot" style="height:{int(height)}px" data-no-search>'
        f"אזור הגרף · רוחב {int(col_span)} מתוך 12</div>"
    )
    return Component(kind="placeholder", title=title, subtitle=subtitle, col_span=col_span, html=body)


OVERVIEW_TITLE = "סקירה"
OVERVIEW_LINKS_TITLE = "קטגוריות המדידה"
OVERVIEW_LINKS_SUBTITLE = "לחיצה על כרטיס פותחת את הקטגוריה."
PDF_LABEL = "ייצוא ל-PDF"
PDF_HINT = "ייצוא ל-PDF: בחלון ההדפסה שנפתח בוחרים ביעד ״שמירה כ-PDF״"
ACTIONS_LABEL = "פעולות"
DARK_MODE_LABEL = "מצב כהה"
SWITCH_LABEL = "תצוגה"
MAX_SWITCH_OPTIONS = 5


def switchable(
    options: Mapping[str, Component],
    title: str = "",
    subtitle: str = "",
    default: Optional[str] = None,
    col_span: Optional[int] = None,
) -> Component:
    """One card that holds several versions of a component, with a toggle between them.

    Use it for the same question at different cuts: daily / weekly / monthly, numbers /
    percentages, all users / new users. Every version is an ordinary component that was
    built (and aggregated in pandas) ahead of time; the toggle only decides which one is
    on screen, so nothing is calculated in the browser::

        section.add(switchable(
            {
                "יומי": line_chart(daily, "date", "users"),
                "שבועי": line_chart(weekly, "week", "users"),
            },
            title="משתמשים פעילים",
            subtitle="משתמשים ייחודיים שביצעו חיפוש.",
        ))

    The card's Excel and copy-as-image buttons act on the version on screen.

    Args:
        options: ``{label on the toggle: component}``, in display order (2 to 5 versions).
            Any chart or table works; KPI cards draw their own title and cannot be used.
        title, subtitle: Header of the card. The versions' own titles are not shown;
            when ``title`` is empty the first version's title and subtitle are used.
        default: Label of the version shown first (the first one when omitted).
        col_span: Width on the 12-column grid (the first version's width when omitted).

    Returns:
        A ``Component``. Call ``.explain(...)`` on it to add the info button.
    """
    if not isinstance(options, Mapping):
        raise TypeError('switchable: options must be a dictionary, e.g. {"יומי": chart_a, "שבועי": chart_b}.')
    if not 2 <= len(options) <= MAX_SWITCH_OPTIONS:
        raise ValueError(f"switchable: give 2 to {MAX_SWITCH_OPTIONS} options (got {len(options)}).")
    entries: List[Dict[str, Any]] = []
    terms: List[str] = []
    for label, component in options.items():
        if not isinstance(label, str) or not label.strip():
            raise ValueError("switchable: every option needs a non-empty text label.")
        if not isinstance(component, Component):
            raise TypeError(f"switchable: option {label!r} must be a Component, got {type(component).__name__}.")
        if component.kind == "switch" or not component.show_header:
            raise ValueError(f"switchable: option {label!r} is a '{component.kind}' component, which cannot be placed inside a toggle.")
        entry: Dict[str, Any] = {"label": label.strip(), "kind": component.kind, "data": component.data}
        if component.export:
            entry["export"] = component.export
        entries.append(entry)
        for term in [label.strip(), *component.search_terms]:
            if term is not None and term not in terms:
                terms.append(term)
    labels = [entry["label"] for entry in entries]
    if len(set(labels)) != len(labels):
        raise ValueError("switchable: option labels must be different from each other.")
    if default is not None and default not in labels:
        raise ValueError(f"switchable: default {default!r} is not one of the options {labels}.")
    first = next(iter(options.values()))
    wrapper = Component(
        kind="switch",
        title=title or first.title,
        subtitle=subtitle if title else (subtitle or first.subtitle),
        data={"options": entries, "selected": labels.index(default) if default is not None else 0, "label": SWITCH_LABEL},
        col_span=validate_col_span(first.col_span if col_span is None else col_span),
        search_terms=terms,
    )
    wrapper.info = next((component.info for component in options.values() if component.info), None)
    return wrapper


# --------------------------------------------------------------------------- #
# Takeaways
# --------------------------------------------------------------------------- #
def _normalise_takeaways(takeaways: Optional[Takeaways]) -> Dict[str, List[str]]:
    """Validate a takeaways mapping and return ``{key: [lines]}`` in display order."""
    if not takeaways:
        return {}
    if not isinstance(takeaways, Mapping):
        raise TypeError(
            "takeaways must be a dictionary, e.g. "
            '{"positive": "...", "attention": "...", "next_step": "..."}.'
        )
    unknown = [key for key in takeaways if key not in TAKEAWAY_TAGS]
    if unknown:
        raise ValueError(
            f"Unknown takeaway key(s) {unknown}. Allowed keys: {list(TAKEAWAY_TAGS)}."
        )
    result: Dict[str, List[str]] = {}
    for key in TAKEAWAY_TAGS:
        value = takeaways.get(key)
        if value is None:
            continue
        lines = [value] if isinstance(value, str) else list(value)
        lines = [str(line).strip() for line in lines if line is not None and str(line).strip()]
        if lines:
            result[key] = lines
    return result


def _render_takeaways(takeaways: Dict[str, List[str]], heading: str) -> str:
    if not takeaways:
        return ""
    rows = []
    for key, lines in takeaways.items():
        label, icon, variant = TAKEAWAY_TAGS[key]
        if len(lines) == 1:
            text = f'<div class="bi-takeaway__text">{escape(lines[0])}</div>'
        else:
            items = "".join(f"<li>{escape(line)}</li>" for line in lines)
            text = f'<ul class="bi-takeaway__text">{items}</ul>'
        rows.append(
            f'<div class="bi-takeaway bi-takeaway--{key}">'
            f'<span class="bi-badge bi-badge--{variant}">{_icon(icon)}{escape(label)}</span>{text}</div>'
        )
    return (
        '<article class="bi-card bi-takeaways" data-searchable>'
        f'<div class="bi-card__head"><h3 class="bi-card__title">{escape(heading)}</h3></div>'
        f'{"".join(rows)}</article>'
    )


def _check_anchor(anchor: Optional[str]) -> Optional[str]:
    if anchor is None:
        return None
    if not _ANCHOR_RE.match(anchor):
        raise ValueError(
            f"anchor {anchor!r} is not valid. Use English letters, digits, '-' or '_', "
            "starting with a letter (e.g. 'onboarding-funnel')."
        )
    return anchor


# --------------------------------------------------------------------------- #
# Section / Category
# --------------------------------------------------------------------------- #
class Section:
    """A titled group of components laid out on a 12-column grid."""

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        takeaways: Optional[Takeaways] = None,
        anchor: Optional[str] = None,
    ) -> None:
        self.title = title
        self.subtitle = subtitle
        self.takeaways = _normalise_takeaways(takeaways)
        self.anchor = _check_anchor(anchor)
        self.items: List[Tuple[Component, int]] = []

    def add(self, component: Component, col_span: Optional[int] = None) -> "Section":
        """Add a component. Components are displayed in the order they are added.

        Args:
            component: A ``Component`` returned by one of the chart functions.
            col_span: Width on the 12-column grid: 12 = full width, 6 = half,
                4 = a third, 3 = a quarter (one KPI card; four of them fill a row).
                Defaults to the component's own ``col_span``.

        Returns:
            The section itself, so calls can be chained.
        """
        if not isinstance(component, Component):
            raise TypeError(
                f"Section.add expects a Component (the result of a chart function), "
                f"got {type(component).__name__}."
            )
        span = validate_col_span(component.col_span if col_span is None else col_span)
        self.items.append((component, span))
        return self

    def set_takeaways(
        self,
        positive: TakeawayValue = None,
        attention: TakeawayValue = None,
        next_step: TakeawayValue = None,
    ) -> "Section":
        """Set the Key Takeaways card shown at the top of this section."""
        self.takeaways = _normalise_takeaways(
            {"positive": positive, "attention": attention, "next_step": next_step}
        )
        return self


class Category:
    """A main measurement area: one entry in the navigation menu (and one page)."""

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        icon: str = "chart",
        expanded: Optional[bool] = None,
        anchor: Optional[str] = None,
    ) -> None:
        if icon not in ICON_NAMES:
            raise ValueError(f"Unknown icon {icon!r}. Available icons: {list(ICON_NAMES)}.")
        self.title = title
        self.subtitle = subtitle
        self.icon = icon
        self.expanded = expanded
        self.anchor = _check_anchor(anchor)
        self.sections: List[Section] = []
        self.highlight: Optional[Dict[str, Any]] = None

    def set_highlight(
        self,
        label: str,
        value: Union[int, float, str, None],
        value_format: str = "auto",
        prefix: str = "",
        suffix: str = "",
    ) -> "Category":
        """Choose the one number that represents this category on the overview page.

        It is shown on the category's card on the overview page
        (``DashboardBuilder.add_overview``). Without an overview page it has no effect.
        Returns the category, so it can be chained::

            cat = dash.add_category("המרה", icon="funnel").set_highlight(
                "שיעור המרה", 14.2, value_format="percent")

        Args:
            label: What the number is (a short noun phrase, e.g. "שיעור המרה").
            value: The number. A string is shown as-is; ``None`` / ``NaN`` shows "—".
            value_format: ``"auto"`` (full number up to 9,999, abbreviated above: 10.4K),
                ``"number"``, ``"decimal"``, ``"decimal2"``, ``"percent"`` or ``"compact"``.
                Percent values are passed in percent units: ``14.2`` means 14.2%.
            prefix: Text before the number, e.g. ``"₪"``.
            suffix: Text after the number, e.g. ``" שנ׳"``.
        """
        if not isinstance(label, str) or not label.strip():
            raise ValueError("set_highlight: 'label' must be a non-empty string.")
        if value_format not in VALUE_FORMATS:
            raise ValueError(
                f"set_highlight: unknown value_format {value_format!r}. Use one of {list(VALUE_FORMATS)}."
            )
        if isinstance(value, bool):
            raise ValueError("set_highlight: 'value' must be a number or a string.")
        shown: Union[float, str, None]
        if isinstance(value, str):
            shown = value.strip() or None
            value_format = "text"
        else:
            shown = clean_number(value)
        self.highlight = {
            "label": label.strip(),
            "value": shown,
            "format": value_format,
            "prefix": str(prefix),
            "suffix": str(suffix),
        }
        return self

    def add_section(
        self,
        title: str,
        subtitle: str = "",
        takeaways: Optional[Takeaways] = None,
        anchor: Optional[str] = None,
    ) -> Section:
        """Add a section (a sub-heading in the navigation menu) and return it."""
        section = Section(title, subtitle=subtitle, takeaways=takeaways, anchor=anchor)
        self.sections.append(section)
        return section


# --------------------------------------------------------------------------- #
# Builder
# --------------------------------------------------------------------------- #
class DashboardBuilder:
    """Builds a single-file, offline, RTL HTML dashboard.

    Args:
        title: Dashboard name: shown as the wordmark at the top of the menu.
        subtitle: One sentence on what the dashboard measures.
        data_period: The period the data covers: a ``(start, end)`` pair of dates
            (shown as "1–30 בנובמבר 2026") or a ready-made string.
        category_mode: ``"pages"`` shows one category at a time (the menu switches
            between them, like separate pages inside the same file). ``"scroll"`` puts
            all categories on one long page.
        user_name: Name shown in the top bar under the greeting. ``None`` or empty
            shows "אנונימי".
        user_image: Optional picture for the user: a path to a local image file
            (png / jpg / gif / webp / svg). It is embedded into the HTML, so the
            dashboard stays a single offline file. Without it, initials are shown.
        search_mode: What the global search does with non-matching components:
            ``"dim"`` (fade them) or ``"hide"`` (remove them from view).
        nav_label: Small heading above the menu entries.
        sticky_sidebar: Keep the menu in view while the page scrolls (the default).
            ``False`` gives the design shell's menu, which scrolls away with the page.
            On a narrow screen, where the menu sits above the content, it never sticks.
        dark_mode: Offer the dark / light toggle in the top bar. The dark colours
            are defined in ``assets/dashboard.css`` (a set derived from the primary
            colour's ramp). ``False`` builds a light-only dashboard.
        dark_tokens: Optional overrides for single dark colours, e.g.
            ``{"--canvas": "#0e0f0f"}``. They are applied on top of the built-in set.
        theme: The theme a viewer sees first: ``"light"``, ``"dark"`` or ``"auto"``
            (follow the viewer's system setting). The viewer's own choice is
            remembered by the browser afterwards.
        palette: The dashboard's primary colour, one of ``layout.PALETTES``:
            ``"green"`` (the default, the design system's colour), ``"pink"``,
            ``"purple"``, ``"orange"``, ``"teal"`` or ``"blue"``. It colours the
            buttons, the menu marker, the highlighted KPI card, the first chart series,
            the heatmap and the scrollbars, in the light and in the dark theme.
            Status colours do not follow it: "good" stays green and "bad" stays red.
        pdf_button: Show an "export to PDF" button in the top bar. It opens the
            browser's print window with a layout made for paper (every category on its
            own pages, light colours, no menu or buttons), where the viewer picks
            "Save as PDF". Off by default. Inside an ``<iframe sandbox>`` the button
            needs the ``allow-modals`` permission (``embed.SANDBOX_WITH_PRINT``).
        actions_menu: Gather the top bar's actions (the dark / light switch and the
            PDF button, whichever of them the dashboard has) into one round button. A
            click on it makes the button grow into a small menu with those actions, so
            the top bar stays quiet. Off by default: each action is then its own button
            in the top bar. Without any action to hold, the button is not shown.
        animate: A short entrance animation when a card comes on screen: KPI numbers
            count up, bars grow and lines are drawn. It plays once per visit to a
            category page (returning to a category plays it again). ``False`` turns it
            off. It is also skipped for viewers whose system asks for reduced motion.
        backdrop: The background behind the dashboard's frame. ``"water"`` (the
            default) shows soft light ripples, like sunlight on the floor of a pool, in a
            greyed pastel of the palette's colour (a quieter version in the dark theme).
            It moves slowly, stands still for viewers whose system asks for reduced
            motion, and is never printed. It is drawn by ``assets/backdrop.js`` with
            the browser's WebGL, offline; where WebGL is missing the same colour shows
            without the ripples. ``"plain"`` keeps the flat grey background.
        show_generated_at: Show the "updated at" chip in the page header.
        generated_at: Override the timestamp (defaults to the time ``build`` runs).
        embed_font: Embed the Heebo font files from ``assets/fonts`` into the HTML
            (about 60 KB), so the typeface never depends on what is installed on the
            viewer's computer. With ``False``, or when the font files are missing, the
            page uses a Heebo font installed on the viewer's computer, if there is one.
    """

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        data_period: Union[str, Sequence[Any], None] = None,
        category_mode: str = "pages",
        user_name: Optional[str] = None,
        user_image: Union[str, Path, None] = None,
        search_mode: str = "dim",
        nav_label: str = "תפריט",
        sticky_sidebar: bool = True,
        dark_mode: bool = True,
        dark_tokens: Optional[Mapping[str, str]] = None,
        theme: str = "light",
        palette: str = "green",
        pdf_button: bool = False,
        actions_menu: bool = False,
        animate: bool = True,
        backdrop: str = "water",
        show_generated_at: bool = True,
        generated_at: Optional[_dt.datetime] = None,
        embed_font: bool = True,
    ) -> None:
        if theme not in ("light", "dark", "auto"):
            raise ValueError(f"theme must be 'light', 'dark' or 'auto' (got {theme!r}).")
        if palette not in PALETTES:
            raise ValueError(f"palette must be one of {', '.join(PALETTES)} (got {palette!r}).")
        if theme != "light" and not dark_mode:
            raise ValueError("theme='dark' / 'auto' cannot be combined with dark_mode=False.")
        if dark_tokens and not dark_mode:
            raise ValueError("dark_tokens cannot be combined with dark_mode=False.")
        if backdrop not in BACKDROPS:
            raise ValueError(f"backdrop must be one of {', '.join(BACKDROPS)} (got {backdrop!r}).")
        if search_mode not in ("dim", "hide"):
            raise ValueError(f"search_mode must be 'dim' or 'hide' (got {search_mode!r}).")
        if category_mode not in ("pages", "scroll"):
            raise ValueError(f"category_mode must be 'pages' or 'scroll' (got {category_mode!r}).")
        self.title = title
        self.subtitle = subtitle
        self.data_period = data_period
        self.category_mode = category_mode
        self.user_name = user_name.strip() if isinstance(user_name, str) else ""
        self.user_image = _image_data_uri(user_image)
        self.search_mode = search_mode
        self.nav_label = nav_label
        self.sticky_sidebar = sticky_sidebar
        self.dark_mode = bool(dark_mode)
        self.dark_tokens = _check_tokens(dark_tokens)
        self.theme = theme
        self.palette = palette
        self.pdf_button = bool(pdf_button)
        self.actions_menu = bool(actions_menu)
        self.animate = bool(animate)
        self.backdrop = backdrop
        self.show_generated_at = show_generated_at
        self.generated_at = generated_at
        self.embed_font = embed_font
        self.takeaways: Dict[str, List[str]] = {}
        self.categories: List[Category] = []
        self._overview: Optional[Category] = None
        self._overview_links: Dict[str, Any] = {}

    # ------------------------------------------------------------- content
    def set_takeaways(
        self,
        positive: TakeawayValue = None,
        attention: TakeawayValue = None,
        next_step: TakeawayValue = None,
    ) -> "DashboardBuilder":
        """Set the dashboard-level Executive Summary (shown on the first page).

        Each argument is a string, or a list of strings for several bullet points.
        """
        self.takeaways = _normalise_takeaways(
            {"positive": positive, "attention": attention, "next_step": next_step}
        )
        return self

    def add_category(
        self,
        title: str,
        subtitle: str = "",
        icon: str = "chart",
        expanded: Optional[bool] = None,
        anchor: Optional[str] = None,
    ) -> Category:
        """Add a measurement category (a menu entry and its page) and return it.

        Args:
            title: Category name as shown in the menu and as the page title.
            subtitle: One sentence under the page title.
            icon: Menu icon, one of ``layout.ICON_NAMES``.
            expanded: ``True`` makes the menu entry start with its sections listed
                under it (as if it was clicked). By default every entry starts closed:
                hovering shows the sections, a click keeps them open.
            anchor: Optional stable id for links (English letters, digits, ``-``).
        """
        category = Category(title, subtitle=subtitle, icon=icon, expanded=expanded, anchor=anchor)
        self.categories.append(category)
        return category

    def add_overview(
        self,
        title: str = OVERVIEW_TITLE,
        subtitle: str = "",
        icon: str = "home",
        links_title: str = OVERVIEW_LINKS_TITLE,
        links_subtitle: str = OVERVIEW_LINKS_SUBTITLE,
        links_col_span: Optional[int] = None,
        anchor: Optional[str] = None,
    ) -> Category:
        """Add an overview page: the page the dashboard opens on. Optional.

        It is always the first entry in the menu, wherever this is called. It shows:

        1. The executive summary (``set_takeaways``), as on any first page.
        2. The sections and cards you add to it, exactly as with a category
           (``add_section`` and ``add``): usually a row of the main KPI cards.
        3. One card per category, added automatically as the last section. A click on a
           card opens its category. The card shows the category's icon, title,
           subtitle and section names, and the number chosen with
           ``Category.set_highlight`` if there is one.

        Args:
            title: Name of the page in the menu and as the page title.
            subtitle: One sentence under the page title.
            icon: Menu icon, one of ``layout.ICON_NAMES``.
            links_title: Heading of the section that holds the category cards.
            links_subtitle: One sentence under that heading.
            links_col_span: Width of each category card on the 12-column grid. By
                default it is chosen by the number of categories, so the rows come out
                full (two cards: 6 each, three: 4 each, four: 3 each).
            anchor: Optional stable id for links (English letters, digits, ``-``).

        Returns:
            The overview page. It is a ``Category``: add sections and cards to it.
        """
        if self._overview is not None:
            raise ValueError("add_overview: the dashboard already has an overview page.")
        if not isinstance(links_title, str) or not links_title.strip():
            raise ValueError("add_overview: 'links_title' must be a non-empty string.")
        span = None if links_col_span is None else validate_col_span(links_col_span)
        overview = Category(title, subtitle=subtitle, icon=icon, anchor=anchor)
        self.categories.insert(0, overview)
        self._overview = overview
        self._overview_links = {
            "title": links_title.strip(),
            "subtitle": links_subtitle,
            "col_span": span,
        }
        return overview

    # --------------------------------------------------------------- build
    def build(self) -> str:
        """Return the complete dashboard as one HTML string."""
        ids = _IdAllocator()
        payload: Dict[str, Any] = {
            "meta": {"title": self.title, "greetings": GREETINGS},
            "components": {},
        }
        pages_mode = self.category_mode == "pages"
        summary = _render_takeaways(self.takeaways, "תקציר מנהלים")
        meta = self._render_meta()

        nav_html: List[str] = []
        pages_html: List[str] = []
        # Category ids first: the overview page links to the categories that follow it.
        cat_ids = [ids.take("cat", category.anchor) for category in self.categories]
        for index, category in enumerate(self.categories):
            cat_id = cat_ids[index]
            is_first = index == 0
            is_open = bool(category.expanded)
            nav_items: List[str] = []
            sections_html: List[str] = []
            sections = list(category.sections)
            if category is self._overview:
                links = self._overview_links_section(cat_ids)
                if links is not None:
                    sections.append(links)
            for section in sections:
                sec_id = ids.take("sec", section.anchor)
                nav_items.append(
                    '<li class="bi-nav__subrow">'
                    f'<a class="bi-nav__subitem" href="#{sec_id}" data-target="{sec_id}">'
                    f'<span class="bi-nav__sublabel">{escape(section.title)}</span>'
                    '<span class="bi-badge bi-nav__count"></span></a></li>'
                )
                sections_html.append(self._render_section(section, sec_id, ids, payload))
            nav_html.append(
                self._render_nav_group(category, cat_id, is_open, pages_mode and is_first, nav_items)
            )

            subtitle = (
                f'<p class="bi-page-head__sub">{escape(category.subtitle)}</p>' if category.subtitle else ""
            )
            if pages_mode:
                # Every category is a page with its own page header (one <h1> visible at a time).
                head = (
                    '<div class="bi-page-head" data-searchable>'
                    f'<div><h1 class="bi-page-head__title">{escape(category.title)}</h1>{subtitle}</div>'
                    f"{meta}</div>"
                )
                extra = summary if is_first else ""
            else:
                head = (
                    '<div class="bi-page-head bi-page-head--category" data-searchable>'
                    f'<div><h2 class="bi-page-head__title">{escape(category.title)}</h2>{subtitle}</div></div>'
                )
                extra = ""
            pages_html.append(
                f'<div class="bi-page{" is-current" if is_first else ""}" id="{cat_id}">'
                f'{head}{extra}{"".join(sections_html)}</div>'
            )

        if pages_mode:
            # The dashboard's name is in the menu, which is not printed: paper gets its own line.
            well = f'<p class="bi-print-head" aria-hidden="true">{escape(self.title)}</p>' + "".join(pages_html)
        else:
            subtitle = f'<p class="bi-page-head__sub">{escape(self.subtitle)}</p>' if self.subtitle else ""
            well = (
                '<div class="bi-page-head">'
                f'<div><h1 class="bi-page-head__title">{escape(self.title)}</h1>{subtitle}</div>{meta}</div>'
                f'{summary}{"".join(pages_html)}'
            )
        if not self.categories:
            well += empty_state_html("עדיין לא הוגדרו קטגוריות בדשבורד.")

        css = "\n".join(_read_asset(name) for name in CSS_FILES if (ASSETS_DIR / name).exists())
        if self.dark_tokens:
            declarations = "".join(f"{name}:{value};" for name, value in self.dark_tokens.items())
            # [data-palette] is always on <html>; naming it here lets these overrides win
            # over the dark set of whichever palette is in use.
            css += f'\n:root[data-palette][data-theme="dark"]{{{declarations}}}\n'
        scripts = "\n".join(
            f"<script>\n{_read_asset(name)}\n</script>"
            for name in JS_FILES
            if (ASSETS_DIR / name).exists()
        )
        return _PAGE_TEMPLATE.format(
            title=escape(self.title),
            theme=self.theme if self.dark_mode else "light",
            palette=self.palette,
            search_mode=self.search_mode,
            category_mode=self.category_mode,
            animate="on" if self.animate else "off",
            backdrop=self.backdrop,
            css=css,
            font_css=_font_face_css() if self.embed_font else "",
            sidebar=self._render_sidebar(nav_html, show_description=pages_mode),
            topbar=self._render_topbar(),
            well=well,
            data=json_for_html(payload),
            scripts=scripts,
            theme_boot=_theme_boot_js(self.dark_mode),
            portal_meta=json_for_html(self._portal_meta()),
        )

    def _portal_meta(self) -> Dict[str, Any]:
        """A short description of the dashboard, read by ``portal.py`` to list it.

        It sits in ``<head>`` so the portal finds it without reading the whole file. The
        ``layout`` list is the first page's cards (kind and width), from which the portal
        draws a small sketch of the dashboard.
        """
        stamp = self.generated_at or _dt.datetime.now()
        sketch: List[List[Any]] = []
        for category in self.categories:
            for section in category.sections:
                sketch.extend([component.kind, span] for component, span in section.items)
            if category is self._overview and self.categories[1:]:
                sketch.extend(["category_link", _links_span(len(self.categories) - 1)]
                              for _ in self.categories[1:])
            if sketch:
                break
        return {
            "version": 1,
            "title": self.title,
            "subtitle": self.subtitle,
            "period": format_period(self.data_period),
            "palette": self.palette,
            "generated_at": stamp.isoformat(timespec="minutes"),
            "categories": [
                {"title": c.title, "icon": c.icon} for c in self.categories if c is not self._overview
            ],
            "layout": sketch[:12],
        }

    def save(self, path: Union[str, Path]) -> Path:
        """Build the dashboard and write it to ``path`` (UTF-8). Returns the path."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.build(), encoding="utf-8")
        return out

    # ------------------------------------------------------------ rendering
    def _overview_links_section(self, cat_ids: List[str]) -> Optional[Section]:
        """The overview page's last section: one card per category (``None`` without categories)."""
        targets = [
            (category, cat_id)
            for category, cat_id in zip(self.categories, cat_ids)
            if category is not self._overview
        ]
        if not targets:
            return None
        settings = self._overview_links
        span = settings["col_span"] or _links_span(len(targets))
        section = Section(settings["title"], subtitle=settings["subtitle"])
        for category, cat_id in targets:
            section.add(_category_link(category, cat_id, span))
        return section

    def _render_sidebar(self, nav_groups: List[str], show_description: bool) -> str:
        sticky = " bi-sidebar--sticky" if self.sticky_sidebar else ""
        description = (
            f'<p class="bi-sidebar__desc">{escape(self.subtitle)}</p>'
            if show_description and self.subtitle
            else ""
        )
        return (
            f'<aside class="bi-sidebar{sticky}" id="sidebar" aria-label="ניווט ראשי">'
            f'<div class="bi-wordmark"><bdi>{escape(self.title)}</bdi></div>{description}'
            f'<p class="bi-nav__section">{escape(self.nav_label)}</p>'
            f'<nav class="bi-nav">{"".join(nav_groups)}</nav>'
            '<p class="bi-nav__empty">לא נמצאו תוצאות לחיפוש.</p>'
            "</aside>"
        )

    @staticmethod
    def _render_nav_group(
        category: Category, cat_id: str, is_open: bool, is_current: bool, items: List[str]
    ) -> str:
        """One menu entry: the category row, and its list of sections.

        The category name is a link to the category's page. A category with sections
        also has a small arrow button: it opens and closes the list of sections under
        the category. Hovering the category shows the same list in a small panel beside
        the menu. A click on the name opens the page and the list together.
        """
        list_id = f"nav-{cat_id}"
        current = ' aria-current="page"' if is_current else ""
        label = f'<span class="bi-nav__label">{escape(category.title)}</span>'
        if not items:
            return (
                f'<div class="bi-nav__group" data-cat="{cat_id}">'
                f'<a class="bi-nav__item" href="#{cat_id}" data-target="{cat_id}"{current} '
                f'title="{escape(category.title)}">{_icon(category.icon)}{label}</a></div>'
            )
        return (
            f'<div class="bi-nav__group{" is-pinned" if is_open else ""}" data-cat="{cat_id}">'
            f'<a class="bi-nav__item bi-nav__item--parent" href="#{cat_id}" data-target="{cat_id}"{current} '
            f'title="{escape(category.title)}">{_icon(category.icon)}{label}</a>'
            f'<button class="bi-nav__chev" type="button" aria-expanded="{"true" if is_open else "false"}" '
            f'aria-controls="{list_id}" aria-label="הסעיפים של {escape(category.title)}">'
            f'{_icon("chevron-left", "bi-ico--sm")}</button>'
            f'<ul class="bi-nav__sub" id="{list_id}" aria-label="{escape(category.title)}">'
            f'{"".join(items)}</ul></div>'
        )

    def _render_actions_menu(self) -> str:
        """The top bar's actions as one button that grows into a menu (``actions_menu=True``).

        The round button and the menu are one surface: closed, it is clipped to the
        button; open, it grows to the size of the menu (dashboard.css, core.js). The items
        keep the ids of the stand-alone buttons, so the same code serves both.
        """
        items: List[str] = []
        if self.dark_mode:
            items.append(
                '<button class="bi-actions__item" id="theme-toggle" type="button" role="menuitemcheckbox" '
                f'aria-checked="false" tabindex="-1">{_icon("moon")}'
                f'<span class="bi-actions__label">{DARK_MODE_LABEL}</span>'
                '<span class="bi-actions__switch" aria-hidden="true"></span></button>'
            )
        if self.pdf_button:
            items.append(
                '<button class="bi-actions__item" id="pdf-export" type="button" role="menuitem" '
                f'tabindex="-1" title="{PDF_HINT}">{_icon("file-down")}'
                f'<span class="bi-actions__label">{PDF_LABEL}</span></button>'
            )
        if not items:
            return ""
        return (
            '<div class="bi-actions" id="actions"><div class="bi-actions__surface"><div class="bi-actions__inner">'
            '<div class="bi-actions__head">'
            f'<span class="bi-actions__title" id="actions-title" aria-hidden="true">{ACTIONS_LABEL}</span>'
            '<button class="bi-actions__toggle" id="actions-toggle" type="button" aria-haspopup="menu" '
            f'aria-expanded="false" aria-controls="actions-menu" aria-label="{ACTIONS_LABEL}" title="{ACTIONS_LABEL}">'
            f'{_icon("more", "bi-actions__ico bi-actions__ico--more")}{_icon("x", "bi-actions__ico bi-actions__ico--close")}'
            "</button></div>"
            f'<div class="bi-actions__menu" id="actions-menu" role="menu" aria-label="{ACTIONS_LABEL}">'
            f'{"".join(items)}</div>'
            "</div></div></div>"
        )

    def _render_topbar(self) -> str:
        if self.actions_menu:
            return self._topbar_html(self._render_actions_menu())
        theme_toggle = ""
        if self.dark_mode:
            # A two-option pill: sun = light, moon = dark. The option in use is highlighted.
            theme_toggle = (
                '<button class="bi-theme-switch" id="theme-toggle" type="button" role="switch" '
                'aria-checked="false" aria-label="מצב כהה" title="מעבר למצב כהה">'
                f'<span class="bi-theme-switch__opt bi-theme-switch__opt--light">{_icon("sun")}</span>'
                f'<span class="bi-theme-switch__opt bi-theme-switch__opt--dark">{_icon("moon")}</span>'
                "</button>"
            )
        pdf_button = ""
        if self.pdf_button:
            pdf_button = (
                f'<button class="bi-pdf-btn" id="pdf-export" type="button" aria-label="{PDF_LABEL}" '
                f'title="{PDF_HINT}">{_icon("file-down")}<span dir="ltr">PDF</span></button>'
            )
        return self._topbar_html(pdf_button + theme_toggle)

    def _topbar_html(self, actions: str) -> str:
        return (
            '<header class="bi-topbar">'
            '<label class="bi-search">'
            f'{_icon("search")}<span class="bi-sr">חיפוש</span>'
            '<input type="search" id="global-search" autocomplete="off" placeholder="חיפוש מדדים, גרפים וטבלאות">'
            '<span class="bi-search__count" id="search-count" aria-live="polite"></span>'
            '<button class="bi-search__clear" id="search-clear" type="button" aria-label="ניקוי החיפוש">'
            f'{_icon("x", "bi-ico--sm")}</button>'
            '<span class="bi-kbd" dir="ltr">/</span>'
            "</label>"
            f'<div class="bi-topbar__actions">{actions}{self._render_user()}</div>'
            "</header>"
        )

    def _render_user(self) -> str:
        """User chip: picture or initials, the greeting, and the user name."""
        name = self.user_name or ANONYMOUS_USER
        if self.user_image:
            avatar = f'<img src="{escape(self.user_image)}" alt="">'
        elif self.user_name:
            avatar = escape(_initials(self.user_name))
        else:
            avatar = _icon("user")
        return (
            '<div class="bi-user">'
            f'<span class="bi-avatar" id="user-avatar" aria-hidden="true">{avatar}</span>'
            '<span class="bi-user__text">'
            # The greeting is filled in by the browser according to the viewer's local time.
            '<span class="bi-user__meta" id="user-greeting">שלום</span>'
            f'<span class="bi-user__name" id="user-name" title="{escape(name)}">{escape(name)}</span>'
            "</span></div>"
        )

    def _render_meta(self) -> str:
        """Two quiet pills at the end of the page header: data period and last update.

        Each pill is an icon, a muted label and the value in ink, on a white pill like
        the search field's. They are plain text, not buttons.
        """
        chips: List[str] = []

        def chip(icon: str, label: str, value_html: str) -> str:
            return (
                f'<span class="bi-meta">{_icon(icon)}<span class="bi-meta__label">{escape(label)}</span>'
                f'<span class="bi-meta__value">{value_html}</span></span>'
            )

        period = format_period(self.data_period)
        if period:
            chips.append(chip("calendar", "תקופת הנתונים", escape(period)))
        if self.show_generated_at:
            stamp = self.generated_at or _dt.datetime.now()
            chips.append(chip(
                "clock", "עודכן",
                f'{escape(format_date_long(stamp))}, <bdi>{stamp.strftime("%H:%M")}</bdi>',
            ))
        return f'<div class="bi-page-head__meta">{"".join(chips)}</div>' if chips else ""

    @staticmethod
    def _render_section(section: Section, sec_id: str, ids: "_IdAllocator", payload: Dict[str, Any]) -> str:
        cards: List[str] = []
        # KPI cards with a target are taller at the bottom; in a section that has some, the
        # other KPI cards leave the same room, so the big numbers stay on one line.
        kpi_targets = any(c.kind == "kpi" and c.data and c.data.get("target") for c, _ in section.items)
        for component, span in section.items:
            cmp_id = ids.take("cmp", None)
            if component.data is not None:
                spec: Dict[str, Any] = {
                    "kind": component.kind,
                    "title": component.title,
                    "subtitle": component.subtitle,
                    "data": component.data,
                }
                if component.export:
                    spec["export"] = component.export
                payload["components"][cmp_id] = spec
            level = kpi_targets and component.kind == "kpi" and not (component.data or {}).get("target")
            cards.append(_render_card(component, cmp_id, span, "bi-stat--no-target" if level else ""))
        subtitle = f'<p class="bi-section__sub">{escape(section.subtitle)}</p>' if section.subtitle else ""
        grid = f'<div class="bi-grid">{"".join(cards)}</div>' if cards else ""
        return (
            f'<section class="bi-section" id="{sec_id}">'
            '<header class="bi-section__head" data-searchable>'
            f'<h2 class="bi-section__title">{escape(section.title)}</h2>{subtitle}</header>'
            f'{_render_takeaways(section.takeaways, "עיקרי הדברים")}{grid}</section>'
        )


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
class _IdAllocator:
    """Hands out deterministic anchor ids (``cat-1``, ``sec-3``, ``cmp-12``).

    Ids are counters rather than slugs of the Hebrew titles, so they are always valid
    and never collide. A custom ``anchor`` is used as-is and must be unique.
    """

    def __init__(self) -> None:
        self._counters: Dict[str, int] = {}
        self._used: set = set()

    def take(self, prefix: str, custom: Optional[str]) -> str:
        if custom is not None:
            if custom in self._used:
                raise ValueError(f"anchor {custom!r} is used more than once; anchors must be unique.")
            self._used.add(custom)
            return custom
        while True:
            self._counters[prefix] = self._counters.get(prefix, 0) + 1
            candidate = f"{prefix}-{self._counters[prefix]}"
            if candidate not in self._used:
                self._used.add(candidate)
                return candidate


def _initials(name: str) -> str:
    """First letters of the first two words of a name (works for Hebrew and English)."""
    return "".join(word[0] for word in name.split()[:2])


def _image_data_uri(image: Union[str, Path, None]) -> str:
    """Turn a local image file into an embedded ``data:`` URI (empty string for no image)."""
    if image is None or image == "":
        return ""
    if isinstance(image, str) and image.startswith("data:image/"):
        return image
    if isinstance(image, str) and re.match(r"^(?:https?:)?//", image):
        raise ValueError("user_image must be a local file: the dashboard cannot load images from the network.")
    path = Path(image)
    mime = _IMAGE_MIME.get(path.suffix.lower())
    if mime is None:
        raise ValueError(
            f"user_image: unsupported file type {path.suffix!r}. Supported: {sorted(_IMAGE_MIME)}."
        )
    if not path.exists():
        raise FileNotFoundError(f"user_image: file not found: {path}")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _check_tokens(tokens: Optional[Mapping[str, str]]) -> Dict[str, str]:
    """Validate a ``{"--token": "value"}`` mapping before it is written into the CSS."""
    if not tokens:
        return {}
    checked: Dict[str, str] = {}
    for name, value in tokens.items():
        if not _TOKEN_NAME_RE.match(str(name)) or not _TOKEN_VALUE_RE.match(str(value)):
            raise ValueError(
                f"dark_tokens: {name!r}: {value!r} is not a valid CSS token. "
                'Expected e.g. {"--surface": "#1b1c1c"}.'
            )
        checked[str(name)] = str(value).strip()
    return checked


def _span_medium(span: int) -> int:
    """Width at 1180px and below, where the shell's four columns become two."""
    return 6 if span <= 6 else 12


def _links_span(count: int) -> int:
    """Width of a category card on the overview page, so that the rows come out full."""
    if count <= 2:
        return 6
    if count % 3 == 0 or count == 5:
        return 4
    return 3


def _category_link(category: Category, cat_id: str, col_span: int) -> Component:
    """A category's card on the overview page: the whole card is one link to the category."""
    title = escape(category.title)
    parts = [
        '<div class="bi-catcard__top">'
        f'<span class="bi-catcard__icon">{_icon(category.icon)}</span>'
        f'<span class="bi-icon-btn bi-icon-btn--md bi-catcard__go" aria-hidden="true">{_icon("arrow-left", "bi-ico--sm")}</span>'
        "</div>",
        # The link is stretched over the whole card (dashboard.css), so its name is the title alone.
        f'<h3 class="bi-catcard__title"><a class="bi-catcard__link" href="#{cat_id}" data-target="{cat_id}">'
        f"{title}</a></h3>",
    ]
    if category.subtitle:
        parts.append(f'<p class="bi-catcard__sub">{escape(category.subtitle)}</p>')
    data: Optional[Dict[str, Any]] = None
    if category.highlight:
        highlight = category.highlight
        # The number is formatted in the browser by the same formatter as the KPI cards.
        parts.append(
            '<p class="bi-catcard__metric"><bdi class="bi-catcard__value"></bdi>'
            f'<span class="bi-catcard__label">{escape(highlight["label"])}</span></p>'
        )
        data = {"highlight": {key: highlight[key] for key in ("value", "format", "prefix", "suffix")}}
    names = [section.title for section in category.sections if section.title]
    if names:
        listing = escape(" · ".join(names))
        parts.append(f'<p class="bi-catcard__sections" title="{listing}">{listing}</p>')
    # The search skips these cards: they repeat titles that the pages themselves hold.
    body = f'<div class="bi-catcard__inner" data-no-search>{"".join(parts)}</div>'
    return Component(
        kind="category_link",
        title=category.title,
        data=data,
        col_span=col_span,
        html=body,
        card_class="bi-catcard",
        show_header=False,
    )


def _render_info(info: Optional[Mapping[str, Any]], cmp_id: str) -> Tuple[str, str]:
    """The info button and the hidden note it opens, for ``Component.explain``."""
    if not info or not info.get("definition"):
        return "", ""
    button = (
        # No title attribute: the browser's own tooltip would sit on top of the note.
        f'<button class="bi-card-action bi-card-info" type="button" '
        f'aria-label="{INFO_LABEL}" aria-expanded="false" data-info="{cmp_id}-info">{_icon("info")}</button>'
    )
    parts = [f'<p class="bi-info__title">{INFO_LABEL}</p><p class="bi-info__text">{escape(info["definition"])}</p>']
    if info.get("source"):
        parts.append(
            f'<p class="bi-info__label">{INFO_SOURCE_LABEL}</p><p class="bi-info__text">{escape(info["source"])}</p>'
        )
    if info.get("notes"):
        items = "".join(f"<li>{escape(note)}</li>" for note in info["notes"])
        parts.append(f'<p class="bi-info__label">{INFO_NOTES_LABEL}</p><ul class="bi-info__notes">{items}</ul>')
    # Kept in the page (hidden) and shown by core.js in one shared pop-over.
    note = f'<div class="bi-info" id="{cmp_id}-info" hidden data-no-search>{"".join(parts)}</div>'
    return button, note


def _render_card(component: Component, cmp_id: str, span: int, layout_class: str = "") -> str:
    info_button, info_note = _render_info(component.info, cmp_id)
    header = ""
    corner = ""
    if component.show_header and (component.title or component.subtitle):
        subtitle = f'<p class="bi-card__sub">{escape(component.subtitle)}</p>' if component.subtitle else ""
        header = (
            '<div class="bi-card__head">'
            f'<div><h3 class="bi-card__title">{escape(component.title)}</h3>{subtitle}</div>'
            f'<div class="bi-card__actions">{info_button}</div></div>'
        )
    elif info_button:
        # No header to sit in (a KPI card draws its own): the button takes the card's corner.
        corner = f'<div class="bi-card__actions bi-card__actions--corner">{info_button}</div>'
    search = " ".join(str(term) for term in component.search_terms if term is not None)
    search_attr = f' data-search="{escape(search)}"' if search else ""
    extra_class = f" {escape(component.card_class)}" if component.card_class else ""
    if corner:
        extra_class += " bi-card--corner"
    if layout_class:
        extra_class += f" {layout_class}"
    return (
        f'<article class="bi-card{extra_class}" id="{cmp_id}" data-kind="{escape(component.kind)}" '
        f'data-searchable{search_attr} style="--span:{span};--span-md:{_span_medium(span)}">'
        f'{header}{corner}<div class="bi-card__body" data-component="{cmp_id}">{component.html}</div>{info_note}</article>'
    )


def _font_face_css() -> str:
    """``@font-face`` rules with the bundled font files embedded as base64 data.

    Returns an empty string when the files are not there: the page then falls back to
    a font installed on the viewer's computer.
    """
    rules: List[str] = []
    for file_name, unicode_range in FONT_FILES:
        path = FONT_DIR / file_name
        if not path.is_file():
            continue
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        rules.append(
            f'@font-face{{font-family:"{FONT_FAMILY}";font-style:normal;font-weight:100 900;'
            f'font-display:block;src:url(data:font/woff2;base64,{encoded}) format("woff2");'
            f"unicode-range:{unicode_range}}}"
        )
    return "".join(rules)


_FORBIDDEN_IN_ASSETS = (
    (re.compile(r"</script", re.IGNORECASE), "a closing </script tag"),
    (re.compile(r"@import|url\(\s*['\"]?(?:https?:)?//", re.IGNORECASE), "an external stylesheet or URL"),
    (re.compile(r"\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon|importScripts)\b"), "a network call"),
)


def _read_asset(name: str) -> str:
    """Read a CSS/JS asset and make sure it keeps the dashboard fully offline."""
    path = ASSETS_DIR / name
    if not path.exists():
        raise FileNotFoundError(
            f"Missing asset file: {path}. The 'assets' folder must sit next to layout.py."
        )
    text = path.read_text(encoding="utf-8")
    for pattern, description in _FORBIDDEN_IN_ASSETS:
        if pattern.search(text):
            raise ValueError(f"assets/{name} contains {description}, which is not allowed offline.")
    return text


def _theme_boot_js(has_dark: bool) -> str:
    """Tiny script for <head>: marks JS as available and sets the theme before first paint."""
    if not has_dark:
        return "document.documentElement.classList.add('js');"
    return (
        "(function(){var r=document.documentElement,t=null;r.classList.add('js');"
        "try{t=localStorage.getItem('dash-theme')}catch(e){}"
        "if(t!=='dark'&&t!=='light'){t=r.getAttribute('data-theme');"
        "if(t==='auto'){t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}}"
        "r.setAttribute('data-theme',t)})();"
    )


_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="he" dir="rtl" data-theme="{theme}" data-palette="{palette}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<script type="application/json" id="bi-portal-meta">{portal_meta}</script>
<script>{theme_boot}</script>
<style id="bi-font">{font_css}</style>
<style>
{css}
</style>
</head>
<body data-search-mode="{search_mode}" data-category-mode="{category_mode}" data-animate="{animate}" data-backdrop="{backdrop}">
<div class="bi-app bi-root" dir="rtl" lang="he">
<a class="bi-skip" href="#main">דילוג לתוכן</a>
<div class="bi-frame">
{sidebar}
<div class="bi-main">
{topbar}
<main class="bi-well" id="main">
{well}
</main>
</div>
</div>
</div>
<script type="application/json" id="dashboard-data">{data}</script>
{scripts}
</body>
</html>
"""
