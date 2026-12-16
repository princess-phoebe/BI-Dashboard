"""Tests for the selectable primary colour (``DashboardBuilder(palette=...)``).

Run from the project folder with::

    python -m unittest discover -s tests -v

The colour tests read the tokens straight from ``assets/dashboard.css``, resolve them
the way a browser does (specificity first, then order) for every palette in the light
and in the dark theme, and check the contrast of each pair of colours that meet in the
dashboard. Uses only the Standard Library.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from layout import ASSETS_DIR, PALETTES, DashboardBuilder  # noqa: E402

THEMES = ("light", "dark")
HEX = re.compile(r"^#[0-9a-f]{6}$")
# A rule that only sets tokens on <html>: ":root", optionally with [data-...] conditions.
ROOT_RULE = re.compile(r'(?<![\w\])-])(:root(?:\[data-[a-z]+(?:="[a-z]+")?\])*)\s*\{([^{}]*)\}')
CONDITION = re.compile(r'\[data-([a-z]+)(?:="([a-z]+)")?\]')
DECLARATION = re.compile(r"(--[a-z0-9-]+)\s*:\s*([^;]+);")
HEAT_TEXT_FLIP = 0.62  # the same constant as in assets/charts_advanced.js

# (text colour, background, minimum contrast). 4.5 is the WCAG AA level for text.
TEXT_PAIRS: Tuple[Tuple[str, str, float], ...] = (
    ("--ink", "--surface", 4.5), ("--ink", "--surface-shell", 4.5), ("--ink", "--canvas", 4.5),
    ("--ink", "--primary-100", 4.5),             # hovered buttons and table rows
    ("--ink-muted", "--surface", 4.5), ("--ink-muted", "--surface-shell", 4.5),
    ("--brand", "--surface", 4.5), ("--brand", "--surface-shell", 4.5),
    ("--brand", "--primary-100", 4.5),           # the initials circle and the theme switch
    ("--brand-hover", "--surface", 4.5), ("--ink-brand", "--surface", 4.5),
    ("--on-brand", "--feature-start", 4.5), ("--on-brand", "--feature-end", 4.5),   # the highlighted KPI card
    ("--on-brand", "--primary-600", 4.5),        # the primary button in the dark theme, the skip link
    ("--success-ink", "--success-bg", 4.5), ("--success-ink", "--surface", 4.5),
    ("--warning-ink", "--warning-bg", 4.5), ("--danger-ink", "--danger-bg", 4.5), ("--danger-ink", "--surface", 4.5),
    ("--info-ink", "--info-bg", 4.5),
    ("--heat-ink", "--heat-low", 4.5),
)
LIGHT_ONLY_TEXT_PAIRS = (("--on-brand", "--primary-700", 4.5), ("--on-brand", "--primary-800", 4.5))  # primary button
# Shapes that must stand out from the ground they sit on (WCAG: 3 for non-text).
SHAPE_PAIRS: Tuple[Tuple[str, str, float], ...] = (
    ("--focus-ring", "--surface", 3.0), ("--focus-ring", "--surface-shell", 3.0),
    ("--brand", "--surface-shell", 3.0),         # the marker of the current menu entry
    ("--chart-cat-1", "--surface", 3.0), ("--chart-cat-2", "--surface", 3.0), ("--chart-cat-3", "--surface", 3.0),
    ("--chart-cat-4", "--surface", 3.0), ("--chart-cat-5", "--surface", 3.0), ("--chart-total", "--surface", 3.0),
    ("--chart-hatch", "--surface", 3.0),
)
# The design system's own pink (--chart-cat-4 in the green set) gives 4.39 under white text;
# the palettes are held to that level for text on chart tiles.
TILE_TEXT_MIN = 4.3


def _luminance(colour: str) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(int(colour[i:i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two ``#rrggbb`` colours."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _mix(low: str, high: str, share: float) -> str:
    """``high`` painted over ``low`` at the given opacity (how the heatmap draws a cell)."""
    parts = (round(int(low[i:i + 2], 16) * (1 - share) + int(high[i:i + 2], 16) * share) for i in (1, 3, 5))
    return "#" + "".join(f"{part:02x}" for part in parts)


def _root_rules(css: str) -> List[Tuple[Dict[str, str], Dict[str, str]]]:
    """Every ``:root[...]{--token:value}`` rule as (conditions, declarations), in source order."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = []
    for selector, body in ROOT_RULE.findall(css):
        conditions = {name: value for name, value in CONDITION.findall(selector)}
        declarations = {name: value.strip() for name, value in DECLARATION.findall(body)}
        if declarations:
            rules.append((conditions, declarations))
    return rules


def resolve_tokens(css: str, palette: str, theme: str) -> Dict[str, str]:
    """The colour every token ends up with for one palette and theme, as a browser computes it."""
    attributes = {"palette": palette, "theme": theme}
    matching = [
        (len(conditions), order, declarations)
        for order, (conditions, declarations) in enumerate(_root_rules(css))
        if all(attributes.get(name) is not None and value in ("", attributes[name]) for name, value in conditions.items())
    ]
    tokens: Dict[str, str] = {}
    for _specificity, _order, declarations in sorted(matching, key=lambda rule: rule[:2]):
        tokens.update(declarations)

    def value_of(name: str, depth: int = 0) -> str:
        value = tokens[name]
        reference = re.fullmatch(r"var\((--[a-z0-9-]+)\)", value)
        if reference and depth < 10:
            return value_of(reference.group(1), depth + 1)
        return value.lower()

    return {name: value_of(name) for name in tokens}


class PaletteOptionTests(unittest.TestCase):
    def test_palette_is_written_into_the_page(self) -> None:
        self.assertIn('data-palette="green"', DashboardBuilder("כותרת").build())
        for palette in PALETTES:
            html = DashboardBuilder("כותרת", palette=palette, theme="dark").build()
            self.assertIn(f'<html lang="he" dir="rtl" data-theme="dark" data-palette="{palette}">', html)
            self.assertEqual(html.count("data-palette=\"" + palette + "\">"), 1)

    def test_unknown_palette_raises_a_clear_error(self) -> None:
        for bad in ("red", "Green", "", None, 3):
            with self.assertRaises(ValueError) as caught:
                DashboardBuilder("כותרת", palette=bad)  # type: ignore[arg-type]
            self.assertIn("palette must be one of", str(caught.exception))
            self.assertIn("purple", str(caught.exception))

    def test_palette_works_with_the_other_colour_options(self) -> None:
        html = DashboardBuilder("כותרת", palette="blue", dark_mode=False).build()
        self.assertIn('data-theme="light" data-palette="blue"', html)
        self.assertNotIn('id="theme-toggle"', html)
        # dark_tokens must still win over the palette's own dark colours
        html = DashboardBuilder("כותרת", palette="pink", dark_tokens={"--canvas": "#010203"}).build()
        css = html[html.index("<style>"):html.rindex("</style>")]
        self.assertEqual(resolve_tokens(css, "pink", "dark")["--canvas"], "#010203")
        self.assertNotEqual(resolve_tokens(css, "pink", "light")["--canvas"], "#010203")

    def test_demo_builds_in_every_palette(self) -> None:
        import main as demo

        data = demo.load_data()
        pages = {palette: demo.build_dashboard(data, palette=palette).build() for palette in PALETTES}
        for palette, html in pages.items():
            self.assertIn(f'data-palette="{palette}"', html)
        # The palette changes one attribute (and its name in the portal metadata) and nothing
        # else: same data, same structure.
        strip = lambda html: re.sub(r'data-palette="[a-z]+"|"palette": ?"[a-z]+"|\d{1,2}:\d{2}', "", html)  # noqa: E731
        self.assertEqual(len({strip(html) for html in pages.values()}), 1)


class PaletteColourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.css = (ASSETS_DIR / "dashboard.css").read_text(encoding="utf-8")
        cls.tokens = {(p, t): resolve_tokens(cls.css, p, t) for p in PALETTES for t in THEMES}

    def test_stylesheet_defines_exactly_the_listed_palettes(self) -> None:
        in_css = set(re.findall(r'\[data-palette="([a-z]+)"\]', self.css))
        self.assertEqual(in_css, set(PALETTES) - {"green"})
        for palette in in_css:
            self.assertIn(f':root[data-palette="{palette}"]{{', self.css)
            self.assertIn(f':root[data-palette="{palette}"][data-theme="dark"]{{', self.css)

    def test_every_colour_token_resolves_to_a_colour(self) -> None:
        names = sorted(self.tokens[("green", "light")])
        colour_names = [n for n in names if HEX.match(self.tokens[("green", "light")][n])]
        self.assertGreaterEqual(len(colour_names), 40)
        for key, tokens in self.tokens.items():
            self.assertEqual(sorted(tokens), names, key)
            for name in colour_names:
                self.assertRegex(tokens[name], HEX, f"{key} {name}")

    def test_green_keeps_the_design_system_colours(self) -> None:
        light, dark = self.tokens[("green", "light")], self.tokens[("green", "dark")]
        self.assertEqual([light[f"--primary-{n}"] for n in (100, 400, 600, 700, 800, 900)],
                         ["#e8f3ec", "#60bd91", "#227d52", "#1d6847", "#175a3c", "#14432d"])
        self.assertEqual((light["--brand"], light["--chart-cat-1"], light["--chart-total"]), ("#1d6847", "#227d52", "#14432d"))
        self.assertEqual((dark["--brand"], dark["--canvas"], dark["--chart-cat-1"]), ("#60bd91", "#0b100e", "#3fae7a"))

    def test_palettes_differ_and_status_colours_do_not(self) -> None:
        status = ("--success-bg", "--success-ink", "--warning-bg", "--warning-ink", "--danger-bg", "--danger-ink",
                  "--info-bg", "--info-ink")
        for theme in THEMES:
            reference = self.tokens[("green", theme)]
            brands = {self.tokens[(p, theme)]["--brand"] for p in PALETTES}
            self.assertEqual(len(brands), len(PALETTES), theme)
            for palette in PALETTES:
                tokens = self.tokens[(palette, theme)]
                self.assertEqual([tokens[n] for n in status], [reference[n] for n in status], (palette, theme))
        # The light grounds are neutral and shared; only the dark grounds take the palette's tint.
        for palette in PALETTES:
            self.assertEqual(self.tokens[(palette, "light")]["--surface"], "#ffffff")
            self.assertEqual(self.tokens[(palette, "light")]["--canvas"], "#ebebed")

    def test_text_and_shapes_have_enough_contrast(self) -> None:
        failures = []
        for (palette, theme), tokens in self.tokens.items():
            pairs = TEXT_PAIRS + SHAPE_PAIRS + (LIGHT_ONLY_TEXT_PAIRS if theme == "light" else ())
            for front, back, minimum in pairs:
                ratio = contrast(tokens[front], tokens[back])
                if ratio < minimum:
                    failures.append(f"{palette}/{theme}: {front} on {back} = {ratio:.2f} (needs {minimum})")
        self.assertEqual(failures, [])

    def test_text_on_chart_colours_is_readable(self) -> None:
        failures = []
        for (palette, theme), tokens in self.tokens.items():
            for slot in range(1, 6):
                ratio = contrast(tokens[f"--chart-on-{slot}"], tokens[f"--chart-cat-{slot}"])
                if ratio < TILE_TEXT_MIN:
                    failures.append(f"{palette}/{theme}: text on chart colour {slot} = {ratio:.2f}")
            # Heatmap: the dark ink below the flip point, the light one above it.
            just_below = _mix(tokens["--heat-low"], tokens["--heat-high"], HEAT_TEXT_FLIP)
            for label, ratio in (
                ("heat ink at the flip point", contrast(tokens["--heat-ink"], just_below)),
                ("strong heat ink at the flip point", contrast(tokens["--heat-ink-strong"], just_below)),
                ("strong heat ink on a full cell", contrast(tokens["--heat-ink-strong"], tokens["--heat-high"])),
            ):
                if ratio < 3.0:
                    failures.append(f"{palette}/{theme}: {label} = {ratio:.2f}")
        self.assertEqual(failures, [])

    def test_each_ramp_runs_from_light_to_deep(self) -> None:
        for palette in PALETTES:
            light = self.tokens[(palette, "light")]
            steps = [_luminance(light[f"--primary-{n}"]) for n in (100, 400, 600, 700, 800, 900)]
            self.assertEqual(steps, sorted(steps, reverse=True), palette)
            dark = self.tokens[(palette, "dark")]
            # dark theme: 100 is the deep tint; 700 and 800 are the lighter hover steps above 600
            self.assertLess(_luminance(dark["--primary-100"]), _luminance(dark["--primary-600"]), palette)
            self.assertLess(_luminance(dark["--primary-600"]), _luminance(dark["--primary-700"]), palette)
            self.assertLess(_luminance(dark["--primary-700"]), _luminance(dark["--primary-800"]), palette)
            self.assertGreater(contrast(dark["--surface"], dark["--canvas"]), 1.1, palette)


if __name__ == "__main__":
    unittest.main()
