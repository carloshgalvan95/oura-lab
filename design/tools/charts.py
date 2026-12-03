"""Oura Lab chart language as plain SVG. Hand-built (no chart library) so the same geometry
can be ported 1:1 to Compose Canvas (drawPath, drawLine, drawCircle, clipRect).

Each function takes a theme palette dict p (see tools/palette.py) and returns an <svg> string.
Rules encoded here are documented in DESIGN.md, section "Chart language".
"""
import itertools, math

SANS = "'Schibsted Grotesk', 'Helvetica Neue', Roboto, sans-serif"
SERIF = "'Shippori Mincho', 'Noto Serif', serif"
_uid = itertools.count(1)
# Chart text sizes follow the size class (micro and label roles): set by the caller before drawing.
SIZES = {11: 11, 13: 13}

def set_class(cls):
    SIZES[11], SIZES[13] = {"compact": (11, 13), "medium": (12, 14), "expanded": (13, 15)}[cls]

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def text(x, y, s, p, size=11, weight=500, fill="ink-3", anchor="start", italic=False, family=SANS, tnum=True, extra=""):
    col = p.get(fill, fill)
    size = SIZES.get(size, size)
    tnum = tnum and weight < 600  # semibold direct value labels are static: proportional figures, no gaps
    st = f"font-family:{family};font-size:{size}px;font-weight:{weight};" + ("font-style:italic;" if italic else "") + ("font-feature-settings:'tnum';" if tnum else "")
    return f'<text x="{x:.1f}" y="{y:.1f}" fill="{col}" text-anchor="{anchor}" style="{st}" {extra}>{esc(s)}</text>'

def smooth_path(pts):
    """Catmull-Rom to cubic Bezier, the same math works with Path.cubicTo in Compose."""
    if len(pts) < 2:
        return ""
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d

def scale(v, d0, d1, r0, r1):
    return r0 + (v - d0) / (d1 - d0) * (r1 - r0) if d1 != d0 else (r0 + r1) / 2

def svg_open(w, h, label):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'

def today_stone(x, y, p, r=4.5, halo="tile"):
    """Today is an ink stone (9dp) with a 2dp paper halo, so it sits on the line like a stone on gravel."""
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 2}" fill="{p[halo]}"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{p["ink"]}"/>'

def hatch_def(p, color="moss", opacity=0.55, uid=None):
    uid = uid or f"h{next(_uid)}"
    return uid, (f'<defs><pattern id="{uid}" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                 f'<line x1="0" y1="0" x2="0" y2="4" stroke="{p[color]}" stroke-width="1" opacity="{opacity}"/></pattern></defs>')

# ---------------------------------------------------------------- sparkline
def sparkline(w, h, vals, p, band=None, label="tendencia"):
    pad_t, pad_b, pad_l, pad_r = 6, 6, 2, 8
    lo, hi = min(vals), max(vals)
    if band:
        lo, hi = min(lo, band[0]), max(hi, band[1])
    span = (hi - lo) or 1
    lo, hi = lo - span * 0.1, hi + span * 0.1
    xs = [scale(i, 0, len(vals) - 1, pad_l, w - pad_r) for i in range(len(vals))]
    ys = [scale(v, lo, hi, h - pad_b, pad_t) for v in vals]
    out = [svg_open(w, h, label)]
    if band:
        y0, y1 = scale(band[1], lo, hi, h - pad_b, pad_t), scale(band[0], lo, hi, h - pad_b, pad_t)
        out.append(f'<rect x="{pad_l}" y="{y0:.1f}" width="{w - pad_l - pad_r:.1f}" height="{y1 - y0:.1f}" fill="{p["ink"]}" opacity="0.06"/>')
    out.append(f'<path d="{smooth_path(list(zip(xs, ys)))}" fill="none" stroke="{p["moss"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>')
    out.append(today_stone(xs[-1], ys[-1], p, r=3.5))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- hero line with hold band
def line_band(w, h, raw, smooth, labels, p, band=(-0.5, 0.75), band_label="tu base", value_label=None, early=False, ticks=3):
    pad_t, pad_b, pad_l, pad_r = 14, 24, 4, 52
    lo = min(min(raw), band[0]) - 0.15
    hi = max(max(raw), band[1]) + 0.15
    n = len(raw)
    X = lambda i: scale(i, 0, n - 1, pad_l + 4, w - pad_r)
    Y = lambda v: scale(v, lo, hi, h - pad_b, pad_t)
    out = [svg_open(w, h, "índice con banda de tu base")]
    by0, by1 = Y(band[1]), Y(band[0])
    out.append(f'<rect x="{pad_l}" y="{by0:.1f}" width="{w - pad_l - pad_r + 6:.1f}" height="{by1 - by0:.1f}" fill="{p["ink"]}" opacity="{0.05 if p["ground"].startswith("#E") else 0.07}"/>')
    for yy in (by0, by1):
        out.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r + 6:.1f}" y2="{yy:.1f}" stroke="{p["stone"]}" stroke-width="1" stroke-dasharray="1 3" opacity="0.8"/>')
    out.append(text(w - pad_r + 12, (by0 + by1) / 2 + 4, band_label, p, size=11, fill="ink-3", tnum=False))
    for i, v in enumerate(raw):
        out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="2" fill="{p["ink-3"]}" opacity="0.55"/>')
    pts = [(X(i), Y(v)) for i, v in enumerate(smooth)]
    dash = ' stroke-dasharray="4 4"' if early else ""
    out.append(f'<path d="{smooth_path(pts)}" fill="none" stroke="{p["moss"]}" stroke-width="{2.5 if w > 260 else 2}" stroke-linecap="round" stroke-linejoin="round"{dash}/>')
    out.append(today_stone(*pts[-1], p))
    if value_label:
        out.append(text(pts[-1][0] + 12, pts[-1][1] + 4, value_label, p, size=13, weight=600, fill="ink"))
    for i in tick_idx(n, ticks)[:-1]:
        out.append(text(X(i), h - 6, labels[i], p, size=11, anchor="start" if i == 0 else "middle", tnum=False))
    out.append(text(X(n - 1), h - 6, "hoy", p, size=11, anchor="middle", fill="ink", weight=600, tnum=False))
    out.append("</svg>")
    return "".join(out)

def tick_idx(n, ticks):
    """Evenly spaced tick indices including first and last; ticks = 2 on 1x1, 3 on 2x1, up to 7 in a detail pane."""
    ticks = max(2, min(ticks, n))
    return sorted({round(i * (n - 1) / (ticks - 1)) for i in range(ticks)})

# ---------------------------------------------------------------- diverging bars
def bars(w, h, vals, labels, weekend, p, unit="h", last_label=None):
    pad_t, pad_b, pad_l, pad_r = 14, 22, 2, 46
    m = max(abs(v) for v in vals) * 1.1
    n = len(vals)
    slot = (w - pad_l - pad_r) / n
    bw = max(3.0, slot * 0.56)
    Y = lambda v: scale(v, -m, m, h - pad_b, pad_t)
    uid, hdef = hatch_def(p, color="ink-3", opacity=0.6)
    out = [svg_open(w, h, "barras divergentes alrededor de cero"), hdef]
    y0 = Y(0)
    for i, v in enumerate(vals):
        x = pad_l + slot * i + (slot - bw) / 2
        y1 = Y(v)
        top, hgt = min(y0, y1), max(abs(y1 - y0), 1.0)
        col = p["moss"] if v >= -0.05 else p["clay"]
        out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{hgt:.1f}" rx="1" fill="{col}"/>')
        if weekend[i]:
            out.append(f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{hgt:.1f}" rx="1" fill="url(#{uid})"/>')
    out.append(f'<line x1="{pad_l}" y1="{y0:.1f}" x2="{w - pad_r + 4:.1f}" y2="{y0:.1f}" stroke="{p["stone"]}" stroke-width="1"/>')
    out.append(text(w - pad_r + 10, y0 + 4, "meta", p, size=11, tnum=False))
    xl = pad_l + slot * (n - 1) + slot / 2
    if last_label:
        out.append(text(xl, Y(vals[-1]) + (-6 if vals[-1] >= 0 else 14), last_label, p, size=11, weight=600, fill="ink", anchor="middle"))
    for i in (0, n - 1):
        out.append(text(pad_l + slot * i + slot / 2, h - 6, labels[i] if i == 0 else "hoy", p, size=11, anchor="middle", fill="ink-3" if i == 0 else "ink", weight=500 if i == 0 else 600, tnum=False))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- range / dot plot with interval (contrast rows)
def range_rows(w, h, rows, p, early=True, lo=-1.5, hi=1.5):
    pad_l, pad_r, pad_t, pad_b = 74, 52, 8, 26
    rh = (h - pad_t - pad_b) / len(rows)
    X = lambda v: scale(max(lo, min(hi, v)), lo, hi, pad_l, w - pad_r)
    uid, hdef = hatch_def(p, opacity=0.4)
    out = [svg_open(w, h, "estimaciones con intervalo"), hdef]
    out.append(f'<line x1="{X(0):.1f}" y1="{pad_t}" x2="{X(0):.1f}" y2="{h - pad_b + 4:.1f}" stroke="{p["stone"]}" stroke-width="1"/>')
    for i, (label, g, cl, ch, nw, nwo) in enumerate(rows):
        cy = pad_t + rh * i + rh / 2
        thin = nw < 5 or nwo < 5
        out.append(text(0, cy + 4, label, p, size=13, weight=500, fill="ink-2", tnum=False))
        if early:
            out.append(f'<rect x="{X(cl):.1f}" y="{cy - 7:.1f}" width="{X(ch) - X(cl):.1f}" height="14" rx="2" fill="url(#{uid})"/>')
        dash = ' stroke-dasharray="3 3"' if thin else ""
        out.append(f'<line x1="{X(cl):.1f}" y1="{cy:.1f}" x2="{X(ch):.1f}" y2="{cy:.1f}" stroke="{p["ink"]}" stroke-width="1.5" stroke-linecap="round"{dash}/>')
        if thin:
            out.append(f'<circle cx="{X(g):.1f}" cy="{cy:.1f}" r="3.5" fill="{p["tile"]}" stroke="{p["ink"]}" stroke-width="1.5"/>')
        else:
            out.append(f'<circle cx="{X(g):.1f}" cy="{cy:.1f}" r="4" fill="{p["ink"]}"/>')
        out.append(text(w - pad_r + 10, cy + 4, f"n {nw}·{nwo}", p, size=11))
    out.append(text(pad_l, h - 6, "menos", p, size=11, tnum=False))
    out.append(text(w - pad_r, h - 6, "más", p, size=11, anchor="end", tnum=False))
    out.append(text(X(0), h - 6, "0", p, size=11, anchor="middle"))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- nightly estimate with interval over time
def dot_interval_series(w, h, est, lo, hi, p, labels, ref=None, ref_label=None, ticks=3):
    pad_t, pad_b, pad_l, pad_r = 14, 24, 6, 56
    n = len(est)
    ymin, ymax = min(lo) - 0.8, max(hi) + 0.8
    X = lambda i: scale(i, 0, n - 1, pad_l + 4, w - pad_r)
    Y = lambda v: scale(v, ymin, ymax, h - pad_b, pad_t)
    out = [svg_open(w, h, "estimación por noche con intervalo")]
    if ref is not None:
        out.append(f'<line x1="{pad_l}" y1="{Y(ref):.1f}" x2="{w - pad_r + 6:.1f}" y2="{Y(ref):.1f}" stroke="{p["stone"]}" stroke-width="1" stroke-dasharray="2 3"/>')
        out.append(text(w - pad_r + 12, Y(ref) + 4, ref_label, p, size=11))
    for i in range(n):
        out.append(f'<line x1="{X(i):.1f}" y1="{Y(lo[i]):.1f}" x2="{X(i):.1f}" y2="{Y(hi[i]):.1f}" stroke="{p["ink"]}" stroke-width="1" opacity="0.28" stroke-linecap="round"/>')
    for i in range(n - 1):
        out.append(f'<circle cx="{X(i):.1f}" cy="{Y(est[i]):.1f}" r="2.4" fill="{p["ink"]}"/>')
    # 7-night rolling mean as the primary line
    roll = [sum(est[max(0, i - 6):i + 1]) / len(est[max(0, i - 6):i + 1]) for i in range(n)]
    out.append(f'<path d="{smooth_path([(X(i), Y(v)) for i, v in enumerate(roll)])}" fill="none" stroke="{p["moss"]}" stroke-width="2.5" stroke-linecap="round"/>')
    out.append(today_stone(X(n - 1), Y(est[-1]), p))
    out.append(text(X(n - 1) + 12, Y(est[-1]) + 4, f"{est[-1]:.0f}", p, size=13, weight=600, fill="ink"))
    for i in tick_idx(n, ticks)[:-1]:
        out.append(text(X(i), h - 6, labels[i], p, size=11, anchor="start" if i == 0 else "middle", tnum=False))
    out.append(text(X(n - 1), h - 6, "hoy", p, size=11, anchor="middle", fill="ink", weight=600, tnum=False))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- stacked sleep stages
STAGES = [("deep", "profundo", "ink"), ("light", "ligero", "stone"), ("rem", "REM", "sand"), ("awake", "despierto", "tile")]

def sleep_stacked(w, h, nights, labels, p):
    pad_t, pad_b, pad_l, pad_r = 18, 22, 2, 70
    n = len(nights)
    tot_max = max(sum(x) for x in nights) * 1.05
    slot = (w - pad_l - pad_r) / n
    bw = slot * 0.5
    Y = lambda v: scale(v, 0, tot_max, h - pad_b, pad_t)
    out = [svg_open(w, h, "etapas de sueño apiladas por noche")]
    pending = []
    for i, night in enumerate(nights):
        x = pad_l + slot * i + (slot - bw) / 2
        acc = 0.0
        for (key, name, col), v in zip(STAGES, night):
            y_top, y_bot = Y(acc + v), Y(acc)
            hh = max(y_bot - y_top - 1.5, 0.8)  # 1.5 px of ground between stages: ma inside the bar
            stroke = f' stroke="{p["stone"]}" stroke-width="1"' if key == "awake" else ""
            out.append(f'<rect x="{x:.1f}" y="{y_top + 1.5:.1f}" width="{bw:.1f}" height="{hh:.1f}" rx="1" fill="{p[col]}"{stroke}/>')
            if i == n - 1:
                pending.append([(y_top + y_bot) / 2 + 4, name, x + bw + 10])
            acc += v
    pending.sort(key=lambda r: -r[0])  # bottom first
    for k in range(1, len(pending)):
        if pending[k - 1][0] - pending[k][0] < 13:
            pending[k][0] = pending[k - 1][0] - 13
    for yy, name, xx in pending:
        out.append(text(xx, yy, name, p, size=11, fill="ink-2", tnum=False))
    out.append(f'<line x1="{pad_l}" y1="{Y(0):.1f}" x2="{w - pad_r + 4:.1f}" y2="{Y(0):.1f}" stroke="{p["hairline"]}" stroke-width="1"/>')
    if n > 1:
        out.append(text(pad_l + slot / 2, h - 6, labels[0], p, size=11, anchor="middle", tnum=False))
    out.append(text(pad_l + slot * (n - 1) + slot / 2, h - 6, "anoche", p, size=11, anchor="middle", fill="ink", weight=600, tnum=False))
    out.append("</svg>")
    return "".join(out)

def sleep_strip(w, h, night, p):
    """One night as a horizontal stacked strip with direct labels under each stage."""
    total = sum(night)
    out = [svg_open(w, h, "etapas de la última noche")]
    x = 0.0
    bar_h = 14
    for (key, name, col), v in zip(STAGES, night):
        ww = v / total * w
        stroke = f' stroke="{p["stone"]}" stroke-width="1"' if key == "awake" else ""
        out.append(f'<rect x="{x + 1:.1f}" y="2" width="{max(ww - 2, 1):.1f}" height="{bar_h}" rx="1.5" fill="{p[col]}"{stroke}/>')
        hrs = f"{int(v)} h {round((v % 1) * 60):02d}" if v >= 1 else f"{round(v * 60)} min"
        if ww > 46:
            out.append(text(x + 1, bar_h + 18, name, p, size=11, fill="ink-2", tnum=False))
            out.append(text(x + 1, bar_h + 32, hrs, p, size=11, weight=600, fill="ink"))
        x += ww
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- heart rate 48 h
def hr48(w, h, t, bpm, windows, p, rest_ref=55):
    pad_t, pad_b, pad_l, pad_r = 20, 40, 2, 52
    T = t[-1]
    ymin, ymax = min(bpm) - 4, max(bpm) + 4
    X = lambda m: scale(m, 0, T, pad_l, w - pad_r)
    Y = lambda v: scale(v, ymin, ymax, h - pad_b, pad_t)
    out = [svg_open(w, h, "frecuencia cardiaca, 48 horas")]
    for (a, b) in windows:
        out.append(f'<rect x="{X(a):.1f}" y="{pad_t - 12}" width="{X(b) - X(a):.1f}" height="{h - pad_b - pad_t + 12:.1f}" fill="{p["sunken"]}" opacity="0.9"/>')
        out.append(text(X(a) + 6, pad_t - 2, "noche", p, size=11, fill="ink-3", tnum=False))
    out.append(f'<line x1="{pad_l}" y1="{Y(rest_ref):.1f}" x2="{w - pad_r + 6:.1f}" y2="{Y(rest_ref):.1f}" stroke="{p["stone"]}" stroke-width="1" stroke-dasharray="2 3"/>')
    out.append(text(w - pad_r + 12, Y(rest_ref) + 4, f"base {rest_ref}", p, size=11))
    pts = [(X(m), Y(v)) for m, v in zip(t, bpm)]
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    out.append(f'<path d="{d}" fill="none" stroke="{p["ink-2"]}" stroke-width="1.25" stroke-linejoin="round"/>')
    for (a, b) in windows:
        idx = [i for i, m in enumerate(t) if a <= m <= b]
        j = min(idx, key=lambda i: bpm[i])
        out.append(f'<circle cx="{X(t[j]):.1f}" cy="{Y(bpm[j]):.1f}" r="3" fill="{p["ink"]}"/>')
        out.append(text(X(t[j]), Y(bpm[j]) + 16, f"mín {bpm[j]:.0f}", p, size=11, weight=600, fill="ink", anchor="middle"))
    out.append(today_stone(*pts[-1], p, r=3.5, halo="tile"))
    out.append(text(X(T), h - 6, "ahora", p, size=11, weight=600, fill="ink", anchor="end", tnum=False))
    for m, lab in ((0, "ayer 08 h"), (T / 2, "hoy 08 h")):
        out.append(text(X(m), h - 6, lab, p, size=11, anchor="start" if m == 0 else "middle", tnum=False))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- n as dots (frequency framing, no table)
def n_dots(n, target, p, r=2.0, gap=8.0, label=True):
    k = max(n, target)
    w = int(gap * k + (90 if label else 4))
    out = [svg_open(w, 14, f"{n} de {target} noches")]
    for i in range(k):
        cx = 4 + i * gap
        if i < n:
            out.append(f'<circle cx="{cx:.1f}" cy="7" r="{r}" fill="{p["ink-2"]}"/>')
        else:
            out.append(f'<circle cx="{cx:.1f}" cy="7" r="{r - 0.25}" fill="none" stroke="{p["stone"]}" stroke-width="1"/>')
    if label:
        out.append(text(4 + k * gap + 4, 11, f"{n} de {target}", p, size=11, weight=600, fill="ink-2"))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- early signal line with ma fade
def early_line(w, h, vals, p, labels, target=14, unit="min"):
    pad_t, pad_b, pad_l, pad_r = 14, 24, 6, 50
    n = len(vals)
    lo, hi = min(vals) - 6, max(vals) + 6
    X = lambda i: scale(i, 0, target - 1, pad_l + 4, w - pad_r)
    Y = lambda v: scale(v, lo, hi, h - pad_b, pad_t)
    uid = f"g{next(_uid)}"
    hid, hdef = hatch_def(p, opacity=0.28)
    out = [svg_open(w, h, "señal temprana con datos parciales"), hdef]
    out.append(f'<defs><linearGradient id="{uid}" x1="0" x2="1" y1="0" y2="0">'
               f'<stop offset="0" stop-color="{p["moss"]}" stop-opacity="0.25"/><stop offset="1" stop-color="{p["moss"]}" stop-opacity="0.85"/></linearGradient>'
               f'<linearGradient id="{uid}f" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{p["moss"]}" stop-opacity="0.7"/>'
               f'<stop offset="1" stop-color="{p["moss"]}" stop-opacity="0"/></linearGradient></defs>')
    # rough interval around a simple fit, hatched: wide because n is small
    m = sum(vals) / n
    slope = (vals[-1] - vals[0]) / (n - 1)
    fit = [vals[0] + slope * i for i in range(n)]
    halfw = [9 - 4 * i / (n - 1) for i in range(n)]
    up = [(X(i), Y(fit[i] + halfw[i])) for i in range(n)]
    dn = [(X(i), Y(fit[i] - halfw[i])) for i in range(n)][::-1]
    out.append(f'<path d="M{" L".join(f"{x:.1f} {y:.1f}" for x, y in up + dn)} Z" fill="url(#{hid})"/>')
    # future: dashed projection fading to nothing (ma)
    fx0, fy0 = X(n - 1), Y(fit[-1])
    fx1, fy1 = X(target - 1), Y(fit[-1] + slope * (target - n))
    out.append(f'<line x1="{fx0:.1f}" y1="{fy0:.1f}" x2="{fx1:.1f}" y2="{fy1:.1f}" stroke="url(#{uid}f)" stroke-width="1.5" stroke-dasharray="4 4"/>')
    pts = [(X(i), Y(v)) for i, v in enumerate(vals)]
    out.append(f'<path d="{smooth_path(pts)}" fill="none" stroke="url(#{uid})" stroke-width="2" stroke-linecap="round" stroke-dasharray="6 4"/>')
    for i, (x, y) in enumerate(pts):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="{p["ink"]}" opacity="{0.3 + 0.7 * i / (n - 1):.2f}"/>')
    out.append(today_stone(*pts[-1], p))
    out.append(text(pts[-1][0] + 10, pts[-1][1] - 8, f"{vals[-1]:.0f} {unit}", p, size=13, weight=600, fill="ink"))
    out.append(text(X(0), h - 6, labels[0], p, size=11, tnum=False))
    out.append(text(X(n - 1), h - 6, "hoy", p, size=11, anchor="middle", fill="ink", weight=600, tnum=False))
    out.append(text(X(target - 1), h - 6, f"noche {target}", p, size=11, anchor="end", tnum=False))
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- empty / calibrating
def raked_empty(w, h, p, lines=4, stone=True):
    """Quiet day: raked sand around one stone, off-center (no empty axes)."""
    out = [svg_open(w, h, "sin datos")]
    cx, cy = w * 0.68, h * 0.55
    for i in range(lines):
        y = h * (i + 1) / (lines + 1)
        if stone:
            d = abs(y - cy)
            lift = max(0.0, 1 - d / (h * 0.6)) * 6
            pts = [(x, y - (lift if y < cy else -lift) * math.exp(-((x - cx) ** 2) / (2 * (w * 0.12) ** 2))) for x in range(0, int(w) + 1, 6)]
            out.append(f'<path d="{smooth_path(pts)}" fill="none" stroke="{p["stone"]}" stroke-width="1" opacity="0.55"/>')
        else:
            out.append(f'<line x1="0" y1="{y:.1f}" x2="{w}" y2="{y:.1f}" stroke="{p["stone"]}" stroke-width="1" opacity="0.55"/>')
    if stone:
        out.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="9" ry="6.5" fill="{p["stone"]}"/>')
    out.append("</svg>")
    return "".join(out)

# ---------------------------------------------------------------- lag map (block type heatmap, id lagmap)
# Every number below is read from tokens/design-tokens.json by name, so a missing token fails loudly
# (KeyError) instead of drawing an invented value. DESIGN.md 9.2, row "Lag map".
import json as _json, os as _os

_TOKENS = None

def _tokens():
    global _TOKENS
    if _TOKENS is None:
        here = _os.path.dirname(_os.path.abspath(__file__))
        with open(_os.path.join(here, "..", "tokens", "design-tokens.json")) as f:
            _TOKENS = _json.load(f)
    return _TOKENS

def tok(path):
    """Token value by dotted path. Dimensions return dp as a float; aliases are resolved."""
    node = _tokens()
    for k in path.split("."):
        node = node[k]
    v = node["$value"]
    if isinstance(v, str) and v.startswith("{"):
        return tok(v[1:-1])
    if isinstance(v, dict) and "unit" in v and "value" in v:
        return float(v["value"])
    return v

def tok_color(p, name):
    """(hex, alpha) of color.<theme>.<name>; the theme is the one whose ground matches p."""
    theme = "dark" if p["ground"].lower() == tok("color.dark.ground")["hex"].lower() else "light"
    v = tok(f"color.{theme}.{name}")
    return v["hex"], v.get("alpha", 1.0)

# Short display names. Neutral metric names only; unknown ids fall back to the id itself.
LAG_PREDICTOR_LABELS = {"steps": "Steps", "active_min": "Active time", "sed_min": "Sedentary",
                        "stress_high_min": "Stress", "recovery_high_min": "Recovery", "stress_bal": "Balance",
                        "nap_h": "Naps", "bed_min": "Bedtime", "fatigue_index": "Fatigue"}
LAG_OUTCOME_LABELS = {"hrv": "HRV", "rhr_min": "Rest HR", "temp": "Temp", "readiness": "Readiness",
                      "lat_min": "Latency", "night_h": "Sleep", "stress_high_min": "Stress"}
LAG_WORDS = {0: "same day", 1: "next day", 2: "2 days later"}
LAG_MIN_N = 5  # below this n a mark is hollow and dotted (DESIGN.md 9.1)

def _lab(key, table):
    return table.get(key, key.replace("_", " ").capitalize())

def fit_label(s, avail, size):
    """Deterministic truncation: Schibsted micro averages 0.56 em per glyph; cut and add an ellipsis."""
    cap = max(1, int(avail // (0.56 * size)))
    return s if len(s) <= cap else s[:max(1, cap - 1)].rstrip() + "\u2026"

def lag_rank_key(c):
    """Order used everywhere cells must be dropped. Only strength and n; never p or q.
    1 defined rho first, 2 n >= 5 first, 3 larger |rho| (2 decimals), 4 larger n, 5 shorter lag,
    6 predictor id, 7 outcome id (alphabetical, so the order is total and stable)."""
    rho = c.get("rho")
    return (rho is None, c["n"] < LAG_MIN_N, -round(abs(rho), 2) if rho is not None else 0.0,
            -c["n"], c["lag"], c["predictor"], c["outcome"])

def lag_pairs(cells, k):
    """Top k predictor and outcome pairs, ranked by their best cell."""
    seen, out = set(), []
    for c in sorted(cells, key=lag_rank_key):
        pair = (c["predictor"], c["outcome"])
        if pair not in seen:
            seen.add(pair); out.append(pair)
        if len(out) == k:
            break
    return out

def _hatch(p, uid):
    col, a = tok_color(p, "data.early-hatch")
    g, sw = tok("stroke.hatch-gap"), tok("stroke.hatch-width")
    return (f'<defs><pattern id="{uid}" width="{g}" height="{g}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<line x1="0" y1="0" x2="0" y2="{g}" stroke="{col}" stroke-width="{sw}" opacity="{a}"/></pattern></defs>')

def lag_mark(cx, cy, rho, n, p, inner):
    """One stone. Area follows |rho|. Positive: round pebble in moss. Negative: flat stone lying down in clay,
    same area (rx = r * sqrt 2, ry = r / sqrt 2). n below 5: hollow, dotted outline, size floor space.s."""
    if rho is None:
        return ""
    r_max = inner / (2 * math.sqrt(2))  # the flat stone at |rho| = 1 just fits the well
    r = max(tok("stroke.pebble") / 2, r_max * math.sqrt(min(abs(rho), 1.0)))
    pos = rho >= 0
    col = (tok_color(p, "moss") if pos else tok_color(p, "clay"))[0]
    halo = tok_color(p, "tile")[0]
    hw = tok("stroke.point-halo")
    if n < LAG_MIN_N:
        r = max(r, tok("space.s") / 2)
    rx, ry = (r, r) if pos else (r * math.sqrt(2), r / math.sqrt(2))
    if n < LAG_MIN_N:
        sw = tok("stroke.data-secondary")
        dash = f'{tok("stroke.ref-dash-on")} {tok("stroke.ref-dash-off")}'
        return (f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{halo}" stroke="{col}" '
                f'stroke-width="{sw}" stroke-dasharray="{dash}" stroke-linecap="round"/>')
    return (f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx + hw:.1f}" ry="{ry + hw:.1f}" fill="{halo}"/>'
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{col}"/>')

def lag_well(x, y, s, c, p, hid, show_n=False):
    """A sunken well (radius.xs) holding one stone; hatched when the cell is early."""
    rad = tok("radius.xs")
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" rx="{rad}" fill="{tok_color(p, "sunken")[0]}"/>']
    if c is None:
        return "".join(out)
    if c.get("early") and c.get("rho") is not None:  # no hatch under the n text of an empty well
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" rx="{rad}" fill="url(#{hid})"/>')
    if c.get("rho") is None:
        if show_n:
            out.append(text(x + s / 2, y + s / 2 + 4, f'n {c["n"]}', p, size=11, anchor="middle"))
        return "".join(out)
    out.append(lag_mark(x + s / 2, y + s / 2, c["rho"], c["n"], p, s - 2 * tok("space.2xs")))
    return "".join(out)

def lag_chip(x, y, p, label="early signal"):
    """The early-signal chip, drawn in SVG: ochre hairline edge, radius.xs, hatch swatch space.s."""
    size = SIZES[11]
    cls = {11: "compact", 12: "medium", 13: "expanded"}[size]
    node = _tokens()["typography"][cls]["micro"]
    h = node["$extensions"]["com.ouralab.type"]["lineHeightPx"] + 2 * tok("space.2xs")
    w = tok("space.s") * 2 + tok("space.xs") + len(label) * 0.56 * size + tok("space.s")
    uid = f"h{next(_uid)}"
    return (_hatch(p, uid) +
            f'<rect x="{x + 0.5:.1f}" y="{y + 0.5:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{tok("radius.xs")}" fill="none" '
            f'stroke="{tok_color(p, "ochre")[0]}" stroke-width="{tok("stroke.hairline")}"/>'
            f'<rect x="{x + tok("space.s"):.1f}" y="{y + h / 2 - tok("space.s") / 2 + 0.5:.1f}" width="{tok("space.s")}" height="{tok("space.s")}" fill="url(#{uid})"/>'
            + text(x + 2 * tok("space.s") + tok("space.xs"), y + h / 2 + size * 0.36 + 0.5, label, p, size=11, weight=600, fill="ink-2", tnum=False)), w, h

def lag_key(x, y, p, strength=True):
    """Sign key (shape and color together) and an optional strength key, as direct text, no legend box."""
    out = [lag_mark(x + 5, y - 4, 0.6, 99, p, 12), text(x + 14, y, "together", p, size=11, fill="ink-2", tnum=False)]
    x2 = x + 14 + 8 * 0.56 * SIZES[11] + 12
    out += [lag_mark(x2 + 7, y - 4, -0.6, 99, p, 12), text(x2 + 17, y, "opposite", p, size=11, fill="ink-2", tnum=False)]
    if strength:
        x3 = x2 + 17 + 8 * 0.56 * SIZES[11] + 14
        for i, v in enumerate((0.15, 0.45, 0.9)):
            out.append(lag_mark(x3 + 4 + i * 12, y - 4, v, 99, p, 12))
        out.append(text(x3 + 40, y, "stronger", p, size=11, fill="ink-2", tnum=False))
    return "".join(out)

def lagmap_1x1(w, h, cells, n, p, target=14):
    """1x1 body (about 130 x 71 dp): the 3 strongest pairs as wells (space.2xl, gap space.xs), the first one
    labelled directly, then hatch swatch and n pebbles. No chip, no key (DESIGN.md 9.1)."""
    s, g = tok("space.2xl"), tok("space.xs")
    hid = f"h{next(_uid)}"
    out = [svg_open(w, h, "lags"), _hatch(p, hid)]
    pairs = lag_pairs(cells, 3)
    best = {}
    for c in sorted(cells, key=lag_rank_key):
        best.setdefault((c["predictor"], c["outcome"]), c)
    for i, pair in enumerate(pairs):
        out.append(lag_well(i * (s + g), 0, s, best[pair], p, hid))
    if pairs:
        c = best[pairs[0]]
        lab = f'{_lab(c["predictor"], LAG_PREDICTOR_LABELS)} \u00b7 {_lab(c["outcome"], LAG_OUTCOME_LABELS)}'
        out.append(text(0, s + 13, fit_label(lab, w, SIZES[11]), p, size=11, weight=600, fill="ink", tnum=False))
        out.append(text(0, s + 26, LAG_WORDS.get(c["lag"], f'{c["lag"]} days later'), p, size=11, fill="ink-3", tnum=False))
    # bottom row: hatch swatch then n pebbles, as in the latency 1x1
    yb = h - 6
    sw = tok("space.s") + tok("space.xs")
    out.append(f'<rect x="0.5" y="{yb - sw / 2:.1f}" width="{sw - 1}" height="{sw - 1}" rx="2" fill="url(#{hid})" '
               f'stroke="{tok_color(p, "ochre")[0]}" stroke-width="{tok("stroke.hairline")}"/>')
    r = tok("stroke.pebble") / 2
    gap = min(6.5, (w - sw - 8) / max(n, target))
    for i in range(max(n, target)):
        cx = sw + 6 + r + i * gap
        if i < n:
            out.append(f'<circle cx="{cx:.1f}" cy="{yb:.1f}" r="{r * 0.8:.1f}" fill="{tok_color(p, "ink-2")[0]}"/>')
        else:
            out.append(f'<circle cx="{cx:.1f}" cy="{yb:.1f}" r="{r * 0.7:.1f}" fill="none" stroke="{tok_color(p, "stone")[0]}" stroke-width="{tok("stroke.hairline")}"/>')
    out.append("</svg>")
    return "".join(out)

def lagmap_strip(w, h, cells, p, rows, well, gap, side=None, key=True, chip=False, lags=(0, 1, 2)):
    """Lag strip: one row per pair (ranked), one column per lag. 2x1, 2x2 and full width on compact.
    side = width of a right panel for the sign key (2x1); otherwise the key goes under the grid.
    The early-signal chip belongs to the tile header (lag_chip); chip=True also draws it under the grid."""
    hid = f"h{next(_uid)}"
    out = [svg_open(w, h, "lags"), _hatch(p, hid)]
    pairs = lag_pairs(cells, rows)
    by = {(c["predictor"], c["outcome"], c["lag"]): c for c in cells}
    grid_w = len(lags) * well + (len(lags) - 1) * gap
    head = SIZES[11] + 3
    right = side or 0
    gx = w - right - grid_w - (tok("space.l") if side else 0)
    if not side:
        gx = w - grid_w - 6 * 0.56 * SIZES[11] - tok("space.s")  # leave room for "days later" under the header
        gx = min(gx, w - grid_w)
    label_w = gx - tok("space.s")
    for j, lag in enumerate(lags):
        out.append(text(gx + j * (well + gap) + well / 2, head - 3, str(lag), p, size=11, anchor="middle"))
    out.append(text(gx + grid_w + tok("space.xs"), head - 3, "days later" if not side else "d", p, size=11, tnum=False))
    for i, (pr, oc) in enumerate(pairs):
        y = head + tok("space.xs") + i * (well + gap)
        a, b = _lab(pr, LAG_PREDICTOR_LABELS), _lab(oc, LAG_OUTCOME_LABELS)
        lab = f'{a} \u00b7 {b}'
        wt, col = (600, "ink") if i == 0 else (500, "ink-2")
        if fit_label(lab, label_w, SIZES[11]) == lab or well < tok("space.2xl"):
            out.append(text(0, y + well / 2 + SIZES[11] * 0.36, fit_label(lab, label_w, SIZES[11]), p, size=11,
                            weight=wt, fill=col, tnum=False))
        else:  # narrow label column: predictor over outcome, each truncated on its own
            out.append(text(0, y + well / 2 - 2, fit_label(a, label_w, SIZES[11]), p, size=11, weight=wt, fill=col, tnum=False))
            out.append(text(0, y + well / 2 + SIZES[11] - 1, fit_label(b, label_w, SIZES[11]), p, size=11, fill="ink-3", tnum=False))
        for j, lag in enumerate(lags):
            c = by.get((pr, oc, lag))
            if c is not None:  # a lag the engine never pairs stays blank paper, not an empty well
                out.append(lag_well(gx + j * (well + gap), y, well, c, p, hid))
    grid_h = head + tok("space.xs") + len(pairs) * (well + gap) - gap
    if side:
        x0 = w - right
        out.append(lag_mark(x0 + 5, head + 12, 0.6, 99, p, 12) + text(x0 + 14, head + 16, "together", p, size=11, fill="ink-2", tnum=False))
        out.append(lag_mark(x0 + 7, head + 32, -0.6, 99, p, 12) + text(x0 + 17, head + 36, "opposite", p, size=11, fill="ink-2", tnum=False))
    else:
        y = grid_h + tok("space.l") + 8
        if key:
            out.append(lag_key(0, y, p))
        if chip:
            c_svg, cw, ch = lag_chip(0, y + tok("space.m"), p)
            out.append(c_svg)
    out.append("</svg>")
    return "".join(out)

def lagmap_matrix(w, h, cells, lag, p, predictors=None, outcomes=None):
    """Full width on medium and expanded: predictors as rows, outcomes as columns, one lag at a time
    (a segmented control above the tile switches lag). Fixed engine order so the grid never reshuffles;
    rows and columns with no cell at this lag are dropped."""
    hid = f"h{next(_uid)}"
    at = [c for c in cells if c["lag"] == lag]
    preds = [x for x in (predictors or LAG_PREDICTOR_LABELS) if any(c["predictor"] == x for c in at)]
    outs = [x for x in (outcomes or LAG_OUTCOME_LABELS) if any(c["outcome"] == x for c in at)]
    by = {(c["predictor"], c["outcome"]): c for c in at}
    s = tok("space.3xl")
    label_w = tok("space.5xl") + tok("space.4xl")  # 112 dp row labels
    pitch = max(tok("space.4xl"), min(tok("space.5xl") + tok("space.l"), (w - label_w) / max(1, len(outs))))
    head = SIZES[11] + 6
    out = [svg_open(w, h, "lags"), _hatch(p, hid)]
    for j, oc in enumerate(outs):
        cx = label_w + j * pitch + pitch / 2
        out.append(text(cx, head - 4, fit_label(_lab(oc, LAG_OUTCOME_LABELS), pitch - tok("space.xs"), SIZES[11]), p, size=11, anchor="middle", tnum=False))
    row = s + tok("space.xs")
    for i, pr in enumerate(preds):
        y = head + tok("space.s") + i * row
        out.append(text(0, y + s / 2 + SIZES[11] * 0.36, fit_label(_lab(pr, LAG_PREDICTOR_LABELS), label_w - tok("space.s"), SIZES[11]), p, size=11, fill="ink-2", tnum=False))
        for j, oc in enumerate(outs):
            c = by.get((pr, oc))
            if c is not None:
                out.append(lag_well(label_w + j * pitch + (pitch - s) / 2, y, s, c, p, hid, show_n=True))
    grid_h = head + tok("space.s") + len(preds) * row
    y = grid_h + tok("space.l") + 8
    out.append(lag_key(0, y, p))
    out.append("</svg>")
    return "".join(out)
