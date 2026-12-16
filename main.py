"""Entry point: connects data to the framework and writes the dashboard ``.html`` file.

Run with::

    python main.py

Switch ``USE_MOCK`` to ``False`` inside the closed network, after creating a
``real_data.py`` whose ``load()`` returns the same keys as ``mock_data.load()``.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, Optional

from charts_basic import (
    bar_chart,
    data_table,
    grouped_bar_chart,
    horizontal_bar_chart,
    kpi_card,
    line_chart,
    stacked_bar_100_chart,
    stacked_bar_chart,
)
from charts_advanced import (
    ab_test_card,
    box_plot,
    cohort_heatmap,
    funnel_chart,
    funnel_compare_chart,
    pie_chart,
    treemap_chart,
    waterfall_chart,
)
from layout import PALETTES, DashboardBuilder, switchable

USE_MOCK = True
OUTPUT_PATH = Path(__file__).resolve().parent / "output" / "dashboard_demo.html"

# The person shown in the top bar: whoever runs this file sets their own name and picture.
# Either edit the two values below, or pass them on the command line:
#     python main.py --user "דנה לוי" --image my_picture.png
# Without a name the dashboard shows "אנונימי"; without a picture it shows initials.
USER_NAME: Optional[str] = "דנה לוי"
USER_IMAGE: Optional[str] = None      # path to a local image file (png / jpg / gif / webp / svg)

# The dashboard's primary colour: "green", "pink", "purple", "orange", "teal" or "blue".
# Edit it here, or pass it on the command line:  python main.py --palette purple
PALETTE: str = "green"

# The "export to PDF" button in the top bar: True shows it, False leaves it out.
PDF_BUTTON: bool = True
# One round button in the top bar that opens into a menu with the dark / light switch and
# the PDF export. False shows each of them as its own button in the top bar.
ACTIONS_MENU: bool = True
# The short entrance animation (numbers count up, bars grow): False turns it off.
ANIMATE: bool = True


def load_data() -> Dict[str, Any]:
    """Return the datasets for the dashboard: mock data here, real data in the closed network."""
    if USE_MOCK:
        import mock_data

        return mock_data.load()
    import real_data  # noqa: WPS433 (exists only inside the closed network)

    return real_data.load()


def build_dashboard(
    data: Dict[str, Any],
    user_name: Optional[str] = USER_NAME,
    user_image: Optional[str] = USER_IMAGE,
    palette: str = PALETTE,
) -> DashboardBuilder:
    """Assemble the demo dashboard. All names and numbers are generic mock content."""
    kpis = data["kpis"]
    dash = DashboardBuilder(
        title="מדידת פיצ'ר חיפוש חכם",
        subtitle="אימוץ, שימוש והמרה של הפיצ'ר מאז ההשקה. כל הנתונים בדוגמה הם נתוני דמה.",
        data_period=data["period"],
        user_name=user_name,          # None / "" -> "אנונימי"
        user_image=user_image,        # optional path to a local picture, e.g. "me.png"
        category_mode="pages",        # "pages": one category per page | "scroll": one long page
        palette=palette,              # primary colour: green / pink / purple / orange / teal / blue
        pdf_button=PDF_BUTTON,        # the "export to PDF" button in the top bar
        actions_menu=ACTIONS_MENU,    # gather the top bar's actions into one button that opens a menu
        animate=ANIMATE,              # the entrance animation
    )
    dash.set_takeaways(
        positive="שיעור האימוץ עלה ל-14.2% מהמשתמשים הפעילים, עלייה של 2.1 נקודות אחוז משבוע שעבר.",
        attention="זמן התגובה החציוני עלה ל-1.8 שניות מאז ההשקה לכלל המשתמשים.",
        next_step="לבחון את מסך התוצאות במובייל ולהריץ ניסוי A/B על סדר התוצאות.",
    )

    # ----- Overview page (optional): the page the dashboard opens on ------------
    # It shows the executive summary, the cards added here, and one card per category
    # (added automatically; a click on a card opens the category).
    funnel_now = data["search_funnel"]["users"]
    funnel_before = data["search_funnel_previous"]["users"]
    conversion_now = round(funnel_now.iloc[-1] / funnel_now.iloc[0] * 100, 1)
    conversion_before = round(funnel_before.iloc[-1] / funnel_before.iloc[0] * 100, 1)

    home = dash.add_overview(subtitle="תמונת המצב של הפיצ'ר במבט אחד: מדדי המפתח, ומשם לכל תחום מדידה.")
    headline = home.add_section("מדדי המפתח", subtitle="השבוע האחרון מול השבוע שקדם לו.")
    headline.add(kpi_card(
        "משתמשים פעילים", kpis["active_users"]["value"],
        previous_value=kpis["active_users"]["previous"], compared_to="השבוע הקודם",
        subtitle="משתמשים ייחודיים שביצעו חיפוש אחד לפחות.", featured=True,
    ))
    headline.add(kpi_card(
        "שיעור אימוץ", kpis["adoption_rate"]["value"], value_format="percent",
        previous_value=kpis["adoption_rate"]["previous"], delta_type="points", compared_to="השבוע הקודם",
        subtitle="משתמשי הפיצ'ר מתוך כלל המשתמשים הפעילים.",
    ))
    headline.add(kpi_card(
        "המרה כוללת", conversion_now, value_format="percent",
        previous_value=conversion_before, delta_type="points", compared_to="החודש הקודם",
        subtitle="מפתיחת שורת החיפוש ועד ביצוע פעולה.",
    ))
    headline.add(kpi_card(
        "זמן תגובה חציוני", kpis["median_latency"]["value"], value_format="decimal", suffix=" שנ׳",
        previous_value=kpis["median_latency"]["previous"], compared_to="השבוע הקודם",
        higher_is_better=False, subtitle="חציון זמן התגובה לחיפוש, בשניות.",
    ))

    # ----- Category 1: adoption ------------------------------------------------
    adoption = dash.add_category(
        "אימוץ הפיצ'ר", subtitle="כמה משתמשים מגלים את הפיצ'ר ומשתמשים בו.", icon="users"
    )
    # The number that represents this category on its card on the overview page.
    adoption.set_highlight("חיפושים למשתמש", kpis["searches_per_user"]["value"], value_format="decimal")

    overview = adoption.add_section(
        "מבט על", subtitle="מדדי המפתח של השבוע האחרון מול השבוע שקדם לו."
    )
    overview.add(kpi_card(
        "משתמשים פעילים", kpis["active_users"]["value"],
        previous_value=kpis["active_users"]["previous"], compared_to="השבוע הקודם",
        subtitle="משתמשים ייחודיים שביצעו חיפוש אחד לפחות.", featured=True,
        target=kpis["active_users"]["target"],      # a goal: progress bar and the gap that is left
    ).explain(                                      # the info button: how the number is calculated
        "משתמשים ייחודיים שביצעו חיפוש אחד לפחות בשבעת הימים האחרונים.",
        source="טבלת אירועי החיפוש, מתעדכנת פעם ביום.",
        notes=["משתמשי בדיקה אינם נספרים.", "משתמש שחיפש בכמה פלטפורמות נספר פעם אחת בכל פלטפורמה."],
    ))
    overview.add(kpi_card(
        "שיעור אימוץ", kpis["adoption_rate"]["value"], value_format="percent",
        previous_value=kpis["adoption_rate"]["previous"], delta_type="points", compared_to="השבוע הקודם",
        subtitle="משתמשי הפיצ'ר מתוך כלל המשתמשים הפעילים.",
        target=kpis["adoption_rate"]["target"],
    ).explain("משתמשים שהשתמשו בפיצ'ר לפחות פעם אחת בשבוע, חלקי כלל המשתמשים הפעילים באותו שבוע."))
    overview.add(kpi_card(
        "חיפושים למשתמש", kpis["searches_per_user"]["value"], value_format="decimal",
        previous_value=kpis["searches_per_user"]["previous"], compared_to="השבוע הקודם",
        subtitle="ממוצע חיפושים למשתמש פעיל.",
    ))
    overview.add(kpi_card(
        "זמן תגובה חציוני", kpis["median_latency"]["value"], value_format="decimal", suffix=" שנ׳",
        previous_value=kpis["median_latency"]["previous"], compared_to="השבוע הקודם",
        higher_is_better=False,       # a rise in response time is bad: shown in red
        subtitle="חציון זמן התגובה לחיפוש, בשניות.",
        target=kpis["median_latency"]["target"],    # with higher_is_better=False the goal is a ceiling
    ))
    # One card, two versions of the same chart. Both are aggregated here, ahead of time;
    # the toggle on the card only switches between them.
    overview.add(switchable(
        {
            "יומי": line_chart(
                data["daily_active_users"], x="date", y="users", series="platform", events=data["events"],
            ),
            "שבועי": line_chart(
                data["weekly_by_platform"], x="week", y="users", series="platform", show_values=True,
            ),
        },
        title="משתמשים פעילים לפי פלטפורמה",
        subtitle="משתמשים ייחודיים ליום, או סכום שבועי בשבועות מלאים, נובמבר 2026.",
    ), col_span=8)
    overview.add(line_chart(
        data["adoption_rate"], x="date", y="adoption_rate",
        title="שיעור אימוץ יומי",
        subtitle="אחוז מהמשתמשים הפעילים. בימים 20–21 אין נתונים.",
        value_format="percent", series_labels={"adoption_rate": "שיעור אימוץ"},
        show_values=True,
        target=kpis["adoption_rate"]["target"],     # a dashed goal line across the chart
    ), col_span=4)

    platforms = adoption.add_section("פלטפורמות", subtitle="היקף השימוש בכל פלטפורמה והחלק שלה מהסך הכול.")
    platforms.add(stacked_bar_chart(
        data["weekly_by_platform"], x="week", y="users", series="platform",
        title="משתמשים פעילים בשבוע לפי פלטפורמה",
        subtitle="סכום המשתמשים הפעילים היומיים בכל שבוע מלא, 1–28 בנובמבר 2026.",
        x_label="תחילת השבוע",
        show_values=True,             # the amounts are written on the chart itself
    ), col_span=6)
    platforms.add(stacked_bar_100_chart(
        data["weekly_by_platform"], x="week", y="users", series="platform",
        title="תמהיל הפלטפורמות בשבוע",
        subtitle="החלק של כל פלטפורמה מתוך המשתמשים הפעילים באותו שבוע.",
        x_label="תחילת השבוע",
    ), col_span=6)

    segments = adoption.add_section("פילוח לפי קהלים", subtitle="השוואת אימוץ בין סגמנטים של משתמשים.")
    segments.add(horizontal_bar_chart(
        data["segments"], category="segment", value="users",
        title="משתמשים לפי סגמנט",
        subtitle="שמונת הסגמנטים הגדולים. שאר הסגמנטים מסוכמים בשורה \"אחר\".",
        top_n=8, category_label="סגמנט", value_label="משתמשים",
        show_share=True,              # the tooltip also shows each bar's share of the total
    ), col_span=6)
    segments.add(grouped_bar_chart(
        data["plan_adoption"], x="plan", y=["before", "after"],
        title="שיעור אימוץ לפי תוכנית",
        subtitle="אחוז המשתמשים הפעילים שהשתמשו בפיצ'ר, לפני ההשקה ואחריה.",
        value_format="percent", series_labels={"before": "לפני ההשקה", "after": "אחרי ההשקה"},
        x_label="תוכנית",
    ), col_span=6)
    segments.add(data_table(
        data["segments"],
        title="מדדי מפתח לפי סגמנט",
        subtitle="כל הסגמנטים, ממוינים לפי מספר המשתמשים.",
        labels={
            "segment": "סגמנט", "users": "משתמשים", "searches": "חיפושים",
            "searches_per_user": "חיפושים למשתמש", "adoption_rate": "שיעור אימוץ",
            "last_active": "פעילות אחרונה",
        },
        formats={"adoption_rate": "percent", "searches_per_user": "decimal2"},
        sort_by="users",
    ), col_span=12)
    segments.add(line_chart(
        data["empty"], x="date", y="value",
        title="אימוץ לפי תוכנית", subtitle="דוגמה לרכיב שלא התקבלו עבורו נתונים.",
    ), col_span=6)
    segments.add(kpi_card("המרה לתשלום", None, subtitle="דוגמה למדד ללא ערך."), col_span=3)
    segments.add(kpi_card("סטטוס הניסוי", "בהרצה", subtitle="ערך טקסטואלי במקום מספר."), col_span=3)

    departments = adoption.add_section(
        "פילוח לפי מחלקות",
        subtitle="לחיצה על מחלקה מציגה את הצוותים שלה. אותו פילוח כגרף עוגה וכגרף דונאט.",
    )
    departments.add(pie_chart(
        data["departments"], category="department", value="users",
        detail="team",                # a click on a department opens its teams
        donut=False,                  # a full pie
        title="משתמשים פעילים לפי מחלקה",
        subtitle="החלק של כל מחלקה מתוך המשתמשים הפעילים בחודש.",
        category_label="מחלקה", detail_label="צוות", value_label="משתמשים",
    ), col_span=6)
    departments.add(pie_chart(
        data["departments"], category="department", value="searches",
        detail="team",
        donut=True,                   # the default: a ring with the total in the middle
        show_values=True,
        title="חיפושים לפי מחלקה",
        subtitle="החלק של כל מחלקה מתוך כלל החיפושים בחודש.",
        category_label="מחלקה", detail_label="צוות", value_label="חיפושים",
    ), col_span=6)

    # ----- Category 2: conversion ----------------------------------------------
    conversion = dash.add_category("המרה", subtitle="מה קורה אחרי החיפוש.", icon="funnel")
    conversion.set_highlight(
        "לחיצה על תוצאה, מתוך הצופים בתוצאות",
        round(funnel_now.iloc[3] / funnel_now.iloc[2] * 100, 1), value_format="percent",
    )

    funnel = conversion.add_section("משפך החיפוש", subtitle="מחיפוש ועד פעולה, שלב אחר שלב.")
    funnel.add(funnel_chart(
        data["search_funnel"], stage="stage", value="users",
        title="משפך החיפוש",
        subtitle="מספר המשתמשים שהגיעו לכל שלב, נובמבר 2026.",
        stage_label="שלב", value_label="משתמשים",
    ), col_span=7)
    funnel.add(pie_chart(
        data["search_sources"], category="source", value="searches",
        title="מקור החיפושים",
        subtitle="החלק של כל נקודת כניסה מתוך כלל החיפושים בחודש.",
        category_label="מקור", value_label="חיפושים",
    ), col_span=5)
    # The same funnel in two periods: two tables of the same shape, the earlier one first.
    funnel.add(funnel_compare_chart(
        data["search_funnel_previous"], data["search_funnel"], stage="stage", value="users",
        title="משפך החיפוש: נובמבר מול אוקטובר",
        subtitle="אותו משפך בשני החודשים, והשינוי בהמרה בין שלב לשלב.",
        previous_label="אוקטובר", current_label="נובמבר",
        stage_label="שלב", value_label="משתמשים",
    ).explain(
        "המרה בין שלבים = המשתמשים שהגיעו לשלב, חלקי המשתמשים שהגיעו לשלב שלפניו.",
        notes=["השינוי מוצג בנקודות אחוז: ההמרה בנובמבר פחות ההמרה באוקטובר.",
               "אורך העמודות הוא החלק מתוך השלב הראשון של אותו חודש, ולכן שני החודשים ניתנים להשוואה גם כשמספר המשתמשים שונה."],
    ), col_span=12)
    bridge = data["active_users_bridge"]
    funnel.add(waterfall_chart(
        bridge["changes"], label="cause", value="change",
        title="השינוי במשתמשים הפעילים",
        subtitle="מה הוסיף ומה גרע משתמשים פעילים בין אוקטובר לנובמבר 2026.",
        start_value=bridge["start"], start_label="אוקטובר", total_label="נובמבר",
        label_header="גורם",
    ), col_span=12)

    experiments = conversion.add_section(
        "ניסויים", subtitle="תוצאות ניסויי A/B על שיעור הלחיצה על תוצאת חיפוש.",
    )
    tests = data["ab_tests"]          # one row per day and group; the card sums them per group
    experiments.add(ab_test_card(
        tests[tests["experiment"] == "result_order"], group="group", users="users", conversions="conversions",
        control="control", variant="variant",
        title="סדר תוצאות חדש",
        subtitle="משתמשים שלחצו על תוצאה מתוך המשתמשים שחיפשו, 17–30 בנובמבר 2026.",
        metric_label="שיעור לחיצה",
    ).explain(
        "שיעור לחיצה = משתמשים שלחצו על תוצאה אחת לפחות, חלקי המשתמשים שחיפשו.",
        source="טבלת הקצאות הניסוי וטבלת אירועי החיפוש.",
        notes="ההפרש מובהק כשרווח הסמך שלו אינו כולל את האפס.",
    ), col_span=6)
    experiments.add(ab_test_card(
        tests[tests["experiment"] == "mobile_layout"], group="group", users="users", conversions="conversions",
        control="control", variant="variant",
        title="מסך תוצאות חדש במובייל",
        subtitle="משתמשי מובייל, 24–30 בנובמבר 2026. הניסוי עדיין רץ.",
        metric_label="שיעור לחיצה",
    ), col_span=6)

    retention = conversion.add_section("שימור", subtitle="חזרה לשימוש בפיצ'ר בשבועות שאחרי השימוש הראשון.")
    retention.add(cohort_heatmap(
        data["weekly_retention"], cohort="cohort_week", period="weeks_since", value="retention",
        size="cohort_size",
        title="שימור לפי קוהורט שבועי",
        subtitle="אחוז המשתמשים שחזרו לפיצ'ר בכל שבוע אחרי השימוש הראשון, לפי שבוע ההצטרפות.",
        cohort_label="שבוע הצטרפות", size_label="משתמשים",
    ), col_span=12)

    # ----- Category 3: quality -------------------------------------------------
    quality = dash.add_category("איכות וביצועים", subtitle="מהירות, אמינות ושגיאות.", icon="gauge")
    quality.set_highlight(
        "חיפושים ללא תוצאות, בשבוע האחרון",
        data["zero_result_rate"]["zero_result_rate"].iloc[-1], value_format="percent",
    )

    latency = quality.add_section("זמני תגובה", subtitle="התפלגות זמן התגובה לפי פלטפורמה.")
    latency.add(box_plot(
        data["latency_samples"], category="platform", value="seconds",
        title="התפלגות זמן תגובה",
        subtitle="שניות לחיפוש: חציון, רבעונים וחריגים לכל פלטפורמה.",
        value_format="decimal", show_values=True, category_label="פלטפורמה", value_label="שניות",
    ), col_span=4)
    latency.add(bar_chart(
        data["zero_result_rate"], x="week", y="zero_result_rate",
        title="חיפושים ללא תוצאות",
        subtitle="אחוז החיפושים השבועי שלא החזירו אף תוצאה.",
        value_format="percent", show_values=True, x_label="תחילת השבוע", value_label="שיעור",
        target=4.0, target_label="תקרה",            # a ceiling: the rate should stay under it
    ), col_span=4)
    # Long category names read best on horizontal bars.
    latency.add(horizontal_bar_chart(
        data["errors_by_type"], category="error_type", value="errors",
        title="שגיאות לפי סוג",
        subtitle="מספר השגיאות בחודש. ששת הסוגים הנפוצים, והשאר בשורה \"אחר\".",
        top_n=6, category_label="סוג שגיאה", value_label="שגיאות",
        show_share=True,
    ), col_span=4)

    topics = quality.add_section("נושאי החיפוש", subtitle="על מה מחפשים, לפי תחום תוכן.")
    topics.add(treemap_chart(
        data["searches_by_topic"], label="topic", value="searches", group="area",
        title="חיפושים לפי נושא",
        subtitle="גודל כל מלבן הוא מספר החיפושים בנושא בחודש. הצבע הוא תחום התוכן.",
        label_header="נושא", value_label="חיפושים", group_label="תחום",
    ), col_span=12)

    return dash


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the dashboard into a single HTML file.")
    parser.add_argument("--user", default=USER_NAME, help="name shown in the top bar")
    parser.add_argument("--image", default=USER_IMAGE, help="path to a picture of the user (optional)")
    parser.add_argument("--palette", default=PALETTE, choices=PALETTES, help="primary colour of the dashboard")
    parser.add_argument("--output", default=str(OUTPUT_PATH), help="where to write the HTML file")
    args = parser.parse_args()
    dashboard = build_dashboard(load_data(), user_name=args.user, user_image=args.image, palette=args.palette)
    path = dashboard.save(args.output)
    print(f"Dashboard written to: {path}")


if __name__ == "__main__":
    main()
