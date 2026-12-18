"""A complete dashboard in one short file: every component and every option, once.

Run it with::

    python example_dashboard.py

and open ``output/example_dashboard.html``. Read the file from top to bottom:

    PART 1  the data: two small tables (mock data, invented numbers)
    PART 2  the dashboard itself: DashboardBuilder -> categories -> sections -> cards
    PART 3  saving the single HTML file

How a dashboard is put together::

    dash     = DashboardBuilder(...)            the page: title, colour, top bar
    category = dash.add_category(...)           one entry in the menu = one page
    section  = category.add_section(...)        a titled group of cards on that page
    section.add(some_chart(table, ...))         one card; cards appear in the order added

    home     = dash.add_overview(...)           optional: an opening page with a card per category

Every chart function takes a pandas DataFrame and the names of the columns to use.
Above every chart there is a "DATA" comment that lists the columns the chart needs,
with one example value for each. That is the shape your own table has to arrive in.

The same pattern repeats for every chart:

    1. prepare a small table with pandas (groupby / sum), a few lines at most;
    2. pass it to the chart function with the column names;
    3. add the result to a section.

Nothing is calculated in the browser: what you pass here is what is shown.

Options that mean the same thing in every chart::

    title, subtitle   the card's heading, and one line that says how the number is calculated
    col_span          the card's width on a 12-column grid: 12 = a full row, 6 = half, 4 = a third
    height            the height of the drawing in pixels
    value_format      how numbers are written:
                          "number"    12,345          "decimal"   12.3       "decimal2"  12.34
                          "percent"   14.2%  (pass 14.2, not 0.142)          "compact"   12.3K
                          "auto"      KPI cards only: compact from 10,000 and up
    show_values       write the values on the chart itself (they are always in the tooltip)
    agg               what to do when several rows fall on the same bar / point / slice:
                      "sum" (the default), "mean", "median", "min", "max", "count"
    *_label           display names for the tooltip and for the headers of the Excel export

Every call below spells out all the options of its function, so a call can be copied
and trimmed. tests/test_example.py fails if an option is ever missing from this file.
"""
from __future__ import annotations

import datetime as dt
import random
from pathlib import Path
from typing import Tuple

import pandas as pd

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
from layout import DashboardBuilder, placeholder, switchable

OUTPUT_PATH = Path(__file__).resolve().parent / "output" / "example_dashboard.html"
FIRST_DAY = dt.date(2026, 11, 1)
DAYS = 28
LAUNCH_DAY = dt.date(2026, 11, 12)        # a new version went out on this day


# =========================================================================== #
# PART 1: THE DATA
# Two tables. Inside the closed network, replace this function with one that
# reads your real tables and returns the same columns.
# =========================================================================== #
def load_tables() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Return ``(activity, cohorts)``. Everything here is invented.

    ``activity``: one row per day, platform, team and experiment group.

        date        datetime  2026-11-01
        platform    text      "iOS"
        department  text      "מכירות"
        team        text      "מכירות שטח"
        group       text      "control"      (the experiment group: control / variant)
        visits      number    71             (users who opened the search)
        searches    number    54             (of them: users who searched)
        clicks      number    31             (of them: users who clicked a result)
        purchases   number    5              (of them: users who bought)
        errors      number    2
        seconds     number    0.9            (response time)

    ``cohorts``: one row per sign-up week and number of weeks since.

        cohort_week   datetime  2026-10-04
        weeks_since   number    2
        retention     number    45.7         (percent units: 45.7 means 45.7%)
        cohort_size   number    1924
    """
    rng = random.Random(7)
    teams = {
        "מכירות": ["מכירות שטח", "מכירות טלפוניות"],
        "שירות": ["תמיכה", "הדרכה"],
        "מוצר": ["מוצר", "עיצוב"],
    }
    platform_size = {"iOS": 60, "Android": 78, "Web": 36}
    platform_seconds = {"iOS": 1.1, "Android": 1.4, "Web": 1.8}
    rows = []
    for offset in range(DAYS):
        day = pd.Timestamp(FIRST_DAY) + pd.Timedelta(days=offset)
        weekend = 0.8 if day.dayofweek in (4, 5) else 1.0        # Friday / Saturday
        launched = day >= pd.Timestamp(LAUNCH_DAY)               # after the launch: fewer search, more click
        for platform, size in platform_size.items():
            for department, team_names in teams.items():
                for team_index, team in enumerate(team_names):
                    for group, buy_rate in (("control", 0.20), ("variant", 0.23)):
                        visits = round(size * weekend * (1 + offset * 0.012) * (1.25 - team_index * 0.4) * rng.uniform(0.85, 1.15))
                        searches = round(visits * rng.uniform(0.74, 0.86) * (0.96 if launched else 1.0))
                        clicks = round(searches * rng.uniform(0.5, 0.62) * (1.12 if launched else 1.0))
                        purchases = round(clicks * buy_rate * rng.uniform(0.8, 1.2))
                        seconds = rng.gauss(platform_seconds[platform], 0.22) + (rng.uniform(1.5, 3) if rng.random() < 0.03 else 0)
                        rows.append({
                            "date": day, "platform": platform, "department": department, "team": team,
                            "group": group, "visits": visits, "searches": searches, "clicks": clicks,
                            "purchases": purchases, "errors": rng.randint(0, 2 + 3 * team_index + (4 if department == "שירות" else 0)),
                            "seconds": round(max(0.3, seconds), 2),
                        })
    activity = pd.DataFrame(rows)

    cohort_rows = []
    first_cohort = pd.Timestamp(2026, 10, 4)
    for week in range(8):
        size = rng.randint(1600, 2600)
        for weeks_since in range(8 - week):
            retention = 100.0 if weeks_since == 0 else 52 * (0.86 ** (weeks_since - 1)) + rng.uniform(-2, 2)
            cohort_rows.append({
                "cohort_week": first_cohort + pd.Timedelta(weeks=week), "weeks_since": weeks_since,
                "retention": round(retention, 1), "cohort_size": size,
            })
    return activity, pd.DataFrame(cohort_rows)


# =========================================================================== #
# PART 2: THE DASHBOARD
# =========================================================================== #
def build_dashboard(activity: pd.DataFrame, cohorts: pd.DataFrame) -> DashboardBuilder:
    last_day = activity["date"].max()
    this_week = activity[activity["date"] > last_day - pd.Timedelta(days=7)]
    last_week = activity[(activity["date"] <= last_day - pd.Timedelta(days=7)) & (activity["date"] > last_day - pd.Timedelta(days=14))]

    # ----------------------------------------------------------------------- #
    # The page. Only `title` is required; every other option is shown here with
    # its meaning. The value written is the default unless the comment says otherwise.
    # ----------------------------------------------------------------------- #
    dash = DashboardBuilder(
        title="דשבורד לדוגמה",                       # the name at the top of the menu
        subtitle="כל הרכיבים וכל האפשרויות. נתוני דמה.",    # one sentence under the name (default: none)
        data_period=(FIRST_DAY, FIRST_DAY + dt.timedelta(days=DAYS - 1)),   # (start, end) or a ready text (default: none)
        category_mode="pages",          # "pages": one category per page | "scroll": one long page
        user_name="דנה לוי",             # shown in the top bar; None -> "אנונימי" (default: None)
        user_image=None,                # path to a local picture file; None -> initials
        search_mode="dim",              # the search fades cards that do not match | "hide": removes them
        nav_label="תפריט",               # the small heading above the menu
        sticky_sidebar=True,            # the menu stays in view while the page scrolls
        dark_mode=True,                 # offer the dark / light switch in the top bar
        dark_tokens=None,               # change single dark colours, e.g. {"--canvas": "#0e0f0f"}
        theme="light",                  # the theme a viewer sees first: "light" | "dark" | "auto"
        palette="green",                # primary colour: green | pink | purple | orange | teal | blue
        pdf_button=True,                # the "export to PDF" button in the top bar (default: False)
        actions_menu=True,              # one button that opens a menu with the dark / light switch and the PDF
                                        # export, instead of a button for each in the top bar (default: False)
        animate=True,                   # entrance animation: numbers count up, bars grow, lines are drawn
        backdrop="water",               # behind the frame: "water" (slow light ripples in the palette's colour) | "plain"
        show_generated_at=True,         # the "updated at" chip in the page header
        generated_at=None,              # a fixed datetime for that chip; None -> the time of the build
        embed_font=True,                # embed the Heebo font into the file (about 60 KB)
    )

    # The executive summary at the top of the first page. Each line is a text, or a
    # list of texts for several bullets. All three are optional.
    dash.set_takeaways(
        positive="מספר המשתמשים הפעילים עלה, והניסוי על סדר התוצאות הצליח.",
        attention=["זמן התגובה באתר גבוה מהיעד.", "מספר השגיאות בצוות התמיכה עולה."],
        next_step="להרחיב את הגרסה החדשה לכל המשתמשים.",
    )

    # DATA for a KPI card: no table, just numbers you calculated.
    visits_now, visits_before = int(this_week["visits"].sum()), int(last_week["visits"].sum())
    rate_now = this_week["purchases"].sum() / this_week["visits"].sum() * 100        # percent units: 4.9 = 4.9%
    rate_before = last_week["purchases"].sum() / last_week["visits"].sum() * 100
    seconds_now, seconds_before = float(this_week["seconds"].median()), float(last_week["seconds"].median())
    income_now, income_before = int(this_week["purchases"].sum()) * 49, int(last_week["purchases"].sum()) * 49

    # ======================================================================= #
    # THE OVERVIEW PAGE (optional)
    # The page the dashboard opens on. It is always the first entry in the menu. It shows:
    #   1. the executive summary (set_takeaways above);
    #   2. the sections and cards added to it here, exactly as with a category;
    #   3. one card per category, added automatically as the last section. A click on a
    #      card opens its category. The card shows the category's icon, title, subtitle
    #      and section names, and one number if the category chose one (set_highlight).
    # Without this call the dashboard simply opens on the first category.
    # ======================================================================= #
    home = dash.add_overview(
        title="סקירה",                               # the name in the menu and the page title
        subtitle="תמונת המצב במבט אחד, ומשם לכל קטגוריה.",    # one sentence under the title (default: none)
        icon="home",                                # menu icon, one of layout.ICON_NAMES
        links_title="קטגוריות המדידה",                 # heading of the section with the category cards
        links_subtitle="לחיצה על כרטיס פותחת את הקטגוריה.",   # one sentence under that heading
        links_col_span=None,            # width of each category card; None -> chosen so the rows come out full
        anchor="home",                  # a stable id for links (default: none)
    )
    # Cards on the overview page are added like anywhere else. A few main KPI cards are enough.
    headline = home.add_section("המספרים החשובים", subtitle="השבוע האחרון מול השבוע שקדם לו.")
    headline.add(kpi_card("משתמשים פעילים", visits_now, previous_value=visits_before, compared_to="השבוע הקודם", featured=True))
    headline.add(kpi_card("שיעור המרה", rate_now, value_format="percent", previous_value=rate_before, delta_type="points", compared_to="השבוע הקודם"))
    headline.add(kpi_card("זמן תגובה חציוני", seconds_now, value_format="decimal2", suffix=" שנ׳", previous_value=seconds_before, compared_to="השבוע הקודם", higher_is_better=False))
    headline.add(kpi_card("הכנסות", income_now, value_format="compact", prefix="₪", previous_value=income_before, compared_to="השבוע הקודם"))

    # ======================================================================= #
    # CATEGORY 1: KPI cards
    # A category is a menu entry and a page. icon: one of layout.ICON_NAMES.
    # ======================================================================= #
    kpis = dash.add_category(
        "מדדי מפתח",
        subtitle="כרטיסי KPI על כל האפשרויות שלהם.",
        icon="gauge",
        expanded=True,                  # the menu entry starts open (default: closed until clicked)
        anchor="kpis",                  # a stable id for links (optional)
    )
    # The one number that represents this category on its card on the overview page.
    # Optional: a category without it gets a card with no number (see the last category).
    kpis.set_highlight(
        "הכנסות השבוע",                  # what the number is
        income_now,                     # a number; a text is shown as it is; None shows "—"
        value_format="auto",            # as in kpi_card: auto | number | decimal | decimal2 | percent | compact
        prefix="₪",                     # text before the number (default: none)
        suffix="",                      # text after the number, e.g. " שנ׳"
    )

    # A section can carry its own takeaways, here or with section.set_takeaways(...).
    cards = kpis.add_section(
        "כרטיסי מדד",
        subtitle="השבוע האחרון מול השבוע שקדם לו.",
        takeaways={"positive": "מספר המשתמשים וההכנסות עלו מול השבוע הקודם."},
        anchor="kpi-cards",
    )

    # The numbers on these cards (visits_now, rate_now ...) were calculated above, before
    # the overview page, which shows some of them too.

    # The basic card: a value and the previous value. The change (in percent) is calculated.
    cards.add(kpi_card(
        "משתמשים פעילים", visits_now,
        previous_value=visits_before,
        compared_to="השבוע הקודם",       # the words after "עלייה מ..." / "ירידה מ..."
        subtitle="משתמשים שפתחו את החיפוש.",
        featured=True,                  # the highlighted card: use it for the first card of a row
        target=20000,                   # a goal: progress bar, and "הושג" or the gap that is left
    ).explain(                          # the info button: how the number is calculated
        "משתמשים ייחודיים שפתחו את החיפוש בשבעת הימים האחרונים.",
        source="טבלת הפעילות, מתעדכנת פעם ביום.",
        notes=["משתמשי בדיקה אינם נספרים.", "השבוע נספר מיום ראשון."],
    ))
    # A percentage: the change between two percentages is shown in percentage points.
    cards.add(kpi_card(
        "שיעור המרה", rate_now, value_format="percent",
        previous_value=rate_before, delta_type="points", compared_to="השבוע הקודם",
        subtitle="רכישות מתוך המשתמשים הפעילים.",
        target=11, target_label="יעד רבעוני",
    ).explain("מספר הרוכשים חלקי מספר המשתמשים הפעילים."))
    # A metric where lower is better: a rise is red, and the target is a ceiling.
    cards.add(kpi_card(
        "זמן תגובה חציוני", seconds_now, value_format="decimal2", suffix=" שנ׳",
        previous_value=seconds_before, compared_to="השבוע הקודם",
        higher_is_better=False,
        subtitle="חציון זמן התגובה לחיפוש.",
        target=1.2,
    ))
    # A prefix, an abbreviated number, and a change in the metric's own units.
    cards.add(kpi_card(
        "הכנסות", income_now, value_format="compact", prefix="₪",
        previous_value=income_before, delta_type="absolute", compared_to="השבוע הקודם",
        subtitle="סך הרכישות בשבוע, בשקלים.",
    ))

    special = kpis.add_section("מצבים מיוחדים", subtitle="שינוי שחושב מראש, ערך טקסטואלי וערך חסר.")
    special.set_takeaways(attention="כרטיס בלי ערך מציג הודעה במקום מספר.")
    # The change itself, when you already calculated it (instead of previous_value).
    # A KPI card is 3 columns wide (four in a row). col_span=4 puts three in a row.
    special.add(kpi_card("שביעות רצון", 4.4, value_format="decimal", delta=3.2, subtitle="ציון ממוצע מתוך 5.", col_span=4))
    special.add(kpi_card("סטטוס הניסוי", "בהרצה", subtitle="טקסט במקום מספר.", col_span=4))
    # The width can also be given when the card is added: this overrides the card's own col_span.
    special.add(kpi_card("מדד שעוד לא נמדד", None, subtitle="ערך חסר."), col_span=4)

    # ======================================================================= #
    # CATEGORY 2: lines and bars
    # ======================================================================= #
    trends = dash.add_category("מגמות והשוואות", subtitle="גרפי קו וגרפי עמודות.", icon="chart")
    trends.set_highlight("משתמשים ביום, בממוצע", activity.groupby("date")["visits"].sum().mean(), value_format="number")
    lines = trends.add_section("גרפי קו")

    # DATA for line_chart, long shape: one row per X value and series.
    #     date      datetime  2026-11-01
    #     platform  text      "iOS"          (one line per value of this column)
    #     visits    number    739
    daily = activity.groupby(["date", "platform"], as_index=False)["visits"].sum()
    lines.add(line_chart(
        daily, x="date", y="visits", series="platform",
        title="משתמשים פעילים ביום לפי פלטפורמה",
        subtitle="משתמשים ייחודיים ליום.",
        events=[{"date": LAUNCH_DAY, "label": "השקת הגרסה החדשה"}],    # a dated marker on the chart
        x_label="תאריך",                 # header of the X column in the Excel file
        height=240,                     # chart height in pixels (default: 200)
        col_span=7,                     # 7 of the 12 columns (default: 6)
    ))

    # DATA for line_chart, wide shape: one row per X value, one column per line.
    #     date         datetime  2026-11-01
    #     search_rate  number    79.2        (percent units)
    #     click_rate   number    44.4
    rates = activity.groupby("date", as_index=False)[["visits", "searches", "clicks"]].sum()
    rates["search_rate"] = rates["searches"] / rates["visits"] * 100
    rates["click_rate"] = rates["clicks"] / rates["visits"] * 100
    lines.add(line_chart(
        rates, x="date", y=["search_rate", "click_rate"],
        series_labels={"search_rate": "חיפשו", "click_rate": "לחצו על תוצאה"},     # display names of the lines
        title="שיעור החיפוש והלחיצה",
        subtitle="אחוז מהמשתמשים הפעילים ביום.",
        value_format="percent",
        y_from_zero=False,              # let the axis start near the data (default: start at zero)
        show_values=True,               # write values on the chart (default: tooltip only)
        target=50, target_label="יעד לחיצה",       # a dashed goal line
        col_span=5,
    ))

    # A chart can also do the grouping itself. Here the raw table goes in as it is,
    # and agg="mean" averages all the rows of each day.
    lines.add(line_chart(
        activity, x="date", y="seconds", agg="mean",
        title="זמן תגובה ממוצע ביום", subtitle="שניות.", value_format="decimal2",
        series_labels={"seconds": "זמן תגובה"},
        col_span=12,
    ))

    bars = trends.add_section("גרפי עמודות")

    # DATA for bar_chart: one row per category (more rows are combined with agg).
    #     team    text    "מכירות שטח"
    #     visits  number  13299
    by_team = activity.groupby("team", as_index=False)["visits"].sum()
    bars.add(bar_chart(
        by_team, x="team", y="visits",
        title="משתמשים פעילים לפי צוות", subtitle="סך הכול בתקופה.",
        value_format="number",          # see the list of formats at the top of the file
        sort="desc",                    # order by value: "desc" | "asc" (default: the table's order)
        top_n=5,                        # keep the 5 largest, sum the rest into "אחר"
        show_values=True,               # write each value above its bar
        show_share=True,                # the tooltip also shows the share of the total
        x_label="צוות", value_label="משתמשים",     # headers for the tooltip and Excel
        agg="sum",                      # several rows for one team are summed (the default)
        height=200,
        target=12000, target_label="יעד לצוות",
        col_span=6,
    ))

    # DATA for grouped_bar_chart, long shape: one row per category and series.
    #     team    text    "מכירות שטח"
    #     period  text    "this_week"    (one bar colour per value of this column)
    #     visits  number  3708
    two_weeks = pd.concat([last_week.assign(period="last_week"), this_week.assign(period="this_week")])
    by_period = two_weeks.groupby(["team", "period"], as_index=False)["visits"].sum()
    bars.add(grouped_bar_chart(
        by_period, x="team", y="visits", series="period",
        series_labels={"last_week": "השבוע הקודם", "this_week": "השבוע האחרון"},   # display names of the series
        title="השבוע האחרון מול הקודם", subtitle="משתמשים פעילים לפי צוות.",
        value_format="number",
        sort="desc", top_n=4,           # the 4 largest teams, the rest summed into "אחר"
        show_values=True, x_label="צוות",
        agg="sum", height=200,
        target=3500, target_label="יעד שבועי",
        col_span=6,
    ))

    # DATA for stacked_bar_chart: the same long shape.
    #     team       text    "מכירות שטח"
    #     platform   text    "iOS"       (one layer per value of this column)
    #     purchases  number  453
    by_team_platform = activity.groupby(["team", "platform"], as_index=False)["purchases"].sum()
    bars.add(stacked_bar_chart(
        by_team_platform, x="team", y="purchases", series="platform",
        series_labels={"Web": "אתר"},    # rename only the series you want to rename
        title="רכישות לפי צוות ופלטפורמה", subtitle="סך הכול בתקופה.",
        value_format="number",
        sort="desc", top_n=4,
        show_values=True, x_label="צוות",
        agg="sum", height=200,
        target=1300, target_label="יעד לצוות",    # compared with the full height of a bar
        col_span=6,
    ))

    # DATA for stacked_bar_100_chart: the same long shape, here with a date on the X axis.
    # Pass the raw numbers: the shares of 100% are calculated by the chart function.
    #     week      datetime  2026-11-01
    #     platform  text      "iOS"
    #     visits    number    5119
    weekly = activity.assign(week=activity["date"].dt.to_period("W-SAT").dt.start_time)
    weekly = weekly.groupby(["week", "platform"], as_index=False)["visits"].sum()
    bars.add(stacked_bar_100_chart(
        weekly, x="week", y="visits", series="platform",
        series_labels={"Web": "אתר"},
        title="תמהיל הפלטפורמות", subtitle="החלק של כל פלטפורמה בכל שבוע.",
        value_format="number",          # the format of the raw number in the tooltip
        sort=None, top_n=None,          # dates always stay in time order, so both are left empty
        show_values=True, x_label="תחילת השבוע",
        agg="sum", height=200,
        col_span=6,
    ))
    # The wide shape (one column per series, as in the second line chart) works in
    # these three charts too: y=["last_week", "this_week"] instead of series=...

    # DATA for horizontal_bar_chart: one row per category. Good for long names.
    #     team    text    "תמיכה"
    #     errors  number  474
    by_errors = activity.groupby("team", as_index=False)["errors"].sum()
    bars.add(horizontal_bar_chart(
        by_errors, category="team", value="errors",
        title="שגיאות לפי צוות", subtitle="ארבעת הצוותים המובילים, והשאר בשורה \"אחר\".",
        value_format="number",
        sort="desc", top_n=4, show_values=True, show_share=True,
        category_label="צוות", value_label="שגיאות",
        agg="sum",
        col_span=6,
    ))

    # A toggle: several versions of one card. Each version is a normal component,
    # prepared here ahead of time; the toggle only switches between them.
    total_daily = activity.groupby("date", as_index=False)["visits"].sum()
    total_weekly = weekly.groupby("week", as_index=False)["visits"].sum()
    bars.add(switchable(
        {
            "יומי": line_chart(total_daily, x="date", y="visits", series_labels={"visits": "משתמשים"}),
            "שבועי": bar_chart(total_weekly, x="week", y="visits", show_values=True),
            "טבלה": data_table(total_weekly, title="", labels={"week": "תחילת השבוע", "visits": "משתמשים"}),
        },
        title="משתמשים פעילים",
        subtitle="אותו מדד בשלוש תצוגות.",
        default="שבועי",                 # the version shown first (default: the first one)
        col_span=6,                     # default: the width of the first version
    ).explain("סך המשתמשים הפעילים בכל הפלטפורמות."))

    # ======================================================================= #
    # CATEGORY 3: breakdowns, funnels and distributions
    # ======================================================================= #
    breakdowns = dash.add_category("פילוחים ומשפכים", subtitle="עוגה, מפת עץ, משפך, משפך השוואתי, מפל, שימור והתפלגות.", icon="funnel")
    breakdowns.set_highlight("שיעור המרה", rate_now, value_format="percent")
    parts = breakdowns.add_section("חלקים מתוך שלם")

    # DATA for pie_chart with a drill-down: one row per category and sub-category.
    #     department  text    "מכירות"
    #     team        text    "מכירות שטח"   (optional: opens when a slice is clicked)
    #     visits      number  13299
    by_department = activity.groupby(["department", "team"], as_index=False)["visits"].sum()
    parts.add(pie_chart(
        by_department, category="department", value="visits",
        detail="team", detail_label="צוות",        # a click on a department shows its teams
        donut=True,                     # a ring with the total in the middle (the default)
        center_label="משתמשים",          # the caption under that total
        max_slices=5,                   # 2 to 5; smaller slices are summed into "אחר"
        show_values=True,               # the legend shows the numbers next to the shares
        title="משתמשים לפי מחלקה", subtitle="לחיצה על מחלקה מציגה את הצוותים שלה.",
        value_format="number",
        category_label="מחלקה", value_label="משתמשים",
        col_span=6,                     # default: 4
    ))
    # A full pie. The raw table goes in as it is, and the chart sums the rows of each platform.
    parts.add(pie_chart(
        activity, category="platform", value="purchases", agg="sum",
        donut=False,
        title="רכישות לפי פלטפורמה", subtitle="החלק של כל פלטפורמה מכלל הרכישות.",
        category_label="פלטפורמה", value_label="רכישות",
        col_span=6,
    ))

    # DATA for treemap_chart: one row per item, with an optional group column.
    #     department  text    "מכירות"       (optional: the colour)
    #     team        text    "מכירות שטח"   (the rectangle)
    #     searches    number  10310          (its size)
    by_searches = activity.groupby(["department", "team"], as_index=False)["searches"].sum()
    parts.add(treemap_chart(
        by_searches, label="team", value="searches", group="department",
        title="חיפושים לפי צוות", subtitle="גודל המלבן הוא מספר החיפושים. הצבע הוא המחלקה.",
        value_format="compact",         # 10.3K instead of 10,310
        top_n=12,                       # the 12 largest items, the rest summed into "אחר"
        show_values=True, height=240,
        label_header="צוות", value_label="חיפושים", group_label="מחלקה",
        agg="sum",
        col_span=12,
    ))

    flow = breakdowns.add_section("משפך ומפל")

    # DATA for funnel_chart: one row per stage, in funnel order.
    #     stage  text    "פתחו את החיפוש"
    #     users  number  66862
    def funnel_table(rows: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({
            "stage": ["פתחו את החיפוש", "חיפשו", "לחצו על תוצאה", "רכשו"],
            "users": [int(rows[column].sum()) for column in ("visits", "searches", "clicks", "purchases")],
        })

    funnel = funnel_table(activity)
    flow.add(funnel_chart(
        funnel, stage="stage", value="users",
        title="משפך החיפוש", subtitle="כמה משתמשים הגיעו לכל שלב.",
        value_format="number",
        show_values=True, stage_label="שלב", value_label="משתמשים",
        agg="sum",                      # several rows for one stage are summed
        col_span=6,
    ))

    # DATA for waterfall_chart: one row per change (negative = a decrease), in order.
    #     platform  text    "iOS"
    #     change    number  320
    change = (this_week.groupby("platform")["visits"].sum() - last_week.groupby("platform")["visits"].sum())
    change = change.rename("change").reset_index()
    flow.add(waterfall_chart(
        change, label="platform", value="change",
        start_value=visits_before, start_label="השבוע הקודם",    # the opening bar (optional)
        total_label="השבוע האחרון",                              # the closing bar; None hides it
        title="מה שינה את מספר המשתמשים", subtitle="השינוי בכל פלטפורמה בין שני השבועות.",
        value_format="number",
        show_values=True, label_header="פלטפורמה", height=240,
        col_span=6,
    ))

    # DATA for funnel_compare_chart: two tables of the funnel shape above, one per period.
    # The periods may differ in length: the comparison is between conversion rates.
    #     stage  text    "פתחו את החיפוש"
    #     users  number  24440           (in the earlier table)   42422   (in the later table)
    before_launch = funnel_table(activity[activity["date"] < pd.Timestamp(LAUNCH_DAY)])
    after_launch = funnel_table(activity[activity["date"] >= pd.Timestamp(LAUNCH_DAY)])
    flow.add(funnel_compare_chart(
        before_launch, after_launch,                # the earlier period first, then the later one
        stage="stage", value="users",
        title="משפך החיפוש לפני ההשקה ואחריה", subtitle="אותו משפך בשתי תקופות, והשינוי בהמרה בכל שלב.",
        value_format="number",
        previous_label="לפני ההשקה", current_label="אחרי ההשקה",    # the names of the two periods
        scale="share",                  # bar length = share of the period's first stage | "value": the number itself
        show_values=True, stage_label="שלב", value_label="משתמשים",
        agg="sum",
        col_span=12,
    ))

    spread = breakdowns.add_section("שימור והתפלגות")

    # DATA for cohort_heatmap: one row per cohort and period (the `cohorts` table as it is).
    #     cohort_week  datetime  2026-10-04
    #     weeks_since  number    2
    #     retention    number    45.7        (percent units)
    #     cohort_size  number    1924        (optional)
    spread.add(cohort_heatmap(
        cohorts, cohort="cohort_week", period="weeks_since", value="retention",
        size="cohort_size",
        title="שימור לפי שבוע הצטרפות", subtitle="אחוז המשתמשים שחזרו בכל שבוע אחרי ההצטרפות.",
        value_format="percent", period_prefix="שבוע", show_values=True,
        cohort_label="שבוע הצטרפות", size_label="משתמשים",
        agg="mean",                     # several rows for one cell are averaged (the default here)
        col_span=8,
    ))

    # DATA for box_plot: the raw observations, one row each. The quartiles are
    # calculated by the chart function, and the raw rows never reach the HTML.
    #     platform  text    "iOS"
    #     seconds   number  0.9
    spread.add(box_plot(
        activity, category="platform", value="seconds",
        title="התפלגות זמן התגובה", subtitle="חציון, רבעונים וחריגים, בשניות.",
        value_format="decimal2", show_values=True,
        max_outliers=20,                # at most 20 outlier points drawn per category
        category_label="פלטפורמה", value_label="שניות", height=240,
        col_span=4,
    ))

    # ======================================================================= #
    # CATEGORY 4: experiments, tables and layout helpers
    # ======================================================================= #
    more = dash.add_category("ניסויים וטבלאות", subtitle="כרטיס ניסוי A/B, טבלה, מצב ריק ומציין מקום.", icon="smartphone")
    # No set_highlight here: this category's card on the overview page has no number.
    tests = more.add_section("ניסויים")

    # DATA for ab_test_card: rows with the group, the users and the conversions.
    # Many rows per group are fine (here: one per day, platform and team): they are summed.
    #     group      text    "control"       (which rows are the control, which the variant)
    #     visits     number  71              (users exposed)
    #     purchases  number  5               (of them: users who converted)
    tests.add(ab_test_card(
        activity, group="group", users="visits", conversions="purchases",
        control="control", variant="variant",          # the two values of the group column
        title="סדר תוצאות חדש", subtitle="רכישות מתוך המשתמשים הפעילים, כל התקופה.",
        metric_label="שיעור המרה",
        control_label="גרסה קיימת", variant_label="גרסה חדשה",
        confidence=0.95,                # 0.95 = the usual 95% confidence level
        higher_is_better=True,          # False for rates that should go down (churn, errors)
        min_conversions=10,             # below this many conversions per group: "מדגם קטן מדי"
        col_span=6,
    ).explain(
        "שיעור המרה = רוכשים חלקי משתמשים פעילים, בכל קבוצה.",
        notes="ההפרש מובהק כשרווח הסמך שלו אינו כולל את האפס.",
    ))
    # One day of one team on one platform: too little data, so the card gives no verdict.
    first_day = activity["date"] == activity["date"].min()
    one_day = activity[first_day & (activity["team"] == "עיצוב") & (activity["platform"] == "Web")]
    tests.add(ab_test_card(
        one_day, group="group", users="visits", conversions="purchases", control="control", variant="variant",
        title="אותו ניסוי, יום אחד בצוות אחד", subtitle="דוגמה למדגם קטן מדי.",
    ))

    tables = more.add_section("טבלה")

    # DATA for data_table: one row per table row.
    #     department       text      "מכירות"
    #     team             text      "מכירות שטח"
    #     visits           number    13299
    #     purchases        number    1321
    #     conversion_rate  number    9.9     (percent units)
    #     seconds          number    1.47
    #     last_active      datetime  2026-11-28
    summary = activity.groupby(["department", "team"], as_index=False).agg(
        visits=("visits", "sum"), purchases=("purchases", "sum"), seconds=("seconds", "mean"), last_active=("date", "max"),
    )
    summary["conversion_rate"] = summary["purchases"] / summary["visits"] * 100
    tables.add(data_table(
        summary,
        title="סיכום לפי צוות", subtitle="שורה לכל צוות.",
        columns=["department", "team", "visits", "purchases", "conversion_rate", "seconds", "last_active"],   # which, and in what order
        labels={
            "department": "מחלקה", "team": "צוות", "visits": "משתמשים", "purchases": "רכישות",
            "conversion_rate": "שיעור המרה", "seconds": "זמן תגובה", "last_active": "פעילות אחרונה",
        },
        formats={"conversion_rate": "percent", "seconds": "decimal2", "last_active": "date"},
        sort_by="visits", sort_desc=True,       # the order the table opens in
        page_size=5,                    # rows per page
        filterable=True,                # the filter box above the table
        max_rows=300,                   # safety limit on the rows written into the file
        col_span=12,
    ))

    helpers = more.add_section("מצב ריק ומציין מקום")
    # A table without rows: every chart shows the standard "no data" message.
    helpers.add(line_chart(
        activity.iloc[0:0], x="date", y="visits", title="גרף ללא נתונים", subtitle="כך נראה רכיב שלא התקבלו עבורו שורות.",
    ))
    # A labelled empty slot, for planning a layout before the data exists.
    helpers.add(placeholder("גרף שעוד לא נבנה", subtitle="מציין מקום.", col_span=6, height=200))

    return dash


# =========================================================================== #
# PART 3: SAVE
# =========================================================================== #
if __name__ == "__main__":
    activity_table, cohorts_table = load_tables()
    dashboard = build_dashboard(activity_table, cohorts_table)
    path = dashboard.save(OUTPUT_PATH)              # one self-contained .html file
    print(f"Dashboard written to: {path}")
    # To show it inside another page, see embed.iframe_tag(html) in embed.py.
