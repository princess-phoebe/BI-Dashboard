"""Smoke tests for the layout engine. Run from the project folder with::

    python -m unittest discover -s tests -v

Uses only the Standard Library (``unittest``) and pandas.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from charts_basic import data_table, kpi_card, line_chart  # noqa: E402
from layout import Component, DashboardBuilder, placeholder, switchable  # noqa: E402
from utils import clean_value, df_to_records, format_date_long, format_period, json_for_html, safe_divide  # noqa: E402

EXTERNAL_REF = re.compile(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import""", re.I)


def extract_data(html: str) -> dict:
    match = re.search(r'<script type="application/json" id="dashboard-data">(.*?)</script>', html, re.S)
    assert match, "data block not found"
    return json.loads(match.group(1))


class LayoutTests(unittest.TestCase):
    def _basic(self) -> DashboardBuilder:
        dash = DashboardBuilder(
            "כותרת", subtitle="תת כותרת.", data_period=(dt.date(2026, 11, 1), dt.date(2026, 11, 30))
        )
        dash.set_takeaways(positive="טוב", attention=["א", "ב"], next_step="הבא")
        cat = dash.add_category("קטגוריה א")
        sec = cat.add_section("סעיף 1", takeaways={"positive": "עלייה"})
        sec.add(placeholder("כרטיס", col_span=3)).add(placeholder("כרטיס רחב"), col_span=12)
        dash.add_category("קטגוריה ב").add_section("סעיף 2")
        return dash

    def test_builds_single_offline_rtl_file(self) -> None:
        html = self._basic().build()
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn('<html lang="he" dir="rtl"', html)
        self.assertIsNone(EXTERNAL_REF.search(html), "output must not reference external resources")
        self.assertNotIn("<link", html)
        self.assertEqual(html.count("<script src"), 0)
        self.assertNotIn("fonts.googleapis", html)
        # The design system's shell classes and tokens are present.
        for marker in ("bi-frame", "bi-sidebar", "bi-topbar", "bi-well", "bi-grid", "--brand:var(--primary-700)"):
            self.assertIn(marker, html)

    def test_order_span_and_anchor_ids(self) -> None:
        html = self._basic().build()
        self.assertLess(html.index('id="cmp-1"'), html.index('id="cmp-2"'))
        self.assertIn("--span:3;", html)
        self.assertIn("--span:12;", html)
        for anchor in ("cat-1", "cat-2", "sec-1", "sec-2"):
            self.assertIn(f'id="{anchor}"', html)
        # Categories and sections are both links to their place in the dashboard.
        for anchor in ("cat-1", "cat-2", "sec-1", "sec-2"):
            self.assertIn(f'data-target="{anchor}"', html)
        self.assertIn('data-cat="cat-1"', html)

    def test_menu_categories_open_on_demand(self) -> None:
        dash = DashboardBuilder("x")
        dash.add_category("closed").add_section("s1")
        dash.add_category("pinned", expanded=True).add_section("s2")
        dash.add_category("no sections")
        body = dash.build().split("<body", 1)[1]
        self.assertEqual(body.count('class="bi-nav__item bi-nav__item--parent"'), 2)   # the name: a link
        self.assertEqual(body.count('<button class="bi-nav__chev"'), 2)                 # the arrow: open / close
        self.assertEqual(body.count("bi-nav__group is-pinned"), 1)
        self.assertEqual(body.count('aria-expanded="true"'), 1)
        # A category without sections has nothing to open, so it stays a link to its page.
        self.assertIn('<a class="bi-nav__item" href="#cat-3" data-target="cat-3"', body)

    def test_font_is_embedded_and_optional(self) -> None:
        html = DashboardBuilder("x").build()
        self.assertEqual(html.count("@font-face{"), 2)
        self.assertIn("url(data:font/woff2;base64,", html)
        self.assertIsNone(EXTERNAL_REF.search(html))
        plain = DashboardBuilder("x", embed_font=False).build()
        self.assertNotIn("@font-face{", plain)
        self.assertIn('<style id="bi-font"></style>', plain)

    def test_takeaways_render_in_fixed_order(self) -> None:
        html = self._basic().build()
        pos, att, nxt = (html.index(f"bi-takeaway--{k}") for k in ("positive", "attention", "next_step"))
        self.assertTrue(pos < att < nxt)
        for label in ("מגמה חיובית", "דורש תשומת לב", "הצעד הבא"):
            self.assertIn(label, html)

    def test_invalid_inputs_raise_clear_errors(self) -> None:
        sec = DashboardBuilder("x").add_category("c").add_section("s")
        for bad in (0, 13, 2.5, "6", True):
            with self.assertRaises(ValueError):
                sec.add(placeholder("p"), col_span=bad)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            sec.add("not a component")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            DashboardBuilder("x").add_category("c").add_section("s", takeaways={"good": "typo"})
        with self.assertRaises(ValueError):
            DashboardBuilder("x", theme="blue")
        with self.assertRaises(ValueError):
            DashboardBuilder("x", theme="dark", dark_mode=False)
        with self.assertRaises(ValueError):
            DashboardBuilder("x").add_category("c", icon="unicorn")
        dash = DashboardBuilder("x")
        dash.add_category("a", anchor="same")
        dash.add_category("b", anchor="same")
        with self.assertRaises(ValueError):
            dash.build()

    def test_text_and_data_are_escaped(self) -> None:
        evil = '</script><script>alert(1)</script> & "quoted"'
        dash = DashboardBuilder(evil, subtitle=evil)
        dash.set_takeaways(positive=evil)
        sec = dash.add_category(evil).add_section(evil)
        sec.add(Component(kind="demo", title=evil, subtitle=evil, data={"label": evil}, search_terms=[evil]))
        html = dash.build()
        self.assertNotIn("<script>alert(1)", html)
        self.assertEqual(extract_data(html)["components"]["cmp-1"]["data"]["label"], evil)

    def test_empty_dashboard_and_empty_section(self) -> None:
        self.assertIn("bi-slot--auto", DashboardBuilder("ריק").build())
        dash = DashboardBuilder("x")
        dash.add_category("c").add_section("s")
        self.assertIn('id="sec-1"', dash.build())

    def test_user_box_and_category_mode(self) -> None:
        html = DashboardBuilder("x").build()
        self.assertIn("אנונימי", html)
        self.assertIn('data-category-mode="pages"', html)
        self.assertNotIn("print-btn", html)
        html = DashboardBuilder("x", user_name="דנה לוי", category_mode="scroll").build()
        self.assertIn('id="user-name" title="דנה לוי">דנה לוי<', html)
        self.assertIn('id="user-avatar" aria-hidden="true">דל<', html)
        self.assertIn('<h1 class="bi-page-head__title">x</h1>', html)
        self.assertIn('data-category-mode="scroll"', html)
        self.assertEqual(extract_data(html)["meta"]["greetings"]["morning"], "בוקר טוב")
        with self.assertRaises(ValueError):
            DashboardBuilder("x", category_mode="tabs")
        with self.assertRaises(ValueError):
            DashboardBuilder("x", user_image="https://example.com/a.png")
        with self.assertRaises(FileNotFoundError):
            DashboardBuilder("x", user_image="missing_file.png")

    def test_user_image_is_embedded(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / "me.svg"
            image.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
            html = DashboardBuilder("x", user_name="A", user_image=image).build()
        self.assertIn('<img src="data:image/svg+xml;base64,', html)

    def test_empty_takeaways_are_skipped(self) -> None:
        dash = DashboardBuilder("x")
        dash.set_takeaways(positive="", attention=None, next_step=[" ", None])  # type: ignore[list-item]
        self.assertNotIn("bi-takeaways", dash.build().split("<body", 1)[1])

    def test_menu_stays_in_view_by_default(self) -> None:
        self.assertIn('class="bi-sidebar bi-sidebar--sticky"', DashboardBuilder("x").build())
        self.assertIn('class="bi-sidebar"', DashboardBuilder("x", sticky_sidebar=False).build())

    def test_header_shows_period_and_update_time(self) -> None:
        stamp = dt.datetime(2026, 12, 9, 13, 5)
        dash = DashboardBuilder("x", data_period=(dt.date(2026, 11, 1), dt.date(2026, 11, 30)), generated_at=stamp)
        dash.add_category("c").add_section("s")
        body = dash.build().split("<body", 1)[1]
        self.assertEqual(body.count('<span class="bi-meta">'), 2)
        self.assertIn('<span class="bi-meta__label">תקופת הנתונים</span>', body)
        self.assertIn('<span class="bi-meta__label">עודכן</span>', body)
        self.assertIn("<bdi>13:05</bdi>", body)
        quiet_dash = DashboardBuilder("x", show_generated_at=False)
        quiet_dash.add_category("c").add_section("s")
        quiet = quiet_dash.build().split("<body", 1)[1]
        self.assertNotIn('class="bi-meta"', quiet)

    def test_dark_theme_is_built_in_and_optional(self) -> None:
        html = DashboardBuilder("x").build()
        self.assertIn('id="theme-toggle"', html)
        self.assertIn('role="switch"', html)
        self.assertIn(':root[data-theme="dark"]{', html)
        self.assertIn('<html lang="he" dir="rtl" data-theme="light" data-palette="green">', html)
        self.assertIn('data-theme="auto"', DashboardBuilder("x", theme="auto").build())
        light_only = DashboardBuilder("x", dark_mode=False).build()
        self.assertNotIn('id="theme-toggle"', light_only)
        custom = DashboardBuilder("x", dark_tokens={"--surface": "#1b1c1c", "--ink": "#f2f2f2"}).build()
        self.assertIn('[data-theme="dark"]{--surface:#1b1c1c;--ink:#f2f2f2;}', custom)
        with self.assertRaises(ValueError):
            DashboardBuilder("x", dark_tokens={"surface": "#000"})
        with self.assertRaises(ValueError):
            DashboardBuilder("x", dark_tokens={"--surface": "red;} body{display:none"})
        with self.assertRaises(ValueError):
            DashboardBuilder("x", theme="dark", dark_mode=False)

    def test_clean_value_handles_missing_and_numpy(self) -> None:
        df = pd.DataFrame(
            {
                "n": [1.5, float("nan"), float("inf")],
                "i": pd.Series([1, 2, 3], dtype="int64"),
                "d": [pd.Timestamp("2026-11-01"), pd.NaT, pd.Timestamp("2026-11-03 10:30")],
                "s": ["א", None, "c"],
            }
        )
        records = df_to_records(df)
        self.assertEqual(records[0], {"n": 1.5, "i": 1, "d": "2026-11-01", "s": "א"})
        self.assertEqual(records[1], {"n": None, "i": 2, "d": None, "s": None})
        self.assertIsNone(records[2]["n"])
        self.assertEqual(records[2]["d"], "2026-11-03T10:30:00")
        self.assertIsInstance(records[0]["i"], int)
        self.assertEqual(df_to_records(pd.DataFrame()), [])
        self.assertIsNone(clean_value(pd.NA))

    def test_json_is_strict_and_script_safe(self) -> None:
        text = json_for_html({"a": float("nan"), "b": "</script>", "c": "עברית"})
        self.assertNotIn("NaN", text)
        self.assertNotIn("<", text)
        self.assertIn("עברית", text)
        self.assertEqual(json.loads(text), {"a": None, "b": "</script>", "c": "עברית"})

    def test_safe_divide_and_period(self) -> None:
        self.assertIsNone(safe_divide(1, 0))
        self.assertIsNone(safe_divide(None, 5))
        self.assertEqual(safe_divide(1, 4), 0.25)
        same_month = format_period((pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-30")))
        self.assertEqual(same_month.replace("\u2066", "").replace("\u2069", ""), "1–30 בנובמבר 2026")
        self.assertEqual(
            format_period((dt.date(2026, 10, 15), dt.date(2026, 11, 30))), "15 באוקטובר – 30 בנובמבר 2026"
        )
        self.assertEqual(
            format_period((dt.date(2025, 12, 1), dt.date(2026, 1, 31))), "1 בדצמבר 2025 – 31 בינואר 2026"
        )
        self.assertEqual(format_period("נובמבר 2026"), "נובמבר 2026")
        self.assertEqual(format_date_long(dt.date(2026, 12, 8)), "8 בדצמבר 2026")


def _one_section(*components: Component, **options) -> str:
    dash = DashboardBuilder("x", **options)
    section = dash.add_category("c").add_section("s")
    for component in components:
        section.add(component)
    return dash.build()


class ExplainTests(unittest.TestCase):
    def test_explain_adds_an_info_button_and_a_hidden_note(self) -> None:
        card = placeholder("כרטיס").explain(
            "הגדרה <b>של</b> המדד.", source="טבלת אירועים.", notes=["הערה א", " ", "הערה ב"],
        )
        self.assertIs(card.explain("הגדרה <b>של</b> המדד.", source="טבלת אירועים.", notes=["הערה א", "הערה ב"]), card)
        self.assertEqual(card.info["notes"], ["הערה א", "הערה ב"])
        html = _one_section(card)
        self.assertIn('class="bi-card-action bi-card-info"', html)
        self.assertIn('aria-expanded="false" data-info="cmp-1-info"', html)
        # The note opens on hover, so the button has no title: the browser's own tooltip
        # would sit on top of it.
        self.assertIn('<button class="bi-card-action bi-card-info" type="button" aria-label="איך זה מחושב"', html)
        self.assertIn('<div class="bi-info" id="cmp-1-info" hidden data-no-search>', html)
        self.assertIn("הגדרה &lt;b&gt;של&lt;/b&gt; המדד.", html)
        for text in ("איך זה מחושב", "מקור הנתונים", "טבלת אירועים.", "חשוב לדעת", "הערה ב"):
            self.assertIn(text, html)
        plain = _one_section(placeholder("כרטיס").explain("רק הגדרה.", notes="הערה אחת"))
        self.assertNotIn("מקור הנתונים", plain)
        self.assertIn("הערה אחת", plain)
        self.assertNotIn('class="bi-card-action bi-card-info"', _one_section(placeholder("כרטיס")))

    def test_a_kpi_card_holds_the_button_in_its_corner(self) -> None:
        html = _one_section(kpi_card("מדד", 5).explain("הסבר."), kpi_card("אחר", 6))
        self.assertEqual(html.count('class="bi-card__actions bi-card__actions--corner"'), 1)
        self.assertEqual(html.count('class="bi-card bi-stat bi-card--corner"'), 1)

    def test_bad_explanations_are_refused(self) -> None:
        for arguments in (("",), ("  ",), (5,), ("הסבר", 7), ("הסבר", "", [1])):
            with self.assertRaises(ValueError):
                placeholder("כרטיס").explain(*arguments)


class SwitchableTests(unittest.TestCase):
    def setUp(self) -> None:
        days = [dt.date(2026, 11, day) for day in range(1, 8)]
        self.daily = line_chart(
            pd.DataFrame({"date": days, "users": range(7)}), "date", "users", title="יומי", subtitle="לפי יום.",
        )
        self.table = data_table(pd.DataFrame({"team": ["צוות א"], "users": [3]}), title="טבלה")
        self.empty = line_chart(pd.DataFrame(columns=["date", "users"]), "date", "users")

    def test_every_version_travels_ready_made(self) -> None:
        card = switchable({"יומי": self.daily, "טבלה": self.table, "ריק": self.empty}, title="משתמשים", default="טבלה")
        self.assertEqual((card.kind, card.title, card.subtitle, card.col_span), ("switch", "משתמשים", "", self.daily.col_span))
        options = card.data["options"]
        self.assertEqual([o["label"] for o in options], ["יומי", "טבלה", "ריק"])
        self.assertEqual([o["kind"] for o in options], ["line", "table", "line"])
        self.assertIs(options[0]["data"], self.daily.data)
        self.assertEqual(options[0]["export"], self.daily.export)
        self.assertIsNone(options[2]["data"])                       # the browser shows the "no data" message
        self.assertEqual(card.data["selected"], 1)
        for term in ("יומי", "טבלה", "צוות א"):
            self.assertIn(term, card.search_terms)
        html = _one_section(card)
        self.assertIn('data-kind="switch"', html)
        spec = extract_data(html)["components"]["cmp-1"]
        self.assertEqual(spec["kind"], "switch")
        self.assertEqual(len(spec["data"]["options"]), 3)
        self.assertIn("renderers['switch']", html)

    def test_header_falls_back_to_the_first_version(self) -> None:
        card = switchable({"יומי": self.daily, "טבלה": self.table}, col_span=12)
        self.assertEqual((card.title, card.subtitle, card.col_span, card.data["selected"]), ("יומי", "לפי יום.", 12, 0))
        self.assertIsNone(card.info)
        self.daily.explain("משתמשים ייחודיים ביום.")
        self.assertEqual(switchable({"יומי": self.daily, "טבלה": self.table}).info["definition"], "משתמשים ייחודיים ביום.")

    def test_bad_options_are_refused(self) -> None:
        with self.assertRaises(TypeError):
            switchable([self.daily, self.table])
        with self.assertRaises(TypeError):
            switchable({"יומי": self.daily, "טבלה": "table"})
        bad_sets = (
            {"יומי": self.daily},                                              # one version is not a toggle
            {str(n): self.daily for n in range(6)},                            # too many to fit
            {"יומי": self.daily, " ": self.table},
            {"יומי": self.daily, "יומי ": self.table},                        # the same label twice
            {"יומי": self.daily, "מדד": kpi_card("מדד", 5)},                  # KPI cards draw their own title
            {"יומי": self.daily, "מתג": switchable({"א": self.daily, "ב": self.table})},
        )
        for options in bad_sets:
            with self.assertRaises(ValueError):
                switchable(options)
        with self.assertRaises(ValueError):
            switchable({"יומי": self.daily, "טבלה": self.table}, default="חודשי")


class ViewerOptionTests(unittest.TestCase):
    def test_pdf_button_is_opt_in(self) -> None:
        plain = _one_section(placeholder("כרטיס"))
        self.assertNotIn('id="pdf-export"', plain)
        with_button = _one_section(placeholder("כרטיס"), pdf_button=True)
        self.assertIn('<button class="bi-pdf-btn" id="pdf-export" type="button" aria-label="ייצוא ל-PDF"', with_button)
        # Paper gets the dashboard's name (the menu that shows it on screen is not printed).
        self.assertIn('<p class="bi-print-head" aria-hidden="true">x</p>', plain)
        self.assertNotIn("bi-print-head\"", _one_section(placeholder("כרטיס"), category_mode="scroll"))

    def test_actions_menu_gathers_the_top_bar_buttons(self) -> None:
        # Off by default: each action is its own button, and there is no menu button.
        separate = _one_section(placeholder("כרטיס"), pdf_button=True)
        self.assertNotIn('id="actions"', separate)
        self.assertIn('class="bi-theme-switch" id="theme-toggle"', separate)
        self.assertIn('class="bi-pdf-btn" id="pdf-export"', separate)

        html = _one_section(placeholder("כרטיס"), pdf_button=True, actions_menu=True)
        bar = html[html.index('<header class="bi-topbar">'):html.index("</header>")]
        # One button that opens a menu, placed before the user chip.
        self.assertIn(
            '<button class="bi-actions__toggle" id="actions-toggle" type="button" aria-haspopup="menu" '
            'aria-expanded="false" aria-controls="actions-menu" aria-label="פעולות"', bar)
        self.assertLess(bar.index('id="actions"'), bar.index('class="bi-user"'))
        self.assertIn('<div class="bi-actions__menu" id="actions-menu" role="menu" aria-label="פעולות">', bar)
        # The stand-alone buttons are gone; the rows carry their ids, so each exists once.
        self.assertNotIn("bi-theme-switch", bar)
        self.assertNotIn("bi-pdf-btn", bar)
        self.assertEqual(html.count('id="theme-toggle"'), 1)
        self.assertEqual(html.count('id="pdf-export"'), 1)
        self.assertIn('id="theme-toggle" type="button" role="menuitemcheckbox" aria-checked="false" tabindex="-1"', bar)
        self.assertIn('id="pdf-export" type="button" role="menuitem" tabindex="-1"', bar)
        self.assertLess(bar.index('id="theme-toggle"'), bar.index('id="pdf-export"'))
        self.assertIn('<span class="bi-actions__label">מצב כהה</span>', bar)
        self.assertIn('<span class="bi-actions__label">ייצוא ל-PDF</span>', bar)

    def test_actions_menu_holds_only_what_the_dashboard_has(self) -> None:
        theme_only = _one_section(placeholder("כרטיס"), actions_menu=True)
        self.assertIn('id="actions"', theme_only)
        self.assertIn('id="theme-toggle"', theme_only)
        self.assertNotIn('id="pdf-export"', theme_only)
        pdf_only = _one_section(placeholder("כרטיס"), actions_menu=True, pdf_button=True, dark_mode=False)
        self.assertIn('id="pdf-export"', pdf_only)
        self.assertNotIn('id="theme-toggle"', pdf_only)
        # Nothing to hold: no button at all.
        empty = _one_section(placeholder("כרטיס"), actions_menu=True, dark_mode=False)
        self.assertNotIn('id="actions"', empty)
        self.assertNotIn('id="actions-toggle"', empty)

    def test_animation_is_on_by_default_and_can_be_turned_off(self) -> None:
        self.assertIn('data-animate="on"', _one_section(placeholder("כרטיס")))
        self.assertIn('data-animate="off"', _one_section(placeholder("כרטיס"), animate=False))

    def test_water_backdrop_is_on_by_default_and_can_be_turned_off(self) -> None:
        water = _one_section(placeholder("כרטיס"))
        self.assertIn('data-backdrop="water"', water)
        self.assertIn("--backdrop-base", water)
        self.assertIn("getContext('webgl'", water)  # assets/backdrop.js is inlined
        self.assertIsNone(EXTERNAL_REF.search(water))
        self.assertIn('data-backdrop="plain"', _one_section(placeholder("כרטיס"), backdrop="plain"))
        with self.assertRaises(ValueError):
            DashboardBuilder("x", backdrop="waves")

    def test_kpi_cards_line_up_next_to_cards_with_a_target(self) -> None:
        html = _one_section(kpi_card("עם יעד", 5, target=8), kpi_card("בלי יעד", 6), placeholder("גרף"))
        self.assertEqual(html.count('class="bi-card bi-stat bi-stat--no-target"'), 1)
        self.assertNotIn('class="bi-card bi-stat bi-stat--no-target"', _one_section(kpi_card("א", 5), kpi_card("ב", 6)))

    def test_demo_uses_the_new_components_and_stays_offline(self) -> None:
        import main

        html = main.build_dashboard(main.load_data()).build()
        components = extract_data(html)["components"].values()
        kinds = {spec["kind"] for spec in components}
        self.assertTrue({"switch", "ab_test", "kpi", "line", "bar"} <= kinds)
        self.assertTrue(any(spec["kind"] == "kpi" and spec["data"].get("target") for spec in components))
        self.assertTrue(any(spec["kind"] == "bar" and spec["data"].get("target") for spec in components))
        self.assertIn('id="pdf-export"', html)
        self.assertIn('class="bi-card-action bi-card-info"', html)
        self.assertIsNone(EXTERNAL_REF.search(html))


class OverviewTests(unittest.TestCase):
    def _dash(self, **options) -> DashboardBuilder:
        dash = DashboardBuilder("כותרת", **options)
        dash.set_takeaways(positive="טוב")
        first = dash.add_category("אימוץ", subtitle="מי משתמש.", icon="users")
        first.set_highlight("שיעור אימוץ", 14.2, value_format="percent")
        first.add_section("מבט על").add(placeholder("כרטיס"))
        first.add_section("פילוחים")
        dash.add_category("המרה", icon="funnel", anchor="conversion").add_section("משפך")
        return dash

    def _cards(self, html: str) -> list:
        return re.findall(r'<article class="bi-card bi-catcard".*?</article>', html, re.S)

    def test_no_overview_unless_asked_for(self) -> None:
        html = self._dash().build()
        self.assertEqual(self._cards(html), [])
        self.assertNotIn('data-kind="category_link"', html)

    def test_overview_is_the_first_page_with_a_card_per_category(self) -> None:
        dash = self._dash()
        home = dash.add_overview(subtitle="במבט אחד.")           # called last, shown first
        home.add_section("מדדי המפתח").add(kpi_card("משתמשים", 1200))
        html = dash.build()
        self.assertIs(dash.categories[0], home)
        # First in the menu, and the page that is open; the summary sits on it.
        self.assertLess(html.index('data-cat="cat-1"'), html.index('data-cat="cat-2"'))
        self.assertIn('<div class="bi-page is-current" id="cat-1">', html)
        self.assertIn('href="#cat-1" data-target="cat-1" aria-current="page" title="סקירה"', html)
        page = html[html.index('<div class="bi-page is-current" id="cat-1">'):html.index('<div class="bi-page" id="cat-2">')]
        self.assertIn("תקציר מנהלים", page)
        # The user's own section comes first, the category cards last, and both are in the menu.
        self.assertLess(page.index("מדדי המפתח"), page.index("קטגוריות המדידה"))
        self.assertIn('<span class="bi-nav__sublabel">קטגוריות המדידה</span>', html)
        cards = self._cards(page)
        self.assertEqual(len(cards), 2)
        self.assertEqual(len(self._cards(html)), 2)               # and nowhere else
        # Each card is one link to its category, with the category's own texts.
        self.assertIn('<a class="bi-catcard__link" href="#cat-2" data-target="cat-2">אימוץ</a>', cards[0])
        self.assertIn('<p class="bi-catcard__sub">מי משתמש.</p>', cards[0])
        self.assertIn('title="מבט על · פילוחים">מבט על · פילוחים</p>', cards[0])
        self.assertIn('href="#conversion" data-target="conversion">המרה</a>', cards[1])
        self.assertNotIn("bi-catcard__sub", cards[1])
        self.assertEqual(cards[0].count("<a "), 1)
        self.assertIn("--span:6;", cards[0])
        # The cards are navigation: the search does not count them as results.
        self.assertIn('<div class="bi-catcard__inner" data-no-search>', cards[0])

    def test_highlight_is_formatted_in_the_browser(self) -> None:
        dash = self._dash()
        dash.add_overview()
        html = dash.build()
        cards = self._cards(html)
        self.assertIn('<bdi class="bi-catcard__value"></bdi><span class="bi-catcard__label">שיעור אימוץ</span>', cards[0])
        self.assertNotIn("bi-catcard__metric", cards[1])           # no highlight was set
        links = [spec for spec in extract_data(html)["components"].values() if spec["kind"] == "category_link"]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["data"], {"highlight": {"value": 14.2, "format": "percent", "prefix": "", "suffix": ""}})

    def test_highlight_accepts_text_and_missing_values(self) -> None:
        dash = DashboardBuilder("כותרת")
        dash.add_overview()
        dash.add_category("א").set_highlight("סטטוס", "יציב")
        dash.add_category("ב").set_highlight("זמן", float("nan"), value_format="decimal", suffix=" שנ׳")
        dash.add_category("ג").set_highlight("הכנסה", 1250, prefix="₪")
        values = [
            spec["data"]["highlight"]
            for spec in extract_data(dash.build())["components"].values() if spec["kind"] == "category_link"
        ]
        self.assertEqual(values[0], {"value": "יציב", "format": "text", "prefix": "", "suffix": ""})
        self.assertEqual(values[1], {"value": None, "format": "decimal", "prefix": "", "suffix": " שנ׳"})
        self.assertEqual(values[2], {"value": 1250.0, "format": "auto", "prefix": "₪", "suffix": ""})

    def test_card_width_follows_the_number_of_categories(self) -> None:
        expected = {1: 6, 2: 6, 3: 4, 4: 3, 5: 4, 6: 4, 7: 3, 8: 3}
        for count, span in expected.items():
            dash = DashboardBuilder("כותרת")
            dash.add_overview()
            for index in range(count):
                dash.add_category(f"קטגוריה {index}")
            cards = self._cards(dash.build())
            self.assertEqual(len(cards), count)
            self.assertTrue(all(f"--span:{span};" in card for card in cards), (count, span))
        dash = DashboardBuilder("כותרת")
        dash.add_overview(links_col_span=12, links_title="לאן ממשיכים", links_subtitle="")
        dash.add_category("א")
        html = dash.build()
        self.assertIn("--span:12;", self._cards(html)[0])
        self.assertIn('<h2 class="bi-section__title">לאן ממשיכים</h2></header>', html)

    def test_overview_alone_and_in_scroll_mode(self) -> None:
        alone = DashboardBuilder("כותרת")
        alone.add_overview().add_section("מדדים").add(placeholder("כרטיס"))
        html = alone.build()
        self.assertEqual(self._cards(html), [])                    # no categories: no cards section
        self.assertNotIn("קטגוריות המדידה</h2>", html)
        scroll = self._dash(category_mode="scroll")
        scroll.add_overview(title="פתיחה", icon="dashboard", anchor="home")
        html = scroll.build()
        self.assertIn('<div class="bi-page is-current" id="home">', html)
        self.assertIn(">פתיחה</h2>", html)
        self.assertEqual(len(self._cards(html)), 2)
        self.assertIn('href="#cat-1" data-target="cat-1">אימוץ</a>', html)

    def test_building_twice_gives_the_same_page(self) -> None:
        dash = self._dash(generated_at=dt.datetime(2026, 11, 30, 9, 0))
        dash.add_overview()
        self.assertEqual(dash.build(), dash.build())
        self.assertEqual(len(dash.categories[0].sections), 0)      # the cards section is not stored

    def test_bad_overview_input_is_refused(self) -> None:
        dash = self._dash()
        dash.add_overview()
        with self.assertRaises(ValueError):
            dash.add_overview()                                    # one overview per dashboard
        with self.assertRaises(ValueError):
            DashboardBuilder("x").add_overview(icon="nope")
        with self.assertRaises(ValueError):
            DashboardBuilder("x").add_overview(links_title=" ")
        with self.assertRaises(ValueError):
            DashboardBuilder("x").add_overview(links_col_span=13)
        category = DashboardBuilder("x").add_category("א")
        with self.assertRaises(ValueError):
            category.set_highlight("", 1)
        with self.assertRaises(ValueError):
            category.set_highlight("מדד", 1, value_format="money")
        with self.assertRaises(ValueError):
            category.set_highlight("מדד", True)
        self.assertIs(category.set_highlight("מדד", 1), category)  # chainable

    def test_texts_on_the_cards_are_escaped(self) -> None:
        dash = DashboardBuilder("כותרת")
        dash.add_overview()
        cat = dash.add_category('<b>"א"</b>', subtitle="<i>ב</i>")
        cat.set_highlight("<u>ג</u>", 1)
        cat.add_section("<s>ד</s>")
        card = self._cards(dash.build())[0]
        for raw in ("<b>", "<i>", "<u>", "<s>"):
            self.assertNotIn(raw, card)


class IconTests(unittest.TestCase):
    def test_every_listed_icon_can_be_used_for_a_category(self) -> None:
        import xml.etree.ElementTree as ET

        import layout

        self.assertEqual(len(set(layout.ICON_NAMES)), len(layout.ICON_NAMES))
        dash = DashboardBuilder("x")
        for name in layout.ICON_NAMES:
            self.assertIn(name, layout._ICONS)
            ET.fromstring(f"<svg>{layout._ICONS[name]}</svg>")       # well-formed markup
            dash.add_category(f"category {name}", icon=name).add_section("s")
        html = dash.build()
        for name in ("home", "headphones", "document", "phone", "smartphone", "sound", "fault",
                     "microphone", "singer_mic", "message", "image", "gallery", "virus"):
            self.assertIn(layout._ICONS[name], html)


if __name__ == "__main__":
    unittest.main()
