"""Unit tests for charts_basic.py (KPI card, data table, line chart). Mock data only."""

from __future__ import annotations

import sys
import unittest
import warnings
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from charts_basic import (  # noqa: E402
    MAX_SERIES,
    OTHER_LABEL,
    bar_chart,
    data_table,
    grouped_bar_chart,
    horizontal_bar_chart,
    kpi_card,
    line_chart,
    stacked_bar_100_chart,
    stacked_bar_chart,
)
from layout import DashboardBuilder  # noqa: E402
from utils import EMPTY_MESSAGE  # noqa: E402


def _days(count: int) -> list:
    return [pd.Timestamp(2026, 11, 1) + pd.Timedelta(days=i) for i in range(count)]


class KpiTests(unittest.TestCase):
    def test_percent_change_and_direction(self) -> None:
        card = kpi_card("Users", 120, previous_value=100)
        self.assertEqual(card.kind, "kpi")
        self.assertAlmostEqual(card.data["delta"], 20.0)
        self.assertEqual((card.data["direction"], card.data["sentiment"]), ("up", "good"))
        self.assertIn("עלייה", card.data["phrase"])

    def test_lower_is_better_flips_sentiment(self) -> None:
        card = kpi_card("Latency", 1.8, previous_value=1.5, higher_is_better=False)
        self.assertEqual((card.data["direction"], card.data["sentiment"]), ("up", "bad"))

    def test_percentage_points_and_flat(self) -> None:
        card = kpi_card("Rate", 14.2, previous_value=12.1, delta_type="points", value_format="percent")
        self.assertAlmostEqual(card.data["delta"], 2.1)
        self.assertIn("נקודות אחוז", card.data["phrase"])
        flat = kpi_card("Flat", 3.8, previous_value=3.8)
        self.assertEqual(flat.data["direction"], "flat")

    def test_missing_values_do_not_crash(self) -> None:
        self.assertIsNone(kpi_card("No previous", 10, previous_value=0).data["delta"])
        self.assertIsNone(kpi_card("No previous", 10).data["delta"])
        empty = kpi_card("Empty", None, previous_value=5)
        self.assertIsNone(empty.data["value"])
        self.assertIsNone(empty.data["delta"])
        self.assertIsNone(kpi_card("NaN", float("nan")).data["value"])

    def test_text_value_and_featured(self) -> None:
        card = kpi_card("Top segment", "Enterprise", featured=True)
        self.assertEqual(card.data["text"], "Enterprise")
        self.assertIn("bi-stat--featured", card.card_class)
        with self.assertRaises(ValueError):
            kpi_card("Bad", 1, value_format="money")


class TargetTests(unittest.TestCase):
    def test_kpi_target_reports_progress_and_gap(self) -> None:
        card = kpi_card("משתמשים", 82400, target=90000)
        goal = card.data["target"]
        self.assertEqual((goal["value"], goal["label"], goal["reached"]), (90000.0, "יעד", False))
        self.assertEqual(goal["gap"], 7600.0)
        self.assertAlmostEqual(goal["progress"], 82400 / 90000, places=4)
        done = kpi_card("משתמשים", 95000, target=90000).data["target"]
        self.assertTrue(done["reached"])
        self.assertEqual(done["progress"], 1.0)                    # the bar never overflows
        self.assertIsNone(kpi_card("משתמשים", 82400).data["target"])

    def test_kpi_target_is_a_ceiling_when_lower_is_better(self) -> None:
        slow = kpi_card("זמן תגובה", 1.8, target=1.5, higher_is_better=False).data["target"]
        self.assertFalse(slow["reached"])
        self.assertAlmostEqual(slow["gap"], 0.3, places=6)
        self.assertAlmostEqual(slow["progress"], 1.5 / 1.8, places=4)
        fast = kpi_card("זמן תגובה", 1.3, target=1.5, higher_is_better=False).data["target"]
        self.assertTrue(fast["reached"])

    def test_kpi_target_without_a_number_and_bad_targets(self) -> None:
        self.assertIsNone(kpi_card("סטטוס", "בהרצה", target=5).data["target"])     # nothing to measure
        self.assertIsNone(kpi_card("ערך חסר", None, target=5).data["target"])
        self.assertIsNone(kpi_card("שלילי", -5, target=10).data["target"]["progress"])   # no bar, the gap stays
        self.assertIsNone(kpi_card("מדד", 5, target=float("nan")).data["target"])
        for bad in ("90", True, [1]):
            with self.assertRaises(ValueError):
                kpi_card("מדד", 5, target=bad)
        with self.assertRaises(ValueError):
            kpi_card("מדד", 5, target=9, target_label=" ")

    def test_charts_carry_the_target_line(self) -> None:
        frame = pd.DataFrame({"date": _days(4), "rate": [10.0, 11.0, 12.5, 13.0]})
        line = line_chart(frame, "date", "rate", value_format="percent", target=18)
        self.assertEqual(line.data["target"], {"value": 18.0, "label": "יעד"})
        self.assertIn("יעד", line.search_terms)
        self.assertIsNone(line_chart(frame, "date", "rate").data["target"])
        teams = pd.DataFrame({"team": ["a", "b"], "new": [5, 7], "back": [2, 3]})
        self.assertEqual(bar_chart(teams, "team", "new", target=6, target_label="תקרה").data["target"],
                         {"value": 6.0, "label": "תקרה"})
        self.assertEqual(grouped_bar_chart(teams, "team", ["new", "back"], target=6).data["target"]["value"], 6.0)
        self.assertEqual(stacked_bar_chart(teams, "team", ["new", "back"], target=9).data["target"]["value"], 9.0)
        with self.assertRaises(TypeError):                         # shares of 100% have no target line
            stacked_bar_100_chart(teams, "team", ["new", "back"], target=50)
        with self.assertRaises(ValueError):
            bar_chart(teams, "team", "new", target="6")


class TableTests(unittest.TestCase):
    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "segment": ["a", "b", "c"],
                "users": [1200, 300, None],
                "rate": [12.5, 3.25, 8.0],
                "day": _days(3),
            }
        )

    def test_columns_formats_and_sort(self) -> None:
        table = data_table(
            self._frame(), "Segments", labels={"segment": "Segment"}, formats={"rate": "percent"},
            sort_by="users",
        )
        columns = table.data["columns"]
        self.assertEqual([c["label"] for c in columns], ["Segment", "users", "rate", "day"])
        self.assertEqual([c["type"] for c in columns], ["text", "number", "number", "date"])
        self.assertEqual(columns[2]["format"], "percent")
        self.assertEqual(table.data["rows"][0][0], "a")          # sorted by users, descending
        self.assertIsNone(table.data["rows"][2][1])               # missing value stays missing
        self.assertEqual(table.data["rows"][0][3], "2026-11-01")  # dates travel as ISO text
        self.assertEqual(len(table.export["rows"]), 3)

    def test_empty_and_missing_columns(self) -> None:
        empty = data_table(pd.DataFrame(columns=["a"]), "Empty")
        self.assertIn(EMPTY_MESSAGE, empty.html)
        self.assertIn(EMPTY_MESSAGE, data_table(None, "None").html)
        with self.assertRaises(ValueError):
            data_table(self._frame(), "Bad", columns=["nope"])

    def test_large_tables_are_cut_with_a_warning(self) -> None:
        frame = pd.DataFrame({"n": range(50)})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            table = data_table(frame, "Big", max_rows=20)
        self.assertEqual(len(table.data["rows"]), 20)
        self.assertTrue(caught)
        self.assertTrue(table.data["note"])


class LineTests(unittest.TestCase):
    def test_long_format_keeps_first_seen_order(self) -> None:
        frame = pd.DataFrame(
            {
                "date": _days(3) * 2,
                "platform": ["web"] * 3 + ["ios"] * 3,
                "users": [1, 2, 3, 4, 5, 6],
            }
        )
        chart = line_chart(frame, x="date", y="users", series="platform", title="Users")
        self.assertEqual([s["name"] for s in chart.data["series"]], ["web", "ios"])
        self.assertEqual([s["slot"] for s in chart.data["series"]], [1, 2])
        self.assertEqual(chart.data["series"][1]["values"], [4, 5, 6])
        self.assertEqual(chart.data["x"][0], "2026-11-01")

    def test_wide_format_and_gaps(self) -> None:
        frame = pd.DataFrame({"date": _days(3), "a": [1.0, None, 3.0], "b": [2, 2, 2]})
        chart = line_chart(frame, x="date", y=["a", "b"], series_labels={"a": "Alpha"})
        self.assertEqual([s["name"] for s in chart.data["series"]], ["Alpha", "b"])
        self.assertEqual(chart.data["series"][0]["values"], [1.0, None, 3.0])  # a gap, not a zero

    def test_more_than_five_series_fold_into_other(self) -> None:
        names = [f"s{i}" for i in range(8)]
        frame = pd.DataFrame(
            {"date": _days(2) * 8, "name": [n for n in names for _ in range(2)], "value": [1] * 16}
        )
        chart = line_chart(frame, x="date", y="value", series="name")
        series = chart.data["series"]
        self.assertEqual(len(series), MAX_SERIES)
        self.assertEqual(series[-1]["name"], OTHER_LABEL)
        self.assertEqual(series[-1]["values"], [4, 4])  # s4..s7 summed

    def test_empty_events_and_errors(self) -> None:
        self.assertIn(EMPTY_MESSAGE, line_chart(pd.DataFrame(), x="d", y="v", title="Empty").html)
        frame = pd.DataFrame({"date": _days(3), "v": [1, 2, 3]})
        chart = line_chart(frame, x="date", y="v", events=[{"date": "2026-11-02", "label": "Launch"}])
        self.assertEqual(chart.data["events"][0]["label"], "Launch")
        with self.assertRaises(ValueError):
            line_chart(frame, x="date", y="missing")

    def test_components_build_into_a_dashboard(self) -> None:
        frame = pd.DataFrame({"date": _days(3), "v": [1, 2, 3]})
        dash = DashboardBuilder("x")
        section = dash.add_category("c").add_section("s")
        section.add(kpi_card("K", 5)).add(line_chart(frame, x="date", y="v", title="L")).add(
            data_table(frame, "T")
        )
        html = dash.build()
        for kind in ("kpi", "line", "table"):
            self.assertIn(f'data-kind="{kind}"', html)


class BarTests(unittest.TestCase):
    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame({"c": list("abcdefg"), "v": [5, 3, 9, 1, None, 7, 2], "w": [1] * 7})

    def test_single_series_keeps_order_unless_sorted(self) -> None:
        plain = bar_chart(self._frame(), "c", "v", value_label="Users")
        self.assertEqual(plain.kind, "bar")
        self.assertEqual(plain.data["x"], list("abcdefg"))
        self.assertIsNone(plain.data["series"][0]["values"][4])  # missing stays missing
        self.assertEqual(plain.data["series"][0]["name"], "Users")
        ordered = bar_chart(self._frame(), "c", "v", sort="desc")
        self.assertEqual(ordered.data["x"][:3], ["c", "f", "a"])
        self.assertEqual(ordered.data["x"][-1], "e")              # no value: always last

    def test_top_n_sums_the_rest_into_other(self) -> None:
        chart = horizontal_bar_chart(self._frame(), "c", "v", top_n=3)
        self.assertEqual(chart.kind, "horizontal_bar")
        self.assertEqual(chart.data["x"], ["c", "f", "a", OTHER_LABEL])
        self.assertEqual(chart.data["series"][0]["values"], [9.0, 7.0, 5.0, 6.0])
        self.assertTrue(chart.data["show_values"])
        self.assertEqual(chart.export["rows"][-1], [OTHER_LABEL, 6.0])
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            rates = bar_chart(self._frame(), "c", "v", value_format="percent", top_n=3)
        self.assertEqual(rates.data["x"], ["c", "f", "a"])           # rates are not summed
        self.assertTrue(caught)

    def test_grouped_and_stacked_shapes(self) -> None:
        grouped = grouped_bar_chart(self._frame(), "c", ["v", "w"], series_labels={"v": "V"})
        self.assertEqual([s["name"] for s in grouped.data["series"]], ["V", "w"])
        self.assertEqual([s["slot"] for s in grouped.data["series"]], [1, 2])
        long_frame = pd.DataFrame({"c": ["a", "a", "b", "b"], "s": ["x", "y", "x", "y"], "v": [1, 2, 3, -4]})
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            stacked = stacked_bar_chart(long_frame, "c", "v", series="s")
        self.assertEqual(stacked.data["series"][1]["values"], [2.0, 0.0])  # negative drawn as 0
        self.assertTrue(caught)

    def test_100_percent_shares_come_from_raw_values(self) -> None:
        chart = stacked_bar_100_chart(self._frame(), "c", ["v", "w"])
        first, second = chart.data["series"]
        self.assertEqual(chart.data["format"], "percent")
        self.assertAlmostEqual(first["values"][0] + second["values"][0], 100.0, places=1)
        self.assertEqual(first["raw"][0], 5.0)
        self.assertIsNone(first["values"][4])
        self.assertEqual(second["values"][4], 100.0)
        self.assertEqual(chart.export["rows"][0], ["a", 5.0, 1.0])   # Excel gets the raw values

    def test_stacked_bars_carry_each_segment_share(self) -> None:
        frame = pd.DataFrame({"q": ["q1", "q2", "q3"], "a": [30, 10, 0], "b": [70, 30, 0]})
        chart = stacked_bar_chart(frame, "q", ["a", "b"])
        first, second = chart.data["series"]
        self.assertEqual(first["shares"], [30.0, 25.0, None])      # an empty stack has no shares
        self.assertEqual(second["shares"], [70.0, 75.0, None])
        self.assertFalse(chart.data["show_values"])                # values on the chart are opt-in

    def test_show_values_and_show_share_are_opt_in(self) -> None:
        frame = pd.DataFrame({"q": ["q1", "q2"], "a": [30, 10], "b": [70, 30]})
        plain = bar_chart(frame, "q", "a")
        self.assertFalse(plain.data["show_values"])
        self.assertNotIn("shares", plain.data["series"][0])
        self.assertEqual(len(plain.export["columns"]), 2)
        shared = bar_chart(frame, "q", "a", show_values=True, show_share=True)
        self.assertTrue(shared.data["show_values"])
        self.assertEqual(shared.data["series"][0]["shares"], [75.0, 25.0])
        self.assertEqual(shared.export["rows"][0], ["q1", 30.0, 75.0])
        sideways = horizontal_bar_chart(frame, "q", "a", show_share=True, show_values=False)
        self.assertFalse(sideways.data["show_values"])
        self.assertEqual(sideways.data["series"][0]["shares"], [75.0, 25.0])
        for build in (grouped_bar_chart, stacked_bar_chart, stacked_bar_100_chart):
            self.assertTrue(build(frame, "q", ["a", "b"], show_values=True).data["show_values"])
        self.assertTrue(line_chart(frame, "q", ["a", "b"], show_values=True).data["show_values"])
        self.assertFalse(line_chart(frame, "q", ["a", "b"]).data["show_values"])

    def test_dates_stay_in_order_and_empty_is_safe(self) -> None:
        frame = pd.DataFrame({"week": _days(3)[::-1], "v": [3, 2, 1]})
        chart = bar_chart(frame, "week", "v")
        self.assertEqual(chart.data["x_type"], "date")
        self.assertEqual(chart.data["x"], ["2026-11-01", "2026-11-02", "2026-11-03"])
        for build in (bar_chart, horizontal_bar_chart):
            self.assertIn(EMPTY_MESSAGE, build(pd.DataFrame(), "c", "v", title="Empty").html)
        self.assertIn(EMPTY_MESSAGE, bar_chart(pd.DataFrame({"c": ["a"], "v": [None]}), "c", "v").html)
        with self.assertRaises(ValueError):
            bar_chart(self._frame(), "c", "v", sort="up")
        with self.assertRaises(ValueError):
            bar_chart(self._frame(), "c", "v", top_n=0)
        with self.assertRaises(ValueError):
            stacked_bar_chart(self._frame(), "c", "missing")


if __name__ == "__main__":
    unittest.main()
