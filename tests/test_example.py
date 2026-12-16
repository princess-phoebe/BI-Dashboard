"""The example dashboard must keep showing everything the framework can do.

``example_dashboard.py`` is the reference a person copies from, so these tests fail
when a component, or one option of a component, is added to the framework and not
to the example. Run from the project folder with::

    python -m unittest discover -s tests -v

Uses only the Standard Library (``unittest``, ``ast``, ``inspect``) and pandas.
"""
from __future__ import annotations

import ast
import inspect
import json
import re
import sys
import unittest
import warnings
from pathlib import Path
from typing import Callable, Dict, Set

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

import charts_advanced  # noqa: E402
import charts_basic  # noqa: E402
import example_dashboard  # noqa: E402
import layout  # noqa: E402

EXTERNAL_REF = re.compile(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import""", re.I)

# Every public function that returns a card.
COMPONENT_FUNCTIONS: Dict[str, Callable] = {
    **{name: getattr(charts_basic, name) for name in charts_basic.__all__},
    **{name: getattr(charts_advanced, name) for name in charts_advanced.__all__},
    "switchable": layout.switchable,
    "placeholder": layout.placeholder,
}
# The calls that build the page around the cards. ``set_takeaways`` has the same
# options on the dashboard and on a section.
LAYOUT_CALLS: Dict[str, Callable] = {
    "DashboardBuilder": layout.DashboardBuilder.__init__,
    "add_category": layout.DashboardBuilder.add_category,
    "add_overview": layout.DashboardBuilder.add_overview,
    "set_highlight": layout.Category.set_highlight,
    "add_section": layout.Category.add_section,
    "set_takeaways": layout.Section.set_takeaways,
    "add": layout.Section.add,
    "explain": layout.Component.explain,
}


def parameters(function: Callable) -> list:
    return [name for name in inspect.signature(function).parameters if name != "self"]


def options_used() -> Dict[str, Set[str]]:
    """Map each function called in the example to the options it is called with."""
    known = {**COMPONENT_FUNCTIONS, **LAYOUT_CALLS}
    used: Dict[str, Set[str]] = {}
    tree = ast.parse((PROJECT / "example_dashboard.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        if name not in known:
            continue
        names = parameters(known[name])
        seen = used.setdefault(name, set())
        seen.update(names[: len(node.args)])                       # positional arguments
        seen.update(keyword.arg for keyword in node.keywords if keyword.arg)
    return used


def build() -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error")                             # a warning is a mistake in the example
        return example_dashboard.build_dashboard(*example_dashboard.load_tables()).build()


def components(html: str) -> list:
    match = re.search(r'<script type="application/json" id="dashboard-data">(.*?)</script>', html, re.S)
    assert match, "data block not found"
    return list(json.loads(match.group(1))["components"].values())


class ExampleDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = build()
        cls.components = components(cls.html)

    def test_it_builds_one_offline_file_from_two_tables(self) -> None:
        tables = example_dashboard.load_tables()
        self.assertEqual(len(tables), 2)
        self.assertTrue(self.html.startswith("<!DOCTYPE html>"))
        self.assertIsNone(EXTERNAL_REF.search(self.html))

    def test_every_component_function_is_used(self) -> None:
        used = options_used()
        missing = sorted(set(COMPONENT_FUNCTIONS) - set(used))
        self.assertEqual(missing, [], "add an example of these to example_dashboard.py")

    def test_every_option_of_every_function_is_shown(self) -> None:
        used = options_used()
        missing = {}
        for name, function in {**COMPONENT_FUNCTIONS, **LAYOUT_CALLS}.items():
            left = [option for option in parameters(function) if option not in used.get(name, set())]
            if left:
                missing[name] = left
        self.assertEqual(missing, {}, "these options are not shown in example_dashboard.py")

    def test_every_kind_of_card_reaches_the_page(self) -> None:
        kinds = {spec["kind"] for spec in self.components}
        kinds |= {option["kind"] for spec in self.components if spec["kind"] == "switch"
                  for option in spec["data"]["options"]}
        expected = {"kpi", "table", "line", "bar", "grouped_bar", "stacked_bar", "stacked_bar_100",
                    "horizontal_bar", "pie", "funnel", "funnel_compare", "waterfall", "heatmap", "treemap",
                    "box",
                    "ab_test", "switch", "category_link"}
        self.assertEqual(expected - kinds, set())

    def test_the_special_states_are_shown(self) -> None:
        verdicts = {spec["data"]["verdict"] for spec in self.components if spec["kind"] == "ab_test"}
        self.assertIn("small", verdicts)                           # the "sample too small" card
        self.assertTrue(verdicts - {"small"})                      # and a card with a real verdict
        self.assertIn("אין נתונים להצגה בטווח שנבחר", self.html)      # the empty state
        self.assertIn('id="pdf-export"', self.html)                # the optional PDF button
        self.assertIn('id="actions-toggle"', self.html)            # the optional actions menu
        self.assertIn('class="bi-card-action bi-card-info"', self.html)                # "how is this calculated"
        self.assertIn("גרף שעוד לא נבנה", self.html)                 # the placeholder card
        self.assertTrue(any(spec["kind"] == "pie" and spec["data"].get("details") for spec in self.components))

    def test_the_overview_page_opens_the_dashboard(self) -> None:
        self.assertIn('<div class="bi-page is-current" id="home">', self.html)
        cards = re.findall(r'<article class="bi-card bi-catcard".*?</article>', self.html, re.S)
        self.assertEqual(len(cards), 4)                            # one card per category
        self.assertEqual(sum("bi-catcard__metric" in card for card in cards), 3)    # one has no number


if __name__ == "__main__":
    unittest.main()
