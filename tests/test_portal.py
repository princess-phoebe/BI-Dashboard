"""Unit tests for portal.py. Mock data only."""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from layout import PALETTES, DashboardBuilder, placeholder  # noqa: E402
from portal import (  # noqa: E402
    DEFAULT_TOPIC,
    PortalBuilder,
    _palette_ramps,
    build_portal,
    read_dashboard,
)


def _dashboard(title: str, palette: str = "green", built: dt.datetime = dt.datetime(2026, 12, 1, 9, 30)) -> str:
    dash = DashboardBuilder(title, subtitle="תת כותרת", data_period="נובמבר 2026",
                            palette=palette, generated_at=built, embed_font=False)
    sec = dash.add_category("אימוץ", icon="users").add_section("מספרים")
    sec.add(placeholder("א"), col_span=6)
    sec.add(placeholder("ב"), col_span=6)
    dash.add_category("המרה", icon="funnel")
    return dash.build()


class MetadataTests(unittest.TestCase):
    def test_dashboard_carries_portal_metadata(self) -> None:
        html = _dashboard("דשבורד", palette="teal")
        meta = json.loads(re.search(r'id="bi-portal-meta">(.*?)</script>', html).group(1))
        self.assertEqual(meta["title"], "דשבורד")
        self.assertEqual(meta["palette"], "teal")
        self.assertEqual(meta["generated_at"], "2026-12-01T09:30")
        self.assertEqual([c["title"] for c in meta["categories"]], ["אימוץ", "המרה"])
        self.assertEqual(meta["layout"], [["placeholder", 6], ["placeholder", 6]])

    def test_read_dashboard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.html"
            path.write_text(_dashboard("שם </script> מסוכן"), encoding="utf-8")
            entry = read_dashboard(path)
            self.assertEqual(entry.title, "שם </script> מסוכן")
            self.assertEqual(entry.period, "נובמבר 2026")
            self.assertEqual(entry.updated, dt.datetime(2026, 12, 1, 9, 30))
            self.assertEqual(entry.pages, ["אימוץ", "המרה"])
            self.assertTrue(entry.framework)

    def test_other_html_is_read_by_its_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "other.html"
            path.write_text("<html><head><title>דוח &amp; ישן</title></head></html>", encoding="utf-8")
            entry = read_dashboard(path)
            self.assertEqual(entry.title, "דוח & ישן")
            self.assertFalse(entry.framework)
            self.assertIsNotNone(entry.updated)


class PortalTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "חיפוש").mkdir()
        (self.root / "_drafts").mkdir()
        (self.root / "חיפוש" / "חכם.html").write_text(_dashboard("חיפוש חכם", "blue"), encoding="utf-8")
        (self.root / "top.html").write_text(_dashboard("מדדים", built=dt.datetime(2026, 12, 5)), encoding="utf-8")
        (self.root / "_drafts" / "x.html").write_text(_dashboard("טיוטה"), encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_folder_scan_topics_and_links(self) -> None:
        out = build_portal(self.root, embed_font=False)
        html = out.read_text(encoding="utf-8")
        self.assertIn("חיפוש חכם", html)
        self.assertNotIn("טיוטה", html)             # _drafts is skipped
        self.assertIn('href="%D7%97%D7%99%D7%A4%D7%95%D7%A9/%D7%97%D7%9B%D7%9D.html"', html)
        self.assertIn('href="top.html"', html)
        self.assertIn(f'data-topic="{DEFAULT_TOPIC}"', html)
        # the portal does not list itself on a second build
        out = build_portal(self.root, embed_font=False)
        self.assertEqual(out.read_text(encoding="utf-8").count('class="pt-card"'), 2)

    def test_portal_json_details(self) -> None:
        (self.root / "portal.json").write_text(json.dumps({
            "title": "הפורטל שלי",
            "topics": ["חיפוש"],
            "dashboards": {
                "top.html": {"owner": "דנה", "audience": ["PM", 'רמ"ד'], "topic": "מוצר"},
                "חיפוש/חכם.html": {"hidden": True},
            },
        }, ensure_ascii=False), encoding="utf-8")
        html = build_portal(self.root, embed_font=False).read_text(encoding="utf-8")
        self.assertIn("<title>הפורטל שלי</title>", html)
        self.assertNotIn("חיפוש חכם", html)
        self.assertIn("דנה", html)
        self.assertIn("רמ&quot;ד", html)
        self.assertIn('data-topic="מוצר"', html)

    def test_offline_and_single_file(self) -> None:
        html = build_portal(self.root).read_text(encoding="utf-8")
        self.assertNotRegex(html, r"(?i)(src|href)=\"https?:")
        self.assertNotRegex(html, r"\b(fetch|XMLHttpRequest|WebSocket)\b")
        self.assertIn('<meta name="generator" content="bi-dashboard-portal">', html)

    def test_cards_sorted_newest_first_and_topic_order(self) -> None:
        portal = PortalBuilder(topic_order=[DEFAULT_TOPIC], embed_font=False)
        portal.add_folder(self.root)
        self.assertEqual(portal.topics(), [DEFAULT_TOPIC, "חיפוש"])
        html = portal.build(self.root)
        self.assertLess(html.index('data-topic="כללי"'), html.index('data-topic="חיפוש"'))

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            PortalBuilder(palette="red")
        with self.assertRaises(ValueError):
            PortalBuilder(theme="dark", dark_mode=False)
        with self.assertRaises(FileNotFoundError):
            PortalBuilder().add_folder(self.root / "missing")


class SketchTests(unittest.TestCase):
    def test_every_palette_has_a_ramp(self) -> None:
        ramps = _palette_ramps()
        for palette in PALETTES:
            self.assertTrue({"100", "400", "600", "900"} <= set(ramps[palette]), palette)

    def test_sketch_is_stable_between_builds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.html"
            path.write_text(_dashboard("קבוע"), encoding="utf-8")
            sketches = []
            for _ in range(2):
                portal = PortalBuilder(embed_font=False)
                portal.add_dashboard(path)
                sketches.append(re.search(r'<svg class="pt-sketch".*?</svg>', portal.build(tmp), re.S).group(0))
            self.assertEqual(sketches[0], sketches[1])


if __name__ == "__main__":
    unittest.main()
