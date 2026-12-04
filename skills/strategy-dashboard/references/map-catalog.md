# Map (Mapbox) catalog

Learned 2026-12-01 while rebuilding "Executive Overview - Profitability" (Shared Studio, dataset *Superstore Sales
Performance Analytics Model*) from a Tableau screenshot: a US map of city bubbles sized by Sales and colored by Profit Ratio.
The reference map read for its settings: "Test Map Dashboard" (Shared Studio), a zip-code area map.

## How to spot it in an image

| You see | Build |
|---|---|
| Circles of different sizes on a base map, at cities or stores | Map, Data Points › Type **Bubble**, Size By a metric |
| Pins of one size | Type **Marker** |
| Filled states, counties or zip codes | Type **Area** (`gtp` 3) with a boundary layer (`lid`, e.g. `pos4` zip codes, `adm1` states) |
| Bubble colors in bands (orange to blue) | A **value** threshold on the Color By metric |

## Building one from code

`insertMap` (JS) / `insert_map` (Python) does all of this in one call, verified 2026-12-01 by a map built from code alone.
By hand:

1. `insertMapbox({ newKey, layout })`, then fill zones: `MAP_ZONE.geo` (12) the geo attribute, `latitude` (17) and
   `longitude` (18) the attribute's Latitude and Longitude forms (unit type **21**, the form id), `colorBy` (7),
   `sizeBy` (8), `tooltip` (9).
2. **Show the attribute's Latitude and Longitude forms in the template.** Without them the map draws its legend and
   nothing else. `updateTemplate` › `addForm` for each form id (`availableObjects.attributes[].forms`, `formGeoRole` 5 and 6).
3. Widget props (`setWidgetProps(key, MAPBOX_CLASS, …)`, plain `fmt`, unitType 522 on a saved dashboard). Start from an
   editor-built map's `visProp.fmt` and change:
   - `gtp`: data point type. Bubble is `'2'` (the format panel's Data Points › Type), Area is `'3'`.
   - `ga`: the geo attribute id. `lat` and `lng`: the latitude and longitude form ids. The editor fills these in. Leave them empty and no points draw.
   - `cmt`: Color By metric id. `smt`: Size By metric id. `tooltip`: the ids concatenated.
   - `lid`: empty for points, a boundary layer for areas. `ln`: layer name (shown in the legend).
   - `mz` / `mp`: zoom and center, e.g. `'3.3'` and `{"lng":-96.5,"lat":38.5}` for the lower 48.
   - `bmt '4'` (Mapbox), `dv` style URL, `showLegend`, `LegendPosition`.
4. Colors: `metricThresholds(mapKey, colorMetricId, bands, 'value')` with `flr`/`ceil` in metric units (0.15 = 15%).
   The threshold dialog has no orange-to-blue diverging preset, so set the bands from code.

## In a spec (Python builder)

Item type `map` (README, "The spec"). The builder reads the geo attribute's Latitude and Longitude forms from the dataset
and does all of the above. `sdc check` flags a bubble map on an attribute without them. Example:
[examples/executive-overview-profitability.json](../examples/executive-overview-profitability.json).

## Gotchas

- The Lat / Long zones and the props without the forms in the template: legend only, no points (test map, 2026-12-01).
- Setting only `gtp` from code left the map empty. Points drew after the editor itself switched Type to Bubble: that
  wrote `lat`/`lng` and `maxst`/`minst`. In the same step the editor copied the Color By metric onto Size By, so check Size By afterwards.
- Saving the dashboard **in the editor** gave the dataset's derived metrics new ids. Re-read ids from the saved instance (e.g.
  the `"n":"<name>","did":"…"` entries in the visualization's `gsi`) before editing it from code again. An old id fails with
  "Object … is not found in metadata".
- `v2/dossiers/{id}/definition` doesn't list derived metrics in `availableObjects`.

## Small multiples of area charts (same build)

- One row of charts per attribute element (Tableau "rows" panes): put the attribute in **`ZONE.rows` (1)**. `yAxis`
  rejects attributes ("The dropzone don't accept template units like attribute"), and the failed edit breaks the instance.
- Two metrics stacked in one area (not one pane each): `VIS.areaStacked`, both metrics on `yAxis`, and Metric Names
  (`'00000000000000000000000000000000'`, unitType 4) on **both** Color By (7) and Break By (5).
- A split such as profitable/unprofitable sales evaluates at row level as a derived metric:
  `Sum(If([Profit Amount] < 0, [Sales Amount], 0))`.
