# Offline RTL BI Dashboard Framework

A small Python framework that turns pandas DataFrames into a **single, self-contained,
right-to-left HTML dashboard**. Built for air-gapped environments: no CDNs, no external
fonts, no network calls. Dependencies: Python 3.9+ Standard Library and pandas 1.3+.

The look follows the "BI Dashboard" design system (`DESIGN.md` + `dashboard-shell.html`):
its tokens and `bi-*` classes are ported as-is into `assets/dashboard.css`.

## Start here: `example_dashboard.py`

```
python example_dashboard.py
```

One short file that builds a complete dashboard from two small tables and shows
**every component and every option** once. Read it from top to bottom: the two tables,
then the page, its categories, sections and cards, then the save. Above each chart a
`DATA` comment lists the columns that chart needs, with one example value per column:
that is the shape your own table has to arrive in. Each call spells out all the options
of its function, so it can be copied and trimmed.

`tests/test_example.py` fails when a component, or one option of a component, exists in
the framework and is missing from the example, so the file cannot fall behind.

## Run the demo

```
python main.py
```

`main.py` is the larger demo: several mock tables, command-line options and a real-data
switch. For learning what is possible, `example_dashboard.py` is the better place.

Whoever runs it sets the name and picture shown in the top bar: edit `USER_NAME` /
`USER_IMAGE` at the top of `main.py`, or pass them on the command line:

```
python main.py --user "Name" --image my_picture.png
```

The primary colour is set the same way: `PALETTE` at the top of `main.py`, or

```
python main.py --palette purple        # green | pink | purple | orange | teal | blue
```

The dashboard is written to `output/dashboard_demo.html`. Open it in Chrome, or embed it
in an iframe. The Heebo font is embedded in the file, so nothing has to be installed on
the viewer's machine.

## Files

| File | Purpose |
|---|---|
| `example_dashboard.py` | The reference example: two tables, every component, every option, with the data shape each chart expects. |
| `main.py` | The demo dashboard. Connects data to components and writes the `.html` file. |
| `mock_data.py` | Generic mock DataFrames for the demo. Replace with `real_data.py` inside the closed network (`USE_MOCK` in `main.py`). |
| `layout.py` | `DashboardBuilder`: frame, navigation menu, top bar, pages, sections, grid, and the optional overview page. Also `switchable` (a toggle between versions of a card) and `placeholder`. |
| `charts_basic.py` | `kpi_card`, `data_table`, `line_chart` and the five bar charts. |
| `charts_advanced.py` | `pie_chart` (donut), `funnel_chart`, `funnel_compare_chart`, `waterfall_chart`, `cohort_heatmap`, `treemap_chart`, `box_plot`, `ab_test_card`. |
| `utils.py` | Shared helpers: NaN/None cleaning, safe JSON embedding, validation, formatting. |
| `portal.py` | `build_portal`: scans a folder of dashboards and writes `index.html`, one home page that lists them all. `portal_demo.py` builds a demo folder. |
| `assets/portal.css`, `assets/portal.js` | The portal's own styles and runtime (it also reuses `dashboard.css`). |
| `embed.py` | `iframe_tag`: the `<iframe>` tag that shows a built dashboard inside a host page. Stands alone; nothing else imports it. |
| `assets/dashboard.css` | Design tokens and shell classes, plus the framework's additions. |
| `assets/core.js` | Runtime: menu, pages, smooth scroll, search, greeting, formatting. |
| `assets/charts.css` | Chart, legend, tooltip, KPI and table styles. |
| `assets/chart_kit.js` | Shared chart parts: tooltip, legend, copy as image, Excel export. |
| `assets/charts_basic.js` | Drawing code for the `charts_basic.py` components. |
| `assets/charts_advanced.js` | Drawing code for the `charts_advanced.py` components. |
| `assets/backdrop.js` | The moving water background behind the frame (`DashboardBuilder(backdrop="water")`). |
| `assets/fonts/` | Heebo (SIL Open Font License, see `OFL.txt`), embedded into every dashboard. |
| `tests/` | `python -m unittest discover -s tests -v` |

The `assets` files are read by `layout.py` at build time and pasted into the output, so
the result is always one `.html` file. The `assets` folder must stay next to `layout.py`.

## Building a dashboard

```python
import datetime as dt
from layout import DashboardBuilder, placeholder

dash = DashboardBuilder(
    title="...",                      # dashboard name (the wordmark above the menu)
    subtitle="...",                   # one sentence on what it measures
    data_period=(dt.date(2026, 11, 1), dt.date(2026, 11, 30)),
    category_mode="pages",            # "pages": one category per page | "scroll": one long page
    user_name="...",                  # shown under the greeting; None -> "אנונימי"
    user_image=None,                  # optional local image file, embedded into the HTML
    search_mode="dim",                # "dim" | "hide" non-matching cards while searching
    sticky_sidebar=True,              # the menu stays in view while scrolling; False: it scrolls away
    dark_mode=True,                   # False: light only, no dark/light toggle
    theme="light",                    # first view: "light" | "dark" | "auto" (viewer's system)
    palette="green",                  # primary colour: "green" | "pink" | "purple" | "orange" | "teal" | "blue"
    dark_tokens=None,                 # {"--surface": "..."}: override single dark colours
    pdf_button=False,                 # True: an "export to PDF" button in the top bar
    actions_menu=False,               # True: one button that opens a menu, instead of a button per action
    animate=True,                     # False: no entrance animation
    backdrop="water",                 # "plain": a flat background instead of the moving water
    embed_font=True,                  # False: rely on a Heebo font installed on the viewer's machine
)
dash.set_takeaways(positive="...", attention="...", next_step="...")   # executive summary

category = dash.add_category("...", subtitle="...", icon="funnel")     # menu entry + page
section = category.add_section("...", subtitle="...",
                               takeaways={"positive": "...", "next_step": ["...", "..."]})
section.add(placeholder("..."), col_span=6)        # order = the order of the add() calls
dash.save("output/my_dashboard.html")
```

* **Order**: components appear in the order they are added.
* **Width**: `col_span` on a 12-column grid. The design's four columns map to
  `col_span=3` (one column, a KPI card), `6` (two columns) and `12` (full width);
  `4` gives a third. At 1180px and below cards re-flow to two columns, at 720px to one.
* **Takeaways**: fixed keys `positive`, `attention`, `next_step`; each a string or a list
  of strings. Available on the dashboard and on every section.
* **Icons**: `layout.ICON_NAMES` lists the 24 menu icons (line icons, inlined): `chart`, `dashboard`,
  `report`, `users`, `package`, `activity`, `funnel`, `gauge`, `target`, `clock`, `search`, `home`,
  `headphones`, `document`, `phone`, `smartphone`, `sound`, `fault`, `microphone`, `singer_mic`, `message`, `image`, `gallery`, `virus`.
* **Primary colour**: `palette=` picks one of `layout.PALETTES`. It colours the buttons, the
  menu marker, the highlighted KPI card, the first chart series, the heatmap, hovers, focus
  rings and scrollbars, in the light and in the dark theme (the dark grounds take the
  palette's tint). Status colours do not follow it: "good" stays green, "attention" stays
  red, "next step" stays blue. An unknown name raises a `ValueError` that lists the names.
* **Anchors**: ids are generated automatically (`cat-1`, `sec-3`, `cmp-12`). Pass
  `anchor="my-id"` to a category or section for a stable id.

### Overview page (optional)

```python
home = dash.add_overview(subtitle="...")                 # the page the dashboard opens on
home.add_section("...").add(kpi_card("...", 82400))      # cards are added as in a category

category = dash.add_category("...", icon="funnel")
category.set_highlight("שיעור המרה", 14.2, value_format="percent")   # the number on its card
```

`add_overview` adds a page that is always the first entry in the menu, wherever it is
called. It shows, in this order: the executive summary (`set_takeaways`), the sections
and cards added to it, and one card per category, added automatically as the last
section. A click on a card (or Enter, when it has the keyboard focus) opens its category,
exactly like the menu entry. A card shows the category's icon, title, subtitle and the
names of its sections, and one number if the category chose one with `set_highlight`.

| Option of `add_overview` | Meaning |
|---|---|
| `title` | Name in the menu and page title (default "סקירה"). |
| `subtitle` | One sentence under the page title. |
| `icon` | Menu icon (default `"home"`). |
| `links_title`, `links_subtitle` | Heading of the section with the category cards, and the sentence under it. |
| `links_col_span` | Width of each category card. By default it follows the number of categories, so rows come out full: 6 for one or two, 4 for three, 3 for four. |
| `anchor` | Stable id for links. |

`Category.set_highlight(label, value, value_format="auto", prefix="", suffix="")` takes
the same value options as `kpi_card`: a number is formatted by `value_format`, a text is
shown as it is, and `None` shows "—". It has no effect without an overview page. A
dashboard has at most one overview page; without it the dashboard opens on the first
category. The global search does not count the category cards as results, because they
repeat titles that the pages themselves hold.

## Components

All components take a DataFrame or plain values and return a `Component` for
`section.add(...)`. Aggregate in pandas first; pass only the rows to show.

```python
from charts_basic import (kpi_card, data_table, line_chart, bar_chart, grouped_bar_chart,
                          stacked_bar_chart, stacked_bar_100_chart, horizontal_bar_chart)

kpi_card("...", value=82400, previous_value=80800, subtitle="...", featured=True)
kpi_card("...", value=14.2, previous_value=12.1, value_format="percent", delta_type="points")
kpi_card("...", value=1.8, previous_value=1.5, suffix=" ...", higher_is_better=False)

data_table(df, "...", subtitle="...", labels={"col": "..."}, formats={"rate": "percent"},
           sort_by="users", page_size=10)

line_chart(df, x="date", y="users", series="platform", title="...", subtitle="...",
           events=[{"date": "2026-11-12", "label": "..."}])      # long format
line_chart(df, x="date", y=["a", "b"], value_format="percent")   # wide format

bar_chart(df, x="week", y="rate", value_format="percent", show_values=True)
bar_chart(df, x="type", y="errors", sort="desc", top_n=5)        # the rest -> "אחר"
grouped_bar_chart(df, x="plan", y=["before", "after"], series_labels={...})
stacked_bar_chart(df, x="week", y="users", series="platform", show_values=True)
stacked_bar_100_chart(df, x="week", y="users", series="platform")   # pass raw values
horizontal_bar_chart(df, category="segment", value="users", top_n=8, show_share=True)
```

```python
from charts_advanced import (pie_chart, funnel_chart, funnel_compare_chart, waterfall_chart,
                             cohort_heatmap, treemap_chart, box_plot)

pie_chart(df, category="source", value="searches")              # a donut (the default)
pie_chart(df, category="source", value="searches", donut=False) # a full pie
pie_chart(df, category="department", value="users",             # click a slice to see what
          detail="team")                                        # it is made of (drill-down)
funnel_chart(df, stage="stage", value="users")                  # rows in funnel order
funnel_compare_chart(old_df, new_df, stage="stage", value="users",   # the same funnel in two periods:
                     previous_label="...", current_label="...")      # two tables of the funnel shape
waterfall_chart(df, label="cause", value="change",              # one row per change (+ / -)
                start_value=58400, start_label="...", total_label="...")
cohort_heatmap(df, cohort="cohort_week", period="week", value="retention",   # long format:
               size="cohort_size")                               # one row per cohort x period
treemap_chart(df, label="topic", value="searches", group="area")   # group is optional
box_plot(df, category="platform", value="seconds")              # raw rows, one per observation
```

A donut shows at most five slices (the rest is summed into "אחר"). The funnel computes
the share that continued from each stage, the waterfall the running total.

**Funnel comparison.** `funnel_compare_chart(previous_df, current_df, stage, value)`
takes two tables of the funnel shape (one row per stage), the earlier period first. Each
stage gets two bars, a neutral one for the earlier period and one in the primary colour
for the later period. Between the stages the chart writes the share that continued from
the previous stage in both periods and the change in percentage points (green with a
plus, red with a minus), and the last line compares the conversion from the first stage
to the last. Computed in pandas:

| Number | How |
|---|---|
| Continued from the previous stage | stage value / previous stage value, per period |
| Out of the first stage | stage value / first stage value, per period |
| Change in conversion | current rate - previous rate, in percentage points |
| Change in volume (tooltip, Excel) | (current value - previous value) / previous value |

`scale="share"` (default) sizes every bar as the share of its own period's first stage,
so periods with different traffic, or of different lengths, compare by conversion;
`scale="value"` sizes the bars by the values themselves. The stage order is taken from
`current_df`. A stage that exists only there is drawn without a previous value; a stage
that exists only in `previous_df` is left out with a warning. One empty table still
draws the other period; two empty tables give the "no data" state.

**Pie or donut, and drill-down.** `donut=True` (default) draws a ring with the total in
the middle, `donut=False` a full pie. With `detail="column"` (one row per category and
sub-category) a click on a slice, or on its legend row, replaces the chart with the
breakdown of that slice, for example a department into its teams. A "חזרה" button (or
`Esc`) returns to the full picture; with the keyboard, the arrow keys choose a slice and
`Enter` opens it. The breakdown is drawn in lighter steps of the slice's own colour, so
it stays clear whose parts these are. The "אחר" slice opens into the categories that
were summed into it. Copy as image copies the level on screen; the Excel export always
holds the full breakdown (category, detail, value, share of the category, share of the
total). All the numbers are computed in pandas; the browser only switches the view.

The cohort heatmap pivots the long table into cohort rows and period columns; the darker
the cell, the higher the value, and a first period that is the same for every cohort
(100%) is kept out of the colour scale. The treemap shows the `top_n` largest labels
(12 by default) and at most five groups, each in its own colour. `box_plot` is the one
component that takes raw observations: quartiles, whiskers (1.5 x IQR) and outliers are
computed in pandas, and only those few numbers are written into the HTML.

### Targets

```python
kpi_card("...", value=82400, target=90000)                       # progress bar + gap, or "הושג"
kpi_card("...", value=1.8, target=1.5, higher_is_better=False)   # the target is a ceiling
line_chart(df, x="date", y="rate", target=18, target_label="יעד רבעוני")   # dashed goal line
bar_chart(...,  target=...)   grouped_bar_chart(..., target=...)   stacked_bar_chart(..., target=...)
```

A KPI card with a target shows a progress bar and either "הושג" or the distance that is
left; whether the target is reached follows `higher_is_better`. On a chart the target is
a dashed horizontal line with its label, and the value axis always includes it. In a row
of KPI cards where only some have a target, the others are padded so the values stay level.

### "How is this calculated": `.explain(...)`

```python
kpi_card(...).explain("definition of the metric", source="where the data comes from",
                      notes=["what is excluded", "when it is updated"])
```

Works on every component. It adds a small info button to the card. Resting the pointer
on the button opens a pop-over with the definition, the source and the notes; moving the
pointer away closes it (the pop-over stays while the pointer is inside it, so its text
can be selected). A click does nothing.

### A/B experiment card

```python
from charts_advanced import ab_test_card

ab_test_card(df, group="group", users="users", conversions="conversions",
             control="control", variant="variant",          # the two values of the group column
             control_label="...", variant_label="...", metric_label="שיעור המרה",
             confidence=0.95, higher_is_better=True, min_conversions=10)
```

One row or many rows per group (they are summed). The card shows the conversion rate of
each group, the difference in percentage points with its confidence interval, the
relative change, and one of four verdicts: "מובהק: הניסוי עדיף", "מובהק: הניסוי פחות טוב",
"עדיין לא מובהק", or "מדגם קטן מדי" when a group has fewer than `min_conversions`
converters or non-converters.

How it is calculated (Standard Library only, in Python, nothing in the browser): rate =
conversions / users; standard error = sqrt(p1(1-p1)/n1 + p2(1-p2)/n2); the interval is
the difference plus or minus z times that error, and the p-value is the two-sided z-test
with the same error, so "significant" always means that the interval excludes zero.

### A toggle inside a card: `switchable`

```python
from layout import switchable

section.add(switchable(
    {"יומי": line_chart(daily, ...), "שבועי": bar_chart(weekly, ...), "טבלה": data_table(weekly, "")},
    title="...", subtitle="...", default="שבועי", col_span=8,
))
```

Two to five versions of one card with a small toggle above the chart. Each version is an
ordinary component that was prepared in pandas beforehand; the browser only switches
which one is drawn, so nothing is calculated when the viewer clicks. Copy as image and
the Excel export follow the version on screen. KPI cards cannot be versions.

### Values on the chart and shares in the tooltip

Every chart function takes `show_values`. `True` writes the numbers on the chart itself;
`False` keeps them in the tooltip only. Labels are drawn only where they fit: when bars
are too narrow every second or third one is labelled, and a stacked segment that is too
small stays unlabelled. The tooltip always has every value.

| Component | `show_values` default | What `True` draws |
|---|---|---|
| `line_chart` | `False` | The latest point of each series and evenly spaced points before it. |
| `bar_chart`, `grouped_bar_chart` | `False` | The value above each bar. |
| `stacked_bar_chart` | `False` | The value inside each segment and the total above the stack. |
| `stacked_bar_100_chart` | `False` | The percentage inside each segment. |
| `horizontal_bar_chart` | `True` | The value at the end of each bar. |
| `pie_chart` | `False` | The amount next to the percentage in the legend. |
| `funnel_chart` | `True` | The value at the end of each bar and the share that continued. |
| `funnel_compare_chart` | `True` | The values of both periods, the share that continued in each, and the change. |
| `waterfall_chart` | `True` | The signed change above each bar. |
| `cohort_heatmap`, `treemap_chart` | `True` | The value inside each cell / tile. |
| `box_plot` | `False` | The median next to each box. |

Percentages next to the amounts in the tooltip:

* `stacked_bar_chart`: always. Each row reads `27,765 (34.8%)`, the share of that
  segment in its own stack, with the stack total below.
* `stacked_bar_100_chart`: always, the other way round: `34.8% (27,765)`.
* `bar_chart` and `horizontal_bar_chart`: with `show_share=True`, for bars that are
  parts of one total. It adds a "חלק מהסך הכול" row to the tooltip and a share column to
  the Excel export. Leave it off for rates and averages, where a share means nothing.
* Donut, funnel and treemap tooltips always include the share.

Which bar chart: one measure over time or a few short categories: `bar_chart`. A few
series side by side: `grouped_bar_chart`. Parts of a total: `stacked_bar_chart`; the mix
only: `stacked_bar_100_chart`. A ranking or long category names: `horizontal_bar_chart`.

* Number formats: `auto` (thousands separators, abbreviates from 10,000: `82.4K`),
  `number`, `decimal`, `decimal2`, `percent` (the value is already in percent units),
  `compact`.
* Colours follow the design system: one series takes the primary colour; several series
  use five fixed colours in order of first appearance (the primary first). A sixth series and beyond is summed into
  "אחר".
* Bars are pills with their values in the tooltip, as the design system specifies;
  `show_values` (above) writes them on the chart as well.
* Text is measured in the embedded Heebo before it is drawn, so a long label is cut with
  "..." (full text in the tooltip) and never runs outside its card.
* Missing values stay missing (a gap in a line, an empty cell), never zero. An empty
  DataFrame renders the "אין נתונים להצגה בטווח שנבחר" state.
* Every chart card has **copy as image** (PNG to the clipboard, or a download when the
  browser blocks the clipboard). Charts and tables have **download to Excel** (`.xlsx`
  written in the browser: right-to-left sheet, real numbers and dates).

## Viewer features

* Menu: clicking a category name opens that category's page and lists its sections
  under it. The round arrow beside the name opens and closes that list without leaving
  the current page (`add_category(..., expanded=True)` starts with the list open).
  Hovering a category shows its sections in a small panel beside the menu, and moving
  away closes it. Clicking a section goes to its place on the page. Each category is its
  own page (or, with `category_mode="scroll"`, part of one long page); sections scroll
  smoothly into view.
* Overview page (when the dashboard has one): each category card opens its category,
  with the pointer or with Tab and Enter.
* Greeting by the viewer's clock (morning / noon / evening, texts in `layout.GREETINGS`)
  above the user name. A hosting platform can override the name through the address:
  `dashboard.html?user=Name`.
* Global search (`/` to focus, `Enter` / `Shift+Enter` to step through results, `Esc` to
  clear). Searches every page, ignores Hebrew niqqud and English letter case.
* Print / save as PDF (Ctrl+P): menu and top bar are hidden, every category starts on a
  new page, cards are never cut between pages, and the light theme is used. With
  `DashboardBuilder(pdf_button=True)` a PDF button in the top bar opens the same print
  window; without it the button is not in the file at all. Inside a sandboxed iframe the
  button needs `allow-modals` (see below); when the browser blocks the window, the
  dashboard says so and suggests Ctrl+P.
* Actions menu (`DashboardBuilder(actions_menu=True)`): the dark / light switch and the
  PDF export move from the top bar into one round button. A click makes the button grow
  into a small menu with a "מצב כהה" switch and a "ייצוא ל-PDF" row; a click elsewhere,
  Esc, or the button itself closes it. The switch row keeps the menu open, the PDF row
  closes it. From the keyboard: Enter or the down arrow opens it, the arrows, Home and
  End move between the rows, Tab leaves. The menu holds only what the dashboard has
  (no PDF row without `pdf_button=True`, no switch with `dark_mode=False`), and without
  either there is no button. Off by default: each action is then its own button.
* Entrance animation when a card comes into view: KPI numbers count up, bars grow, lines
  are drawn (under a second). It plays once per visit to a category, so returning to a
  category plays it again. It is skipped for viewers whose system
  asks for reduced motion, and `DashboardBuilder(animate=False)` turns it off for all.
* Water backdrop behind the frame: soft light ripples, like sunlight on the floor of a
  pool, in a greyed pastel of the palette's colour (quieter in the dark theme). It is
  drawn by `assets/backdrop.js` with the browser's WebGL, offline, at a third of the
  screen's size and about 30 frames a second, and pauses while the tab is hidden. It
  stands still for viewers whose system asks for reduced motion and is never printed;
  without WebGL the same colour shows, flat. Its two colours are the `--backdrop-base`
  and `--backdrop-light` tokens in `dashboard.css`. `DashboardBuilder(backdrop="plain")`
  keeps the flat grey background.
* Info button on cards that have `.explain(...)`: hovering it shows the explanation. And
  the toggle of `switchable` cards.

## Sharing many dashboards: the portal

Each dashboard is one `.html` file that needs no server, so a closed network needs no web
platform to share them: put the files in a shared network folder and give people one link,
the portal page. `portal.py` builds it.

```
python portal_demo.py                               # demo: output/portal_demo/index.html
python portal.py "\\server\BI" --title "דשבורדי המוצר"   # the real folder
```

Folder layout: the first level of sub-folders are the topics. Files directly in the folder
get the topic "כללי"; folders that start with `_` or `.` (e.g. `_drafts`) are skipped.

```
BI/
  index.html          <- the portal (written by portal.py; rerun it after adding a dashboard)
  portal.json         <- optional: owner, audience, topic order
  חיפוש/smart_search.html
  הודעות/messages_v2.html
```

What the portal shows, with no setup:

* A card per dashboard: a small sketch of its first page, drawn in the dashboard's own
  palette from its real cards (KPIs, lines, funnels...), title, subtitle, page names,
  data period, topic, and how long ago it was built. Read from metadata that every
  dashboard now carries in `<head>` (`DashboardBuilder` writes it; nothing to set).
* A big search (`/` focuses it) over names, subtitles, pages, topics, owners and
  audiences. `רמ"ד` and `רמד` match the same.
* Topic chips with counts, and sort by last update or by name.
* "חדש" for a dashboard built in the last 7 days, "לא עודכן ..." after 30 days
  (`new_days`, `stale_days`), counted on the viewer's clock, so an old portal stays right.
* Pins and "recently opened", kept in each viewer's browser.
* The search and topic are kept in the address (`index.html#topic=חיפוש`), so a filtered
  view can be sent as a link.
* The same light / dark switch as the dashboards; a choice made in one applies to both.

`portal.json` adds what a file cannot tell (all keys optional):

```json
{
  "title": "דשבורדי המוצר",
  "topics": ["חיפוש", "הודעות"],
  "dashboards": {
    "חיפוש/smart_search.html": {"owner": "דנה לוי", "audience": ["PM", "רמ\"ד"]},
    "old_report.html": {"hidden": true}
  }
}
```

Other keys per dashboard: `topic` (instead of the folder name), `title`, `description`
(instead of the subtitle). Any other `.html` in the folder is listed too, by its `<title>`
and file date. Links are relative, so the same folder works later on an internal web
server (IIS / nginx) as it is. From Python: `PortalBuilder` (`add_folder`,
`add_dashboard`, `save`).

## Embedding in an iframe

`embed.py` writes the `<iframe>` tag for the host platform. It is a separate file: the
dashboard itself does not depend on it.

```python
from embed import iframe_tag

html = dash.build()                                    # the dashboard, as one HTML string
tag = iframe_tag(html, height="calc(100vh - 64px)")    # 64px = the host page's own header
```

or, when the platform serves the saved file at an address:

```python
dash.save("output/dashboard.html")
tag = iframe_tag(src="/static/dashboard.html", height="calc(100vh - 64px)")
```

The tag it writes, and why each part is there:

```html
<iframe title="דשבורד"
        srcdoc="...the whole dashboard, escaped..."
        style="display:block;width:100%;height:calc(100vh - 64px);border:0"
        sandbox="allow-scripts allow-same-origin allow-downloads"
        allow="clipboard-write"></iframe>
```

| Part | Why |
|---|---|
| A fixed `height` (the visible area, not the content's height) | The dashboard scrolls inside the iframe, so the menu stays in view and the coloured scrollbar is the dashboard's own. If the iframe grows with its content and the host page scrolls instead, the menu cannot stay in view. |
| `allow-scripts` | The charts are drawn by the JavaScript inside the file. Required. |
| `allow-downloads` | "Download to Excel", and the PNG when the clipboard is not available. |
| `allow-same-origin` | Remembers the viewer's dark / light choice. `sandbox=embed.SANDBOX_ISOLATED` drops it: everything else still works, the choice just resets on each visit. |
| `allow="clipboard-write"` | "Copy as image" when the dashboard is served from a different origin than the host. |

* `sandbox=embed.SANDBOX_WITH_PRINT` adds `allow-modals`. Use it when the dashboard was
  built with `pdf_button=True`: without `allow-modals` Chrome does not let a sandboxed
  frame open the print window, and the button can only show its "blocked" message.
* `sandbox=None` leaves the attribute out, for a platform that adds its own. If the
  platform's own sandbox has no `allow-scripts`, the dashboard stays empty; without
  `allow-downloads` the Excel button does nothing.
* Chrome allows writing to the clipboard only on pages served over HTTPS (or localhost).
  On a plain `http://` address "copy as image" downloads the PNG instead; this is the
  browser's rule and no iframe attribute changes it.
* With `allow-scripts` and `allow-same-origin` together Chrome prints a console warning
  that the frame could remove its own sandbox. That is expected here: the document is
  the one this framework generated, with no external code.
* `python embed.py output/dashboard_demo.html` writes a small host page around the
  dashboard (`..._embedded.html`) for trying the embedding locally.

## Deliberate differences from the design files

* The Google Fonts link is removed (offline). Heebo is embedded in the HTML instead.
* A dark theme was added (the design ships light only): green-tinted dark grounds from
  the same green ramp, and lighter steps of the five chart colours, checked for contrast
  and colour-blind separation. It lives in `assets/dashboard.css` (section 1b).
* Scrollbars use the primary colour.
* The primary colour is selectable (`palette=`). The design system defines green only; the
  other five (pink, purple, orange, teal, blue) are the same ramp in another hue, in
  `assets/dashboard.css` section 1c. Pink, purple and blue keep each green step's contrast
  exactly; orange and teal are a little lighter (white text on them still passes 4.5:1),
  because those hues turn brown or grey at the green's depth. Chart colours 2 to 5 stay as
  they are, except a slot that would sit too close to the primary, which takes a free hue.
  For this the shell's `--green-N` tokens are named `--primary-N`; the green values are
  unchanged. `tests/test_palettes.py` checks the contrast of every palette in both themes.
* The menu stays in view while the page scrolls (`sticky_sidebar=False` restores the
  shell's menu, which scrolls away). On a narrow screen, where the menu sits above the
  content, it never sticks.
* Page header: the data period and the update time are two white pills with an icon, a
  quiet label and the value. The dark / light control is a two-option pill (sun, moon)
  in the top bar.
* A long user name gets the room it needs: the search field narrows first, then the name
  wraps (up to three lines) before it is cut.
* Cards are more compact than the shell: 16px block padding, KPI value 36/40 instead of
  44/48, charts 200px high by default (`height=` per chart), small borderless action
  buttons.
* The grid has 12 tracks instead of 4 so thirds are possible; the four-column layout is
  unchanged.
* One added colour pair, `--info-bg` / `--info-ink`, for the blue "next step" tag.

## Status

Done: layout engine, all of `charts_basic.py` (KPI card, data table, line chart, five bar
charts), all of `charts_advanced.py` (donut, funnel, funnel comparison, waterfall, cohort
heatmap, treemap, box plot, A/B experiment card), targets, `.explain(...)`, `switchable`, the optional PDF
button, the entrance animation, copy as image, Excel export, dark theme, six primary
colours, the optional overview page, the optional actions menu, and `example_dashboard.py` with its
coverage test. 112 unit tests.
