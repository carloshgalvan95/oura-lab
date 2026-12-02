"""Mocks for every target window, light and dark, with synthetic data only.

Screens (dp = CSS px):
  phone   360 x 780  compact      01_phone_brief, 02_phone_detail, 03_phone_early rendered at 3x (1080 x 2340 px)
  cover   475 x 751  compact      04_fold_cover                      rendered at 3x
  inner   704 x 933  medium       05_fold_inner_portrait_A, 06_fold_inner_portrait_B (hinge horizontal at y 466) at 2x
  inner   933 x 704  expanded     07_fold_inner_landscape_A, 08_fold_inner_landscape_B (hinge vertical at x 466) at 2x
Layout is absolute and computed from the bento tokens (gutter 16, radius 28, padding 20, square row unit).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette, read
from render import render
import charts as C
import synthetic as S

P = palette()
G, PAD = 16, 20

def mark_small(theme, px=20):
    return read("mark/oura-lab-mark-small-color-%s.svg" % theme).replace("<svg ", f'<svg width="{px}" height="{px}" ', 1)

# ------------------------------------------------------------------ data (seeded, invented)
RAW, SM = S.recovery_index(28)
D28 = S.dates(28)
HRV = S.hrv_spark(14)
EST, LO, HI = S.rhr_nightly(28)
T48, BPM, WIN = S.hr_48h()
NIGHTS = S.sleep_stages(7)
LAT = S.latency_early(9)

def ticks_for(w):
    return 2 if w < 200 else 3 if w < 340 else 5 if w < 520 else 7

def fmt_h(t):
    return f"{int(t)} h {round((t % 1) * 60):02d}"

# ------------------------------------------------------------------ tile contents (w, h = outer tile size)
def label(txt, n=None):
    return f'<div class="label"><span>{txt}</span>' + (f'<span class="n">{n}</span>' if n else "") + "</div>"

def t_recovery(p, w, h, big=False):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    if big and w >= 560:  # side-by-side number and chart (inner portrait canvas)
        cw = iw - 180
        return (label("Recuperación, 28 noches", "n 28") +
                f'<div class="split"><div class="side"><div class="metric xl">+{SM[-1]:.2f}</div><div class="cap">índice hoy, sobre tu base</div>{C.n_dots(14, 14, p, label=False)}<div class="cap">14 de 14 noches para la base</div></div>'
                f'<div class="chart">{C.line_band(cw, ih - 30, RAW, SM, D28, p, value_label=None, ticks=ticks_for(cw))}</div></div>')
    return label("Recuperación, 28 noches", "n 28") + f'<div class="chart">{C.line_band(iw, ih - 30, RAW, SM, D28, p, value_label=f"+{SM[-1]:.2f}", ticks=ticks_for(iw))}</div>'

def t_hrv(p, w, h):
    iw = w - 2 * PAD
    return label("VFC" if w < 200 else "VFC nocturna", "n 14") + f'<div class="metric">{HRV[-1]:.0f}<small>ms</small></div><div class="chart bottom">{C.sparkline(iw, 34, HRV, p, band=(42, 47))}</div>'

def t_rhr(p, w, h):
    iw = w - 2 * PAD
    return label("Reposo" if w < 200 else "Pulso en reposo", "n 28") + f'<div class="metric">{EST[-1]:.0f}<small>lpm</small></div><div class="chart bottom">{C.sparkline(iw, 34, EST[-14:], p, band=(53.5, 55.5))}</div>'

def t_sleep_total(p, w, h):
    iw = w - 2 * PAD
    tot = [sum(n) for n in NIGHTS]
    return label("Sueño", "n 7") + f'<div class="metric">{fmt_h(tot[-1])}</div><div class="chart bottom">{C.sparkline(iw, 34, tot, p, band=(7.0, 7.6))}</div>'

def t_latency_small(p, w, h):
    return (label("Latencia", "n 9") + f'<div class="metric">{LAT[-1]:.0f}<small>min</small></div>'
            f'<div class="bottom pebbles"><i class="hatch"></i>{C.n_dots(9, 14, p, r=1.6, gap=6.5, label=False)}</div>')

def t_quiet(p, w, h):
    iw = w - 2 * PAD
    return label("Temperatura") + f'<div class="chart bottom" style="bottom:52px">{C.raked_empty(iw, 46, p, lines=3)}</div><div class="bottom quiet">Día tranquilo. Sin lectura.</div>'

def t_sleep_strip(p, w, h):
    iw = w - 2 * PAD
    night = NIGHTS[-1]
    return (f'<div class="label"><span>Anoche</span><span class="strong">{fmt_h(sum(night))}</span></div>'
            f'<div class="chart">{C.sleep_strip(iw, 50, night, p)}</div>')

def t_sleep_stacked(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    return label("Etapas, 7 noches", f"anoche {fmt_h(sum(NIGHTS[-1]))}") + f'<div class="chart">{C.sleep_stacked(iw, ih - 28, NIGHTS, S.days(7), p)}</div>'

def t_sleep_tall(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    night = NIGHTS[-1]
    return (label("Anoche") + f'<div class="metric">{fmt_h(sum(night))}</div>'
            f'<div class="chart">{C.sleep_stacked(iw, ih - 92, [night], ["anoche"], p)}</div>')

def t_hr48(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    return label("Pulso, últimas 48 h", "cada 10 min") + f'<div class="chart">{C.hr48(iw, ih - 26, T48, BPM, WIN, p)}</div>'

def t_early_line(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    return label("Latencia de sueño", "n 9") + f'<div class="chart">{C.early_line(iw, ih - 28, LAT, p, S.days(9))}</div>'

def t_calib(p, w, h):
    return (label("Calibrando tu base", "mínimo 14 noches") + f'<div style="margin-top:10px">{C.n_dots(9, 14, p)}</div>'
            '<p class="cap" style="margin-top:8px">Faltan 5 noches. Hasta entonces, todo es provisional.</p>')

def t_range(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    return label("Hábitos y latencia", "asociación") + f'<div class="chart">{C.range_rows(iw, ih - 28, S.habit_contrast(), p)}</div>'

def t_rhr_detail(p, w, h):
    iw, ih = w - 2 * PAD, h - 2 * PAD
    return label("Por noche, intervalo de 80 %", "n 28") + f'<div class="chart">{C.dot_interval_series(iw, ih - 28, EST, LO, HI, p, D28, ref=55, ref_label="base 55", ticks=ticks_for(iw))}</div>'

# ------------------------------------------------------------------ page scaffolding
def css(W, H):
    return f"""
{font_css("../../fonts")}
*{{box-sizing:border-box}}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{background:var(--ol-ground);color:var(--ol-ink);font-family:var(--ol-font-sans);-webkit-font-smoothing:antialiased;position:relative;
  background-image:radial-gradient(60% 40% at 0% 0%, var(--ol-wash-a), transparent 70%),radial-gradient(50% 35% at 100% 100%, var(--ol-wash-b), transparent 70%)}}
.abs{{position:absolute}}
.status{{position:absolute;left:0;right:0;top:0;height:32px;padding:10px 24px 0;display:flex;justify-content:space-between;font:600 13px/16px var(--ol-font-sans);font-feature-settings:"tnum"}}
.date{{font:var(--ol-type-caption);color:var(--ol-ink-3);display:flex;align-items:center;justify-content:space-between}}
.title{{font:var(--ol-type-title-screen);margin:0;text-wrap:balance}}
.title.display{{font:var(--ol-type-display)}}
.tile{{position:absolute;background:var(--ol-tile);border:1px solid var(--ol-hairline);border-radius:var(--ol-radius-tile);padding:{PAD}px;overflow:hidden}}
.tile.sel{{border:1.5px solid var(--ol-ink)}}
.label{{font:var(--ol-type-label);color:var(--ol-ink-2);display:flex;justify-content:space-between;align-items:baseline;gap:8px}}
.label .n{{font:var(--ol-type-micro);font-feature-settings:"tnum";letter-spacing:.02em;color:var(--ol-ink-3);white-space:nowrap}}
.label .strong{{font-weight:600;color:var(--ol-ink);font-feature-settings:"tnum"}}
.metric{{font:var(--ol-type-metric-l);font-feature-settings:"pnum","lnum";letter-spacing:-.01em;margin-top:6px}}
.metric.xl{{font:var(--ol-type-metric-xl)}}
.metric.x2{{font:var(--ol-type-metric-2xl)}}
.metric small{{font:var(--ol-type-label);color:var(--ol-ink-3);margin-left:4px;letter-spacing:0}}
.chart{{margin-top:10px}} .chart svg{{display:block;overflow:visible}}
.bottom{{position:absolute;left:{PAD}px;right:{PAD}px;bottom:{PAD}px}}
.bottom.quiet{{font:var(--ol-type-caption);color:var(--ol-ink-2)}}
.cap{{font:var(--ol-type-caption);color:var(--ol-ink-2);margin:6px 0 0}}
.split{{display:flex;gap:24px;margin-top:6px}} .split .side{{width:156px;flex:none;display:flex;flex-direction:column;gap:8px}}
.note{{position:absolute;font:var(--ol-type-annotation);color:var(--ol-ink-2)}}
.note b{{font-style:normal;font-weight:600;color:var(--ol-ink)}}
.chip{{display:inline-flex;align-items:center;gap:6px;font:var(--ol-type-micro);font-weight:600;color:var(--ol-ink-2);border:1px solid var(--ol-ochre);border-radius:var(--ol-radius-xs);padding:1px 7px;margin-top:8px}}
.chip i{{width:10px;height:10px;display:inline-block;background:repeating-linear-gradient(45deg,var(--ol-moss) 0 1px,transparent 1px 3.5px);border-radius:1px}}
.glass{{background:var(--ol-glass);backdrop-filter:blur(var(--ol-blur-glass));-webkit-backdrop-filter:blur(var(--ol-blur-glass));border:1px solid var(--ol-glass-border);box-shadow:inset 0 1px 0 var(--ol-glass-highlight)}}
.glass.dense{{background:var(--ol-glass-dense)}}
.nav{{position:absolute;height:56px;border-radius:28px;display:flex;justify-content:space-around;align-items:center}}
.nav a{{font:var(--ol-type-label);color:var(--ol-ink);opacity:.62;padding:8px 10px;position:relative}}
.nav a.on{{opacity:1;font-weight:600}}
.nav a.on::after{{content:"";position:absolute;left:10px;right:10px;bottom:2px;height:2px;border-radius:1px;background:var(--ol-ink)}}
.foot{{position:absolute;font:var(--ol-type-micro);letter-spacing:.02em;color:var(--ol-ink-3)}}
.seg{{display:inline-flex;gap:4px;background:var(--ol-sunken);border-radius:999px;padding:3px}}
.seg span{{font:var(--ol-type-label);padding:5px 14px;border-radius:999px;color:var(--ol-ink-2)}}
.seg span.on{{background:var(--ol-tile);color:var(--ol-ink);font-weight:600}}
.tip{{position:absolute;border-radius:16px;padding:8px 12px;font:var(--ol-type-micro);font-feature-settings:"tnum";color:var(--ol-ink-2);white-space:nowrap}}
.tip b{{display:block;font:var(--ol-type-label);font-weight:600;color:var(--ol-ink);font-feature-settings:"tnum"}}
.back{{font:var(--ol-type-label);color:var(--ol-ink-2)}}
.pebbles{{display:flex;align-items:center;gap:6px}} .pebbles svg{{display:block}}
.hatch{{width:12px;height:12px;flex:none;display:inline-block;border:1px solid var(--ol-ochre);border-radius:2px;background:repeating-linear-gradient(45deg,var(--ol-moss) 0 1px,transparent 1px 3.5px)}}
.seg span{{white-space:nowrap}}
"""

STATUS = '<div class="status"><span>08:12</span><svg width="30" height="12" viewBox="0 0 30 12"><rect x="0.5" y="0.5" width="24" height="11" rx="3" fill="none" stroke="currentColor" opacity=".5"/><rect x="2.5" y="2.5" width="16" height="7" rx="1.5" fill="currentColor"/><rect x="26" y="4" width="2" height="4" rx="1" fill="currentColor" opacity=".5"/></svg></div>'

def page(theme, W, H, body, title):
    return f"""<!doctype html><html lang="es" data-theme="{theme}"><head><meta charset="utf-8"><meta name="viewport" content="width={W}">
<title>{title}</title><link rel="stylesheet" href="../../tokens/tokens.css"><style>{css(W, H)}</style></head>
<body>{STATUS}{body}</body></html>"""

def tile(p, x, y, w, h, fn, cls="", **kw):
    return f'<div class="tile {cls}" data-fp="{fn.__name__[2:]}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{fn(p, w, h, **kw)}</div>'

def nav(x, y, w, active="hoy"):
    tabs = [("Hoy", "hoy"), ("Tendencias", "tend"), ("Señales", "sen")]
    items = "".join(f'<a class="{"on" if k == active else ""}">{t}</a>' for t, k in tabs)
    return f'<nav class="glass nav" style="left:{x}px;top:{y}px;width:{w}px">{items}</nav>'

def foot(x, y, align="left", w=None):
    st = f"left:{x}px;top:{y}px" + (f";width:{w}px;text-align:center" if w else "")
    return f'<div class="foot" style="{st}">synthetic data · datos sintéticos</div>'

def header(theme, x, y, w, date, title, display=False, mark=True):
    m = mark_small(theme) if mark else ""
    return (f'<div class="abs date" style="left:{x}px;top:{y}px;width:{w}px;height:20px"><span>{date}</span>{m}</div>'
            f'<h1 class="abs title{" display" if display else ""}" style="left:{x}px;top:{y + 28}px;width:{w}px">{title}</h1>')

# ------------------------------------------------------------------ screens
def phone_brief(theme):
    p = P[theme]; C.set_class("compact"); W, H, M = 360, 780, 20
    u = (W - 2 * M - G) // 2  # 152
    y0 = 176
    b = header(theme, M, 52, W - 2 * M, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base")
    b += tile(p, M, y0, 2 * u + G, 2 * u + G, t_recovery)
    b += tile(p, M, y0 + 2 * u + 2 * G, u, u, t_hrv)
    b += f'<p class="note" style="left:{M + u + G + 2}px;top:{y0 + 2 * u + 2 * G + 4}px;width:{u - 4}px"><b>Cinco noches</b> seguidas sobre tu base. Asociación, no causa.</p>'
    b += nav(M, H - 28 - 56, W - 2 * M) + foot(0, H - 22, w=W)
    return page(theme, W, H, b, "Hoy")

def phone_detail(theme):
    p = P[theme]; C.set_class("compact"); W, H, M = 360, 780, 20
    u = (W - 2 * M - G) // 2
    b = (f'<div class="abs date" style="left:{M}px;top:52px;width:{W - 2 * M}px"><span class="back">‹ Hoy</span><span>pulso en reposo</span></div>'
         f'<h1 class="abs title" style="left:{M}px;top:80px;width:{W - 2 * M}px">Tu pulso en reposo bajó 3 lpm en dos semanas</h1>'
         f'<div class="abs seg" style="left:{M}px;top:200px"><span>1 sem</span><span class="on">1 mes</span><span>3 meses</span></div>')
    y = 252
    b += tile(p, M, y, 2 * u + G, 2 * u + G - 24, t_rhr_detail)
    i = 13
    b += f'<div class="glass dense tip" style="left:{M + 92}px;top:{y + 48}px"><b>{D28[i]} · {EST[i]:.0f} lpm</b>intervalo {LO[i]:.0f} a {HI[i]:.0f}</div>'
    y2 = y + 2 * u + G - 24 + G
    b += tile(p, M, y2, 2 * u + G, u + 24, t_hr48)
    b += foot(0, H - 22, w=W)
    return page(theme, W, H, b, "Detalle")

def phone_early(theme):
    p = P[theme]; C.set_class("compact"); W, H, M = 360, 780, 20
    u = (W - 2 * M - G) // 2
    b = header(theme, M, 52, W - 2 * M, "señales", "Dormiste más rápido, sin confirmar")
    b += f'<div class="abs chip" style="left:{M}px;top:152px"><i></i>señal temprana</div>'
    y = 192
    b += tile(p, M, y, 2 * u + G, 124, t_calib)
    b += tile(p, M, y + 124 + G, 2 * u + G, u + 32, t_early_line)
    y3 = y + 124 + G + u + 32 + G
    b += tile(p, M, y3, u, u, t_quiet)
    b += f'<p class="note" style="left:{M + u + G + 2}px;top:{y3 + 4}px;width:{u - 4}px">Discontinuo es provisional. Se vuelve sólido a las <b>14 noches</b>.</p>'
    b += nav(M, H - 28 - 56, W - 2 * M, "sen") + foot(0, H - 22, w=W)
    return page(theme, W, H, b, "Señal temprana")

def cover(theme):
    p = P[theme]; C.set_class("compact"); W, H, M = 475, 751, 20
    u = (W - 2 * M - G) / 2  # 209.5
    u = int(u)
    b = header(theme, M, 52, W - 2 * M, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base")
    y0 = 172
    b += tile(p, M, y0, 2 * u + G, u, t_recovery)
    b += tile(p, M, y0 + u + G, u, u, t_hrv)
    b += tile(p, M + u + G, y0 + u + G, u, u, t_sleep_total)
    b += nav(M + 40, H - 30 - 56, W - 2 * M - 80) + foot(0, H - 22, w=W)
    return page(theme, W, H, b, "Portada")

def inner_portrait_A(theme):
    """Tray over canvas: the finding and its hero chart above the crease, the tray below it. Tabletop ready."""
    p = P[theme]; C.set_class("medium"); W, H, M = 704, 933, 24
    u = (W - 2 * M - 3 * G) // 4  # 152
    b = header(theme, M, 52, W - 2 * M, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base", display=True)
    b += tile(p, M, 140, W - 2 * M, 442 - 140, t_recovery, big=True)
    yb = 490
    for i, fn in enumerate((t_hrv, t_rhr, t_sleep_total, t_latency_small)):
        b += tile(p, M + i * (u + G), yb, u, u, fn)
    y2 = yb + u + G
    b += tile(p, M, y2, 2 * u + G, u, t_sleep_stacked)
    b += tile(p, M + 2 * (u + G), y2, 2 * u + G, u, t_hr48)
    b += nav((W - 360) // 2, H - 24 - 56, 360) + foot(M, H - 18)
    return page(theme, W, H, b, "Interior vertical A")

def inner_portrait_B(theme):
    """Four-column tray; the row gutter sits on the crease (y 466)."""
    p = P[theme]; C.set_class("medium"); W, H, M = 704, 933, 24
    u = (W - 2 * M - 3 * G) // 4
    b = header(theme, M, 44, W - 2 * M, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base", display=True)
    y0 = 466 - G // 2 - (2 * u + G)  # 138
    b += tile(p, M, y0, 3 * u + 2 * G, 2 * u + G, t_recovery)
    b += tile(p, M + 3 * (u + G), y0, u, 2 * u + G, t_sleep_tall)
    yb = 466 + G // 2
    for i, fn in enumerate((t_hrv, t_rhr, t_latency_small, t_quiet)):
        b += tile(p, M + i * (u + G), yb, u, u, fn)
    y2 = yb + u + G
    b += tile(p, M, y2, 2 * u + G, u, t_hr48)
    b += tile(p, M + 2 * (u + G), y2, 2 * u + G, u, t_range)
    b += nav((W - 360) // 2, H - 24 - 56, 360) + foot(M, H - 18)
    return page(theme, W, H, b, "Interior vertical B")

def detail_pane(p, x, y, w, h):
    iw = w - 2 * PAD
    i = 20
    chart = C.line_band(iw, 250, RAW, SM, D28, p, value_label=None, ticks=5)
    return (f'<div class="tile" data-fp="detail" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
            f'{label("Recuperación", "n 28")}'
            f'<h2 class="title" style="font:var(--ol-type-title-section);margin:8px 0 0">Cinco noches seguidas sobre tu base</h2>'
            f'<div style="display:flex;align-items:flex-end;justify-content:space-between;margin-top:14px">'
            f'<div><div class="metric x2">+{SM[-1]:.2f}</div><div class="cap" style="margin-top:2px">índice hoy</div></div>'
            f'<div class="seg"><span>1 sem</span><span class="on">1 mes</span><span>3 m</span></div></div>'
            f'<div class="chart" style="margin-top:18px">{chart}</div>'
            f'<div class="glass dense tip" style="left:{PAD + 150}px;top:262px"><b>{D28[i]} · +{SM[i]:.2f}</b>sobre tu base</div>'
            f'<div style="display:flex;align-items:center;gap:10px;margin-top:14px">{C.n_dots(14, 14, p, label=False)}<span class="cap" style="margin:0">base completa, 14 de 14</span></div>'
            f'<p class="cap">Observacional: asociación, no causa.</p></div>')

def inner_landscape_A(theme):
    """List and detail split on the crease: tray on the left half, the open stone on the right half."""
    p = P[theme]; C.set_class("expanded"); W, H, M = 933, 704, 24
    L0, L1, R0, R1 = M, 466 - 24, 466 + 24, W - M
    lw = L1 - L0
    u = (lw - G) // 2  # 201
    b = header(theme, L0, 48, lw, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base")
    y0 = 172
    b += tile(p, L0, y0, lw, u, t_recovery, cls="sel")
    b += tile(p, L0, y0 + u + G, u, u, t_hrv)
    b += tile(p, L0 + u + G, y0 + u + G, u, u, t_sleep_total)
    b += detail_pane(p, R0, 48, R1 - R0, H - 48 - 40)
    b += nav(L0 + (lw - 340) // 2, H - 24 - 56 - 10, 340) + foot(L0, H - 18)
    return page(theme, W, H, b, "Interior horizontal A")

def inner_landscape_B(theme):
    """Whole tray across both halves; the middle gutter sits on the crease; a tile opens in its own half."""
    p = P[theme]; C.set_class("expanded"); W, H, M = 933, 704, 24
    u = (W - 2 * M - 3 * G) // 4  # 209
    lw = 2 * u + G
    R0 = M + 2 * (u + G)
    b = header(theme, M, 48, lw, "esta semana · martes 1 dic", "Dormiste 38 min más que tu base")
    y0 = 172
    hh = H - y0 - 24 - 56 - 24 - 10
    b += tile(p, M, y0, lw, hh, t_recovery)
    b += tile(p, R0, 48, u, u, t_hrv)
    b += tile(p, R0 + u + G, 48, u, u, t_rhr)
    b += tile(p, R0, 48 + u + G, lw, u, t_hr48)
    b += f'<p class="note" style="left:{R0 + 2}px;top:{48 + 2 * u + 2 * G + 8}px;width:{lw - 20}px">Toca una piedra y se abre aquí, en su mitad. La otra mitad no se mueve.</p>'
    b += nav(M + (lw - 340) // 2, H - 24 - 56, 340) + foot(M, H - 18)
    return page(theme, W, H, b, "Interior horizontal B")

REJECTED = {"06_fold_inner_portrait_B", "08_fold_inner_landscape_B"}

SCREENS = [
    ("01_phone_brief", phone_brief, 360, 780, 3, "Phone, daily brief"),
    ("02_phone_detail", phone_detail, 360, 780, 3, "Phone, chart detail"),
    ("03_phone_early", phone_early, 360, 780, 3, "Phone, calibrating and early signal"),
    ("04_fold_cover", cover, 475, 751, 3, "Fold8 cover"),
    ("05_fold_inner_portrait_A", inner_portrait_A, 704, 933, 2, "Inner portrait A, tray over canvas"),
    ("06_fold_inner_portrait_B", inner_portrait_B, 704, 933, 2, "Inner portrait B, four-column tray"),
    ("07_fold_inner_landscape_A", inner_landscape_A, 933, 704, 2, "Inner landscape A, list and detail on the crease"),
    ("08_fold_inner_landscape_B", inner_landscape_B, 933, 704, 2, "Inner landscape B, whole tray, crease gutter"),
]

def sheet(theme, keys, name, title, sub, W, H, crease=True):
    pp = P[theme]
    figs = []
    for k, _, w, h, _, lab in [s for s in SCREENS if s[0] in keys]:
        sc = 0.5 if w > 600 else 0.62
        cw, ch = round(w * sc), round(h * sc)
        line = ""
        if crease and "inner_portrait" in k:
            line = f'<div class="crease h" style="top:{round(466 * sc)}px"></div>'
        elif crease and "inner_landscape" in k:
            line = f'<div class="crease v" style="left:{round(466 * sc)}px"></div>'
        rel = "alternatives/png" if k in REJECTED else "png"
        label = lab + " (rejected)" if k in REJECTED else lab
        figs.append(f'<figure><div class="frame" style="width:{cw}px;height:{ch}px"><img src="{rel}/{k}_{theme}.png" style="width:{cw}px;height:{ch}px">{line}</div><figcaption>{label}<span>{w} x {h} dp</span></figcaption></figure>')
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;background:{pp['sunken']};font-family:"Schibsted Grotesk";color:{pp['ink']}}}
.wrap{{padding:40px 48px 28px}} h1{{font-family:"Shippori Mincho";font-weight:500;font-size:28px;margin:0 0 4px}}
.sub{{font-size:13px;color:{pp['ink-2']};margin:0 0 24px;max-width:1100px}}
.row{{display:flex;gap:36px;flex-wrap:wrap;align-items:flex-start}} figure{{margin:0}}
.frame{{position:relative;border-radius:18px;overflow:hidden;box-shadow:0 0 0 1px {pp['hairline']}}} img{{display:block}}
.crease{{position:absolute;border:0 dashed {pp['clay']};opacity:.8}} .crease.h{{left:0;right:0;border-top-width:1.5px}} .crease.v{{top:0;bottom:0;border-left-width:1.5px}}
figcaption{{font-size:13px;color:{pp['ink-2']};margin-top:10px;display:flex;justify-content:space-between;gap:12px}} figcaption span{{color:{pp['ink-3']};font-feature-settings:"tnum"}}
.foot{{font-size:11px;color:{pp['ink-3']};margin-top:22px;letter-spacing:.02em}}
</style></head><body><div class="wrap"><h1>{title}</h1><p class="sub">{sub}</p>
<div class="row">{''.join(figs)}</div><div class="foot">synthetic data · every value comes from a fixed seed in tools/synthetic.py · dashed clay line = hinge position (sheet overlay only, not part of the UI)</div></div></body></html>"""
    src = os.path.join(ROOT, "mocks", f"{name}_{theme}.html")
    open(src, "w").write(html)
    render(src, os.path.join(ROOT, "mocks", f"{name}_{theme}.png"), W, H, 2)

def main(only=None):
    for key, fn, w, h, sc, _ in SCREENS:
        if only and key not in only:
            continue
        rejected = key in REJECTED
        src_dir = os.path.join(ROOT, "mocks", "alternatives" if rejected else "", "src")
        png_dir = os.path.join(ROOT, "mocks", "alternatives" if rejected else "", "png")
        os.makedirs(src_dir, exist_ok=True)
        os.makedirs(png_dir, exist_ok=True)
        for theme in ("light", "dark"):
            src = os.path.join(src_dir, f"{key}_{theme}.html")
            open(src, "w").write(fn(theme))
            render(src, os.path.join(png_dir, f"{key}_{theme}.png"), w, h, sc)
    for theme in ("light", "dark"):
        sheet(theme, [s[0] for s in SCREENS[:3]], "mocks_sheet_phone", f"Oura Lab, conventional phone ({theme})",
              "360 x 780 dp, compact width. Each phone PNG is 1080 x 2340 px (3x). Same layout runs in the iPhone PWA.", 1000, 690)
        sheet(theme, [s[0] for s in SCREENS[3:]], "mocks_sheet_fold", f"Oura Lab on Galaxy Z Fold8 ({theme})",
              "Cover (compact) and the unfolded inner screen: two portrait compositions (medium width, hinge horizontal at y 466) and two landscape compositions (expanded width, hinge vertical at x 466).", 1600, 1120)

if __name__ == "__main__":
    main(sys.argv[1:] or None)
    print("mocks ok")
