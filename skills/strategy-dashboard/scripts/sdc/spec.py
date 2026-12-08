"""The dashboard spec (JSON) and the checks that run before anything is built.

A spec describes the whole dashboard: one dataset, pages, and on each page a list of items drawn back to front. Claude
writes it from an image; `dashboard.py check spec.json` validates it and `dashboard.py build spec.json` builds it.
See examples/enterprise-hub.json and the README for every field.

check_structure() needs no server. check_data() resolves every attribute and metric name against the dataset's own
lists, attributes and metrics looked up separately (a dataset can have both with the same name).
"""
import re

from .constants import (KPI_ALIGN, KPI_CHANGE, KPI_LAYOUT, LEADER_LINE, LEGEND_SHAPES, LEGEND_SLOT, MAP_TYPE, TREND_SHAPES,
                        VIS, ZONE, TIME_ATTRIBUTE_TYPES)

VIZ_TYPES = {'kpi_card', 'iconic_kpi', 'chart', 'line', 'donut', 'narrative', 'grid', 'map', 'heatmap', 'sankey'}   # grid = Grid (Modern), always
FIELD_TYPES = {'text', 'rich_text', 'image', 'shape'}
REUSABLE = {'kpi_card', 'iconic_kpi', 'chart', 'line'}   # can become a page's default visualization in place
METRIC_ONLY_ZONES = {'angle', 'sizeBy'}
ATTRIBUTE_DEFAULT_ZONES = {'sliceBy', 'colorBy', 'breakBy', 'rows'}
SHAPES = {'Line', 'Rectangle', 'Ellipse', 'Triangle', 'Polygon'}
ALIGNS = {'left', 'center', 'right'}
REF_TYPES = {'maximum', 'minimum', 'average', 'median', 'first', 'last', 'constant'}
REF_LABELS = {'type', 'metric', 'value'}


def check_title_format(w, tf):
    """title_format works on every visualization type except the Iconic KPI (iconic_kpi, which has no title bar)."""
    p = []
    if not isinstance(tf, dict):
        return [f'{w}: title_format must be an object']
    unknown = set(tf) - {'lines', 'subtitle', 'align', 'subtitle_align', 'wrap', 'subtitle_wrap', 'font', 'subtitle_font'}
    if unknown:
        p.append(f'{w}: unknown title_format field(s) {sorted(unknown)}')
    if tf.get('lines') not in (None, 1, 2):
        p.append(f'{w}: title_format.lines must be 1 or 2')
    if tf.get('lines') == 1 and tf.get('subtitle'):
        p.append(f'{w}: title_format has a subtitle but lines 1 (the second line would be hidden)')
    for k in ('align', 'subtitle_align'):
        if tf.get(k) is not None and tf[k] not in ALIGNS:
            p.append(f'{w}: title_format.{k} must be left, center or right')
    for k in ('wrap', 'subtitle_wrap'):
        if tf.get(k) is not None and not isinstance(tf[k], bool):
            p.append(f'{w}: title_format.{k} must be true or false')
    return p


def check_reference_lines(w, lines):
    p = []
    for i, rl in enumerate(lines or []):
        ww = f'{w} reference_lines[{i}]'
        if rl.get('type') not in REF_TYPES:
            p.append(f'{ww}: type must be one of {sorted(REF_TYPES)}')
        if rl.get('type') == 'constant' and not isinstance(rl.get('value'), (int, float)):
            p.append(f'{ww}: a constant line needs a numeric "value" (a metric or attribute is not allowed)')
        lab = rl.get('label', ['type', 'value'])
        if not isinstance(lab, int) and not set(lab) <= REF_LABELS:
            p.append(f'{ww}: label items must be from {sorted(REF_LABELS)}')
    return p


ICONIC_FIELDS = {'icon', 'tooltip', 'trend_shape', 'previous_value_label', 'reference_line', 'change', 'fill_opacity'}


def _check_background(w, b):
    if b is None:
        return []
    p = []
    if not isinstance(b, dict) or not isinstance(b.get('color'), str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}', b['color']):
        return [f'{w}: needs a color like "#ABABAB"']
    op = b.get('opacity')
    if op is not None and (not isinstance(op, (int, float)) or isinstance(op, bool) or not 0 <= op <= 100):
        p.append(f'{w}: opacity must be a number from 0 to 100 (the default, 100, shows the color exactly)')
    return p


def check_iconic_kpi(w, it):
    """Iconic KPI fields (references/iconic-kpi-catalog.md)."""
    p = []
    names = _as_list(it.get('metrics') or it.get('metric'))
    if not names:
        p.append(f'{w}: "metric" (or "metrics", one card each) is required')
    if it.get('metric') and it.get('metrics'):
        p.append(f'{w}: use "metric" or "metrics", not both')
    if it.get('content') is not None and it['content'] not in ('all', 'name_and_value'):
        p.append(f'{w}: content must be "all" or "name_and_value"')
    if it.get('card_layout') is not None and it['card_layout'] not in KPI_LAYOUT:
        p.append(f'{w}: card_layout must be one of {", ".join(KPI_LAYOUT)}')
    if it.get('columns') is not None and (not isinstance(it['columns'], int) or isinstance(it['columns'], bool)
                                          or it['columns'] < 1):
        p.append(f'{w}: columns must be a whole number of 1 or more')
    if it.get('card_alignment') is not None and it['card_alignment'] not in KPI_ALIGN:
        p.append(f'{w}: card_alignment must be left, middle or right')
    p += _check_background(f'{w} background', it.get('background'))
    cards = it.get('cards')
    if cards is not None:
        if not isinstance(cards, dict):
            p.append(f'{w}: cards must be {{"<metric name>": {{"background", "opacity", "icon"}}}}')
        else:
            for name, c in cards.items():
                if name not in names:
                    p.append(f'{w}: cards has {name!r}, which is not one of the item\'s metrics')
                if not isinstance(c, dict) or set(c) - {'background', 'opacity', 'icon'}:
                    p.append(f'{w}: cards[{name!r}] takes background, opacity and icon')
                    continue
                p += _check_background(f'{w} cards[{name!r}]', {'color': c['background'], 'opacity': c.get('opacity')}
                                       if c.get('background') is not None else None)
                if c.get('icon') is not None and not (isinstance(c['icon'], str) and c['icon'].endswith('.svg')):
                    p.append(f'{w}: cards[{name!r}].icon must be a material-symbols file such as "payments-fill.svg"')
    notes = it.get('notes')
    if notes is not None:
        if not isinstance(notes, dict):
            p.append(f'{w}: notes must be {{"<metric>": "text with {{[Metric]}} values"}}')
        else:
            if it.get('card_layout') == 'stacked':
                p.append(f'{w}: notes need cards that stay in place; not available with card_layout "stacked"')
            for name, n in notes.items():
                if name not in names:
                    p.append(f'{w}: notes has {name!r}, which is not one of the item\'s metrics')
                if isinstance(n, dict) and n.get('runs'):
                    if not all(isinstance(r, dict) and isinstance(r.get('text'), str) for r in n['runs']):
                        p.append(f'{w}: notes[{name!r}].runs must be [{{"text", "size", "color", "bold"}}, ...]')
                else:
                    text = n.get('text') if isinstance(n, dict) else n
                    if not isinstance(text, str) or not text:
                        p.append(f'{w}: notes[{name!r}] needs text (a string, {{"text", "size", "color"}} or {{"runs"}})')
                if isinstance(n, dict) and n.get('align') is not None and n['align'] not in ALIGNS:
                    p.append(f'{w}: notes[{name!r}].align must be left, center or right')
    labels = it.get('labels')
    if labels is not None:
        if not isinstance(labels, dict) or not all(isinstance(v, str) and v for v in labels.values()):
            p.append(f'{w}: labels must be {{"<metric>": "name shown on the card"}}')
        else:
            for name in labels:
                if name not in names:
                    p.append(f'{w}: labels has {name!r}, which is not one of the item\'s metrics')
    if it.get('trend') in TREND_SHAPES:
        p.append(f'{w}: "trend" is the trend attribute; the shape {it["trend"]!r} goes in "trend_shape"')
    if it.get('title_format') is not None:
        p.append(f'{w}: the Iconic KPI has no title bar, so title_format does not apply')
    icon = it.get('icon')
    if icon is not None and icon is not False and icon is not True and not (isinstance(icon, str) and icon.endswith('.svg')):
        p.append(f'{w}: icon must be false, true or a material-symbols file such as "delivery_truck_speed-fill.svg"')
    if it.get('tooltip') is not None and not isinstance(it['tooltip'], bool):
        p.append(f'{w}: tooltip must be true or false')
    if it.get('trend_shape') is not None and it['trend_shape'] not in TREND_SHAPES:
        p.append(f'{w}: trend_shape must be one of {", ".join(TREND_SHAPES)}')
    if it.get('previous_value_label') is not None and not isinstance(it['previous_value_label'], str):
        p.append(f'{w}: previous_value_label must be text')
    rl = it.get('reference_line')
    if rl is not None:
        if not isinstance(rl, dict) or not isinstance(rl.get('value'), (int, float)) or isinstance(rl.get('value'), bool):
            p.append(f'{w}: reference_line must be {{"value": <number>, "label", "color", "style"}}')
    ch = it.get('change')
    if ch is not None and ch is not False and ch not in KPI_CHANGE:
        p.append(f'{w}: change must be "percent", "amount" or false')
    fo = it.get('fill_opacity')
    if fo is not None and (not isinstance(fo, (int, float)) or isinstance(fo, bool) or not 0 <= fo <= 100):
        p.append(f'{w}: fill_opacity must be a number from 0 to 100')
    return p


QUAL_OPS = ('=', '!=', '>', '<', '>=', '<=')


def check_grid_extras(w, it):
    """labels, number_formats, sort, limit and thresholds on a grid item (references/grid-catalog.md "Ranked grid")."""
    p = []
    fields = set(_as_list(it.get('rows'))) | set(_as_list(it.get('columns'))) | set(_as_list(it.get('metrics')))
    for name in (it.get('labels') or {}):
        if name not in fields:
            p.append(f'{w}: labels has {name!r}, which is not one of the grid\'s rows, columns or metrics')
    for name in (it.get('number_formats') or {}):
        if name not in _as_list(it.get('metrics')):
            p.append(f'{w}: number_formats has {name!r}, which is not one of the grid\'s metrics')
    srt = it.get('sort')
    if srt is not None and not (isinstance(srt, dict) and srt.get('metric')):
        p.append(f'{w}: sort must be {{"metric", "ascending"}}')
    lim = it.get('limit')
    if lim is not None:
        if not (isinstance(lim, dict) and lim.get('metric') and isinstance(lim.get('value'), (int, float))):
            p.append(f'{w}: limit must be {{"metric", "op", "value": <number>}}')
        elif lim.get('op', '<=') not in QUAL_OPS:
            p.append(f'{w}: limit op must be one of {" ".join(QUAL_OPS)}')
    for i, th in enumerate(it.get('thresholds') or []):
        ww = f'{w} thresholds[{i}]'
        if not isinstance(th, dict) or not th.get('on'):
            p.append(f'{ww}: needs "on" (the row attribute or metric it colors)')
            continue
        if th['on'] not in fields:
            p.append(f'{ww}: {th["on"]!r} is not one of the grid\'s rows, columns or metrics')
        kinds = [k for k in ('elements', 'bands', 'when') if th.get(k)]
        if len(kinds) != 1:
            p.append(f'{ww}: give exactly one of "elements" (attribute colors), "bands" (value bands) or "when" (a condition)')
        elif kinds[0] == 'when':
            wh = th['when']
            if not (isinstance(wh, dict) and wh.get('metric') and wh.get('op') in QUAL_OPS
                    and isinstance(wh.get('value'), (int, float))):
                p.append(f'{ww}: when must be {{"metric", "op" ({" ".join(QUAL_OPS)}), "value": <number>}}')
            if not (th.get('font') or th.get('fill') or th.get('replace_text') is not None):
                p.append(f'{ww}: a condition needs "font", "fill" or "replace_text"')
        elif kinds[0] == 'bands' and not all(isinstance(b, dict) and (b.get('font') or b.get('color')) for b in th['bands']):
            p.append(f'{ww}: each band needs "font" or "color", with "flr" and/or "ceil"')
    return p


def check_chart_look(w, it):
    """legend, data_labels, leader_lines, marker_size on chart items (references/pie-catalog.md)."""
    p = []
    lg = it.get('legend')
    if lg is not None and lg is not False:
        if not isinstance(lg, dict):
            p.append(f'{w}: legend must be false or an object')
        else:
            unknown = set(lg) - {'position', 'align', 'title', 'shape'}
            if unknown:
                p.append(f'{w}: unknown legend field(s) {sorted(unknown)}')
            pos = lg.get('position')
            if pos is not None and pos not in LEGEND_SLOT:
                p.append(f'{w}: legend.position must be left, right, top or bottom')
            elif lg.get('align') is not None:
                ok = LEGEND_SLOT[pos or 'right']
                if lg['align'] not in ok:
                    p.append(f'{w}: legend.align for {pos or "right"} must be one of {", ".join(ok)}')
            if lg.get('title') is not None and not isinstance(lg['title'], bool):
                p.append(f'{w}: legend.title must be true or false')
            if lg.get('shape') is not None and lg['shape'] not in LEGEND_SHAPES:
                p.append(f'{w}: legend.shape must be one of {", ".join(LEGEND_SHAPES)}')
    dl = it.get('data_labels')
    if dl is not None and it.get('type') == 'chart' and dl != 'hide' and not (
            isinstance(dl, list) and set(dl) <= {'text', 'value', 'percent'}):
        p.append(f'{w}: data_labels must be "hide" or a list from text, value, percent')
    if it.get('leader_lines') is not None:
        if it.get('leader_lines') not in LEADER_LINE:
            p.append(f'{w}: leader_lines must be auto, show or hide')
        if it.get('type') != 'chart' or it.get('vis') not in ('pie', 'ring'):
            p.append(f'{w}: leader_lines only work on pie and ring charts')
    ms = it.get('marker_size')
    if ms is not None and (isinstance(ms, bool) or not isinstance(ms, (int, float)) or not 0 < ms <= 1):
        p.append(f'{w}: marker_size must be a number above 0 and up to 1 (the default is 0.6)')
    if it.get('type') not in ('chart', 'line'):
        for k in ('legend', 'leader_lines', 'marker_size'):
            if it.get(k) is not None:
                p.append(f'{w}: {k} only works on chart items')
    elif it.get('type') == 'line' and it.get('marker_size') is not None:
        p.append(f'{w}: marker_size only works on chart items')
    return p


MAP_FIELDS = {'geo', 'color_by', 'size_by', 'tooltip', 'data_points', 'layer_name', 'boundary', 'zoom', 'center', 'legend',
              'bands', 'props'}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_map(w, it):
    """Map item fields (references/map-catalog.md)."""
    p = []
    if not it.get('geo'):
        p.append(f'{w}: "geo" (the attribute the points or areas sit on) is required')
    dp = it.get('data_points', 'bubble')
    if dp not in MAP_TYPE:
        p.append(f'{w}: data_points must be one of {", ".join(MAP_TYPE)} (marker is not supported yet)')
    if dp == 'area' and not it.get('boundary'):
        p.append(f'{w}: data_points "area" needs a "boundary" layer, e.g. "adm1" (states) or "pos4" (zip codes)')
    if it.get('tooltip') is not None and not (isinstance(it['tooltip'], list) and all(isinstance(t, str) for t in it['tooltip'])):
        p.append(f'{w}: tooltip must be a list of metric names')
    if it.get('zoom') is not None and not (_num(it['zoom']) and 0 <= it['zoom'] <= 22):
        p.append(f'{w}: zoom must be a number from 0 to 22 (about 3.3 shows the lower 48 states)')
    c = it.get('center')
    if c is not None and not (isinstance(c, list) and len(c) == 2 and all(_num(v) for v in c)
                              and -180 <= c[0] <= 180 and -90 <= c[1] <= 90):
        p.append(f'{w}: center must be [longitude, latitude], e.g. [-96.5, 38.5]')
    if it.get('legend') is not None and not isinstance(it['legend'], bool):
        p.append(f'{w}: legend must be true or false')
    bands = it.get('bands')
    if bands is not None:
        if not it.get('color_by'):
            p.append(f'{w}: bands color the "color_by" metric, so it needs one')
        if not (isinstance(bands, list) and bands and all(
                isinstance(b, dict) and isinstance(b.get('color'), str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', b['color'])
                and set(b) <= {'color', 'flr', 'ceil'} and all(_num(b[k]) for k in ('flr', 'ceil') if k in b)
                for b in bands)):
            p.append(f'{w}: bands must be [{{"color": "#rrggbb", "flr", "ceil"}}, ...] with flr / ceil in metric units')
    if it.get('props') is not None and not isinstance(it['props'], dict):
        p.append(f'{w}: props must be an object of widget props')
    for k in ('data_labels', 'leader_lines', 'marker_size'):
        if it.get(k) is not None:
            p.append(f'{w}: {k} does not apply to a map')
    return p


FILTER_STYLES = {'drop_down': 0, 'slider': 1, 'list_box': 2, 'radio': 3, 'check_boxes': 4, 'button_bar': 5,
                 'link_bar': 6, 'search_box': 9}
METRIC_FILTER_STYLES = ('slider', 'qualification')
METRIC_OPS = ('=', '<>', '>', '<', '>=', '<=', 'between', 'not between', 'in', 'not in', 'is null', 'is not null')
METRIC_RANKS = ('highest', 'lowest', 'highest%', 'lowest%')
DATE_KEYS = ('preset', 'after', 'between')


def check_filters(spec):
    """Top-level "filters": the chapter filter panel (references/filter-catalog.md), top to bottom."""
    fs = spec.get('filters')
    if fs is None:
        return []
    if not isinstance(fs, list):
        return ['spec: filters must be a list']
    p = []
    attrs = [f.get('attribute') for f in fs if isinstance(f, dict) and not f.get('date')]   # element filters
    for i, f in enumerate(fs):
        w = f'filter {i + 1}'
        if not isinstance(f, dict):
            p.append(f'{w}: must be an object')
            continue
        w = f'filter {i + 1} ({f.get("attribute") or f.get("metric")!r})'
        if bool(f.get('attribute')) == bool(f.get('metric')):
            p.append(f'{w}: give exactly one of "attribute" or "metric"')
            continue
        known = {'attribute', 'metric', 'name', 'style', 'selected', 'cascade_to', 'date', 'condition', 'include'}
        if set(f) - known:
            p.append(f'{w}: unknown field(s) {sorted(set(f) - known)}')
        if f.get('name') is not None and not isinstance(f['name'], str):
            p.append(f'{w}: name must be text')
        if f.get('attribute'):
            for k in ('condition', 'include'):
                if k in f:
                    p.append(f'{w}: "{k}" is for metric filters')
            d = f.get('date')
            if d is not None:
                if not isinstance(d, dict) or len([k for k in DATE_KEYS if k in d]) != 1 or set(d) - set(DATE_KEYS):
                    p.append(f'{w}: date must be {{"preset": "ytd"}}, {{"after": "1/1/2025"}} or '
                             f'{{"between": ["1/1/2025", "12/31/2025"]}}')
                elif 'between' in d and not (isinstance(d['between'], list) and len(d['between']) == 2):
                    p.append(f'{w}: date.between must be two dates')
                for k in ('style', 'selected', 'cascade_to'):
                    if k in f:
                        p.append(f'{w}: "{k}" does not apply to a date qualification filter')
                continue
            if f.get('style') is not None and f['style'] not in FILTER_STYLES:
                p.append(f'{w}: style must be one of {", ".join(FILTER_STYLES)}')
            if f.get('selected') is not None and not isinstance(f['selected'], list):
                p.append(f'{w}: selected must be a list of element ids')
            for c in f.get('cascade_to') or []:
                if c not in attrs or c == f['attribute']:
                    p.append(f'{w}: cascade_to {c!r} is not another element filter in this list')
        else:
            for k in ('selected', 'cascade_to', 'date'):
                if k in f:
                    p.append(f'{w}: "{k}" is for attribute filters')
            if f.get('style', 'slider') not in METRIC_FILTER_STYLES:
                p.append(f'{w}: a metric filter\'s style must be "slider" or "qualification"')
            if f.get('include') is not None and not isinstance(f['include'], bool):
                p.append(f'{w}: include must be true or false (false = Exclude)')
            c = f.get('condition')
            if c is not None:
                if not isinstance(c, dict):
                    p.append(f'{w}: condition must be {{"op", "value"}} or {{"rank", "value"}}')
                elif c.get('rank') is not None:
                    if c['rank'] not in METRIC_RANKS or not _num(c.get('value')):
                        p.append(f'{w}: a rank condition is {{"rank": {"|".join(METRIC_RANKS)}, "value": <number>}}')
                    if f.get('include') is False:
                        p.append(f'{w}: exclude does not work with rank; use the opposite rank (highest <-> lowest)')
                elif c.get('op') not in METRIC_OPS:
                    p.append(f'{w}: condition op must be one of {", ".join(METRIC_OPS)}')
                elif c['op'] in ('between', 'not between') and not (
                        isinstance(c.get('value'), list) and len(c['value']) == 2 and all(_num(v) for v in c['value'])):
                    p.append(f'{w}: {c["op"]} needs "value": [low, high]')
    seen = [f['attribute'] for f in fs if isinstance(f, dict) and f.get('attribute') and not f.get('date')]
    for a in sorted(set(seen)):
        if seen.count(a) > 1:   # cascade_to names element filters by attribute, so each may appear once
            p.append(f'filters: {a!r} has more than one element filter')
    return p


class SpecError(ValueError):
    def __init__(self, problems):
        super().__init__('\n'.join(problems))
        self.problems = problems


def _as_list(v):
    return [] if v is None else v if isinstance(v, list) else [v]


def items(spec):
    for page in spec.get('pages', []):
        for it in page.get('items', []):
            yield page, it


TOKEN = re.compile(r'\{\[(.+?)\]\}')   # dynamic text: {[Metric Name]} shows that metric's formatted value


def tokens(text):
    """Object names used as dynamic text, {[Order Total Amount]}, in a Text or Rich Text value."""
    return TOKEN.findall(text or '')


def note_boxes(it):
    """Where each card of an Iconic KPI sits, as boxes in page percent, in metric order (grid, horizontal, vertical)."""
    names = _as_list(it.get('metrics') or it.get('metric'))
    n = len(names)
    lay = it.get('card_layout', 'grid')
    cols = n if lay == 'horizontal' else 1 if lay == 'vertical' else min(n, it.get('columns') or 4)
    rows = -(-n // cols)
    x, y, w, h = it['box']
    cw, ch = w / cols, h / rows
    return {m: [x + (i % cols) * cw, y + (i // cols) * ch, cw, ch] for i, m in enumerate(names)}


def expand_kpi_notes(spec):
    """Copy of the spec where each Iconic KPI's `notes` become Rich Text items layered on its cards, right after it.
    A note sits under the card's value: from 74% of the card's height down, 26% tall, as wide as the card, centered,
    9pt #35383a, transparent (the layout of "KPI Disscovery" Page 3)."""
    out = {**spec, 'pages': []}
    for pg in spec.get('pages', []):
        its = []
        for it in pg.get('items', []):
            its.append(it)
            if it.get('type') == 'iconic_kpi' and isinstance(it.get('notes'), dict) and it.get('box'):
                boxes = note_boxes(it)
                for i, (name, n) in enumerate(it['notes'].items()):
                    if name not in boxes:
                        continue
                    n = n if isinstance(n, dict) else {'text': n}
                    bx, by, bw, bh = boxes[name]
                    runs = n.get('runs') or [{'text': n['text'], **({'color': n['color']} if n.get('color') else {})}]
                    runs = [{'size': n.get('size', 9), **r} for r in runs]
                    # cards without a trend are always centered (the plugin ignores cardAlignment then), so notes are too
                    align = n.get('align') or ({'left': 'left', 'right': 'right'}.get(it.get('card_alignment'), 'center')
                                               if it.get('trend') else 'center')
                    its.append({'id': f'{it["id"]}_note{i + 1}', 'type': 'rich_text', 'align': align, 'runs': runs,
                                'box': [round(bx, 3), round(by + bh * 0.74, 3), round(bw, 3), round(bh * 0.26, 3)]})
        out['pages'].append({**pg, 'items': its})
    return out


def check_structure(spec):
    """Problems that need no server. Returns a list of strings (empty = fine)."""
    p = []
    if not spec.get('name'):
        p.append('spec: "name" is required')
    ds = spec.get('dataset')
    if not ds or not (isinstance(ds, str) or ds.get('id') or ds.get('name')):
        p.append('spec: "dataset" needs a name or {"id", "name"}')
    pages = spec.get('pages') or []
    if not pages:
        p.append('spec: at least one page is required')
    bg = spec.get('background')
    if bg is not None and not (isinstance(bg, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', bg)):
        p.append('spec: background must be a color like "#B9D3EE" (every page\'s background)')
    if spec.get('hover_highlight') is not None and not isinstance(spec['hover_highlight'], bool):
        p.append('spec: hover_highlight must be true or false (false, the default, disables it)')
    dms = spec.get('derived_metrics') or []
    if not isinstance(dms, list):
        p.append('spec: derived_metrics must be a list of {"name", "formula", "format"}')
        dms = []
    for i, dm in enumerate(dms):
        if not isinstance(dm, dict) or not dm.get('name') or not dm.get('formula') or set(dm) - {'name', 'formula', 'format'}:
            p.append(f'spec: derived_metrics[{i}] needs "name" and "formula" (and an optional "format")')
        elif '"' in dm['name'] or '[' in dm['name']:
            p.append(f'spec: derived_metrics[{i}] name must not contain quotes or brackets')
    tas = spec.get('time_attributes') or []
    if not isinstance(tas, list):
        p.append('spec: time_attributes must be a list of {"attribute", "types"}')
        tas = []
    for i, ta in enumerate(tas):
        if not isinstance(ta, dict) or not ta.get('attribute') or not isinstance(ta.get('types'), list) or not ta['types']:
            p.append(f'spec: time_attributes[{i}] needs "attribute" (a date) and "types" (a non-empty list)')
            continue
        for typ in ta['types']:
            if typ not in TIME_ATTRIBUTE_TYPES:
                p.append(f'spec: time_attributes[{i}] type {typ!r} is not one of {", ".join(TIME_ATTRIBUTE_TYPES)}')
    p += check_filters(spec)
    page_ids = [pg.get('id') for pg in pages]
    ids = {}
    for pg in pages:
        where = f'page {pg.get("id")!r}'
        if not pg.get('id'):
            p.append('page: "id" is required')
        if pg.get('layout', 'freeform') != 'freeform':
            p.append(f'{where}: only layout "freeform" is supported so far')
        its = pg.get('items') or []
        if pg.get('layout', 'freeform') != 'freeform' and any(it.get('notes') for it in its):
            p.append(f'{where}: Iconic KPI notes layer text on top of the cards, which only a free-form layout allows')
        if not any(it.get('type') in REUSABLE for it in its):
            p.append(f'{where}: needs at least one kpi_card, iconic_kpi, chart or line item (the page\'s default visualization, a '
                     f'classic Grid, becomes the first one; grid items are always new Modern Grids)')
        for it in its:
            iid, typ = it.get('id'), it.get('type')
            w = f'{where} item {iid!r}'
            if not iid:
                p.append(f'{where}: every item needs an "id"')
            elif iid in ids:
                p.append(f'{w}: duplicate id')
            ids[iid] = it
            if typ not in VIZ_TYPES | FIELD_TYPES:
                p.append(f'{w}: unknown type {typ!r}')
                continue
            box = it.get('box')
            if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
                p.append(f'{w}: "box" must be [x, y, w, h] in percent of the page')
            else:
                x, y, bw, bh = box
                if min(x, y) < 0 or bw <= 0 or bh <= 0 or x + bw > 100.5 or y + bh > 100.5:
                    p.append(f'{w}: box {box} falls outside the page')
            if typ == 'chart':
                if it.get('vis') not in VIS:
                    p.append(f'{w}: vis must be one of {sorted(VIS)}')
                for z in (it.get('zones') or {}):
                    if z not in ZONE:
                        p.append(f'{w}: unknown zone {z!r} (zones: {sorted(ZONE)})')
                if not it.get('zones'):
                    p.append(f'{w}: "zones" is required')
            if typ == 'map':
                p += check_map(w, it)
            if typ == 'iconic_kpi':
                p += check_iconic_kpi(w, it)
            elif typ in VIZ_TYPES and it.get('title_format') is not None:
                p += check_title_format(w, it['title_format'])
            if typ != 'map':   # a map's legend is true / false, checked in check_map
                p += check_chart_look(w, it)
            if it.get('reference_lines'):
                if typ not in ('chart', 'line'):
                    p.append(f'{w}: reference_lines only work on chart and line items')
                p += check_reference_lines(w, it['reference_lines'])
            if typ == 'grid':
                p += check_grid_extras(w, it)
                if not (it.get('rows') or it.get('metrics')):
                    p.append(f'{w}: a grid needs "rows" and/or "metrics"')
                if it.get('kind', 'modern') != 'modern':
                    p.append(f'{w}: only the Grid (Modern) is built; classic and compound grids are not used')
            if typ == 'kpi_card' and not it.get('metric'):
                p.append(f'{w}: "metric" is required')
            if typ == 'line' and not (it.get('x') and (it.get('metrics') or it.get('metric'))):
                p.append(f'{w}: "x" and "metrics" are required')
            if typ == 'heatmap' and not (it.get('grouping') and (it.get('color_by') or it.get('size_by'))):
                p.append(f'{w}: "grouping" (attributes) and "color_by" and/or "size_by" (metrics) are required')
            if typ == 'sankey' and not (len(_as_list(it.get('levels'))) >= 2 and it.get('metric')):
                p.append(f'{w}: "levels" (2 or more attributes, first stage first) and "metric" are required')
            if typ == 'donut' and not (it.get('metric') and it.get('slice')):
                p.append(f'{w}: "metric" and "slice" are required')
            if typ == 'narrative':
                ins = it.get('instruction') or ''
                if not ins:
                    p.append(f'{w}: "instruction" is required')
                if '"' in ins:
                    p.append(f'{w}: instruction must not contain double quotes (the edit fails with a 500)')
                if not it.get('sources'):
                    p.append(f'{w}: "sources" (item ids) is required')
                fm = it.get('formatting')
                if fm is not None and (not isinstance(fm, str) or '"' in fm or '<' in fm):
                    p.append(f'{w}: "formatting" is plain text: no double quotes, no HTML tags (Library rejects '
                             'an instruction that contains tags); describe colors in words or #hex')
            if typ == 'text' and 'text' not in it:
                p.append(f'{w}: "text" is required')
            if typ == 'rich_text':
                if not it.get('runs'):
                    p.append(f'{w}: "runs" is required')
                if it.get('link'):
                    p.append(f'{w}: links only work on plain text; use type "text" with "font" instead of rich_text')
            if typ == 'image' and not it.get('url'):
                p.append(f'{w}: "url" is required')
            if typ == 'shape' and it.get('shape', 'Rectangle') not in SHAPES:
                p.append(f'{w}: shape must be one of {sorted(SHAPES)}')
            link = it.get('link')
            if link and typ == 'text':
                if not (link.get('url') or link.get('page') or link.get('dashboard')):
                    p.append(f'{w}: link needs "page", "url" or "dashboard"')
                if link.get('page') and not link.get('dashboard') and link['page'] not in page_ids:
                    p.append(f'{w}: link page {link["page"]!r} is not a page id in this spec')
    for _pg, it in items(spec):
        if it.get('type') == 'narrative':
            for src in it.get('sources') or []:
                if src not in ids:
                    p.append(f'item {it.get("id")!r}: source {src!r} is not an item id')
                elif ids[src].get('type') not in VIZ_TYPES - {'narrative'}:
                    p.append(f'item {it.get("id")!r}: source {src!r} is a {ids[src].get("type")}, not a visualization')
    return p


class Names:
    """Attribute and metric ids by name, kept apart. resolve() takes 'metric:Name' / 'attribute:Name' to force a kind."""

    def __init__(self, available):
        self.attributes = {o['name']: o for o in available.get('attributes', [])}
        self.metrics = {o['name']: o for o in available.get('metrics', [])}

    def resolve(self, name, kind=None):
        """Returns (id, unitType 12|4). kind: 'attribute', 'metric' or None (whichever exists; error if both)."""
        if ':' in name and name.split(':', 1)[0] in ('metric', 'attribute'):
            kind, name = name.split(':', 1)
        in_a, in_m = name in self.attributes, name in self.metrics
        if kind == 'metric' or (kind is None and in_m and not in_a):
            if not in_m:
                raise KeyError(f'no metric named {name!r}{self._near(name, self.metrics)}')
            return self.metrics[name]['id'], 4
        if kind == 'attribute' or (kind is None and in_a and not in_m):
            if not in_a:
                raise KeyError(f'no attribute named {name!r}{self._near(name, self.attributes)}')
            return self.attributes[name]['id'], 12
        if in_a and in_m:
            raise KeyError(f'{name!r} is both an attribute and a metric: write "attribute:{name}" or "metric:{name}"')
        raise KeyError(f'no attribute or metric named {name!r}{self._near(name, {**self.attributes, **self.metrics})}')

    def metric(self, name):
        return self.resolve(name, 'metric')[0]

    def attribute(self, name):
        return self.resolve(name, 'attribute')[0]

    @staticmethod
    def _near(name, pool):
        import difflib
        close = difflib.get_close_matches(name, list(pool), n=3, cutoff=0.6)
        return f' (did you mean {", ".join(repr(c) for c in close)}?)' if close else ''


def geo_forms(attr):
    """(latitude form id, longitude form id) of an attribute from availableObjects, or None."""
    forms = attr.get('forms') or []

    def find(cat, role):
        return next((f['id'] for f in forms if f.get('baseFormCategory') == cat or f.get('formGeoRole') == role), None)
    lat, lng = find('Latitude', 5), find('Longitude', 6)
    return (lat, lng) if lat and lng else None


def date_form(attr):
    """The form a date qualification filter compares: the attribute's date form, else its ID form."""
    forms = attr.get('forms') or []
    f = next((f for f in forms if (f.get('dataType') or '').lower() in ('date', 'datetime', 'timestamp')
              or f.get('baseFormType') in ('date', 'dateTime', 'timeStamp')), None) or \
        next((f for f in forms if f.get('name') == 'ID'), None) or (forms[0] if forms else None)
    return f['id'] if f else None


def zone_kind(zone):
    if zone in METRIC_ONLY_ZONES:
        return 'metric'
    if zone in ATTRIBUTE_DEFAULT_ZONES:
        return 'attribute'
    return None


FORMULA_NAME = re.compile(r'\[([^\]]+)\]')   # [Metric] or [Attribute] in a derived metric formula


def check_data(spec, names):
    """Resolve every name in the spec. Returns a list of problems. Derived metrics are added to `names` (id None until
    the build creates them), after checking that each formula's [names] exist."""
    p = []
    for dm in spec.get('derived_metrics') or []:
        if dm['name'] in names.metrics:
            p.append(f'derived metric {dm["name"]!r}: a metric with that name already exists (formulas would be ambiguous)')
        for ref in FORMULA_NAME.findall(dm['formula']):
            try:
                names.resolve(ref)
            except KeyError as e:
                p.append(f'derived metric {dm["name"]!r} formula: {e.args[0]}')
        names.metrics[dm['name']] = {'name': dm['name'], 'id': None}
    from .session import time_attribute_name
    for ta in spec.get('time_attributes') or []:
        try:
            names.resolve(ta['attribute'], 'attribute')
        except KeyError as e:
            p.append(f'time_attributes: {e.args[0]}')
            continue
        for typ in ta['types']:
            new = time_attribute_name(ta['attribute'].split(':', 1)[-1], typ)
            if new in names.attributes:
                p.append(f'time_attributes: {new!r} already exists in the dataset (use it; creating it again adds " 1")')
            names.attributes[new] = {'name': new, 'id': None}

    def need(where, name, kind=None):
        try:
            names.resolve(name, kind)
        except KeyError as e:
            p.append(f'{where}: {e.args[0]}')

    for _pg, it in items(spec):
        w, typ = f'item {it.get("id")!r}', it.get('type')
        texts = [it.get('text')] if typ == 'text' else [r.get('text') for r in it.get('runs') or []] \
            if typ == 'rich_text' else []
        for t in texts:
            for name in tokens(t):
                need(f'{w} dynamic text {{[{name}]}}', name)
        if typ == 'iconic_kpi':
            for m in _as_list(it.get('metrics') or it.get('metric')):
                need(w, m, 'metric')
            if it.get('trend'):
                need(w, it['trend'], 'attribute')
        elif typ == 'kpi_card':
            need(w, it['metric'], 'metric')
            for k in ('trend', 'break_by'):
                if it.get(k):
                    need(w, it[k], 'attribute')
        elif typ == 'chart':
            for z, vals in (it.get('zones') or {}).items():
                for v in _as_list(vals):
                    need(f'{w} zone {z}', v, zone_kind(z))
            if it.get('sort'):
                need(f'{w} sort', it['sort']['metric'], 'metric')
            for m in (it.get('metric_colors') or {}):
                need(f'{w} metric_colors', m, 'metric')
        if typ == 'grid':
            for k, kind in (('rows', 'attribute'), ('columns', 'attribute'), ('metrics', 'metric')):
                for v in _as_list(it.get(k)):
                    need(f'{w} {k}', v, kind)
            for k in ('sort', 'limit'):
                if (it.get(k) or {}).get('metric'):
                    need(f'{w} {k}', it[k]['metric'], 'metric')
            for th in it.get('thresholds') or []:
                if (th.get('when') or {}).get('metric'):
                    need(f'{w} threshold condition', th['when']['metric'], 'metric')
        if typ in ('chart', 'line'):
            for rl in it.get('reference_lines') or []:
                if rl.get('metric'):
                    need(f'{w} reference_lines', rl['metric'], 'metric')
        if typ == 'line':
            for v in _as_list(it.get('x')):
                need(w, v, 'attribute')
            for v in _as_list(it.get('metrics') or it.get('metric')):
                need(w, v, 'metric')
            if it.get('break_by'):
                need(w, it['break_by'], 'attribute')
            for m in (it.get('metric_colors') or {}):
                need(f'{w} metric_colors', m, 'metric')
        elif typ == 'map' and it.get('geo'):
            need(w, it['geo'], 'attribute')
            for k in ('color_by', 'size_by'):
                if it.get(k):
                    need(f'{w} {k}', it[k], 'metric')
            for m in it.get('tooltip') or []:
                need(f'{w} tooltip', m, 'metric')
            a = names.attributes.get(it['geo'].split(':', 1)[-1])
            if a and it.get('data_points', 'bubble') == 'bubble' and not geo_forms(a):
                p.append(f'{w}: {it["geo"]!r} has no Latitude and Longitude forms, so bubbles have nowhere to go '
                         f'(pick an attribute that has them, or data_points "area" with a boundary)')
        elif typ == 'heatmap':
            for a in _as_list(it['grouping']):
                need(w, a, 'attribute')
            for k in ('color_by', 'size_by'):
                if it.get(k):
                    need(f'{w} {k}', it[k], 'metric')
        elif typ == 'sankey':
            for a in _as_list(it['levels']):
                need(w, a, 'attribute')
            need(w, it['metric'], 'metric')
            for m in it.get('tooltip') or []:
                need(f'{w} tooltip', m, 'metric')
        elif typ == 'donut':
            need(w, it['metric'], 'metric')
            need(w, it['slice'], 'attribute')
            for k, kind in (('color_by', 'attribute'), ('target', 'metric'), ('break_by', 'attribute')):
                if it.get(k):
                    need(w, it[k], kind)
    for nf in number_formats(spec):
        for m in nf['metrics']:
            need('number_formats', m, 'metric')
    for i, f in enumerate(spec.get('filters') or []):
        if not isinstance(f, dict):
            continue
        if f.get('attribute'):
            need(f'filter {i + 1}', f['attribute'], 'attribute')
        elif f.get('metric'):
            need(f'filter {i + 1}', f['metric'], 'metric')
    return p


def number_formats(spec):
    """Normalizes "number_formats": either {"<metric>": "<format>"} or [{"metrics": [...], "format": "..."}]."""
    nf = spec.get('number_formats') or []
    if isinstance(nf, dict):
        groups = {}
        for m, f in nf.items():
            groups.setdefault(f, []).append(m)
        return [{'metrics': ms, 'format': f} for f, ms in groups.items()]
    return nf
