"""Demo of the portal: builds a folder of mock dashboards and its portal page.

    python portal_demo.py

Writes ``output/portal_demo/`` with a few dashboards in topic sub-folders, a
``portal.json`` with owners and audiences, and ``output/portal_demo/index.html``.
All names and numbers are mock content. To build the portal of a real folder,
run ``python portal.py <folder>`` instead.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

import example_dashboard
import main as demo
from portal import build_portal

OUT = Path(__file__).resolve().parent / "output" / "portal_demo"

# (topic folder, file, source, title, subtitle, palette, built N days ago, first page)
# source: "main" (the demo) or "example"; first page: "overview" keeps the overview page
# first, a number opens on that category instead (so the sketches differ).
DASHBOARDS = [
    ("חיפוש", "smart_search.html", "main", "מדידת פיצ'ר חיפוש חכם",
     "אימוץ, שימוש והמרה של החיפוש החכם מאז ההשקה.", "green", 0, "overview"),
    ("חיפוש", "search_quality.html", "main", "איכות תוצאות החיפוש",
     "זמני תגובה, חיפושים בלי תוצאות ושיעור ההקלקה על התוצאה הראשונה.", "teal", 9, 2),
    ("הודעות", "messages_v2.html", "example", "מסך ההודעות החדש",
     "השוואת הגרסה החדשה של מסך ההודעות לגרסה הקודמת.", "blue", 2, "overview"),
    ("הודעות", "notifications.html", "main", "התראות פוש",
     "שיעור הפתיחה של ההתראות, לפי סוג התראה ושעה ביום.", "purple", 45, 1),
    ("אונבורדינג", "onboarding_funnel.html", "main", "משפך ההרשמה",
     "מהתקנה ועד פעולה ראשונה: איפה משתמשים נושרים.", "orange", 4, 1),
    ("אונבורדינג", "tutorial.html", "example", "מדריך הפתיחה",
     "כמה משתמשים מסיימים את המדריך, ומה קורה להם אחר כך.", "pink", 16, 1),
    ("כללי", "weekly_kpis.html", "example", "מדדי מוצר שבועיים",
     "המספרים שעולים בפורום המוצר בכל יום ראשון.", "green", 1, 2),
]

DETAILS = {
    "topics": ["חיפוש", "הודעות", "אונבורדינג"],
    "dashboards": {
        "חיפוש/smart_search.html": {"owner": "דנה לוי", "audience": ["PM", "רמ\"ד"]},
        "חיפוש/search_quality.html": {"owner": "דנה לוי", "audience": ["PM"]},
        "הודעות/messages_v2.html": {"owner": "נועה כהן", "audience": ["PM", "רע\"ן"]},
        "הודעות/notifications.html": {"owner": "נועה כהן", "audience": ["PM"]},
        "אונבורדינג/onboarding_funnel.html": {"owner": "דנה לוי", "audience": ["PM", "רש\"צ"]},
        "weekly_kpis.html": {"owner": "צוות האנליסטים", "audience": ["רע\"ן", "רמ\"ד"]},
    },
}


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    data = demo.load_data()
    tables = example_dashboard.load_tables()
    now = dt.datetime.now().replace(second=0, microsecond=0)
    for topic, name, source, title, subtitle, palette, days, first in DASHBOARDS:
        dash = demo.build_dashboard(data) if source == "main" else example_dashboard.build_dashboard(*tables)
        dash.title, dash.subtitle, dash.palette = title, subtitle, palette
        dash.generated_at = now - dt.timedelta(days=days, hours=days % 5)
        if first != "overview":
            if dash._overview is not None:          # a demo trick: open on a chart page
                dash.categories.remove(dash._overview)
                dash._overview = None
            index = min(int(first), len(dash.categories)) - 1
            dash.categories.insert(0, dash.categories.pop(index))
        folder = OUT if topic == "כללי" else OUT / topic
        dash.save(folder / name)
    (OUT / "portal.json").write_text(json.dumps(DETAILS, ensure_ascii=False, indent=2), encoding="utf-8")
    path = build_portal(OUT, title="דשבורדי המוצר", subtitle="כל המדידות של צוותי המוצר במקום אחד. חפשו לפי שם, נושא, עמוד או אחראי.")
    print(f"Portal written to: {path}")


if __name__ == "__main__":
    main()
