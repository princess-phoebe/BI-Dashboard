"""Unit tests for embed.py. Mock data only."""

from __future__ import annotations

import sys
import unittest
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from embed import SANDBOX_FULL, SANDBOX_ISOLATED, SANDBOX_WITH_PRINT, host_page, iframe_tag  # noqa: E402
from layout import DashboardBuilder  # noqa: E402


class IframeTagTests(unittest.TestCase):
    def test_srcdoc_holds_the_whole_document(self) -> None:
        html = DashboardBuilder('a "quoted" & <b>title</b>').build()
        tag = iframe_tag(html)
        self.assertTrue(tag.startswith("<iframe ") and tag.endswith("></iframe>"))
        value = tag.split('srcdoc="', 1)[1].split('"', 1)[0]
        self.assertNotIn("<", value)                       # escaped: one valid attribute value
        self.assertEqual(unescape(value), html)            # and the browser gets it back intact
        self.assertIn('sandbox="allow-scripts allow-same-origin allow-downloads"', tag)
        self.assertIn('allow="clipboard-write"', tag)
        self.assertIn("height:100vh", tag)
        self.assertIn("width:100%", tag)
        self.assertIn("border:0", tag)

    def test_src_height_and_sandbox_options(self) -> None:
        tag = iframe_tag(src="dash.html?user=A&x=1", height=900, width="80%", title="T", element_id="d1",
                         sandbox=SANDBOX_ISOLATED)
        self.assertIn('src="dash.html?user=A&amp;x=1"', tag)
        self.assertNotIn("srcdoc", tag)
        self.assertIn("height:900px", tag)
        self.assertIn("width:80%", tag)
        self.assertIn('id="d1"', tag)
        self.assertIn('title="T"', tag)
        self.assertIn('sandbox="allow-scripts allow-downloads"', tag)
        self.assertNotIn("sandbox=", iframe_tag("<p>x</p>", sandbox=None))
        self.assertIn("height:calc(100vh - 64px)", iframe_tag("<p>x</p>", height="calc(100vh - 64px)"))
        self.assertEqual(list(SANDBOX_FULL), ["allow-scripts", "allow-same-origin", "allow-downloads"])
        # The "export to PDF" button opens the print window, which needs one more permission.
        self.assertEqual(list(SANDBOX_WITH_PRINT), [*SANDBOX_FULL, "allow-modals"])
        self.assertIn('sandbox="allow-scripts allow-same-origin allow-downloads allow-modals"',
                      iframe_tag("<p>x</p>", sandbox=SANDBOX_WITH_PRINT))

    def test_bad_input_is_refused(self) -> None:
        for kwargs in (
            {},                                              # neither html nor src
            {"html": "<p>x</p>", "src": "a.html"},           # both
            {"html": "   "},
            {"html": "<p>x</p>", "height": 0},
            {"html": "<p>x</p>", "height": '100vh" onload="x'},
            {"html": "<p>x</p>", "sandbox": ["allow-downloads"]},      # the charts need scripts
            {"html": "<p>x</p>", "sandbox": "allow-scripts"},          # a string, not a list
        ):
            with self.assertRaises(ValueError):
                iframe_tag(**kwargs)  # type: ignore[arg-type]

    def test_host_page_wraps_the_tag(self) -> None:
        tag = iframe_tag("<p>x</p>")
        page = host_page(tag, title="Demo")
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn('<html lang="he" dir="rtl">', page)
        self.assertIn("<title>Demo</title>", page)
        self.assertIn(tag, page)


if __name__ == "__main__":
    unittest.main()
