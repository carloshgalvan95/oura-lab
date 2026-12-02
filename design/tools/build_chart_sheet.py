"""Chart language specimen: charts/chart_language.html and .png (light and dark)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render
import charts as C
import synthetic as S

P = palette()

def panel(theme):
    p = P[theme]
    raw, sm = S.recovery_index(28)
    d28 = S.dates(28)
    est, lo, hi = S.rhr_nightly(28)
    t, bpm, win = S.hr_48h()
    nights = S.sleep_stages(7)
    gap = S.sleep_gap(14)
    d14 = S.days(14)
    wk = [x in ("sáb", "dom") for x in d14]
    hrv = S.hrv_spark(14)
    lat = S.latency_early(9)
    tiles = [
        ("Línea y sparkline", "sparkline 1.5 dp en musgo, sin ejes; piedra de tinta = hoy; banda = tu base",
         f'<div class="row">{C.sparkline(140, 44, hrv, p, band=(42, 48))}<div class="num">{hrv[-1]:.0f}<span> ms</span></div></div>'
         + C.line_band(330, 150, raw, sm, d28, p, value_label=f"+{sm[-1]:.2f}")),
        ("Barras", "cero = meta; musgo arriba, arcilla abajo; fin de semana con trama",
         C.bars(330, 130, gap, d14, wk, p, last_label=f"{gap[-1]:+.1f} h")),
        ("Rango con intervalo", "punto = estimación; línea = intervalo 80 %; hueco y discontinuo si n < 5; trama = señal temprana",
         C.range_rows(330, 128, S.habit_contrast(), p)),
        ("Estimación por noche", "intervalo por noche en tinta tenue; media de 7 noches en musgo",
         C.dot_interval_series(330, 140, est, lo, hi, p, d28, ref=55, ref_label="base 55")),
        ("Etapas de sueño apiladas", "rampa tonal de tinta, no arcoíris; 1.5 px de papel entre etapas; etiquetas directas",
         C.sleep_stacked(330, 150, nights, S.days(7), p)),
        ("Frecuencia cardiaca 48 h", "noches como bandas hundidas; mínimo por noche marcado; base punteada",
         C.hr48(330, 150, t, bpm, win, p)),
        ("Señal temprana", "datos parciales: trazo discontinuo, desvanecido al inicio (ma), proyección que se disuelve",
         C.early_line(330, 140, lat, p, S.days(9)) + f'<div class="ndots">{C.n_dots(9, 14, p)}</div>'),
        ("Vacío y calibrando", "sin ejes vacíos: grava rastrillada alrededor de una piedra y una frase",
         f'<div class="empty">{C.raked_empty(330, 70, p)}<p>Día tranquilo. Sin lectura de anoche.</p></div>'),
    ]
    cells = "".join(f'<div class="tile"><h3>{a}</h3><p class="cap">{b}</p>{c}</div>' for a, b, c in tiles)
    return f'<section class="panel {theme}"><h2>{"Light" if theme == "light" else "Dark"}</h2><div class="grid">{cells}</div><div class="foot">synthetic data · datos sintéticos</div></section>'

def css_vars(p):
    return ";".join(f"--{k}:{v}" for k, v in p.items())

html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
{font_css("../fonts")}
body{{margin:0;background:#D9D2C6;font-family:"Schibsted Grotesk"}}
.wrap{{display:flex;gap:0}}
.panel{{padding:36px 32px 24px;width:820px;box-sizing:border-box}}
.light{{{css_vars(P['light'])};background:var(--ground);color:var(--ink)}}
.dark{{{css_vars(P['dark'])};background:var(--ground);color:var(--ink)}}
h2{{font-family:"Shippori Mincho";font-weight:500;font-size:28px;margin:0 0 20px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.tile{{background:var(--tile);border-radius:28px;padding:20px;border:1px solid var(--hairline)}}
h3{{font-family:"Shippori Mincho";font-weight:500;font-size:19px;line-height:24px;margin:0}}
.cap{{font-size:13px;line-height:18px;color:var(--ink-3);margin:4px 0 10px;min-height:36px}}
.row{{display:flex;align-items:center;gap:12px;margin-bottom:8px}}
.num{{font-size:28px;line-height:34px;font-weight:500;font-feature-settings:"tnum"}}
.num span{{font-size:13px;color:var(--ink-3);font-weight:500}}
.ndots{{margin-top:6px}}
.empty p{{font-size:13px;color:var(--ink-2);margin:8px 0 0}}
.foot{{font-size:11px;color:var(--ink-3);margin-top:16px;letter-spacing:.02em}}
svg{{display:block;overflow:visible}}
</style></head><body><div class="wrap">{panel("light")}{panel("dark")}</div></body></html>"""
out = os.path.join(ROOT, "charts", "chart_language.html")
open(out, "w").write(html)
render(out, os.path.join(ROOT, "charts", "chart_language.png"), 1640, 1290, 2)
print("ok")
