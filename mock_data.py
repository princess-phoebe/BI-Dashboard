"""Generic mock data for developing and demonstrating dashboards.

Everything here is invented: names, numbers and dates carry no real information.

``load()`` returns a dictionary of DataFrames and plain values. Inside the closed
network, write a ``real_data.py`` with a ``load()`` function that returns the same
keys built from the real sources, and switch ``USE_MOCK`` in ``main.py``.
"""
from __future__ import annotations

import datetime as dt
import random
from typing import Any, Dict

import pandas as pd

PERIOD_START = dt.date(2026, 11, 1)
PERIOD_END = dt.date(2026, 11, 30)
PLATFORMS = ("iOS", "Android", "אתר")


def daily_active_users(seed: int = 7) -> pd.DataFrame:
    """Long format: one row per day and platform (date, platform, users)."""
    rng = random.Random(seed)
    base = {"iOS": 3200, "Android": 4100, "אתר": 1900}
    rows = []
    days = pd.date_range(PERIOD_START, PERIOD_END, freq="D")
    for i, day in enumerate(days):
        for platform in PLATFORMS:
            weekend = 0.82 if day.dayofweek in (4, 5) else 1.0   # Friday / Saturday dip
            launch_lift = 1.18 if day.date() >= dt.date(2026, 11, 12) else 1.0
            trend = 1 + i * 0.006
            users = base[platform] * weekend * launch_lift * trend * rng.uniform(0.94, 1.06)
            rows.append({"date": day, "platform": platform, "users": round(users)})
    return pd.DataFrame(rows)


def adoption_rate(seed: int = 11) -> pd.DataFrame:
    """Wide format: one row per day with the adoption rate in percent units."""
    rng = random.Random(seed)
    days = pd.date_range(PERIOD_START, PERIOD_END, freq="D")
    rate = 9.5
    rows = []
    for day in days:
        rate += rng.uniform(-0.15, 0.4)
        value = None if day.day in (20, 21) else round(rate, 2)   # two days without data
        rows.append({"date": day, "adoption_rate": value})
    return pd.DataFrame(rows)


def segments(seed: int = 3) -> pd.DataFrame:
    """One row per user segment with the key metrics."""
    rng = random.Random(seed)
    names = [
        "משתמשים חדשים (עד 30 יום)", "משתמשים ותיקים (מעל שנה)", "מנויי פרימיום", "מנויים בתוכנית בסיסית",
        "משתמשי ניסיון", "לקוחות עסקיים קטנים", "לקוחות עסקיים בינוניים", "ארגונים גדולים",
        "משתמשים שחזרו אחרי חצי שנה של חוסר פעילות", "סטודנטים", "שותפים ומשווקים", "צוותי תמיכה פנימיים",
        "משתמשי מובייל בלבד", "משתמשי דסקטופ בלבד",
    ]
    rows = []
    for name in names:
        users = rng.randint(180, 24000)
        searches = users * rng.uniform(1.4, 6.5)
        rows.append({
            "segment": name,
            "users": users,
            "searches": round(searches),
            "searches_per_user": round(searches / users, 2),
            "adoption_rate": round(rng.uniform(4, 31), 1),
            "last_active": PERIOD_END - dt.timedelta(days=rng.randint(0, 9)),
        })
    frame = pd.DataFrame(rows)
    frame["last_active"] = pd.to_datetime(frame["last_active"])
    frame.loc[4, "adoption_rate"] = None   # a missing value, to show how it is displayed
    return frame


def weekly_by_platform(dau: pd.DataFrame) -> pd.DataFrame:
    """Aggregate the daily rows to full weeks (Sunday to Saturday): week, platform, users."""
    full_weeks = dau[dau["date"] < pd.Timestamp(2026, 11, 29)].copy()   # 29-30 is a partial week
    full_weeks["week"] = full_weeks["date"] - pd.to_timedelta((full_weeks["date"].dt.dayofweek + 1) % 7, unit="D")
    return full_weeks.groupby(["week", "platform"], sort=False, as_index=False)["users"].sum()


def plan_adoption() -> pd.DataFrame:
    """Wide format: adoption rate (percent units) per plan, before and after the launch."""
    return pd.DataFrame({
        "plan": ["חינמית", "בסיסית", "פרימיום", "עסקית"],
        "before": [6.4, 9.8, 15.1, 18.9],
        "after": [9.1, 13.6, 21.7, 24.3],
    })


def zero_result_rate(seed: int = 5) -> pd.DataFrame:
    """Weekly share of searches that returned nothing (percent units)."""
    rng = random.Random(seed)
    weeks = pd.date_range(pd.Timestamp(2026, 10, 4), periods=8, freq="7D")
    rate = 7.6
    rows = []
    for week in weeks:
        rate = max(2.0, rate - rng.uniform(-0.3, 0.8))
        rows.append({"week": week, "zero_result_rate": round(rate, 1)})
    return pd.DataFrame(rows)


def errors_by_type() -> pd.DataFrame:
    """Error counts per error type."""
    return pd.DataFrame({
        "error_type": [
            "פסק זמן בשירות החיפוש", "שאילתה ארוכה מהמותר", "שגיאת הרשאות", "אינדקס לא זמין",
            "תקלה בהשלמה אוטומטית", "שגיאת תצוגה בתוצאות", "חריגה ממכסת בקשות", "קידוד תווים שגוי",
            "שגיאה לא מזוהה",
        ],
        "errors": [1840, 1210, 760, 540, 410, 365, 290, 120, 85],
    })


def search_funnel() -> pd.DataFrame:
    """Users reaching each stage of the search journey, in funnel order."""
    return pd.DataFrame({
        "stage": ["פתיחת שורת החיפוש", "הקלדת שאילתה", "צפייה בתוצאות", "לחיצה על תוצאה", "ביצוע פעולה"],
        "users": [48200, 41350, 30120, 17480, 6940],
    })


def search_funnel_previous() -> pd.DataFrame:
    """The same funnel one month earlier, for ``funnel_compare_chart``."""
    return pd.DataFrame({
        "stage": ["פתיחת שורת החיפוש", "הקלדת שאילתה", "צפייה בתוצאות", "לחיצה על תוצאה", "ביצוע פעולה"],
        "users": [44100, 37050, 26300, 14100, 5720],
    })


def search_sources() -> pd.DataFrame:
    """Searches by the place in the product where they started."""
    return pd.DataFrame({
        "source": ["שורת החיפוש הראשית", "קיצור מקלדת", "דף הבית", "תפריט צד", "התראות", "קישור חיצוני", "אחר"],
        "searches": [152400, 61800, 43900, 21500, 9800, 6200, 3100],
    })


def users_by_department() -> pd.DataFrame:
    """Active users and searches by department and team: one row per team.

    Two levels on purpose, for the drill-down pie: a department opens into its teams.
    """
    teams = {
        "מכירות": [("מכירות לעסקים", 6200, 31400), ("מכירות לארגונים", 4100, 26800), ("הצלחת לקוחות", 3300, 14900),
                   ("מכירות פנים", 1900, 7200)],
        "מוצר ופיתוח": [("פיתוח צד שרת", 3900, 22100), ("פיתוח צד לקוח", 3400, 18700), ("ניהול מוצר", 1700, 12300),
                        ("עיצוב", 1100, 5600), ("בדיקות", 950, 4100), ("תשתיות", 800, 3900), ("דאטה", 650, 5200)],
        "שירות לקוחות": [("תמיכה טכנית", 4800, 29500), ("מוקד טלפוני", 3600, 15800), ("הדרכה", 1200, 4700)],
        "שיווק": [("שיווק דיגיטלי", 2600, 11900), ("תוכן", 1500, 8800), ("אירועים", 700, 2100)],
        "כספים": [("הנהלת חשבונות", 1300, 5400), ("בקרה ותקציב", 900, 4300)],
        "משאבי אנוש": [("גיוס", 850, 3200), ("רווחה והדרכה", 600, 1900)],
        "משפטי": [("חוזים", 400, 2600), ("רגולציה", 250, 1500)],
    }
    rows = [
        {"department": department, "team": team, "users": users, "searches": searches}
        for department, members in teams.items()
        for team, users, searches in members
    ]
    return pd.DataFrame(rows)


def active_users_bridge() -> Dict[str, Any]:
    """Change in monthly active users, broken into its causes."""
    return {
        "start": 58400,
        "changes": pd.DataFrame({
            "cause": ["משתמשים חדשים", "משתמשים שחזרו", "נטישה", "מעבר לתוכנית אחרת", "חשבונות שנסגרו"],
            "change": [19200, 7100, -11400, -3900, -2600],
        }),
    }


def weekly_retention(seed: int = 9) -> pd.DataFrame:
    """Long format: sign-up week, weeks since sign-up, retention (percent units), cohort size."""
    rng = random.Random(seed)
    first_week = pd.Timestamp(2026, 9, 27)
    cohorts = 9
    rows = []
    for c in range(cohorts):
        week = first_week + pd.Timedelta(days=7 * c)
        size = rng.randint(1800, 4200)
        lift = 1.0 + (0.18 if week >= pd.Timestamp(2026, 11, 8) else 0.0)   # cohorts after the launch retain better
        rate = 100.0
        for period in range(cohorts - c):                                   # newer cohorts have fewer weeks behind them
            if period > 0:
                rate = rate * (rng.uniform(0.42, 0.55) if period == 1 else rng.uniform(0.84, 0.93))
            value = 100.0 if period == 0 else min(100.0, rate * lift)
            rows.append({"cohort_week": week, "weeks_since": period, "retention": round(value, 1), "cohort_size": size})
    return pd.DataFrame(rows)


def latency_samples(seed: int = 21) -> pd.DataFrame:
    """Raw observations: one row per sampled search with its response time in seconds."""
    rng = random.Random(seed)
    centres = {"iOS": 1.4, "Android": 1.9, "אתר": 1.1}
    rows = []
    for platform, centre in centres.items():
        for _ in range(400):
            seconds = rng.lognormvariate(0, 0.35) * centre
            if rng.random() < 0.02:
                seconds *= rng.uniform(2.5, 4.0)          # the occasional very slow request
            rows.append({"platform": platform, "seconds": round(seconds, 3)})
    return pd.DataFrame(rows)


def searches_by_topic() -> pd.DataFrame:
    """Searches per content topic, grouped by content area."""
    return pd.DataFrame({
        "area": ["מסמכים"] * 4 + ["אנשים"] * 3 + ["הגדרות"] * 3 + ["עזרה"] * 2,
        "topic": [
            "חוזים", "חשבוניות", "דוחות", "מצגות",
            "אנשי קשר", "צוותים", "לקוחות",
            "הרשאות", "התראות", "חיבורים",
            "מדריכים", "שאלות נפוצות",
        ],
        "searches": [64200, 48100, 31900, 12400, 41800, 22300, 18700, 15600, 9800, 7200, 13900, 8700],
    })


def ab_tests(seed: int = 13) -> pd.DataFrame:
    """Two A/B experiments, one row per day and group (experiment, date, group, users, conversions).

    ``result_order`` has a clear winner; ``mobile_layout`` has not run long enough to tell.
    """
    rng = random.Random(seed)
    plans = {
        # experiment: (first day, days, users per day and group, control rate, variant rate)
        "result_order": (dt.date(2026, 11, 17), 14, 2900, 0.121, 0.134),
        "mobile_layout": (dt.date(2026, 11, 24), 7, 1500, 0.082, 0.084),
    }
    rows = []
    for experiment, (first_day, days, per_day, control_rate, variant_rate) in plans.items():
        for offset in range(days):
            day = first_day + dt.timedelta(days=offset)
            for group, rate in (("control", control_rate), ("variant", variant_rate)):
                users = round(per_day * rng.uniform(0.9, 1.1))
                conversions = round(users * rate * rng.uniform(0.93, 1.07))
                rows.append({"experiment": experiment, "date": day, "group": group, "users": users, "conversions": conversions})
    return pd.DataFrame(rows)


def load() -> Dict[str, Any]:
    """Return every dataset the demo dashboard needs."""
    dau = daily_active_users()
    last_week = dau[dau["date"] > pd.Timestamp(PERIOD_END) - pd.Timedelta(days=7)]
    prev_week = dau[
        (dau["date"] <= pd.Timestamp(PERIOD_END) - pd.Timedelta(days=7))
        & (dau["date"] > pd.Timestamp(PERIOD_END) - pd.Timedelta(days=14))
    ]
    return {
        "period": (PERIOD_START, PERIOD_END),
        "daily_active_users": dau,
        "adoption_rate": adoption_rate(),
        "segments": segments(),
        "weekly_by_platform": weekly_by_platform(dau),
        "plan_adoption": plan_adoption(),
        "zero_result_rate": zero_result_rate(),
        "errors_by_type": errors_by_type(),
        "weekly_retention": weekly_retention(),
        "latency_samples": latency_samples(),
        "searches_by_topic": searches_by_topic(),
        "search_funnel": search_funnel(),
        "search_funnel_previous": search_funnel_previous(),
        "search_sources": search_sources(),
        "departments": users_by_department(),
        "active_users_bridge": active_users_bridge(),
        "ab_tests": ab_tests(),
        "empty": pd.DataFrame(columns=["date", "value"]),
        "events": [{"date": dt.date(2026, 11, 12), "label": "השקת הפיצ'ר לכלל המשתמשים"}],
        "kpis": {
            "active_users": {"value": int(last_week["users"].sum()), "previous": int(prev_week["users"].sum()), "target": 90000},
            "adoption_rate": {"value": 14.2, "previous": 12.1, "target": 18.0},
            "searches_per_user": {"value": 3.8, "previous": 3.8},
            "median_latency": {"value": 1.8, "previous": 1.5, "target": 1.5},
        },
    }
