"""Small helpers that reproduce JavaScript's string and JSON output exactly.

The editor actions embed JSON and numbers inside strings, so Python must write them the way the JS client (and the
editor) does: no spaces after separators, 50 not 50.0, true not True. The parity tests compare against the JS client.
"""
import base64
import json
import math
import os
import re
from urllib.parse import quote


def js_num(x):
    """String(x) for a JS number: integral floats lose the '.0'."""
    if isinstance(x, bool):
        return 'true' if x else 'false'
    if isinstance(x, float):
        if math.isfinite(x) and x.is_integer() and abs(x) < 1e21:
            return str(int(x))
        return repr(x)
    return str(x)


def js_str(v):
    """String(v) for the values the helpers stringify."""
    if v is None:
        return 'null'
    if isinstance(v, (bool, int, float)):
        return js_num(v)
    return str(v)


def _norm(o):
    if isinstance(o, bool) or o is None:
        return o
    if isinstance(o, float) and math.isfinite(o) and o.is_integer():
        return int(o)
    if isinstance(o, dict):
        return {k: _norm(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_norm(v) for v in o]
    return o


def jdump(o):
    """JSON.stringify(o)."""
    return json.dumps(_norm(o), separators=(',', ':'), ensure_ascii=False)


def bgr(hex_color):
    """'#rrggbb' -> Strategy's BGR integer, as a string (wrap in int() where the JS wraps it in Number())."""
    h = hex_color.replace('#', '', 1)
    if len(h) == 3:
        h = ''.join(c + c for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return str(b * 65536 + g * 256 + r)


def esc_attr(v):
    """The JS helpers' XML attribute escape: & " < > (in that order)."""
    return js_str(v).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')


def parse_float_prefix(s, default):
    """parseFloat(s) || default."""
    m = re.match(r'\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?', str(s or ''))
    v = float(m.group(0)) if m else 0.0
    return v if v else default


def to_fixed_num(x, digits):
    """+x.toFixed(digits)."""
    return float(f'{x:.{digits}f}')


def encode_uri_component(s):
    return quote(s, safe="-_.!~*'()")


def rich_text_value(runs, align=None, header=None, list=None, indent=None):  # noqa: A002 (mirrors the JS option)
    """Rich Text field value: run texts joined by U+2446, then U+2446 U+2440 + base64(encodeURIComponent(Quill Delta))."""
    def block(r):
        return {k: r[k] for k in ('align', 'header', 'list', 'indent') if r.get(k) is not None}

    ops = []
    for r in runs:
        if r.get('text') == '\n':
            a = block(r)
            ops.append({'insert': '\n', 'attributes': a} if a else {'insert': '\n'})
            continue
        a = {'color': r.get('color') or '#35383a', 'size': 'size' + js_num(r.get('size') or 10),
             'font': r.get('font') or 'opensans'}
        for k in ('bold', 'italic', 'underline', 'strike'):
            if r.get(k):
                a[k] = True
        ops.append({'insert': r['text'], 'attributes': a})
    last = block({'align': align, 'header': header, 'list': list, 'indent': indent})
    ops.append({'insert': '\n', 'attributes': last} if last else {'insert': '\n'})
    b64 = base64.b64encode(encode_uri_component(jdump(ops)).encode('ascii')).decode('ascii')
    return '⑆'.join(o['insert'] for o in ops) + '⑆⑀' + b64


def random_key32():
    """32 hex characters, upper case (the editor's GUID-style keys)."""
    return os.urandom(16).hex().upper()


# ---- dynamic dates for date filters (dynDate / datePreset in the JS client) ----
DYN_TYPE = {'day': 3, 'week': 4, 'month': 5, 'quarter': 14, 'year': 6}


def _js_date(y, m0, d):
    """new Date(y, m0, d) as a datetime.date: months and days past the ends roll over, as in JS (d 0 = last day before)."""
    import datetime
    y, m0 = y + m0 // 12, m0 % 12
    return datetime.date(y, m0 + 1, 1) + datetime.timedelta(days=d - 1)


def dyn_date(type='day', days=0, months=0, month=0, day=0, week=0, weekday=0, today=None):  # noqa: A002
    """The editor's dynamic date string 'isDyn::<type>::<days>::<months>::<month>::<day>::<week>::<weekday>::<shown>::0::0::0'."""
    import datetime
    t = today or datetime.date.today()
    if type == 'day':
        d = t + datetime.timedelta(days=days)
    elif type == 'week':
        x = t + datetime.timedelta(days=days)
        d = x + datetime.timedelta(days=weekday - (x.weekday() + 1) % 7)   # JS getDay(): Sunday 0
    else:
        p = _js_date(t.year, t.month - 1 + months, 1)
        if type == 'month':
            d = _js_date(p.year, p.month, 0) if day < 0 else _js_date(p.year, p.month - 1, day or 1)
        elif type == 'quarter':
            q = (p.month - 1) - (p.month - 1) % 3
            d = _js_date(p.year, q + 3, 0) if day < 0 else _js_date(p.year, q, day or 1)
        else:
            d = _js_date(p.year, (month or 1) - 1, day or 1)
    shown = f'{d.month}/{d.day}/{d.year}'
    return '::'.join(str(v) for v in ['isDyn', DYN_TYPE[type], days, months, month, day, week, weekday, shown, 0, 0, 0])


def date_preset(spec, today=None):
    """'today', 'yesterday', 'mtd', 'qtd', 'ytd', 'last|next N day|week|month|quarter|year(s)' -> {'fn', 'value'}."""
    s = str(spec).strip().lower()

    def D(**o):
        return dyn_date(today=today, **o)

    def between(a, b):
        return {'fn': 17, 'value': D(**a) + '\u001e' + D(**b)}
    now = {'type': 'day'}
    if s == 'today':
        return between(now, now)
    if s == 'yesterday':
        return between({'type': 'day', 'days': -1}, {'type': 'day', 'days': -1})
    if s == 'mtd':
        return between({'type': 'month', 'day': 1}, now)
    if s == 'qtd':
        return between({'type': 'quarter', 'day': 1}, now)
    if s == 'ytd':
        return between({'type': 'year', 'month': 1, 'day': 1}, now)
    m = re.match(r'^(last|next)\s+(\d+)\s+(day|week|month|quarter|year)s?$', s)
    if not m:
        raise ValueError('Unknown date preset: ' + str(spec))
    n, last, unit = int(m.group(2)), m.group(1) == 'last', m.group(3)
    if unit == 'day':
        return (between({'type': 'day', 'days': -n}, {'type': 'day', 'days': -1}) if last
                else between({'type': 'day', 'days': 1}, {'type': 'day', 'days': n}))
    if unit == 'week':
        return (between({'type': 'week', 'days': -7 * n}, {'type': 'week', 'days': -7, 'weekday': 6}) if last
                else between({'type': 'week', 'days': 7}, {'type': 'week', 'days': 7 * n, 'weekday': 6}))
    k = {'month': 1, 'quarter': 3, 'year': 12}[unit]
    first = {'month': 1, 'day': 1} if unit == 'year' else {'day': 1}
    end = {'month': 12, 'day': 31} if unit == 'year' else {'day': -1}
    return (between({'type': unit, 'months': -k * n, **first}, {'type': unit, 'months': -k, **end}) if last
            else between({'type': unit, 'months': k, **first}, {'type': unit, 'months': k * n, **end}))
