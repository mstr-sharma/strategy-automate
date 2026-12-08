---
name: strategy-dashboard
description: Build Strategy (formerly MicroStrategy) Library dashboards from code — chapters, pages, charts (bar, line, pie, ring, donut, heat map, Sankey, map; stacked and bubble through the browser client), KPI cards and Iconic KPIs, Grid (Modern), text, rich text, images, shapes, filter panels, selectors, narratives, Auto Summary, number formats and free-form layout — from a JSON spec over REST, then save and read every item back. Use it for "build a dashboard", "rebuild this dashboard from a screenshot", "recreate this Tableau / Power BI page in Strategy", "add a chart / KPI / filter to a dashboard from code", "dashboard spec", or "profile a dataset for a dashboard". Running, exporting, copying or deleting existing dashboards belongs to strategy-content.
---

# Strategy dashboard authoring

Builds a real Library dashboard from a picture and a dataset: you (the agent) turn the source into one JSON spec, `dashboard.py check` validates it against the dataset without building anything, and `dashboard.py build` creates the draft, adds every page and item, applies layout and formats, saves it (Auto Summary on) and re-opens it to check each item. The plain REST API cannot add or rebind visualizations (`skills/strategy-content/SKILL.md`, workflow 6); this skill replays the dashboard editor's own edit actions instead.

```bash
SKILL=skills/strategy-dashboard
python3 skills/strategy-platform/scripts/strategy_auth.py login              # once; later commands reuse the session
python3 $SKILL/scripts/dashboard.py whoami                                   # sign-in + project check
python3 $SKILL/scripts/dashboard.py profile "<dataset name or id>" -o work/ds.json   # attributes and metrics, for the spec
python3 $SKILL/scripts/dashboard.py check my-spec.json                       # validate; builds nothing
python3 $SKILL/scripts/dashboard.py build my-spec.json                       # build, save, re-open, [OK]/[MISS] per item
```

Settings are the platform's: `MSTR_BASE`, `MSTR_PROJECT_ID` or `MSTR_PROJECT_NAME` (a spec's `"project_id"` overrides it), and `MSTR_AUTH_METHOD` / `--auth-method` (`memory/reference_strategy_env.md`, `memory/reference_strategy_authentication.md`). Keep `work/` (profiles, specs for a customer) out of the repo.

## Source inputs

Before building or rebuilding a dashboard, look at what the user gave as the source.

| Input | Use |
|---|---|
| Screenshot(s) | Enough on its own. Read the values and layout off the image |
| Screenshot + markdown | Best: the markdown supplies exact wording for titles, subtitles and notes |
| HTML or code behind the page | Enough on its own: exact values, colors, sort and layout |
| Markdown or other text describing an **existing** dashboard, alone | **Not enough. Stop and ask for a screenshot** |

A text description alone loses what the build depends on — chart types and orientation, sort order, values, colors, change columns and layout. Do not profile the dataset, write a spec or build anything; ask for a screenshot (the full page, or one image per section) or the HTML behind it, and wait. A dashboard built from a markdown export alone got every chart type by guesswork ([examples/advisor-sales-v2.json](examples/advisor-sales-v2.json) is kept as the cautionary case). A user describing a **new** dashboard in their own words ("a bar chart of sales by region, sorted descending") has given the visuals: go ahead.

## Workflow

1. **Classify the source** (above), then the dataset: it must be a **published** cube or Mosaic model the user can see (`profile` fails otherwise; an unpublished one fails the draft with "Intelligent Cube ... is not published").
2. **Profile** the dataset, then **recognize** each visualization in the image with the "how to spot it" table in its catalog ([references/README.md](references/README.md)).
3. **Write the spec**, starting from the closest example in [examples/](examples/). The full field reference is [references/builder-guide.md](references/builder-guide.md#the-spec); names resolve against the dataset (`metric:Name` / `attribute:Name` when both exist).
4. **`check`** until it passes. It catches unknown or ambiguous names (with "did you mean"), boxes off the page, quotes in narrative instructions, bad links and narrative sources.
5. **`build`**. A failure before Save As leaves nothing behind. A `[MISS]` comes after the save: the dashboard exists and needs fixing or deleting — say so, with its id.
6. **Compare** the saved dashboard with the source image and list what was dropped (house rules below), then hand over the id and its Library link.

## House rules

From [references/builder-guide.md](references/builder-guide.md#house-rules), which has the full list:

- Build the visualization; drop annotations it can't draw (a value under each label, a change column beside bars) and list them in the summary. Don't add another object to carry them.
- Grids are always Grid (Modern) unless the user asks otherwise. Line charts are curved (smoothness 0.3) unless the image shows straight lines.
- Every saved dashboard gets Auto Summary and has container hover highlight off. A page background is the dashboard background, not a rectangle.
- Time attributes are created only when the image uses one the dataset lacks.

## Safety

- `build` writes: it saves a new dashboard (Save As) in the user's My Reports unless the spec says otherwise. It never overwrites an existing dashboard. Deleting a dashboard is a `strategy-content` workflow and needs the user's confirmation.
- Sign-in, tokens and caching are `strategy_auth.py`'s; a password or API-token session is logged out at the end, a browser session is left for the next command.

## What this relies on

- **Internal endpoints.** Edits go through the editor's servlet, `POST /servlet/taskProc` (`getServerJSONResults`, `mojoRWManipulation`), with the REST session's token and cookies — not part of the published REST spec, and not covered by `tests/test_rest_contract.py`. The `/api` calls are `POST /api/dossiers/draft/instances`, `POST /api/dossiers/{id}/instances`, `…/saveAs`, `GET /api/v2/dossiers/{id}/definition`, `GET /api/v2/cubes/{id}`, search and folders.
- **Version.** Captured and verified on Library 11.6.1000 (November 2026). Other versions may send different actions; when an edit fails with a bare 500, read the `x-mstr-taskerrorcode` header and the troubleshooting table in the builder guide.
- **Two clients, kept in step.** `scripts/sdc/` (Python) is a port of `scripts/strategy-dashboard-client.js`, the browser-console client where every helper was captured. The JS client still has helpers not yet ported (Modern Grid row/column sets, on-canvas and object selectors, bubble, stacked bar, time attributes; heat map and Sankey were ported 2026-12-04); it runs inside a signed-in Library page ([builder guide, quick start](references/builder-guide.md#quick-start)). `tests/test_dashboard_parity.py` replays `tests/fixtures/dashboard/cases.json` through Python and compares every call with `golden.json`, which `node tests/fixtures/dashboard/harness.js` records from the JS client.

## Files

- `scripts/dashboard.py` — the command line; `scripts/sdc/` — the builder (`transport.py` sign-in + raw calls, `session.py` editor actions, `spec.py` checks, `build.py` builder, `constants.py`).
- `scripts/strategy-dashboard-client.js` — the browser client and its header list of helpers and gotchas.
- `references/` — one catalog per visualization or feature, plus `builder-guide.md` (spec, examples, helper index, house rules, troubleshooting).
- `references/embedding.md` — embedding a built dashboard with the Embedding SDK and host-page controls (page tabs, filters, dates): what works, what broke on 11.6.1000, and the workarounds.
- `examples/` — specs; every one must pass `tests/test_dashboard_examples.py`. They name their dataset without an id: give `"dataset": {"id": …}` when the name is ambiguous in your project.
