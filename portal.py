"""Portal: one home page that lists every dashboard in a folder.

Dashboards are single ``.html`` files, so sharing them needs no web platform: put them
in a shared network folder (``\\\\server\\BI\\``), and give people one link, the portal.
``build_portal`` scans the folder and writes ``index.html`` next to the dashboards:

* a card per dashboard, with a small sketch of its first page drawn in its own colour,
  its subtitle, data period, topic and the time it was last built;
* a search box (``/`` focuses it), topic filters and sorting;
* "new" and "not updated for a while" badges, worked out on the viewer's clock;
* pins and "recently opened", kept in the viewer's browser;
* the same look, palettes and dark mode as the dashboards.

Like a dashboard, the portal is ONE offline file: no server, no network, no external
fonts. Its links are relative, so the folder can later move to an internal web server
(IIS / nginx) as it is.

Folder layout (the first level of sub-folders are the topics)::

    BI/
      index.html            <- the portal (written by build_portal)
      portal.json           <- optional: owner, audience, topic per dashboard
      חיפוש/
        smart_search.html
      הודעות/
        messages_v2.html
      onboarding.html       <- no sub-folder: topic "כללי"

Usage::

    python portal.py "\\\\server\\BI" --title "דשבורדי מוצר" --palette green

or from Python::

    from portal import build_portal
    build_portal("//server/BI", title="דשבורדי מוצר")

``portal.json`` (optional, next to index.html) adds what a file cannot tell::

    {
      "topics": ["חיפוש", "הודעות"],                      # display order of the topics
      "dashboards": {
        "חיפוש/smart_search.html": {
          "owner": "דנה לוי",
          "audience": ["PM", "רמ\\"ד"],
          "topic": "חיפוש",                               # overrides the folder name
          "description": "...",                           # overrides the subtitle
          "hidden": false                                 # true: leave it out of the portal
        }
      }
    }

Dashboards built with this framework carry their title, subtitle, period, palette, build
time and page list (``layout.DashboardBuilder`` writes them into ``<head>``). Any other
``.html`` file in the folder is listed too, with its ``<title>`` and file date.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from random import Random
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union
from urllib.parse import quote

from layout import (
    ASSETS_DIR,
    PALETTES,
    _font_face_css,
    _icon,
    _read_asset,
    _theme_boot_js,
)
from utils import escape, format_date_long, json_for_html

__all__ = ["PortalBuilder", "DashboardEntry", "read_dashboard", "build_portal", "DEFAULT_TOPIC"]

#: Topic of a dashboard that sits directly in the portal's folder, with no topic set.
DEFAULT_TOPIC = "כללי"
#: Written into the portal page, so a later scan of the same folder skips it.
GENERATOR = "bi-dashboard-portal"
CONFIG_FILE = "portal.json"

_META_RE = re.compile(
    r'<script type="application/json" id="bi-portal-meta">(.*?)</script>', re.DOTALL
)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.DOTALL | re.IGNORECASE)
_GENERATOR_RE = re.compile(r'<meta name="generator" content="' + GENERATOR + '"')

PathLike = Union[str, Path]


@dataclass
class DashboardEntry:
    """One dashboard on the portal.

    Attributes:
        path: The dashboard's ``.html`` file.
        title: Name on the card.
        subtitle: One or two sentences under the name.
        topic: The group the card is shown in.
        period: The data period, as text ("1–30 בנובמבר 2026").
        palette: The dashboard's primary colour (``layout.PALETTES``); colours its sketch.
        updated: When the dashboard was last built (or the file's date).
        pages: Names of the dashboard's category pages.
        layout: The first page's cards as ``[kind, col_span]`` pairs, for the sketch.
        owner: Who to ask about the dashboard.
        audience: Who it is for (e.g. ``["PM", "רמ\\"ד"]``).
        framework: ``True`` for a dashboard built with this framework.
    """

    path: Path
    title: str
    subtitle: str = ""
    topic: str = DEFAULT_TOPIC
    period: str = ""
    palette: str = "green"
    updated: Optional[_dt.datetime] = None
    pages: List[str] = field(default_factory=list)
    layout: List[Tuple[str, int]] = field(default_factory=list)
    owner: str = ""
    audience: List[str] = field(default_factory=list)
    framework: bool = True


def read_dashboard(path: PathLike) -> DashboardEntry:
    """Read what the portal shows about one ``.html`` file.

    Raises:
        FileNotFoundError: The file does not exist.
    """
    file = Path(path)
    text = file.read_text(encoding="utf-8", errors="replace")
    mtime = _dt.datetime.fromtimestamp(file.stat().st_mtime).replace(second=0, microsecond=0)
    match = _META_RE.search(text)
    meta: Dict[str, Any] = {}
    if match:
        try:
            meta = json.loads(match.group(1))
        except ValueError:
            meta = {}
    if not meta:
        title_match = _TITLE_RE.search(text)
        title = _unescape(title_match.group(1).strip()) if title_match else ""
        return DashboardEntry(path=file, title=title or file.stem, updated=mtime, framework=False)
    updated = _parse_time(meta.get("generated_at")) or mtime
    palette = meta.get("palette") if meta.get("palette") in PALETTES else "green"
    layout: List[Tuple[str, int]] = []
    for item in meta.get("layout") or []:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            try:
                layout.append((str(item[0]), max(1, min(12, int(item[1])))))
            except (TypeError, ValueError):
                continue
    return DashboardEntry(
        path=file,
        title=str(meta.get("title") or file.stem),
        subtitle=str(meta.get("subtitle") or ""),
        period=str(meta.get("period") or ""),
        palette=palette,
        updated=updated,
        pages=[str(c.get("title", "")) for c in meta.get("categories") or [] if isinstance(c, dict)],
        layout=layout,
    )


class PortalBuilder:
    """Builds the portal page: one card per dashboard, grouped by topic.

    Args:
        title: The portal's name, at the top of the page.
        subtitle: One sentence under the name.
        palette: The portal's own primary colour (``layout.PALETTES``). Each card's
            sketch keeps its dashboard's colour.
        theme: First view: ``"light"``, ``"dark"`` or ``"auto"``. The viewer's own choice,
            made here or in any dashboard, is remembered and shared by both.
        dark_mode: Offer the dark / light switch.
        new_days: A dashboard built within this many days gets a "new" badge.
        stale_days: A dashboard not built for more than this many days gets a
            "not updated" badge. ``None``: never.
        topic_order: Topics to show first, in this order. The rest follow by name.
        embed_font: Embed the Heebo font (about 40 KB), as dashboards do.
    """

    def __init__(
        self,
        title: str = "פורטל הדשבורדים",
        subtitle: str = "כל דשבורדי המוצר במקום אחד. חפשו לפי שם, נושא או עמוד.",
        palette: str = "green",
        theme: str = "light",
        dark_mode: bool = True,
        new_days: int = 7,
        stale_days: Optional[int] = 30,
        topic_order: Optional[Sequence[str]] = None,
        embed_font: bool = True,
    ) -> None:
        if palette not in PALETTES:
            raise ValueError(f"palette must be one of {', '.join(PALETTES)} (got {palette!r}).")
        if theme not in ("light", "dark", "auto"):
            raise ValueError(f"theme must be 'light', 'dark' or 'auto' (got {theme!r}).")
        if theme != "light" and not dark_mode:
            raise ValueError("theme='dark' / 'auto' cannot be combined with dark_mode=False.")
        if not isinstance(new_days, int) or new_days < 0:
            raise ValueError("new_days must be a whole number of days, 0 or more.")
        if stale_days is not None and (not isinstance(stale_days, int) or stale_days < 1):
            raise ValueError("stale_days must be a whole number of days, 1 or more, or None.")
        self.title = title
        self.subtitle = subtitle
        self.palette = palette
        self.theme = theme
        self.dark_mode = bool(dark_mode)
        self.new_days = new_days
        self.stale_days = stale_days
        self.topic_order = list(topic_order or [])
        self.embed_font = embed_font
        self.entries: List[DashboardEntry] = []

    # ------------------------------------------------------------- content
    def add_dashboard(
        self,
        path: PathLike,
        topic: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        owner: str = "",
        audience: Union[str, Sequence[str], None] = None,
    ) -> DashboardEntry:
        """Add one dashboard file. Arguments left out come from the file itself.

        Args:
            path: The ``.html`` file.
            topic: The group to show it in (default: "כללי").
            title: Overrides the dashboard's own title.
            description: Overrides the dashboard's subtitle on the card.
            owner: Who to ask about it.
            audience: Who it is for: a string or a list (``["PM", "רמ\\"ד"]``).
        """
        entry = read_dashboard(path)
        if topic:
            entry.topic = topic.strip()
        if title:
            entry.title = title.strip()
        if description is not None:
            entry.subtitle = description.strip()
        entry.owner = (owner or "").strip()
        if isinstance(audience, str):
            audience = [audience]
        entry.audience = [a.strip() for a in audience or [] if isinstance(a, str) and a.strip()]
        self.entries.append(entry)
        return entry

    def add_folder(
        self,
        folder: PathLike,
        details: Optional[Mapping[str, Mapping[str, Any]]] = None,
        skip: Iterable[PathLike] = (),
    ) -> List[DashboardEntry]:
        """Add every ``.html`` file in ``folder`` and its sub-folders.

        A file's topic is the name of the first sub-folder it sits in; files directly in
        ``folder`` get "כללי". Portal pages (this file's output) are skipped.

        Args:
            folder: The folder to scan.
            details: Optional settings per file, keyed by its path relative to
                ``folder`` with forward slashes: ``topic``, ``title``, ``description``,
                ``owner``, ``audience``, ``hidden`` (the ``"dashboards"`` part of
                ``portal.json``).
            skip: Files to leave out.
        """
        root = Path(folder)
        if not root.is_dir():
            raise FileNotFoundError(f"add_folder: {root} is not a folder.")
        skipped = {Path(p).resolve() for p in skip}
        details = dict(details or {})
        added: List[DashboardEntry] = []
        files = sorted(
            (p for p in root.rglob("*") if p.suffix.lower() in (".html", ".htm") and p.is_file()),
            key=lambda p: p.as_posix(),
        )
        for file in files:
            if file.resolve() in skipped or _is_portal(file):
                continue
            rel = file.relative_to(root)
            if any(part.startswith((".", "_")) for part in rel.parts[:-1]):
                continue  # hidden and work-in-progress folders: .git, _drafts ...
            extra = details.get(rel.as_posix(), {})
            if extra.get("hidden"):
                continue
            topic = extra.get("topic") or (rel.parts[0] if len(rel.parts) > 1 else DEFAULT_TOPIC)
            added.append(self.add_dashboard(
                file,
                topic=topic,
                title=extra.get("title"),
                description=extra.get("description"),
                owner=extra.get("owner", ""),
                audience=extra.get("audience"),
            ))
        return added

    # --------------------------------------------------------------- build
    def topics(self) -> List[str]:
        """The topics in display order: ``topic_order`` first, then by name."""
        present = {e.topic for e in self.entries}
        first = [t for t in self.topic_order if t in present]
        rest = sorted(present - set(first), key=lambda t: (t == DEFAULT_TOPIC, t))
        return first + rest

    def build(self, base_dir: PathLike = ".") -> str:
        """Return the portal page. Links are relative to ``base_dir`` (where it is saved)."""
        base = Path(base_dir).resolve()
        built_at = _dt.datetime.now().replace(second=0, microsecond=0)
        ordered = sorted(
            self.entries, key=lambda e: e.updated or _dt.datetime.min, reverse=True
        )
        data: List[Dict[str, Any]] = []
        groups: List[str] = []
        for topic in self.topics():
            cards = []
            for entry in (e for e in ordered if e.topic == topic):
                index = len(data)
                href = _relative_href(entry.path, base)
                data.append({
                    "id": f"d{index}",
                    "href": href,
                    "key": _storage_key(entry.path, base),
                    "title": entry.title,
                    "topic": entry.topic,
                    "updated": entry.updated.isoformat(timespec="minutes") if entry.updated else "",
                    "search": " ".join(
                        [entry.title, entry.subtitle, entry.topic, entry.owner, entry.period,
                         *entry.audience, *entry.pages]
                    ),
                })
                cards.append(self._render_card(entry, f"d{index}", href))
            groups.append(
                f'<section class="pt-group" data-topic="{escape(topic)}">'
                '<header class="pt-group__head">'
                f'<h2 class="pt-group__title">{escape(topic)}</h2>'
                f'<span class="pt-group__count">{len(cards)}</span></header>'
                f'<div class="pt-grid">{"".join(cards)}</div></section>'
            )
        chips = ['<button class="pt-chip" type="button" data-topic="" aria-pressed="true">'
                 f'הכל<span class="pt-chip__count">{len(data)}</span></button>']
        for topic in self.topics():
            count = sum(1 for e in self.entries if e.topic == topic)
            chips.append(
                f'<button class="pt-chip" type="button" data-topic="{escape(topic)}" aria-pressed="false">'
                f'{escape(topic)}<span class="pt-chip__count">{count}</span></button>'
            )
        latest = max((e.updated for e in self.entries if e.updated), default=None)
        stats = [
            f'<span class="pt-stat"><b>{len(data)}</b> דשבורדים</span>',
            f'<span class="pt-stat"><b>{len(self.topics())}</b> נושאים</span>',
        ]
        if latest:
            stats.append(
                f'<span class="pt-stat" data-latest="{latest.isoformat(timespec="minutes")}">'
                f'עדכון אחרון: <b class="pt-stat__when">{escape(format_date_long(latest))}</b></span>'
            )
        empty_folder = "" if data else (
            '<div class="pt-empty pt-empty--folder"><p class="pt-empty__title">עדיין אין כאן דשבורדים.</p>'
            '<p>שמרו קובץ HTML של דשבורד בתיקייה הזאת, והריצו שוב את <code>portal.py</code>.</p></div>'
        )
        settings = {
            "newDays": self.new_days,
            "staleDays": self.stale_days,
            "storage": "bi-portal:" + _short_hash(self.title),
        }
        theme_switch = ""
        if self.dark_mode:
            theme_switch = (
                '<button class="bi-theme-switch pt-theme" id="theme-toggle" type="button" role="switch" '
                'aria-checked="false" aria-label="מצב כהה" title="מעבר למצב כהה">'
                f'<span class="bi-theme-switch__opt bi-theme-switch__opt--light">{_icon("sun")}</span>'
                f'<span class="bi-theme-switch__opt bi-theme-switch__opt--dark">{_icon("moon")}</span>'
                "</button>"
            )
        css = "\n".join(_read_asset(name) for name in ("dashboard.css", "portal.css"))
        return _PORTAL_TEMPLATE.format(
            title=escape(self.title),
            subtitle=escape(self.subtitle),
            generator=GENERATOR,
            theme=self.theme if self.dark_mode else "light",
            palette=self.palette,
            theme_boot=_theme_boot_js(self.dark_mode),
            font_css=_font_face_css() if self.embed_font else "",
            css=css,
            theme_switch=theme_switch,
            brand_icon=_icon("dashboard"),
            search_icon=_icon("search"),
            clear_icon=_icon("x", "bi-ico--sm"),
            stats="".join(stats),
            chips="".join(chips),
            groups="".join(groups) + empty_folder,
            built_at=escape(format_date_long(built_at)),
            built_time=built_at.strftime("%H:%M"),
            data=json_for_html({"settings": settings, "dashboards": data}),
            script=_read_asset("portal.js"),
            pin_icon=_PIN_ICON,
            clock_icon=_icon("clock", "bi-ico--sm"),
        )

    def save(self, path: PathLike) -> Path:
        """Build the portal and write it to ``path`` (UTF-8). Returns the path."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.build(out.parent), encoding="utf-8")
        return out

    # ------------------------------------------------------------ rendering
    def _render_card(self, entry: DashboardEntry, card_id: str, href: str) -> str:
        updated = entry.updated.isoformat(timespec="minutes") if entry.updated else ""
        when = escape(format_date_long(entry.updated)) if entry.updated else ""
        period = (
            f'<span class="pt-card__period">{_icon("calendar", "bi-ico--sm")}{escape(entry.period)}</span>'
            if entry.period else ""
        )
        pages = ""
        if entry.pages:
            shown = " · ".join(escape(p) for p in entry.pages[:4])
            more = f" ועוד {len(entry.pages) - 4}" if len(entry.pages) > 4 else ""
            pages = f'<p class="pt-card__pages" title="עמודי הדשבורד">{shown}{more}</p>'
        people = []
        if entry.owner:
            people.append(f'<span class="pt-card__owner">{_icon("user", "bi-ico--sm")}{escape(entry.owner)}</span>')
        people.extend(f'<span class="bi-badge pt-card__aud">{escape(a)}</span>' for a in entry.audience)
        people_html = f'<div class="pt-card__people">{"".join(people)}</div>' if people else ""
        subtitle = f'<p class="pt-card__sub">{escape(entry.subtitle)}</p>' if entry.subtitle else ""
        external = "" if entry.framework else '<span class="bi-badge pt-card__ext">קובץ HTML</span>'
        return (
            f'<article class="pt-card" id="{card_id}" data-id="{card_id}" data-updated="{updated}" '
            f'data-title="{escape(entry.title)}">'
            f'<div class="pt-thumb">{_sketch(entry)}'
            f'<span class="pt-card__badges"></span>'
            f'<button class="pt-pin" type="button" aria-pressed="false" aria-label="נעיצה: {escape(entry.title)}" '
            f'title="נעיצה בראש הדף">{_PIN_ICON}</button></div>'
            '<div class="pt-card__body">'
            f'<h3 class="pt-card__title"><a class="pt-card__link" href="{escape(href)}">'
            f'<bdi>{escape(entry.title)}</bdi></a>{_icon("arrow-left", "bi-ico--sm pt-card__go")}</h3>'
            f"{subtitle}{pages}{people_html}"
            '<div class="pt-card__foot">'
            f'<span class="bi-badge pt-card__topic">{escape(entry.topic)}</span>{external}{period}'
            f'<span class="pt-card__when" data-when="{updated}" title="מועד הבנייה האחרון">'
            f'{_icon("clock", "bi-ico--sm")}<span class="pt-card__when-text">{when}</span></span>'
            "</div></div></article>"
        )


def build_portal(
    folder: PathLike,
    output: str = "index.html",
    **options: Any,
) -> Path:
    """Scan ``folder`` and write the portal page into it (``index.html`` by default).

    Reads ``portal.json`` in the folder if there is one (see the module docstring).
    ``options`` go to ``PortalBuilder`` (``title``, ``subtitle``, ``palette`` ...).
    Returns the path of the portal page.
    """
    root = Path(folder)
    config: Dict[str, Any] = {}
    config_path = root / CONFIG_FILE
    if config_path.is_file():
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise ValueError(f"{config_path} is not valid JSON: {error}") from error
    for key in ("title", "subtitle", "palette", "theme", "new_days", "stale_days"):
        if key in config and key not in options:
            options[key] = config[key]
    if "topics" in config and "topic_order" not in options:
        options["topic_order"] = config["topics"]
    portal = PortalBuilder(**options)
    out = root / output
    portal.add_folder(root, details=config.get("dashboards"), skip=[out])
    return portal.save(out)


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
_PIN_ICON = (
    '<svg class="bi-ico bi-ico--sm" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 17v5"></path><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 '
    '1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 '
    '0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"></path></svg>'
)


def _is_portal(file: Path) -> bool:
    with open(file, "r", encoding="utf-8", errors="replace") as handle:
        head = handle.read(2048)
    return bool(_GENERATOR_RE.search(head))


def _relative_href(path: Path, base: Path) -> str:
    """A relative, URL-encoded link from the portal's folder to ``path``."""
    target = path.resolve()
    try:
        rel = target.relative_to(base).as_posix()
    except ValueError:
        import os

        rel = Path(os.path.relpath(target, base)).as_posix()
    return quote(rel, safe="/._-~")


def _storage_key(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _short_hash(text: str) -> str:
    return format(zlib.crc32(text.encode("utf-8")), "08x")


def _parse_time(value: Any) -> Optional[_dt.datetime]:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except ValueError:
        return None


def _unescape(text: str) -> str:
    import html

    return html.unescape(text)


# ---- the sketch: a small drawing of the dashboard's first page ------------- #
_W, _H = 320, 200
_SIDEBAR = 58          # the menu, on the right (RTL)
_PAD = 8
_GAP = 5
_ROW_H = {"kpi": 30, "category_link": 40, "table": 62, "placeholder": 48}
_DEFAULT_ROW_H = 62
#: The menu and grid of a dashboard that carries no layout (an outside HTML file).
_GENERIC_LAYOUT = [("kpi", 3), ("kpi", 3), ("kpi", 3), ("kpi", 3), ("line", 8), ("pie", 4)]


def _sketch(entry: DashboardEntry) -> str:
    """An SVG sketch of the dashboard: its menu, and the first page's cards by kind and width.

    Shapes come from the card kinds and a seed taken from the title, so the sketch
    looks the same at every build. Colours are CSS variables: the card sets the
    dashboard's palette, and the theme sets the grounds.
    """
    rnd = Random(zlib.crc32(entry.title.encode("utf-8")))
    layout = entry.layout or _GENERIC_LAYOUT
    parts: List[str] = [f'<rect class="s-bg" width="{_W}" height="{_H}"/>']
    # menu
    sx = _W - _SIDEBAR
    parts.append(f'<rect class="s-shell" x="{sx}" y="0" width="{_SIDEBAR}" height="{_H}"/>')
    parts.append(f'<rect class="s-ink" x="{sx + 10}" y="14" width="{_SIDEBAR - 20}" height="6" rx="3"/>')
    nav = max(3, min(6, len(entry.pages) + 1)) if entry.pages else 4
    for i in range(nav):
        y = 36 + i * 15
        cls = "s-a" if i == 0 else "s-mute"
        width = _SIDEBAR - 24 - rnd.randint(0, 12)
        parts.append(f'<rect class="{cls}" x="{_W - 14 - width}" y="{y}" width="{width}" height="4" rx="2"/>')
        if i == 0:
            parts.append(f'<rect class="s-a" x="{_W - 4}" y="{y - 3}" width="3" height="10" rx="1.5"/>')
    # top bar: search pill and avatar
    parts.append(f'<rect class="s-card" x="{_PAD + 26}" y="{_PAD}" width="92" height="12" rx="6"/>')
    parts.append(f'<circle class="s-a1" cx="{_PAD + 8}" cy="{_PAD + 6}" r="6"/>')
    # cards, packed into rows of 12 from the right
    area_w = sx - _PAD * 2
    unit = (area_w + _GAP) / 12
    y = _PAD + 22
    row: List[Tuple[str, int]] = []
    rows: List[List[Tuple[str, int]]] = []
    used = 0
    for kind, span in layout:
        if used + span > 12 and row:
            rows.append(row)
            row, used = [], 0
        row.append((kind, span))
        used += span
    if row:
        rows.append(row)
    heights = [max(_ROW_H.get(kind, _DEFAULT_ROW_H) for kind, _ in row) for row in rows]
    room = _H - _PAD - y - _GAP * (len(rows) - 1)
    natural = sum(heights)
    if natural < room:  # a short first page: taller cards fill the sketch instead of a blank
        heights = [h * min(2.2, room / natural) for h in heights]
    for row, height in zip(rows, heights):
        height = round(height, 1)
        if y >= _H - 6:
            break
        x_end = sx - _PAD
        for kind, span in row:
            w = unit * span - _GAP
            x = x_end - w
            parts.append(f'<rect class="s-card" x="{x:.1f}" y="{y}" width="{w:.1f}" height="{height}" rx="4"/>')
            parts.append(_glyph(kind, x, y, w, height, rnd))
            x_end = x - _GAP
        y += height + _GAP
    return (
        f'<svg class="pt-sketch" viewBox="0 0 {_W} {_H}" preserveAspectRatio="xMidYMin slice" '
        f'aria-hidden="true" focusable="false" style="{_palette_style(entry.palette)}">'
        f'{"".join(parts)}</svg>'
    )


def _glyph(kind: str, x: float, y: float, w: float, h: float, rnd: Random) -> str:
    """The inside of one sketched card."""
    p = 5
    ix, iy, iw, ih = x + p, y + p, w - 2 * p, h - 2 * p
    out: List[str] = []
    title_w = min(iw * 0.55, 46)
    if kind in ("kpi", "category_link"):  # centre the content in a card made taller
        natural = _ROW_H[kind] - 2 * p
        if ih > natural:
            iy += (ih - natural) / 2
    if kind == "kpi":
        out.append(f'<rect class="s-mute" x="{ix + iw - title_w:.1f}" y="{iy}" width="{title_w:.1f}" height="3" rx="1.5"/>')
        out.append(f'<rect class="s-ink" x="{ix + iw - iw * 0.5:.1f}" y="{iy + 8}" width="{iw * 0.5:.1f}" height="8" rx="2"/>')
        out.append(f'<rect class="s-a1" x="{ix:.1f}" y="{iy + 10}" width="{min(iw * 0.3, 16):.1f}" height="5" rx="2.5"/>')
        return "".join(out)
    if kind == "category_link":
        out.append(f'<circle class="s-a1" cx="{ix + iw - 7:.1f}" cy="{iy + 7}" r="7"/>')
        out.append(f'<rect class="s-ink" x="{ix + iw - 18 - title_w:.1f}" y="{iy + 3}" width="{title_w:.1f}" height="4" rx="2"/>')
        out.append(f'<rect class="s-mute" x="{ix + iw * 0.2:.1f}" y="{iy + 19}" width="{iw * 0.8:.1f}" height="3" rx="1.5"/>')
        out.append(f'<rect class="s-mute" x="{ix + iw * 0.45:.1f}" y="{iy + 25}" width="{iw * 0.55:.1f}" height="3" rx="1.5"/>')
        return "".join(out)
    # charts: a title line, then the drawing below it
    out.append(f'<rect class="s-ink" x="{ix + iw - title_w:.1f}" y="{iy}" width="{title_w:.1f}" height="4" rx="2"/>')
    cy, ch = iy + 10, ih - 10
    if ch < 8:
        return "".join(out)
    if kind == "line":
        n = 9
        values = _walk(rnd, n)
        pts = [(ix + iw * i / (n - 1), cy + ch - ch * v) for i, v in enumerate(values)]
        line = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        out.append(f'<polygon class="s-a1" points="{ix:.1f},{cy + ch:.1f} {line} {ix + iw:.1f},{cy + ch:.1f}" opacity=".7"/>')
        out.append(f'<polyline class="s-line" points="{line}"/>')
        values2 = _walk(rnd, n, 0.15, 0.5)
        line2 = " ".join(f"{ix + iw * i / (n - 1):.1f},{cy + ch - ch * v:.1f}" for i, v in enumerate(values2))
        out.append(f'<polyline class="s-line2" points="{line2}"/>')
    elif kind in ("pie",):
        r = min(ch, iw) / 2 - 2
        cx_, cy_ = ix + iw / 2, cy + ch / 2
        circ = 2 * 3.14159 * r
        share = 0.45 + rnd.random() * 0.25
        out.append(f'<circle class="s-ring" cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r:.1f}"/>')
        out.append(
            f'<circle class="s-arc" cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r:.1f}" '
            f'stroke-dasharray="{circ * share:.1f} {circ:.1f}" transform="rotate(-90 {cx_:.1f} {cy_:.1f})"/>'
        )
    elif kind in ("funnel", "funnel_compare"):
        steps = 4
        bh = (ch - (steps - 1) * 2) / steps
        width = iw
        for i in range(steps):
            bw = width * (1 - i * (0.18 + rnd.random() * 0.06))
            out.append(f'<rect class="{"s-a" if i == 0 else "s-a4"}" x="{ix + (iw - bw) / 2:.1f}" '
                       f'y="{cy + i * (bh + 2):.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1.5"/>')
    elif kind == "heatmap":
        cols, rows_ = 8, 4
        cw, rh = iw / cols, ch / rows_
        for r_ in range(rows_):
            for c in range(cols - r_):
                op = 0.25 + 0.75 * max(0.0, 1 - (c * 0.09 + r_ * 0.12) - rnd.random() * 0.2)
                out.append(f'<rect class="s-a" x="{ix + iw - (c + 1) * cw + 0.5:.1f}" y="{cy + r_ * rh + 0.5:.1f}" '
                           f'width="{cw - 1:.1f}" height="{rh - 1:.1f}" rx="1" opacity="{op:.2f}"/>')
    elif kind == "treemap":
        a = iw * (0.45 + rnd.random() * 0.15)
        b = ch * (0.5 + rnd.random() * 0.2)
        out.append(f'<rect class="s-a" x="{ix + iw - a:.1f}" y="{cy}" width="{a:.1f}" height="{ch:.1f}" rx="2"/>')
        out.append(f'<rect class="s-a4" x="{ix:.1f}" y="{cy}" width="{iw - a - 2:.1f}" height="{b:.1f}" rx="2"/>')
        out.append(f'<rect class="s-a1" x="{ix:.1f}" y="{cy + b + 2:.1f}" width="{iw - a - 2:.1f}" height="{ch - b - 2:.1f}" rx="2"/>')
    elif kind in ("table", "placeholder", "switch"):
        lines = max(2, int(ch // 9))
        for i in range(lines):
            ly = cy + i * 9
            out.append(f'<rect class="{"s-mute" if i else "s-ink"}" x="{ix:.1f}" y="{ly:.1f}" width="{iw:.1f}" height="{2 if i else 3}" rx="1"/>')
            if i:
                out.append(f'<rect class="s-a4" x="{ix:.1f}" y="{ly - 1:.1f}" width="{iw * (0.1 + rnd.random() * 0.2):.1f}" height="4" rx="2"/>')
    elif kind == "horizontal_bar":
        n = 4
        bh = (ch - (n - 1) * 3) / n
        for i in range(n):
            bw = iw * (0.9 - i * 0.17 - rnd.random() * 0.08)
            out.append(f'<rect class="s-a" x="{ix + iw - bw:.1f}" y="{cy + i * (bh + 3):.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1.5"/>')
    elif kind == "waterfall":
        n = 6
        bw = iw / n - 3
        level = 0.2
        for i in range(n):
            last = i == n - 1
            step = 0.25 if i == 0 else rnd.uniform(-0.15, 0.2)
            top, bottom = (max(level, level + step), min(level, level + step)) if not last else (level, 0)
            if i == 0:
                top, bottom = 0.45, 0
                level = 0.45
            elif not last:
                level += step
            cls = "s-ink" if i in (0, n - 1) else ("s-a" if step >= 0 else "s-a4")
            out.append(f'<rect class="{cls}" x="{ix + iw - (i + 1) * (bw + 3) + 3:.1f}" y="{cy + ch - ch * top:.1f}" '
                       f'width="{bw:.1f}" height="{max(2, ch * (top - bottom)):.1f}" rx="1"/>')
    elif kind == "ab_test":
        for i, cls in enumerate(("s-mute2", "s-a")):
            bw = iw * (0.55 + 0.25 * i)
            out.append(f'<rect class="{cls}" x="{ix + iw - bw:.1f}" y="{cy + 4 + i * 12:.1f}" width="{bw:.1f}" height="7" rx="3.5"/>')
    elif kind == "box":
        n = 4
        bw = iw / n - 6
        for i in range(n):
            mid = cy + ch * (0.35 + rnd.random() * 0.3)
            half = ch * (0.12 + rnd.random() * 0.1)
            x0 = ix + iw - (i + 1) * (bw + 6) + 6
            out.append(f'<line class="s-whisk" x1="{x0 + bw / 2:.1f}" x2="{x0 + bw / 2:.1f}" y1="{mid - half * 2:.1f}" y2="{mid + half * 2:.1f}"/>')
            out.append(f'<rect class="s-a4" x="{x0:.1f}" y="{mid - half:.1f}" width="{bw:.1f}" height="{half * 2:.1f}" rx="1"/>')
    else:  # bar, grouped_bar, stacked_bar, stacked_bar_100 and anything new
        n = 7 if iw > 90 else 4
        bw = iw / n * 0.62
        stacked = kind.startswith("stacked")
        for i in range(n):
            v = 0.35 + rnd.random() * 0.6
            bx = ix + iw - (i + 1) * iw / n + (iw / n - bw) / 2
            if stacked:
                low = v * (0.4 + rnd.random() * 0.2)
                out.append(f'<rect class="s-a4" x="{bx:.1f}" y="{cy + ch - ch * v:.1f}" width="{bw:.1f}" height="{ch * (v - low):.1f}"/>')
                out.append(f'<rect class="s-a" x="{bx:.1f}" y="{cy + ch - ch * low:.1f}" width="{bw:.1f}" height="{ch * low:.1f}"/>')
            else:
                out.append(f'<rect class="s-a" x="{bx:.1f}" y="{cy + ch - ch * v:.1f}" width="{bw:.1f}" height="{ch * v:.1f}" rx="1.5"/>')
    return "".join(out)


def _walk(rnd: Random, n: int, low: float = 0.35, high: float = 0.95) -> List[float]:
    value = low + rnd.random() * (high - low) * 0.5
    values = []
    for _ in range(n):
        value = min(high, max(low * 0.6, value + rnd.uniform(-0.12, 0.16)))
        values.append(value)
    return values


_RAMP_CACHE: Dict[str, Dict[str, str]] = {}


def _palette_ramps() -> Dict[str, Dict[str, str]]:
    """Each palette's light primary ramp, read from ``assets/dashboard.css``."""
    if _RAMP_CACHE:
        return _RAMP_CACHE
    css = (ASSETS_DIR / "dashboard.css").read_text(encoding="utf-8")
    blocks = {"green": re.search(r":root\{(.*?)\}", css, re.DOTALL)}
    for name in PALETTES:
        if name != "green":
            blocks[name] = re.search(r':root\[data-palette="' + name + r'"\]\{(.*?)\}', css, re.DOTALL)
    for name, match in blocks.items():
        body = match.group(1) if match else ""
        _RAMP_CACHE[name] = dict(re.findall(r"--primary-(\d+):(#[0-9a-fA-F]{3,8})", body))
    return _RAMP_CACHE


def _palette_style(palette: str) -> str:
    ramp = _palette_ramps().get(palette) or _palette_ramps()["green"]
    return ";".join(f"--s{step}:{ramp[step]}" for step in ("100", "400", "600", "900") if step in ramp)


_PORTAL_TEMPLATE = """<!DOCTYPE html>
<html lang="he" dir="rtl" data-theme="{theme}" data-palette="{palette}">
<head>
<meta charset="utf-8">
<meta name="generator" content="{generator}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<script>{theme_boot}</script>
<style id="bi-font">{font_css}</style>
<style>
{css}
</style>
</head>
<body>
<div class="bi-app bi-root pt-root" dir="rtl" lang="he">
<a class="bi-skip" href="#pt-main">דילוג לתוכן</a>
<div class="pt-frame">
<header class="pt-hero">
  <div class="pt-hero__bar">
    <span class="pt-hero__brand">{brand_icon}<span>פורטל BI</span></span>
    {theme_switch}
  </div>
  <h1 class="pt-hero__title">{title}</h1>
  <p class="pt-hero__sub">{subtitle}</p>
  <label class="bi-search pt-search">{search_icon}
    <span class="bi-sr">חיפוש דשבורד</span>
    <input id="pt-q" type="search" placeholder="חיפוש לפי שם, נושא, עמוד או אחראי…" autocomplete="off">
    <span class="pt-search__count" id="pt-count" aria-live="polite"></span>
    <button class="bi-search__clear pt-search__clear" type="button" id="pt-clear" aria-label="ניקוי החיפוש">{clear_icon}</button>
    <kbd class="bi-kbd pt-kbd">/</kbd>
  </label>
  <div class="pt-hero__stats">{stats}</div>
</header>
<main class="pt-well" id="pt-main">
  <div class="pt-toolbar">
    <div class="pt-chips" role="group" aria-label="סינון לפי נושא">{chips}</div>
    <label class="pt-sort"><span>מיון:</span>
      <select id="pt-sort">
        <option value="updated">עודכן לאחרונה</option>
        <option value="title">לפי שם (א–ת)</option>
      </select>
    </label>
  </div>
  <section class="pt-mine" id="pt-mine" hidden>
    <div class="pt-mine__col" id="pt-pinned-wrap" hidden>
      <h2 class="pt-mine__title">{pin_icon}נעוצים</h2>
      <div class="pt-grid" id="pt-pinned"></div>
    </div>
    <div class="pt-mine__col pt-mine__col--recent" id="pt-recent-wrap" hidden>
      <h2 class="pt-mine__title">{clock_icon}פתחת לאחרונה</h2>
      <ul class="pt-recent" id="pt-recent"></ul>
    </div>
  </section>
  <div class="pt-groups" id="pt-groups">{groups}</div>
  <div class="pt-empty" id="pt-empty" hidden>
    <p class="pt-empty__title">לא נמצא דשבורד שמתאים לחיפוש.</p>
    <p>נסו מילה אחרת, או <button type="button" class="pt-linkbtn" id="pt-reset">הציגו את כל הדשבורדים</button>.</p>
  </div>
</main>
<footer class="pt-foot">הדף נבנה אוטומטית ב-{built_at}, <bdi>{built_time}</bdi>. דשבורד חדש בתיקייה יופיע כאן בבנייה הבאה של הפורטל.</footer>
</div>
</div>
<script type="application/json" id="portal-data">{data}</script>
<script>
{script}
</script>
</body>
</html>
"""


def main(argv: Optional[Sequence[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Build the portal page (index.html) for a folder of dashboards.")
    parser.add_argument("folder", help="The folder that holds the dashboards (and gets index.html).")
    parser.add_argument("--title", help="The portal's name.")
    parser.add_argument("--subtitle", help="One sentence under the name.")
    parser.add_argument("--palette", choices=PALETTES, help="The portal's primary colour.")
    parser.add_argument("--output", default="index.html", help="File name of the portal page.")
    args = parser.parse_args(argv)
    options = {k: v for k, v in (("title", args.title), ("subtitle", args.subtitle),
                                 ("palette", args.palette)) if v}
    out = build_portal(args.folder, output=args.output, **options)
    print(f"Portal written to {out}")


if __name__ == "__main__":
    main()
