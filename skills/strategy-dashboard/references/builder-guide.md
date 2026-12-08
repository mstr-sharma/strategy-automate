# Dashboard builder guide

The full reference for `scripts/dashboard.py` (the Python builder) and `scripts/strategy-dashboard-client.js` (the
browser client): the spec format, examples, how the port stays faithful to the client, the helper index, house rules and
troubleshooting. Start at [../SKILL.md](../SKILL.md). Every helper was captured by recording what the dashboard editor
sends, then checked by building real dashboards and reading them back, on Library 11.6.1000 (November 2026). Other
Library versions may differ.

Sign-in is the platform's (`skills/strategy-platform/scripts/strategy_auth.py`): `MSTR_BASE`, `MSTR_PROJECT_ID` or
`MSTR_PROJECT_NAME`, and `MSTR_AUTH_METHOD` / `--auth-method`. A dataset must be **published** (cube status bit 32) or
creating the draft fails with "Intelligent Cube ... is not published".

## Python builder

### What it does

```bash
python3 skills/strategy-platform/scripts/strategy_auth.py login   # once; later commands reuse the session
python3 $SKILL/scripts/dashboard.py profile "<dataset name or id>" -o work/ds.json   # the dataset's attributes and metrics
python3 $SKILL/scripts/dashboard.py check examples/enterprise-hub.json    # validate a spec; builds nothing
python3 $SKILL/scripts/dashboard.py build examples/enterprise-hub.json    # build, save, re-open and check every item
```

`build` creates a draft on the dataset, adds the pages, builds every item in the order listed (back to front), applies
the free-form layout and number formats, saves with Save As (Auto Summary on), then re-opens the saved dashboard and prints
`[OK]` or `[MISS]` for each item, plus whether each page got its Auto Summary window, with timings. A failure before Save As
leaves nothing behind (the draft is never saved). A `[MISS]` in the check comes after the save: the dashboard exists and
needs fixing or deleting. Narratives return no data, so their check only confirms the visualization answers.

First live run (2026-11-22, a demo project, "Retail Orders Sales Performance Model (global)"): two pages, 17 items,
**14 seconds**, 62 edit calls, 17 of 17 items OK, Auto Summary on both pages, both page links working in Library.

Requirements: the repo's (Python 3.9+ and `requests`). Node is needed only to regenerate the parity golden files.

### The spec

One JSON file per dashboard. Top level:

| Field | Meaning |
|---|---|
| `name` | Dashboard name. `overwrite: true` replaces one of the same name in the folder. |
| `dataset` | `{"id", "name"}`, or just a name (searched; give the id if the search can't find it). |
| `project_id` | Optional; overrides `MSTR_PROJECT_ID` for this spec. |
| `folder` / `folder_id` | Where to save; default My Reports. |
| `auto_summary` | Default `true` (house rule). |
| `number_formats` | `{"<metric>": "<format>"}` or `[{"metrics": [...], "format": "..."}]`, e.g. `"$#,##0.0,,\"M\""` for $126.8M in grids, KPIs and text. Charts scale `,,` a second time ($0.1M), so give a chart a derived metric `/ 1000000` with `$#,##0.0"M"` (bar-catalog.md, Gotchas). |
| `background` | `"#F3F5F8"`: every page's background (Dashboard Formatting Properties › Background). Use it instead of a page-sized rectangle. |
| `hover_highlight` | `false` (the default) checks "Disable highlight on hover for containers in Presentation mode"; `true` leaves the highlight on. |
| `time_attributes` | `[{"attribute": "Allowance Date", "types": ["Quarter"]}]`: dashboard-level time attributes (Create Time Attributes) made before the pages and named by convention ("Allowance Quarter"), usable everywhere by that name. Only the types the dashboard uses; `check` rejects one the dataset already has. Verified 2026-12-04 as an Iconic KPI trend on a Mosaic model. See [time-attributes.md](time-attributes.md) |
| `derived_metrics` | `[{"name", "formula", "format"}]`: dataset-level metrics created before the pages, usable by name everywhere (zones, KPIs, `{[Name]}` text). Plain-text formulas, e.g. `Sum(If([Producer Category]@ID = \"Active Producer\", 1, 0))`, `([A] - [B]) / [B]`. `check` resolves each `[name]` in the formula. |
| `filters` | The chapter filter panel, top to bottom. Element filter: `{"attribute", "name", "style", "selected", "cascade_to"}`, style `drop_down`, `slider`, `list_box`, `radio`, `check_boxes`, `button_bar`, `link_bar` or `search_box` (default). Date qualification: `{"attribute", "date": {"preset": "ytd"} \| {"after": "1/1/2025"} \| {"between": [a, b]}}`. Metric filter: `{"metric", "style": "slider" \| "qualification", "condition": {"op", "value"} \| {"rank", "value"}, "include"}`. `cascade_to` names element filters this one narrows. See [reference/filter-catalog.md](filter-catalog.md). |
| `pages` | `[{"id", "title", "layout": "freeform", "items": [...]}]`. Only free-form layout so far. |

Every item has an `id`, a `type` and a `box`: `[x, y, w, h]` in percent of the page. Items are drawn in list order, back to
front. Text boxes get 2% added to their height (`exact_height: true` to opt out). Visualizations also take `title` (shows
the title bar with that text), `title_bar: false`, `title_format` (below), `border: {"color", "radius"}` and `fill: {"container", "title"}`.

**Title bar (`title_format`).** Every visualization type has a title bar **except the Iconic KPI**. `"title_format":
{"lines": 1|2, "subtitle": "second line", "align": "left"|"center"|"right", "wrap": true|false, "font": {...},
"subtitle_font": {...}}`, plus `subtitle_align` and `subtitle_wrap` to treat the second line differently. Fonts take
`name`, `size`, `bold`, `italic`, `underline` and `color`. Details: [bar-catalog.md](bar-catalog.md).

| Type | Fields |
|---|---|
| `kpi_card` | `metric`, optional `trend` (attribute: sparkline and % badge), `break_by`, `props` (setKpiCardProps settings) |
| `iconic_kpi` | The Iconic KPI (no title bar): `metric`, `trend` (attribute), `icon` (`false`, `true` or a Material Symbols file such as `"payments-fill.svg"`), `tooltip`, `trend_shape` (`area`, `line`, `bar`, `none`), `previous_value_label`, `reference_line` (`{"value", "label", "color", "style"}`), `change` (`"percent"`, `"amount"` or `false`), `fill_opacity`; several metrics in one visual (a KPI strip): `metrics`, `content` (`"name_and_value"`), `card_layout` (`grid`, `stacked`, `horizontal`, `vertical`), `columns`, `card_alignment`, `background` and per-card `cards` (colors default to opacity 100); `labels` (`{"<metric>": "NAME ON THE CARD"}`), `notes` (`{"<metric>": "text with {[Metric]} values"}` or `{"runs": [...], "align"}`: a Rich Text line layered on that card); `props`; see reference/iconic-kpi-catalog.md |
| `chart` | `vis` (`bar`, `hbar`, `clusteredBar`, `clusteredHbar`, `line`, `area`, `pie`, `ring`, `pctHbar`, `stackedBar`, `scatter`, `combo`, ...), `zones` (`{"xAxis": "Region", "yAxis": "Revenue", ...}`, a name or a list), `series_color`, `colors` (element colors on Color By), `metric_colors`, `legend` (`false`, or `{"position": left/right/top/bottom, "align", "title", "shape": circle/square/roundedRectangle/line}`), `data_labels` (`"hide"` or a list from `text`, `value`, `percent`), `leader_lines` (`auto`/`show`/`hide`, pie and ring), `marker_size` (pie size, default 0.6; see reference/pie-catalog.md), `sort: {"metric", "ascending", "axis"}`, `reference_lines` (`[{"type": "average"|"median"|"maximum"|"minimum"|"first"|"last"|"constant", "value", "label": ["type", "metric", "value"], "metric", "color", "style"}]`), `props` (GraphMatrix props). Small multiples (one row of charts per element): the attribute goes in zone `rows`. `areaStacked` with two or more `yAxis` metrics stacks them in one area. |
| `grid` | A **Grid (Modern)**, always: `rows` (attributes), `columns` (attributes, optional), `metrics`, `merge_column_headers` (default true). Needs rows and/or metrics. Ranked tables: `labels` (renames in the grid), `number_formats` (this grid only), `sort`, `limit` (`{"metric", "op", "value"}`, e.g. a rank metric `<=` 15), `thresholds` (`elements` font colors on an attribute, value `bands`, or a `when` condition on another metric with `font`/`fill`/`replace_text`); see reference/grid-catalog.md "Ranked grid". |
| `line` | `x`, `metrics`, `share_axis` (2+ metrics on one axis in one pane instead of a pane each), `break_by`, `style` (`curved` default at 0.3, or `straight`), `smoothness`, `color`, `markers`, `data_labels`, `metric_colors`, `reference_lines`, `props` |
| `donut` | `metric`, `slice`, `color_by`, `target`, `break_by`, `colors`, `props` |
| `map` | A Map: `geo` (an attribute; bubbles need its Latitude and Longitude forms), `color_by`, `size_by`, `tooltip` (more metrics), `data_points` (`bubble` default, or `area` with a `boundary` layer such as `adm1`), `layer_name`, `zoom`, `center` `[lng, lat]`, `legend`, `bands` (value colors on `color_by`: `[{"color", "flr", "ceil"}]` in metric units), `props`. See [reference/map-catalog.md](map-catalog.md) |
| `narrative` | `sources` (item ids on the same page), `instruction` (no double quotes), `formatting` (plain-text formatting asks such as colors by hex and bold numbers, no HTML tags; sets `hasFormatInstruction` so the AI returns styled text, verified 2026-12-04). Source charts, not KPIs: KPI sources feed the AI their trend points and it mixes them into totals |
| `heatmap` | `grouping` (attributes, outer first), `color_by` and/or `size_by` (metrics), `bands` (Color By percentile colors, lowest 20% first; `[]` for none), `props`. See [heatmap-catalog.md](heatmap-catalog.md) |
| `sankey` | `levels` (2+ attributes, first stage first), `metric` (flow width), `tooltip` (metrics), `props`. See [sankey-catalog.md](sankey-catalog.md) |
| `text` | `text`, `font: {"name", "size", "bold", "italic", "color"}`, `align`, `fill` (default none), `link: {"page": "<page id>"}` or `{"url", "new_tab"}`, `tooltip` |
| `rich_text` | `runs` (as `addRichText`), `align`, `header`, `list`, `indent`, `transparent` (default true). No links: use `text`. `{[Metric Name]}` in a run shows that metric's value (dynamic text). |
| `image` | `url`, `size_mode` (`fill` default, or `fit`) |
| `shape` | `shape` (`Rectangle`, `Ellipse`, `Line`, `Triangle`, `Polygon`), `fill`, `stroke`, `stroke_width`, `settings`, `opacity`, `dash` |

Names are looked up in the dataset's attributes and metrics separately. When a name is both, write `metric:Name` or
`attribute:Name`. Each page needs at least one `kpi_card`, `iconic_kpi`, `chart` or `line`: the first becomes the page's default
visualization in place. (The default visualization is a classic Grid, so a `grid` item can't take its place; it is
inserted as a new Grid (Modern).)

`check` catches before anything is built: unknown names (with "did you mean"), ambiguous names, unknown types and zones,
boxes off the page, quotes in narrative instructions, links on rich text, links to missing pages, and narrative sources
that are missing, not visualizations, or on another page.

### Examples

[`examples/`](../examples/) holds dashboard specs. They do four jobs:

- **Proof that a feature works.** When a visualization type is added to the builder, its example is what gets built
  live, and the matching catalog in this folder links to it.
- **Rebuilds of real dashboards** from a source image, kept so they can be rebuilt.
- **Templates.** When writing a new spec, start from the example closest to the source.
- **Test inputs.** [`tests/test_examples.py`](../../../tests/test_dashboard_examples.py) runs the offline spec checks on every file here, so a
  builder change that makes an example invalid fails the tests. Some catalog tests also load specific examples.

| Spec | Dataset | What it shows |
|---|---|---|
| [`executive-overview-profitability.json`](../examples/executive-overview-profitability.json) | Superstore Sales Performance Analytics Model | A rebuild of a Tableau "Executive Overview - Profitability" screenshot: KPI strip, bubble map with value color bands, stacked-area small multiples, filter panel. Built live 2026-12-01 ([map-catalog.md](map-catalog.md)) |
| [`advisor-sales-v3.json`](../examples/advisor-sales-v3.json) | Advisor Sales and Opportunity Performance Model | A three-page rebuild from a screenshot: KPI strips, horizontal clustered bars, ranked grids ([grid-catalog.md](grid-catalog.md)) |
| [`advisor-kpis.json`](../examples/advisor-kpis.json) | Advisor Sales and Opportunity Performance Model | KPI cards with Rich Text notes, derived metrics, ranked Top 15 grid ([iconic-kpi-catalog.md](iconic-kpi-catalog.md)) |
| [`advisor-sales-v2.json`](../examples/advisor-sales-v2.json) | Advisor Sales and Opportunity Performance Model | **Cautionary.** Built from a markdown file alone, so every chart type was guessed. Why [SKILL.md](../SKILL.md#source-inputs) requires a screenshot |
| [`retail-test.json`](../examples/retail-test.json) | Retail Orders Sales Performance Model (global) | The first live Python build: two pages, 17 items (KPI cards, line, ring, donut, bars, a narrative) |
| [`bar-catalog-test.json`](../examples/bar-catalog-test.json) | Retail Orders Sales Performance Model (global) | Title bars (lines, alignment, fonts), reference lines ([bar-catalog.md](bar-catalog.md)) |
| [`pie-catalog-test.json`](../examples/pie-catalog-test.json) | Retail Orders Sales Performance Model (global) | Pie and ring legends, data labels, leader lines, marker size ([pie-catalog.md](pie-catalog.md)) |
| [`grid-test.json`](../examples/grid-test.json) | Retail Orders Sales Performance Model (global) | Two Grids (Modern), one with an attribute across the columns, beside a bar chart ([grid-catalog.md](grid-catalog.md)) |
| [`iconic-kpi-test.json`](../examples/iconic-kpi-test.json) | Retail Orders Sales Performance Model (global) | Iconic KPI looks: icon, trend shape, reference line, change ([iconic-kpi-catalog.md](iconic-kpi-catalog.md)) |
| [`kpi-strip-test.json`](../examples/kpi-strip-test.json) | Retail Orders Sales Performance Model (global) | KPI strip: one Iconic KPI, several metrics, a color per card |
| [`kpi-notes-test.json`](../examples/kpi-notes-test.json) | Retail Orders Sales Performance Model (global) | Bare KPIs with Rich Text `{[Metric]}` notes layered on the cards |
| [`enterprise-hub.json`](../examples/enterprise-hub.json) | Enterprise Performance Hub | A two-page insurance hub with links between pages and narratives. The field reference for [`sdc/spec.py`](../scripts/sdc/spec.py). Checked offline only: its dataset isn't visible to the current account |

To add one, put the spec here and run `python3 -m unittest discover -s tests`. If it proves a feature, link to it from that
feature's catalog.

### How the port stays faithful

Each method in [`sdc/session.py`](../scripts/sdc/session.py) is the same-named JS helper in snake_case and sends the same actions in the
same edit calls. [`tests/harness.js`](../../../tests/fixtures/dashboard/harness.js) runs the JS client in Node with the network stubbed and records
what every case in [`tests/cases.json`](../../../tests/fixtures/dashboard/cases.json) sends into `tests/fixtures/dashboard/golden.json`; [`tests/test_parity.py`](../../../tests/test_dashboard_parity.py)
runs the same cases through Python and compares call by call. After changing a JS helper or adding a case:

```bash
node tests/fixtures/dashboard/harness.js && python3 -m unittest discover -s tests
```

To port another helper: add its cases to `cases.json`, regenerate the golden file, write the Python method until the tests
pass, then add a spec type for it in `spec.py` and `build.py`.

## How it works (JavaScript client)

The client needs a **Library session**: an `X-MSTR-AuthToken` plus the session cookies issued with it. It calls the same
endpoints the editor uses, with that session. The tested way to get one is to run the client inside a signed-in Library
page, which supplies both and works with single sign-on (the [Python builder](#python-builder) is the
alternative). The calls are:

1. `POST /api/dossiers/draft/instances` creates a new, unsaved dashboard with your datasets
   (`POST /api/dossiers/{id}/instances` opens an existing one).
2. `getServerJSONResults` (on `/servlet/taskProc`) loads that instance into the editor's server state.
3. `mojoRWManipulation` (also on `/servlet/taskProc`) applies the editor's own edit actions: insert a chart, fill its drop
   zones, format it, lay out the page, and so on. Each helper sends one or more of these.
4. `POST /api/documents/{id}/instances/{mid}/saveAs` (new) or `/save` (overwrite) stores the result.
5. `GET /api/v2/dossiers/{id}/definition` and the visualization data endpoints read it back for checking.

## Quick start

### 1. Get the client into the page

Library's Content Security Policy blocks `eval()`, `new Function()` and `<script>` tags that lack the page's nonce. So
don't fetch the file and evaluate it. Put the code itself in what you run:

- **Browser console:** paste the whole file and press Enter.
- **Claude in Chrome or the built-in browser:** paste the helpers you need, copied verbatim from the file, into a
  `javascript_tool` call body. Wrap them in a function that ends with `window.SDC = { client, bgr, VIS, ZONE, … }`, so
  later calls can use them. A trimmed copy (the utilities plus the session methods your build uses) keeps the call small.

Copying the page's nonce onto your own `<script>` tag also gets past the policy, but it's a way around the page's
security. Don't do it (Claude Code's auto mode refuses it).

### 2. Capture the auth token

Write calls need the `X-MSTR-AuthToken` the Library app sends.

```js
captureToken();                       // patches fetch and XMLHttpRequest to copy the token into window.__tok
// Now make the app send a request: open a dashboard, or push a *different* in-app route, e.g.
__mstrRouterHistory.push('/MicroStrategyLibrary/app/home');
// then check:
!!window.__tok                        // must be true before you go on
```

Pushing the route you're already on sends nothing. The token isn't in localStorage or sessionStorage, so don't go
looking for it there.

### 3. Find the project and dataset ids

- **Project id:** the first id in a Library dashboard URL (`/MicroStrategyLibrary/app/<projectId>/<dashboardId>`).
- **Dataset id:** search for it by name, or read it from a dashboard that already uses it.

```js
const H = { 'X-MSTR-AuthToken': window.__tok, 'X-MSTR-ProjectID': projectId, Accept: 'application/json' };
await (await fetch('/MicroStrategyLibrary/api/searches/results?name=My%20Dataset&pattern=4', { headers: H })).json();
// or: (await c.definition(dashboardId)).datasets
```

Then list its fields. Look metrics up in `.metrics` and attributes in `.attributes`, never a combined list: a dataset can
have an attribute and a metric with the same name.

```js
const cube = await (await fetch(`/MicroStrategyLibrary/api/v2/cubes/${datasetId}`, { headers: H })).json();
const ao = cube.definition.availableObjects;
const M = (n) => ao.metrics.find((x) => x.name === n).id;
const A = (n) => ao.attributes.find((x) => x.name === n).id;
```

### 4. Build and save

```js
const c = client(window.__tok, projectId);
const s = await c.newDashboard([{ id: datasetId, name: 'My Dataset' }]);   // page K53, default grid K52

await s.toKpiCard('K52');                                                   // reuse the default visualization
await s.fillZones('K52', datasetId, [{ zoneId: KPI_ZONE.metric, unitId: M('Revenue'), unitType: UNIT.metric }]);

await s.insertChart({ newKey: 'W62', vis: VIS.bar, layout: { t: 'b', o: 'h', children: [
  { t: 'c', k: 'K52', l: 50 }, { t: 'c', k: 'W62', l: 50 }] } });
await s.fillZones('W62', datasetId, [
  { zoneId: ZONE.xAxis, unitId: A('Region'), unitType: UNIT.attribute },
  { zoneId: ZONE.yAxis, unitId: M('Revenue'), unitType: UNIT.metric }]);

const saved = await s.saveAs('My dashboard (built from code)', await c.myFolder());
saved.id;                                                                   // the new dashboard's id
```

`buildExample()` at the end of the client is a longer worked example: a grid, a bar chart, a pie chart and a line chart.

### 5. Check it

Read the saved dashboard back (`c.definition(id)`, then the visualization data endpoints) and compare the numbers with
your source image. Then open it in Library and look at every page. Do this last: any full page load clears the client,
the session and the token from the page (see [Troubleshooting](#troubleshooting)).

## Running outside a browser

Done: that is the [Python builder](#python-builder). A REST session from `/api/auth/login` or `/api/auth/delegate` (token
plus cookies) is accepted by `/servlet/taskProc`, verified 2026-11-22.

## Helper index

All helpers live on the session that `c.newDashboard()` or `c.open()` returns. The header of the client lists them too.

| Area | Helpers | Notes |
|---|---|---|
| Structure | `addChapter`, `chapterKeys`, `switchChapter`, `addPage`, `renameChapter`, `renamePage`, `structure`, `duplicateChapter`, `deleteChapter`, `moveChapter`, `duplicatePage`, `deletePage`, `movePage` | |
| Layout | `setLayout` (tiled boxes), `setFreeformLayout` (free-form: x / y / width / height in percent, layered back to front) | |
| Charts | `insertChart`, `changeType`, `fillZones`, `chartFormat`, `chartProps` / `setChartProps`, `setMetricColor`, `metricColors`, `elementColors`, `setPalette`, `trendLine`, `referenceLine` | [bar](bar-catalog.md), [line](line-catalog.md), [stacked bar](stacked-bar-catalog.md), [bubble](bubble-catalog.md), [correlation](correlation-catalog.md), [deviation](deviation-catalog.md), [ranking](ranking-catalog.md) |
| Special charts | `insertLine`, `insertStackedBar`, `insertBubble`, `insertDonut`, `insertHeatmap`, `insertSankey`, `insertMap` (`insertMapbox` is the bare widget) | [donut](donut-catalog.md), [heat map](heatmap-catalog.md), [Sankey](sankey-catalog.md) |
| KPIs | `insertKpiCard`, `toKpiCard`, `setKpiCardProps`, `insertComparisonKpi`, `insertMultiMetricKpi`, `setKpiProperties`, `insertKpi` / `toIconicKpi` (Iconic), `iconicKpiLook`, `kpiCardFormats`, `setKpiIcon` | [KPI catalog](kpi-catalog.md), [Iconic KPI catalog](iconic-kpi-catalog.md) |
| Grids | `insertModernGrid` (the default grid), `metricLimit`, `conditionThresholds`, `addToGrid` (classic grid only), `moveField`, `sortByMetric`, `attributeThresholds`, `metricThresholds`, `buildModernGrid` (row sets), `buildColumnSetGrid` (column sets and microcharts) | [grid catalog](grid-catalog.md) |
| Text, images, shapes | `addText`, `addRichText`, `setLink`, `insertImage`, `insertShape` | [text](text-catalog.md), [shapes](shape-catalog.md) |
| AI | `addNarratives` (an AI summary on the canvas), `enableAutoSummary` (the Auto Summary button) | [Auto Summary](auto-summary.md) |
| Filters | `addChapterFilter`, `addDateFilter`, `addMetricFilter` (filter panel), `addCanvasSelector` (on the canvas), `addObjectSelector` (swaps attributes or metrics), `keepOnly` (one visualization) | [filter panel](filter-catalog.md), [canvas selector](canvas-selector-catalog.md), [object selector](object-selector-catalog.md) |
| Data | `createDerivedMetric`, `createDerivedAttribute`, `createTimeAttributes`, `renameDatasetAttribute`, `numberFormat` | [time attributes](time-attributes.md) |
| Look | `dashboardFormat` (page background, hover highlight), `setTitle`, `titleBar`, `setFill`, `cardBorder`, `setWidgetProps`, `rename`, `formDisplay` | |
| Save | `saveAs`, `save` (both turn on Auto Summary first unless you pass `{ autoSummary: false }`) | |

## Key ideas

- **Keys.** Every object on a page has a key. A new draft has page `K53` with a default visualization `K52`; `K51` is a
  hidden prototype that new visualizations are copied from. New keys are yours to choose (`W62`, `W63` …): use any key
  that isn't already in the instance. That includes node keys of text boxes and images, not only visualization keys.
- **Drop zones.** Charts take attributes and metrics in numbered zones (`ZONE` for standard charts; `KPI_ZONE`,
  `DONUT_ZONE`, `HEATMAP_ZONE`, `SANKEY_ZONE` and so on for others). `UNIT.attribute` is 12, `UNIT.metric` is 4.
- **Change the type before adding fields.** `changeType` resets a visualization's drop zones.
- **Several chapters.** Call `switchChapter` before editing another chapter's pages.
- **Free-form layout last.** Call `setFreeformLayout` per page after every object is on it, before saving. It adds 2% to
  each text box's height, because a box sized exactly to its text is cut off in the viewer.
- **Colors** are sent as BGR integers; `bgr('#rrggbb')` converts them.

## House rules

These are conventions for dashboards built with this repo:

- **A markdown file alone is not a source.** It loses chart types, sort order, values and layout. Rebuilding a
  dashboard needs a **screenshot**, alone or with the markdown, or the HTML behind the page. With only markdown, Claude
  stops and asks for a screenshot (see [SKILL.md](../SKILL.md#source-inputs)).
- **Build the visualization, drop the annotations it can't show.** When a source chart has extra numbers around it
  that the Strategy chart can't draw (a value under each label, a change column beside the bars), build the chart
  alone. Don't add a grid or other object to carry those numbers. List what was dropped in the build summary. See
  [bar-catalog.md](bar-catalog.md#annotations-around-a-chart-the-chart-cant-show).
- Every saved dashboard gets **Auto Summary** (`saveAs` and `save` turn it on).
- Every saved dashboard has **highlight on hover for containers disabled** in Presentation mode (`saveAs` / `save` set
  `hideVizBoxShadow`; pass `hoverHighlight: true` / spec `"hover_highlight": true` to keep it).
- A page background color is the **dashboard background** (`dashboardFormat({ background })`, spec `background`), not a
  rectangle behind everything.
- **Line charts** are curved with a smoothness of 0.3 unless the source image shows straight lines.
- **Time attributes** ("Processed Year", "Paid Month") are created only when the source image uses one the dataset
  lacks, and only those types.
- An object on a background of the same color gets **no fill** (`setFill(..., { container: 'none' })`).
- **Grids are always Grid (Modern)** unless the user asks for a classic Grid or a Compound Grid. Use
  `insertModernGrid` / spec type `grid`, or `buildModernGrid` / `buildColumnSetGrid` for row and column sets. The blank
  dashboard's default visualization (K52) is a classic Grid: turn it into a chart rather than filling it with
  `addToGrid`. See [grid-catalog.md](grid-catalog.md#three-kinds-of-grid).
- **Linked labels** (a "‹ Back to Home" or a card title that opens a page) are plain Text boxes, not Rich Text.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Every edit fails with a 500 after one failed | A failed edit can leave the instance broken. Try one small harmless edit; if that fails too, open a fresh instance and start over. |
| A taskProc call returns 500 with no message | taskProc reports errors only in the `x-mstr-taskerrorcode` header. Calling `save` on the same instance usually surfaces the real message. |
| `window.__tok` stays false | The app hasn't sent a request since `captureToken()`. Open a dashboard or push a different route. |
| The client, session and token are gone | A full page load (navigate, reload, a link that leaves the app) clears them. Finish and save before viewing. To edit again, re-run `captureToken()`, trigger a request with `__mstrRouterHistory.push` (no reload), and `c.open(dashboardId)`. |
| A link on a text box does nothing | `setLink` only works on plain Text boxes. On Rich Text the link saves, but clicking it just selects the box. |
| `addNarratives` fails with a 500 | The instruction contains double quotes. Remove them. |
| A selector breaks the document | Give on-canvas selectors at least ~11% of the page height, and don't format a selector's title in the same edit that creates it. |
| Auto Summary fails with a 500 | A page has an on-canvas selector on an attribute unrelated to the page's metrics. Pick a selector attribute that relates to them. |
| A metric-only zone rejects a field | The dataset has an attribute and a metric with the same name and the attribute was sent. Look the id up in `availableObjects.metrics`. |

More gotchas are in the header of [`strategy-dashboard-client.js`](../scripts/strategy-dashboard-client.js) and at the end of each
catalog.


## Not carried over

The build scripts that verified each catalog (`build-kpi-showcase.js`, `build-text.js`, `build-shapes.js`,
`build-filter-panel.js`, `build-grids-showcase.js`, `build-correlation-showcase.js`, `build-deviation-showcase.js`,
`build-ranking-showcase.js`) and three reference pages (`freeform-layout.md`, `link-catalog.md`,
`chapter-page-catalog.md`) are mentioned in comments but were never published. The comments on `setFreeformLayout`,
`setLink` and the chapter and page helpers in the client cover the same ground.
