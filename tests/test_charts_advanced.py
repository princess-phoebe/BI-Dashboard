"""Unit tests for charts_advanced.py. Mock data only."""

from __future__ import annotations

import sys
import unittest
import warnings
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from charts_advanced import (  # noqa: E402
    ab_test_card, box_plot, cohort_heatmap, funnel_chart, funnel_compare_chart, pie_chart, treemap_chart,
    waterfall_chart,
)
from charts_basic import OTHER_LABEL  # noqa: E402
from layout import DashboardBuilder  # noqa: E402
from utils import EMPTY_MESSAGE  # noqa: E402


class PieTests(unittest.TestCase):
    def test_slices_are_sorted_and_folded(self) -> None:
        frame = pd.DataFrame({"c": list("abcdefg"), "v": [10, 40, 5, 20, 15, 6, 4]})
        chart = pie_chart(frame, "c", "v")
        self.assertEqual(chart.kind, "pie")
        self.assertEqual(chart.data["labels"], ["b", "d", "e", "a", OTHER_LABEL])
        self.assertEqual(chart.data["values"][-1], 15.0)           # c + f + g
        self.assertAlmostEqual(sum(chart.data["shares"]), 100.0, places=1)
        self.assertEqual(chart.data["total"], 100.0)
        self.assertEqual(chart.export["rows"][0], ["b", 40.0, 40.0])
        three = pie_chart(frame, "c", "v", max_slices=3, donut=False)
        self.assertEqual(three.data["labels"], ["b", "d", OTHER_LABEL])
        self.assertFalse(three.data["donut"])

    def test_detail_column_adds_a_breakdown_per_slice(self) -> None:
        frame = pd.DataFrame({
            "dept": ["a", "a", "a", "b", "b", "c", "d", "e", "f", "f", "g"],
            "team": ["a1", "a2", "a3", "b1", None, "c1", "d1", "e1", "f1", "f2", "g1"],
            "users": [10, 20, 5, 30, 10, 8, 6, 4, 2, 1, 0],
        })
        chart = pie_chart(frame, "dept", "users", detail="team", max_slices=4,
                          category_label="Dept", detail_label="Team")
        self.assertEqual(chart.data["labels"], ["b", "a", "c", OTHER_LABEL])
        details = chart.data["details"]
        self.assertEqual(len(details), 4)                         # one breakdown per slice
        self.assertEqual(details[1]["labels"], ["a2", "a1", "a3"])   # largest first
        self.assertEqual(details[1]["total"], 35.0)               # = the slice it opens
        self.assertAlmostEqual(sum(details[1]["shares"]), 100.0, places=1)
        self.assertEqual(details[0]["labels"], ["b1", "ללא שיוך"])   # a missing team keeps its value
        # "Other" opens into the categories that were summed into it.
        self.assertEqual(details[3]["labels"], ["d", "e", "f"])
        self.assertEqual(details[3]["total"], chart.data["values"][3])
        # Excel: the full breakdown, nothing folded, with both shares.
        self.assertEqual([c["label"] for c in chart.export["columns"]][:2], ["Dept", "Team"])
        self.assertEqual(chart.export["rows"][0], ["b", "b1", 30.0, 75.0, 31.25])
        self.assertEqual(len(chart.export["rows"]), 10)
        self.assertIn("a2", chart.search_terms)
        # Without detail nothing changes.
        plain = pie_chart(frame, "dept", "users")
        self.assertNotIn("details", plain.data)
        self.assertEqual(len(plain.export["columns"]), 3)
        with self.assertRaises(ValueError):
            pie_chart(frame, "dept", "users", detail="missing")

    def test_a_category_named_other_is_not_mistaken_for_the_folded_slice(self) -> None:
        frame = pd.DataFrame({"c": [OTHER_LABEL, "x"], "t": ["o1", "x1"], "v": [9, 1]})
        chart = pie_chart(frame, "c", "v", detail="t")
        self.assertEqual(chart.data["labels"], [OTHER_LABEL, "x"])
        self.assertEqual(chart.data["details"][0]["labels"], ["o1"])

    def test_bad_values_are_left_out(self) -> None:
        frame = pd.DataFrame({"c": ["a", "b", "c", "d"], "v": [5, 0, None, -3]})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            chart = pie_chart(frame, "c", "v")
        self.assertEqual(chart.data["labels"], ["a"])
        self.assertEqual(chart.data["shares"], [100.0])
        self.assertTrue(caught)
        self.assertIn(EMPTY_MESSAGE, pie_chart(pd.DataFrame({"c": ["a"], "v": [0]}), "c", "v").html)
        self.assertIn(EMPTY_MESSAGE, pie_chart(pd.DataFrame(), "c", "v").html)
        with self.assertRaises(ValueError):
            pie_chart(frame, "c", "v", max_slices=9)


class FunnelTests(unittest.TestCase):
    def test_conversion_between_stages(self) -> None:
        frame = pd.DataFrame({"stage": ["a", "b", "c"], "users": [200, 100, 25]})
        chart = funnel_chart(frame, "stage", "users")
        self.assertEqual(chart.data["labels"], ["a", "b", "c"])     # row order, never sorted
        self.assertEqual(chart.data["of_previous"], [None, 50.0, 25.0])
        self.assertEqual(chart.data["of_first"], [100.0, 50.0, 12.5])
        self.assertEqual(chart.export["rows"][2], ["c", 25.0, 25.0, 12.5])

    def test_zero_and_missing_stages_do_not_crash(self) -> None:
        frame = pd.DataFrame({"stage": ["a", "b", "c"], "users": [0, 10, None]})
        chart = funnel_chart(frame, "stage", "users")
        self.assertEqual(chart.data["of_previous"], [None, None, None])   # division by zero / missing
        self.assertTrue(chart.data["show_values"])
        self.assertFalse(funnel_chart(frame, "stage", "users", show_values=False).data["show_values"])
        self.assertIn(EMPTY_MESSAGE, funnel_chart(pd.DataFrame(), "stage", "users").html)
        with self.assertRaises(ValueError):
            funnel_chart(pd.DataFrame({"stage": ["a"], "users": [-1]}), "stage", "users")


class FunnelCompareTests(unittest.TestCase):
    OLD = pd.DataFrame({"stage": ["a", "b", "c"], "users": [200, 100, 25]})
    NEW = pd.DataFrame({"stage": ["a", "b", "c"], "users": [400, 240, 48]})

    def test_rates_and_changes_of_two_periods(self) -> None:
        chart = funnel_compare_chart(self.OLD, self.NEW, "stage", "users", previous_label="old", current_label="new")
        data = chart.data
        self.assertEqual(chart.kind, "funnel_compare")
        self.assertEqual(data["labels"], ["a", "b", "c"])
        before, after = data["periods"]
        self.assertEqual((before["role"], before["label"], after["role"], after["label"]),
                         ("previous", "old", "current", "new"))
        self.assertEqual(before["values"], [200.0, 100.0, 25.0])
        self.assertEqual(before["of_previous"], [None, 50.0, 25.0])
        self.assertEqual(before["of_first"], [100.0, 50.0, 12.5])
        self.assertEqual(after["of_previous"], [None, 60.0, 20.0])
        self.assertEqual(after["of_first"], [100.0, 60.0, 12.0])
        # Changes: volume in percent, the two rates in percentage points.
        self.assertEqual(data["change"]["values"], [100.0, 140.0, 92.0])
        self.assertEqual(data["change"]["of_previous"], [None, 10.0, -5.0])
        self.assertEqual(data["change"]["of_first"], [0.0, 10.0, -0.5])
        self.assertEqual(data["overall"], {"previous": 12.5, "current": 12.0, "change": -0.5})
        self.assertEqual(data["scale"], "share")
        self.assertTrue(data["show_values"])
        self.assertEqual(len(chart.export["columns"]), 10)
        self.assertEqual(chart.export["rows"][1], ["b", 100.0, 240.0, 140.0, 50.0, 60.0, 10.0, 50.0, 60.0, 10.0])
        self.assertIn("old", chart.search_terms)

    def test_rows_of_one_stage_are_combined_and_the_current_order_wins(self) -> None:
        old = pd.DataFrame({"stage": ["b", "a", "a"], "users": [50, 60, 40]})          # another order, split rows
        chart = funnel_compare_chart(old, self.NEW.iloc[:2], "stage", "users")
        self.assertEqual(chart.data["labels"], ["a", "b"])
        self.assertEqual(chart.data["periods"][0]["values"], [100.0, 50.0])
        mean = funnel_compare_chart(old, self.NEW.iloc[:2], "stage", "users", agg="mean", scale="value", show_values=False)
        self.assertEqual(mean.data["periods"][0]["values"], [50.0, 50.0])
        self.assertEqual(mean.data["scale"], "value")
        self.assertFalse(mean.data["show_values"])

    def test_stages_that_exist_in_one_period_only(self) -> None:
        new = pd.DataFrame({"stage": ["a", "x", "b"], "users": [400, 300, 240]})
        chart = funnel_compare_chart(self.OLD.iloc[:2], new, "stage", "users")
        self.assertEqual(chart.data["periods"][0]["values"], [200.0, None, 100.0])
        self.assertEqual(chart.data["periods"][0]["of_previous"], [None, None, None])   # nothing to divide by
        self.assertEqual(chart.data["change"]["of_previous"], [None, None, None])
        self.assertEqual(chart.data["change"]["of_first"], [0.0, None, 10.0])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            dropped = funnel_compare_chart(self.OLD, self.NEW.iloc[:2], "stage", "users")    # "c" is only in the old table
        self.assertEqual(dropped.data["labels"], ["a", "b"])
        self.assertTrue(any("only in previous_df" in str(w.message) for w in caught))

    def test_empty_periods_zeros_and_bad_input(self) -> None:
        empty = pd.DataFrame()
        self.assertIn(EMPTY_MESSAGE, funnel_compare_chart(empty, empty, "stage", "users").html)
        only_new = funnel_compare_chart(empty, self.NEW, "stage", "users")              # no earlier period yet
        self.assertEqual(only_new.data["periods"][0]["values"], [None, None, None])
        self.assertEqual(only_new.data["periods"][1]["of_first"], [100.0, 60.0, 12.0])
        self.assertEqual(only_new.data["overall"], {"previous": None, "current": 12.0, "change": None})
        only_old = funnel_compare_chart(self.OLD, None, "stage", "users")
        self.assertEqual(only_old.data["labels"], ["a", "b", "c"])
        self.assertEqual(only_old.data["periods"][1]["values"], [None, None, None])
        zeros = funnel_compare_chart(self.OLD, pd.DataFrame({"stage": ["a", "b", "c"], "users": [0, 0, 0]}), "stage", "users")
        self.assertEqual(zeros.data["periods"][1]["of_first"], [None, None, None])     # division by zero
        self.assertEqual(zeros.data["change"]["values"], [-100.0, -100.0, -100.0])
        one_stage = funnel_compare_chart(self.OLD.iloc[:1], self.NEW.iloc[:1], "stage", "users")
        self.assertEqual(one_stage.data["overall"], {"previous": None, "current": None, "change": None})
        for kwargs in ({"scale": "log"}, {"value_format": "nope"}, {"previous_label": " "},
                       {"previous_label": "x", "current_label": "x"}):
            with self.assertRaises(ValueError):
                funnel_compare_chart(self.OLD, self.NEW, "stage", "users", **kwargs)
        with self.assertRaises(ValueError):
            funnel_compare_chart(self.OLD, self.NEW, "stage", "missing")
        with self.assertRaises(ValueError):
            funnel_compare_chart(pd.DataFrame({"stage": ["a"], "users": [-1]}), self.NEW, "stage", "users")

    def test_it_builds_into_a_dashboard(self) -> None:
        dash = DashboardBuilder("x")
        dash.add_category("c").add_section("s").add(funnel_compare_chart(self.OLD, self.NEW, "stage", "users"))
        html = dash.build()
        self.assertIn('data-kind="funnel_compare"', html)
        self.assertIn("Dash.register('funnel_compare'", html)


class WaterfallTests(unittest.TestCase):
    def test_running_total(self) -> None:
        frame = pd.DataFrame({"cause": ["new", "lost", "gap", "back"], "change": [30, -50, None, 5]})
        chart = waterfall_chart(frame, "cause", "change", start_value=100, start_label="Start", total_label="End")
        steps = chart.data["steps"]
        self.assertEqual([s["label"] for s in steps], ["Start", "new", "lost", "back", "End"])
        self.assertEqual([s["kind"] for s in steps], ["total", "up", "down", "up", "total"])
        self.assertEqual([(s["start"], s["end"]) for s in steps],
                         [(0.0, 100.0), (100.0, 130.0), (130.0, 80.0), (80.0, 85.0), (0.0, 85.0)])
        self.assertEqual(chart.export["rows"][0], ["Start", None, 100.0])
        self.assertEqual(chart.export["rows"][2], ["lost", -50.0, 80.0])

    def test_without_opening_or_closing_bars(self) -> None:
        frame = pd.DataFrame({"cause": ["a", "b"], "change": [-5, 2]})
        chart = waterfall_chart(frame, "cause", "change", total_label=None)
        self.assertEqual([s["kind"] for s in chart.data["steps"]], ["down", "up"])
        self.assertEqual(chart.data["steps"][1]["end"], -3.0)
        empty = waterfall_chart(pd.DataFrame({"cause": ["a"], "change": [None]}), "cause", "change")
        self.assertIn(EMPTY_MESSAGE, empty.html)

    def test_components_build_into_a_dashboard(self) -> None:
        frame = pd.DataFrame({"c": ["a", "b"], "v": [3, 1]})
        dash = DashboardBuilder("x")
        section = dash.add_category("c").add_section("s")
        section.add(pie_chart(frame, "c", "v")).add(funnel_chart(frame, "c", "v")).add(waterfall_chart(frame, "c", "v"))
        html = dash.build()
        for kind in ("pie", "funnel", "waterfall"):
            self.assertIn(f'data-kind="{kind}"', html)
            self.assertIn(f"Dash.register('{kind}'", html)


class CohortHeatmapTests(unittest.TestCase):
    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame({
            "cohort": ["w1", "w1", "w1", "w2", "w2", "w3"],
            "week": [0, 1, 2, 0, 1, 0],
            "rate": [100, 50, 40, 100, 60, 100],
            "users": [200, 200, 200, 300, 300, 150],
        })

    def test_pivot_keeps_the_triangle_shape(self) -> None:
        chart = cohort_heatmap(self._frame(), "cohort", "week", "rate", size="users", period_prefix="Week")
        self.assertEqual(chart.kind, "heatmap")
        self.assertEqual(chart.data["cohorts"], ["w1", "w2", "w3"])
        self.assertEqual(chart.data["periods"], ["Week 0", "Week 1", "Week 2"])
        self.assertEqual(chart.data["values"],
                         [[100.0, 50.0, 40.0], [100.0, 60.0, None], [100.0, None, None]])
        self.assertEqual(chart.data["sizes"], [200.0, 300.0, 150.0])
        # The first period is always 100%, so it does not stretch the colour scale.
        self.assertEqual(chart.data["domain"], [40.0, 60.0])
        self.assertTrue(chart.data["show_values"])
        self.assertEqual(chart.export["rows"][1], ["w2", 300.0, 100.0, 60.0, None])

    def test_without_sizes_and_empty(self) -> None:
        chart = cohort_heatmap(self._frame(), "cohort", "week", "rate", show_values=False)
        self.assertIsNone(chart.data.get("sizes"))
        self.assertFalse(chart.data["show_values"])
        self.assertEqual(len(chart.export["columns"]), 4)
        self.assertIn(EMPTY_MESSAGE, cohort_heatmap(pd.DataFrame(), "cohort", "week", "rate").html)
        with self.assertRaises(ValueError):
            cohort_heatmap(self._frame(), "cohort", "week", "missing")


class TreemapTests(unittest.TestCase):
    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame({
            "topic": list("abcdef"), "searches": [50, 30, 10, 5, 3, 2],
            "area": ["x", "x", "y", "y", "z", "z"],
        })

    def test_groups_and_shares(self) -> None:
        chart = treemap_chart(self._frame(), "topic", "searches", group="area")
        self.assertEqual(chart.kind, "treemap")
        self.assertTrue(chart.data["grouped"])
        self.assertEqual([g["name"] for g in chart.data["groups"]], ["x", "y", "z"])
        self.assertEqual([g["slot"] for g in chart.data["groups"]], [1, 2, 3])
        self.assertEqual([g["total"] for g in chart.data["groups"]], [80.0, 15.0, 5.0])
        shares = [item["share"] for g in chart.data["groups"] for item in g["items"]]
        self.assertAlmostEqual(sum(shares), 100.0, places=1)
        self.assertEqual(chart.export["rows"][0], ["x", "a", 50.0, 50.0])

    def test_flat_top_n_and_bad_values(self) -> None:
        chart = treemap_chart(self._frame(), "topic", "searches", top_n=3)
        self.assertFalse(chart.data["grouped"])
        labels = [item["label"] for g in chart.data["groups"] for item in g["items"]]
        self.assertEqual(labels, ["a", "b", "c", OTHER_LABEL])
        self.assertEqual(chart.data["total"], 100.0)
        bad = pd.DataFrame({"topic": ["a", "b", "c"], "searches": [4, None, -2]})
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            kept = treemap_chart(bad, "topic", "searches")
        self.assertEqual([item["label"] for g in kept.data["groups"] for item in g["items"]], ["a"])
        self.assertIn(EMPTY_MESSAGE, treemap_chart(pd.DataFrame(), "topic", "searches").html)


class BoxPlotTests(unittest.TestCase):
    def test_quartiles_whiskers_and_outliers(self) -> None:
        frame = pd.DataFrame({"c": ["a"] * 9 + ["b"] * 5, "v": [1, 2, 3, 4, 5, 6, 7, 8, 100, 2, 2, 2, 2, 2]})
        chart = box_plot(frame, "c", "v")
        self.assertEqual(chart.kind, "box")
        self.assertEqual(chart.data["labels"], ["a", "b"])
        first, second = chart.data["boxes"]
        self.assertEqual((first["q1"], first["median"], first["q3"]), (3.0, 5.0, 7.0))
        self.assertEqual((first["low"], first["high"]), (1.0, 8.0))   # whiskers stop at 1.5 x IQR
        self.assertEqual(first["outliers"], [100.0])
        self.assertEqual(first["n"], 9)
        self.assertEqual((second["low"], second["median"], second["high"]), (2.0, 2.0, 2.0))
        self.assertEqual(chart.export["rows"][0][:2], ["a", 9])

    def test_outliers_are_capped_but_counted(self) -> None:
        values = [10.0] * 50 + [float(1000 + i) for i in range(12)]
        frame = pd.DataFrame({"c": ["a"] * len(values), "v": values})
        chart = box_plot(frame, "c", "v", max_outliers=5)
        box = chart.data["boxes"][0]
        self.assertEqual(len(box["outliers"]), 5)
        self.assertEqual(box["outlier_count"], 12)
        self.assertIn(EMPTY_MESSAGE, box_plot(pd.DataFrame(), "c", "v").html)
        self.assertIn(EMPTY_MESSAGE, box_plot(pd.DataFrame({"c": ["a"], "v": [None]}), "c", "v").html)


class AbTestTests(unittest.TestCase):
    @staticmethod
    def _frame(control_users, control_hits, variant_users, variant_hits) -> pd.DataFrame:
        return pd.DataFrame({
            "g": ["A", "B"], "users": [control_users, variant_users], "hits": [control_hits, variant_hits],
        })

    def _card(self, *counts, **options):
        return ab_test_card(self._frame(*counts), "g", "users", "hits", control="A", variant="B", **options)

    def test_statistics_match_a_hand_calculation(self) -> None:
        data = self._card(10000, 1240, 10000, 1380, title="ניסוי").data
        control, variant = data["groups"]
        self.assertEqual((control["role"], control["rate"], variant["rate"]), ("control", 12.4, 13.8))
        self.assertAlmostEqual(data["diff"], 1.4, places=4)
        self.assertAlmostEqual(data["uplift"], 11.2903, places=3)
        # se = sqrt(.124 * .876 / 10000 + .138 * .862 / 10000) = 0.0047705; 1.96 * se = 0.00935
        self.assertAlmostEqual(data["interval"][0], 0.465, places=2)
        self.assertAlmostEqual(data["interval"][1], 2.335, places=2)
        self.assertAlmostEqual(data["p_value"], 0.00334, places=4)    # z = 0.014 / 0.0047705 = 2.935
        self.assertEqual(data["verdict"], "better")
        self.assertEqual(data["confidence"], 95.0)

    def test_verdicts(self) -> None:
        self.assertEqual(self._card(10000, 1240, 10000, 1100).data["verdict"], "worse")
        unsure = self._card(4000, 480, 4100, 510).data
        self.assertEqual(unsure["verdict"], "inconclusive")
        self.assertLess(unsure["interval"][0], 0)
        self.assertGreater(unsure["interval"][1], 0)
        # A rate that should go down: fewer is better.
        self.assertEqual(self._card(20000, 900, 20000, 780, higher_is_better=False).data["verdict"], "better")
        self.assertEqual(self._card(20000, 900, 20000, 780).data["verdict"], "worse")
        # A stricter confidence level can withdraw a verdict.
        edge = (10000, 1240, 10000, 1335)
        self.assertEqual(self._card(*edge).data["verdict"], "better")
        self.assertEqual(self._card(*edge, confidence=0.99).data["verdict"], "inconclusive")

    def test_verdict_always_agrees_with_the_interval(self) -> None:
        for hits in range(1150, 1360, 7):
            data = self._card(10000, 1240, 10000, hits).data
            low, high = data["interval"]
            self.assertEqual(data["verdict"] != "inconclusive", low > 0 or high < 0, hits)

    def test_small_samples_get_no_verdict(self) -> None:
        small = self._card(120, 6, 130, 11).data
        self.assertEqual(small["verdict"], "small")
        self.assertIsNone(small["interval"])
        self.assertIsNone(small["p_value"])
        self.assertIn("10", small["verdict_text"])
        self.assertEqual(self._card(120, 6, 130, 11, min_conversions=5).data["verdict"], "inconclusive")
        nothing = self._card(500, 0, 500, 0).data
        self.assertEqual((nothing["verdict"], nothing["uplift"]), ("small", None))

    def test_daily_rows_are_summed_per_group(self) -> None:
        daily = pd.DataFrame({
            "g": ["A", "B", "A", "B", "C"], "users": [5000, 5000, 5000, 5000, 1],
            "hits": [600, 680, 640, 700, 1],
        })
        card = ab_test_card(daily, "g", "users", "hits", control="A", variant="B", title="ניסוי",
                            control_label="קיים", variant_label="חדש", metric_label="שיעור לחיצה")
        self.assertEqual([(g["users"], g["conversions"]) for g in card.data["groups"]], [(10000, 1240), (10000, 1380)])
        self.assertEqual([g["label"] for g in card.data["groups"]], ["קיים", "חדש"])
        self.assertEqual(card.export["rows"][0][:4], ["קיים", 10000, 1240, 12.4])
        self.assertEqual(card.export["rows"][1][-1], card.data["verdict_label"])
        self.assertEqual(len(card.export["columns"]), len(card.export["rows"][1]))
        self.assertIn("שיעור לחיצה", card.search_terms)

    def test_bad_input_is_refused_and_empty_is_safe(self) -> None:
        frame = self._frame(1000, 100, 1000, 120)
        with self.assertRaises(ValueError):
            ab_test_card(frame, "g", "users", "hits", control="A", variant="Z")       # unknown group
        with self.assertRaises(ValueError):
            ab_test_card(frame, "g", "users", "hits", control="A", variant="A")
        with self.assertRaises(ValueError):
            self._card(1000, 1200, 1000, 120)                                         # more hits than users
        with self.assertRaises(ValueError):
            self._card(1000, 100.5, 1000, 120)
        for confidence in (0, 0.5, 1, 95, True):
            with self.assertRaises(ValueError):
                self._card(1000, 100, 1000, 120, confidence=confidence)
        with self.assertRaises(ValueError):
            ab_test_card(frame, "g", "users", "missing", control="A", variant="B")
        self.assertIn(EMPTY_MESSAGE, ab_test_card(frame.iloc[0:0], "g", "users", "hits", "A", "B").html)
        self.assertIn(EMPTY_MESSAGE, self._card(0, 0, 1000, 120).html)

    def test_card_builds_into_a_dashboard(self) -> None:
        dash = DashboardBuilder("x")
        dash.add_category("c").add_section("s").add(self._card(10000, 1240, 10000, 1380, title="ניסוי <b>"))
        html = dash.build()
        self.assertIn('data-kind="ab_test"', html)
        self.assertIn("Dash.register('ab_test'", html)
        self.assertNotIn("ניסוי <b>", html)


class BatchBuildTests(unittest.TestCase):
    def test_heatmap_treemap_and_box_build_into_a_dashboard(self) -> None:
        cohorts = pd.DataFrame({"cohort": ["w1", "w1"], "week": [0, 1], "rate": [100, 40]})
        frame = pd.DataFrame({"c": ["a", "b", "a", "b"], "v": [3, 1, 4, 2]})
        dash = DashboardBuilder("x")
        section = dash.add_category("c").add_section("s")
        section.add(cohort_heatmap(cohorts, "cohort", "week", "rate"))
        section.add(treemap_chart(frame, "c", "v")).add(box_plot(frame, "c", "v"))
        html = dash.build()
        for kind in ("heatmap", "treemap", "box"):
            self.assertIn(f'data-kind="{kind}"', html)
            self.assertIn(f"Dash.register('{kind}'", html)


if __name__ == "__main__":
    unittest.main()
