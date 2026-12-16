"""קובץ לימוד: איך בונים דשבורד, צעד אחרי צעד.

הרצה:
    python learn_example.py

התוצאה: output/learn_example.html  (קובץ HTML אחד, נפתח בדפדפן, בלי אינטרנט).

איך לקרוא את הקובץ:
    מעל כל שורה שיוצרת משהו בדשבורד יש הערה שמסבירה בדיוק מה היא יוצרת.
    הנתונים כתובים ידנית כרשימות פשוטות של שורות (רשימה של מילונים), בלי חישובים.
    הפונקציה table(...) רק עוטפת את הרשימה בטבלה, כי זה מה שפונקציות הגרפים מקבלות.

מבנה כל דשבורד (4 רמות):
    dash     = DashboardBuilder(...)         הדף כולו: כותרת, צבע, סרגל עליון
    category = dash.add_category(...)        פריט בתפריט הצד = עמוד אחד
    section  = category.add_section(...)     קבוצת כרטיסים עם כותרת בתוך העמוד
    section.add(גרף(...))                    כרטיס אחד (גרף / KPI / טבלה) בתוך הקבוצה

רוחב כרטיס (col_span): הדף מחולק ל-12 עמודות. 12 = שורה מלאה, 6 = חצי, 4 = שליש, 3 = רבע.
פורמט מספרים (value_format): "number" 12,345 | "decimal" 12.3 | "decimal2" 12.34 |
                             "percent" 14.2%  (מעבירים 14.2, לא 0.142) | "compact" 12.3K
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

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

OUTPUT_PATH = Path(__file__).resolve().parent / "output" / "learn_example.html"


def table(rows):
    """הופך רשימה של שורות (מילונים) לטבלה שפונקציות הגרפים מקבלות. זה כל ה-pandas בקובץ."""
    return pd.DataFrame(rows)


def day(n):
    """תאריך: היום ה-n בדצמבר 2026."""
    return dt.date(2026, 12, n)


# =========================================================================== #
# חלק 1: הנתונים (מספרים מומצאים, כתובים ידנית)
# כל טבלה היא רשימה של שורות. כל שורה היא מילון: {"שם עמודה": ערך}.
# =========================================================================== #

# משתמשים פעילים ביום, לפי פלטפורמה (שורה לכל יום ופלטפורמה)
DAILY_USERS = [
    {"date": day(1), "platform": "iOS", "users": 520}, {"date": day(1), "platform": "Android", "users": 640},
    {"date": day(2), "platform": "iOS", "users": 540}, {"date": day(2), "platform": "Android", "users": 655},
    {"date": day(3), "platform": "iOS", "users": 510}, {"date": day(3), "platform": "Android", "users": 670},
    {"date": day(4), "platform": "iOS", "users": 580}, {"date": day(4), "platform": "Android", "users": 700},
    {"date": day(5), "platform": "iOS", "users": 610}, {"date": day(5), "platform": "Android", "users": 720},
    {"date": day(6), "platform": "iOS", "users": 630}, {"date": day(6), "platform": "Android", "users": 760},
    {"date": day(7), "platform": "iOS", "users": 650}, {"date": day(7), "platform": "Android", "users": 790},
]

# אחוז המרה ביום. צורה "רחבה": עמודה לכל קו (search_rate, click_rate)
DAILY_RATES = [
    {"date": day(1), "search_rate": 78.0, "click_rate": 41.0},
    {"date": day(2), "search_rate": 79.5, "click_rate": 42.5},
    {"date": day(3), "search_rate": 77.0, "click_rate": 43.0},
    {"date": day(4), "search_rate": 80.0, "click_rate": 46.0},
    {"date": day(5), "search_rate": 81.0, "click_rate": 48.5},
    {"date": day(6), "search_rate": 80.5, "click_rate": 49.0},
    {"date": day(7), "search_rate": 82.0, "click_rate": 51.0},
]

# משתמשים לפי צוות, בשבוע הקודם ובשבוע הנוכחי
TEAMS = [
    {"team": "מכירות", "period": "שבוע קודם", "users": 1200},
    {"team": "מכירות", "period": "השבוע", "users": 1350},
    {"team": "שירות", "period": "שבוע קודם", "users": 900},
    {"team": "שירות", "period": "השבוע", "users": 870},
    {"team": "מוצר", "period": "שבוע קודם", "users": 600},
    {"team": "מוצר", "period": "השבוע", "users": 720},
    {"team": "עיצוב", "period": "שבוע קודם", "users": 300},
    {"team": "עיצוב", "period": "השבוע", "users": 340},
]

# רכישות לפי צוות ופלטפורמה
PURCHASES = [
    {"team": "מכירות", "platform": "iOS", "purchases": 140}, {"team": "מכירות", "platform": "Android", "purchases": 180},
    {"team": "שירות", "platform": "iOS", "purchases": 90}, {"team": "שירות", "platform": "Android", "purchases": 70},
    {"team": "מוצר", "platform": "iOS", "purchases": 60}, {"team": "מוצר", "platform": "Android", "purchases": 85},
]

# שגיאות לפי מסך באפליקציה
ERRORS = [
    {"screen": "מסך תוצאות החיפוש", "errors": 120},
    {"screen": "מסך התשלום", "errors": 85},
    {"screen": "מסך הפרופיל", "errors": 40},
    {"screen": "מסך ההגדרות", "errors": 22},
    {"screen": "מסך הבית", "errors": 15},
]

# משתמשים לפי מחלקה וצוות (לעוגה עם "קדיחה" ולמפת עץ)
DEPARTMENTS = [
    {"department": "מכירות", "team": "מכירות שטח", "users": 800},
    {"department": "מכירות", "team": "מכירות טלפוניות", "users": 550},
    {"department": "שירות", "team": "תמיכה", "users": 600},
    {"department": "שירות", "team": "הדרכה", "users": 270},
    {"department": "מוצר", "team": "מוצר", "users": 450},
    {"department": "מוצר", "team": "עיצוב", "users": 340},
]

# משפך: שורה לכל שלב, בסדר המשפך
FUNNEL_BEFORE = [
    {"stage": "פתחו את החיפוש", "users": 10000},
    {"stage": "חיפשו", "users": 8000},
    {"stage": "לחצו על תוצאה", "users": 4200},
    {"stage": "רכשו", "users": 800},
]
FUNNEL_AFTER = [
    {"stage": "פתחו את החיפוש", "users": 12000},
    {"stage": "חיפשו", "users": 9300},
    {"stage": "לחצו על תוצאה", "users": 5600},
    {"stage": "רכשו", "users": 1150},
]

# מפל: מה השתנה בכל פלטפורמה בין שבוע קודם להשבוע (שלילי = ירידה)
CHANGES = [
    {"platform": "iOS", "change": 320},
    {"platform": "Android", "change": 450},
    {"platform": "Web", "change": -180},
]

# שימור: שורה לכל שבוע הצטרפות ומספר שבועות מאז (אחוזים)
COHORTS = [
    {"cohort": day(1), "week": 0, "retention": 100.0}, {"cohort": day(1), "week": 1, "retention": 52.0},
    {"cohort": day(1), "week": 2, "retention": 44.0}, {"cohort": day(1), "week": 3, "retention": 39.0},
    {"cohort": day(8), "week": 0, "retention": 100.0}, {"cohort": day(8), "week": 1, "retention": 55.0},
    {"cohort": day(8), "week": 2, "retention": 47.0},
    {"cohort": day(15), "week": 0, "retention": 100.0}, {"cohort": day(15), "week": 1, "retention": 58.0},
]

# זמני תגובה גולמיים (שורה לכל מדידה). התיבה מחשבת חציון ורבעונים בעצמה.
RESPONSE_TIMES = (
    [{"platform": "iOS", "seconds": s} for s in [0.8, 0.9, 1.0, 1.1, 1.1, 1.2, 1.3, 1.4, 2.9]]
    + [{"platform": "Android", "seconds": s} for s in [1.0, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0, 3.5]]
)

# ניסוי A/B: כמה משתמשים בכל קבוצה וכמה מהם המירו
AB_TEST = [
    {"group": "control", "users": 5000, "conversions": 400},
    {"group": "variant", "users": 5000, "conversions": 470},
]

# טבלת סיכום
SUMMARY = [
    {"team": "מכירות", "users": 1350, "purchases": 320, "rate": 23.7, "last_active": day(7)},
    {"team": "שירות", "users": 870, "purchases": 160, "rate": 18.4, "last_active": day(7)},
    {"team": "מוצר", "users": 720, "purchases": 145, "rate": 20.1, "last_active": day(6)},
    {"team": "עיצוב", "users": 340, "purchases": 52, "rate": 15.3, "last_active": day(5)},
]


# =========================================================================== #
# חלק 2: בניית הדשבורד
# =========================================================================== #
def build_dashboard() -> DashboardBuilder:

    # ----------------------------------------------------------------------- #
    # יוצר את הדשבורד עצמו (הדף כולו). רק title חובה.
    #   title         - השם שמופיע בראש התפריט
    #   subtitle      - שורת הסבר מתחת לשם
    #   data_period   - תקופת הנתונים (מוצגת בכותרת הדף)
    #   palette       - הצבע הראשי: green | pink | purple | orange | teal | blue
    #   theme         - ערכת הנושא בפתיחה: "light" | "dark" | "auto"
    #   actions_menu  - כפתור אחד בסרגל העליון עם מתג כהה/בהיר וייצוא PDF
    # ----------------------------------------------------------------------- #
    dash = DashboardBuilder(
        title="דשבורד לימוד",
        subtitle="דוגמה פשוטה לכל סוגי הרכיבים. נתוני דמה.",
        data_period=(day(1), day(7)),
        palette="green",
        theme="light",
        pdf_button=True,
        actions_menu=True,
    )

    # יוצר את "תקציר המנהלים" (שלוש שורות צבעוניות) בראש העמוד הראשון:
    #   positive = מה טוב (ירוק) | attention = מה דורש תשומת לב (כתום) | next_step = הצעד הבא
    dash.set_takeaways(
        positive="מספר המשתמשים עלה ב-12% לעומת השבוע הקודם.",
        attention="יש עלייה בשגיאות במסך תוצאות החיפוש.",
        next_step="להרחיב את הגרסה החדשה לכל המשתמשים.",
    )

    # ======================================================================= #
    # עמוד פתיחה (סקירה) - לא חובה
    # יוצר עמוד ראשון בתפריט, ובתחתיו נוסף אוטומטית כרטיס קישור לכל קטגוריה.
    #   icon        - אייקון בתפריט (שם מתוך layout.ICON_NAMES)
    #   links_title - הכותרת מעל כרטיסי הקישור לקטגוריות
    # ======================================================================= #
    home = dash.add_overview(
        title="סקירה",
        subtitle="תמונת המצב במבט אחד.",
        icon="home",
        links_title="קטגוריות",
    )

    # יוצר בעמוד הסקירה קבוצה (section) בשם "המספרים החשובים"
    headline = home.add_section("המספרים החשובים", subtitle="השבוע מול השבוע הקודם.")

    # יוצר כרטיס KPI "משתמשים פעילים": מספר גדול + חץ שינוי באחוזים מול previous_value.
    #   featured=True - הכרטיס המודגש (צבעוני) בשורה
    headline.add(kpi_card("משתמשים פעילים", 3280, previous_value=2930, compared_to="השבוע הקודם", featured=True))

    # יוצר כרטיס KPI "שיעור המרה" באחוזים.
    #   delta_type="points" - השינוי מוצג בנקודות אחוז (1.6 נק׳) ולא באחוזים מהאחוז
    headline.add(kpi_card("שיעור המרה", 9.6, value_format="percent", previous_value=8.0,
                          delta_type="points", compared_to="השבוע הקודם"))

    # יוצר כרטיס KPI "זמן תגובה" שבו ירידה היא דבר טוב.
    #   higher_is_better=False - עלייה תיצבע באדום וירידה בירוק
    #   suffix - טקסט אחרי המספר
    headline.add(kpi_card("זמן תגובה חציוני", 1.25, value_format="decimal2", suffix=" שנ׳",
                          previous_value=1.4, compared_to="השבוע הקודם", higher_is_better=False))

    # יוצר כרטיס KPI "הכנסות" עם קידומת ₪ ומספר מקוצר (56.4K).
    #   target - יעד: מוסיף פס התקדמות ו"הושג" / כמה חסר
    headline.add(kpi_card("הכנסות", 56400, value_format="compact", prefix="₪",
                          previous_value=49800, compared_to="השבוע הקודם", target=60000))

    # ======================================================================= #
    # קטגוריה 1: מגמות (פריט בתפריט + עמוד)
    #   icon     - אייקון בתפריט
    #   expanded - הפריט בתפריט פתוח מההתחלה (מציג את הקבוצות שבו)
    # ======================================================================= #
    trends = dash.add_category("מגמות", subtitle="גרפי קו לאורך זמן.", icon="chart", expanded=True)

    # יוצר את המספר שמייצג את הקטגוריה בכרטיס שלה בעמוד הסקירה
    trends.set_highlight("משתמשים ביום, בממוצע", 1300, value_format="number")

    # יוצר בעמוד "מגמות" קבוצה בשם "גרפי קו"
    lines = trends.add_section("גרפי קו")

    # יוצר גרף קו "משתמשים פעילים ביום" - קו אחד לכל פלטפורמה.
    #   x="date"            - ציר X: עמודת התאריך
    #   y="users"           - ציר Y: עמודת הערך
    #   series="platform"   - קו נפרד לכל ערך בעמודה הזו (iOS, Android)
    #   events              - קו אנכי מסומן בתאריך מסוים (למשל השקה)
    #   col_span=7          - 7 מתוך 12 עמודות רוחב
    lines.add(line_chart(
        table(DAILY_USERS), x="date", y="users", series="platform",
        title="משתמשים פעילים ביום",
        subtitle="לפי פלטפורמה.",
        events=[{"date": day(4), "label": "השקת גרסה"}],
        height=240,
        col_span=7,
    ))

    # יוצר גרף קו "שיעור חיפוש ולחיצה" - שני קווים משתי עמודות שונות (צורה "רחבה").
    #   y=[...]             - רשימת עמודות: קו לכל עמודה
    #   series_labels       - שמות התצוגה של הקווים
    #   target              - קו יעד מקווקו
    #   y_from_zero=False   - הציר מתחיל קרוב לנתונים ולא מאפס
    lines.add(line_chart(
        table(DAILY_RATES), x="date", y=["search_rate", "click_rate"],
        series_labels={"search_rate": "חיפשו", "click_rate": "לחצו על תוצאה"},
        title="שיעור חיפוש ולחיצה",
        subtitle="אחוז מהמשתמשים הפעילים.",
        value_format="percent",
        y_from_zero=False,
        target=50, target_label="יעד לחיצה",
        col_span=5,
    ))

    # ======================================================================= #
    # קטגוריה 2: השוואות (גרפי עמודות)
    # ======================================================================= #
    compare = dash.add_category("השוואות", subtitle="גרפי עמודות.", icon="gauge")
    bars = compare.add_section("גרפי עמודות")

    # יוצר גרף עמודות פשוט "משתמשים לפי צוות" - עמודה לכל צוות.
    #   השבוע בלבד: מסננים את הרשימה בשורה פשוטה (list comprehension)
    #   sort="desc"     - מהגדול לקטן
    #   show_values     - המספר כתוב מעל כל עמודה
    #   show_share      - בחלונית הריחוף מוצג גם האחוז מהסך הכול
    this_week = [row for row in TEAMS if row["period"] == "השבוע"]
    bars.add(bar_chart(
        table(this_week), x="team", y="users",
        title="משתמשים לפי צוות", subtitle="השבוע.",
        sort="desc", show_values=True, show_share=True,
        x_label="צוות", value_label="משתמשים",
        col_span=6,
    ))

    # יוצר גרף עמודות מקובצות "השבוע מול שבוע קודם" - שתי עמודות צמודות לכל צוות.
    #   series="period" - צבע עמודה לכל ערך בעמודה period
    bars.add(grouped_bar_chart(
        table(TEAMS), x="team", y="users", series="period",
        title="השבוע מול שבוע קודם", subtitle="משתמשים לפי צוות.",
        show_values=True, x_label="צוות",
        col_span=6,
    ))

    # יוצר גרף עמודות מוערמות "רכישות לפי צוות ופלטפורמה" - כל עמודה בנויה משכבות.
    #   series="platform" - שכבה לכל פלטפורמה
    bars.add(stacked_bar_chart(
        table(PURCHASES), x="team", y="purchases", series="platform",
        title="רכישות לפי צוות ופלטפורמה",
        show_values=True, x_label="צוות",
        col_span=6,
    ))

    # יוצר גרף עמודות מוערמות ל-100% "תמהיל פלטפורמות" - כל עמודה = 100%, והשכבות הן החלקים.
    #   מעבירים מספרים גולמיים; האחוזים מחושבים לבד
    bars.add(stacked_bar_100_chart(
        table(PURCHASES), x="team", y="purchases", series="platform",
        title="תמהיל פלטפורמות ברכישות", subtitle="החלק של כל פלטפורמה בכל צוות.",
        show_values=True, x_label="צוות",
        col_span=6,
    ))

    # יוצר גרף עמודות אופקי "שגיאות לפי מסך" - מתאים לשמות ארוכים.
    #   category / value - (במקום x / y) עמודת השם ועמודת הערך
    #   top_n=4          - 4 הגדולים, השאר מסוכמים לשורת "אחר"
    bars.add(horizontal_bar_chart(
        table(ERRORS), category="screen", value="errors",
        title="שגיאות לפי מסך",
        sort="desc", top_n=4, show_values=True,
        category_label="מסך", value_label="שגיאות",
        col_span=6,
    ))

    # יוצר כרטיס עם מתג תצוגות "משתמשים פעילים" - אותו מדד בשלוש תצוגות, והצופה בוחר.
    #   מילון: {שם הכפתור: רכיב}. default - התצוגה שמוצגת בפתיחה
    ios_only = [row for row in DAILY_USERS if row["platform"] == "iOS"]
    bars.add(switchable(
        {
            "קו": line_chart(table(ios_only), x="date", y="users"),
            "עמודות": bar_chart(table(ios_only), x="date", y="users", show_values=True),
            "טבלה": data_table(table(ios_only), title="", labels={"date": "תאריך", "users": "משתמשים"}),
        },
        title="משתמשי iOS ביום",
        subtitle="אותו מדד בשלוש תצוגות.",
        default="קו",
        col_span=6,
    ))

    # ======================================================================= #
    # קטגוריה 3: פילוחים ומשפכים
    # ======================================================================= #
    breakdowns = dash.add_category("פילוחים ומשפכים", subtitle="עוגה, מפת עץ, משפך, מפל.", icon="funnel")
    parts = breakdowns.add_section("חלקים מתוך שלם")

    # יוצר גרף טבעת (דונאט) "משתמשים לפי מחלקה". לחיצה על פרוסה פותחת את הצוותים שלה.
    #   category="department" - פרוסה לכל מחלקה (השורות של אותה מחלקה מסוכמות)
    #   detail="team"         - מה נפתח בלחיצה על פרוסה
    #   donut=True            - טבעת עם הסך הכול באמצע; False = עוגה מלאה
    parts.add(pie_chart(
        table(DEPARTMENTS), category="department", value="users",
        detail="team", detail_label="צוות",
        donut=True, center_label="משתמשים",
        title="משתמשים לפי מחלקה", subtitle="לחצו על מחלקה כדי לראות את הצוותים.",
        category_label="מחלקה", value_label="משתמשים",
        col_span=6,
    ))

    # יוצר מפת עץ "משתמשים לפי צוות" - מלבן לכל צוות, גודל = ערך, צבע = מחלקה.
    #   label="team"        - מה כל מלבן
    #   group="department"  - לפי מה צובעים
    parts.add(treemap_chart(
        table(DEPARTMENTS), label="team", value="users", group="department",
        title="משתמשים לפי צוות", subtitle="גודל = משתמשים. צבע = מחלקה.",
        show_values=True,
        col_span=6,
    ))

    flow = breakdowns.add_section("משפך ומפל")

    # יוצר גרף משפך "משפך החיפוש" - פס לכל שלב, עם אחוז המעבר בין שלבים.
    #   השורות חייבות להיות בסדר המשפך
    flow.add(funnel_chart(
        table(FUNNEL_AFTER), stage="stage", value="users",
        title="משפך החיפוש", subtitle="כמה משתמשים הגיעו לכל שלב.",
        show_values=True,
        col_span=6,
    ))

    # יוצר גרף מפל "מה שינה את מספר המשתמשים" - עמודת פתיחה, שינוי לכל פלטפורמה, ועמודת סיכום.
    #   start_value / start_label - העמודה הראשונה (נקודת המוצא)
    #   total_label               - העמודה האחרונה (התוצאה)
    flow.add(waterfall_chart(
        table(CHANGES), label="platform", value="change",
        start_value=2690, start_label="שבוע קודם",
        total_label="השבוע",
        title="מה שינה את מספר המשתמשים",
        show_values=True,
        col_span=6,
    ))

    # יוצר משפך השוואתי "לפני ואחרי ההשקה" - שני משפכים זה לצד זה, עם השינוי בהמרה בכל שלב.
    #   קודם הטבלה המוקדמת, אחר כך המאוחרת
    flow.add(funnel_compare_chart(
        table(FUNNEL_BEFORE), table(FUNNEL_AFTER),
        stage="stage", value="users",
        previous_label="לפני ההשקה", current_label="אחרי ההשקה",
        title="משפך החיפוש לפני ואחרי ההשקה",
        show_values=True,
        col_span=12,
    ))

    spread = breakdowns.add_section("שימור והתפלגות")

    # יוצר מפת חום "שימור לפי שבוע הצטרפות" - שורה לכל קבוצת הצטרפות, עמודה לכל שבוע מאז.
    #   cohort - עמודת קבוצת ההצטרפות | period - שבועות מאז | value - אחוז השימור
    spread.add(cohort_heatmap(
        table(COHORTS), cohort="cohort", period="week", value="retention",
        title="שימור לפי שבוע הצטרפות",
        value_format="percent", period_prefix="שבוע", show_values=True,
        col_span=8,
    ))

    # יוצר תרשים תיבה "התפלגות זמן התגובה" - חציון, רבעונים וחריגים לכל פלטפורמה.
    #   מעבירים את המדידות הגולמיות; החישוב נעשה לבד
    spread.add(box_plot(
        table(RESPONSE_TIMES), category="platform", value="seconds",
        title="התפלגות זמן התגובה", subtitle="בשניות.",
        value_format="decimal2", show_values=True,
        col_span=4,
    ))

    # ======================================================================= #
    # קטגוריה 4: ניסויים וטבלאות
    # ======================================================================= #
    more = dash.add_category("ניסויים וטבלאות", subtitle="ניסוי A/B, טבלה ומציין מקום.", icon="smartphone")
    tests = more.add_section("ניסויים")

    # יוצר כרטיס ניסוי A/B "סדר תוצאות חדש" - המרה בכל קבוצה, ההפרש, והאם הוא מובהק.
    #   group            - העמודה שאומרת לאיזו קבוצה שייכת השורה
    #   control/variant  - הערכים של שתי הקבוצות בעמודה הזו
    #   users/conversions- כמה נחשפו / כמה המירו
    #   .explain(...)    - מוסיף לכרטיס כפתור (i) עם הסבר איך המספר מחושב
    tests.add(ab_test_card(
        table(AB_TEST), group="group", users="users", conversions="conversions",
        control="control", variant="variant",
        control_label="גרסה קיימת", variant_label="גרסה חדשה",
        title="סדר תוצאות חדש", metric_label="שיעור המרה",
        confidence=0.95,
        col_span=6,
    ).explain("שיעור המרה = ממירים חלקי משתמשים, בכל קבוצה."))

    # יוצר מציין מקום "גרף שעוד לא נבנה" - כרטיס ריק עם כותרת, לתכנון פריסה לפני שיש נתונים
    tests.add(placeholder("גרף שעוד לא נבנה", subtitle="מציין מקום.", col_span=6, height=200))

    tables = more.add_section("טבלה")

    # יוצר טבלת נתונים "סיכום לפי צוות" עם מיון, עמודים, תיבת סינון וייצוא לאקסל.
    #   columns   - אילו עמודות ובאיזה סדר
    #   labels    - כותרות העמודות לתצוגה
    #   formats   - פורמט לכל עמודה (percent / decimal2 / date ...)
    #   sort_by   - לפי מה ממוינת בפתיחה
    tables.add(data_table(
        table(SUMMARY),
        title="סיכום לפי צוות",
        columns=["team", "users", "purchases", "rate", "last_active"],
        labels={"team": "צוות", "users": "משתמשים", "purchases": "רכישות",
                "rate": "שיעור המרה", "last_active": "פעילות אחרונה"},
        formats={"rate": "percent", "last_active": "date"},
        sort_by="users", sort_desc=True,
        page_size=10, filterable=True,
        col_span=12,
    ))

    return dash


# =========================================================================== #
# חלק 3: שמירה לקובץ HTML אחד
# =========================================================================== #
if __name__ == "__main__":
    dashboard = build_dashboard()
    # שומר את כל הדשבורד לקובץ HTML עצמאי אחד (כולל גופנים וסקריפטים, בלי אינטרנט)
    path = dashboard.save(OUTPUT_PATH)
    print(f"Dashboard written to: {path}")
