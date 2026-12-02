"""Bento grid diagram: layout/bento_grid.html and .png.

Tile footprints are read from the real mock screens (build_mocks.py), so the diagram
cannot drift from the mocks. Light theme only: it is a spec drawing, not UI.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render
import build_mocks as BM

p = palette()["light"]
NAMES = {"recovery": "hero", "hrv": "1x1", "rhr": "1x1", "sleep_total": "1x1", "latency_small": "1x1",
         "quiet": "1x1 quiet", "sleep_stacked": "2x1", "sleep_tall": "1x2 tall", "hr48": "2x1",
         "early_line": "full", "calib": "full, short", "range": "2x1", "rhr_detail": "full", "detail": "detail pane"}

def footprints(html):
    out = []
    for m in re.finditer(r'class="tile[^"]*" data-fp="(\w+)" style="left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px;height:([\d.]+)px', html):
        out.append((m.group(1), *map(float, m.groups()[1:])))
    nav = re.search(r'class="glass nav" style="left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px', html)
    return out, tuple(map(float, nav.groups())) if nav else None

def diagram(key, fn, W, H, label, cls, cols, M, sc, crease=None):
    tiles, nav = footprints(fn("light"))
    G = 16
    u = (W - 2 * M - (cols - 1) * G) / cols
    r = []
    for i in range(cols):
        x = M + i * (u + G)
        r.append(f'<rect x="{x}" y="0" width="{u}" height="{H}" fill="{p["moss"]}" opacity=".06"/>')
    r.append(f'<rect x="0" y="0" width="{M}" height="{H}" fill="{p["clay"]}" opacity=".07"/><rect x="{W - M}" y="0" width="{M}" height="{H}" fill="{p["clay"]}" opacity=".07"/>')
    for name, x, y, w, h in tiles:
        r.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="28" fill="{p["tile"]}" stroke="{p["stone"]}" stroke-width="1.5"/>')
        r.append(f'<text x="{x + w / 2}" y="{y + h / 2 - 4}" text-anchor="middle" font-size="22" fill="{p["ink"]}" font-weight="600">{NAMES.get(name, name)}</text>')
        r.append(f'<text x="{x + w / 2}" y="{y + h / 2 + 22}" text-anchor="middle" font-size="18" fill="{p["ink-3"]}" style="font-feature-settings:\'tnum\'">{round(w)} x {round(h)}</text>')
    if nav:
        x, y, w = nav
        r.append(f'<rect x="{x}" y="{y}" width="{w}" height="56" rx="28" fill="none" stroke="{p["indigo"]}" stroke-width="2" stroke-dasharray="6 4"/>')
        r.append(f'<text x="{x + w / 2}" y="{y + 35}" text-anchor="middle" font-size="18" fill="{p["indigo"]}" font-weight="600">glass nav</text>')
    if crease == "h":
        r.append(f'<line x1="0" x2="{W}" y1="466" y2="466" stroke="{p["clay"]}" stroke-width="3" stroke-dasharray="10 6"/>')
    elif crease == "v":
        r.append(f'<line y1="0" y2="{H}" x1="466" x2="466" stroke="{p["clay"]}" stroke-width="3" stroke-dasharray="10 6"/>')
    svg = (f'<svg viewBox="0 0 {W} {H}" width="{W * sc}" height="{H * sc}" style="font-family:\'Schibsted Grotesk\'">'
           f'<rect width="{W}" height="{H}" rx="24" fill="{p["ground"]}" stroke="{p["hairline"]}" stroke-width="2"/>{"".join(r)}</svg>')
    return f'<figure>{svg}<figcaption><b>{label}</b><span>{W} x {H} dp · {cls} · {cols} col · margin {M} · gutter 16</span></figcaption></figure>'

S = {k: (fn, w, h) for k, fn, w, h, _, _ in BM.SCREENS}
figs_top = [
    diagram("01", *S["01_phone_brief"], "Phone, daily brief", "compact", 2, 20, 0.5),
    diagram("04", *S["04_fold_cover"], "Fold8 cover", "compact", 2, 20, 0.5),
    diagram("05", *S["05_fold_inner_portrait_A"], "Inner portrait A, tray over canvas", "medium", 4, 24, 0.5, "h"),
    diagram("06", *S["06_fold_inner_portrait_B"], "Inner portrait B, four-column tray", "medium", 4, 24, 0.5, "h"),
]
figs_bot = [
    diagram("07", *S["07_fold_inner_landscape_A"], "Inner landscape A, list and detail", "expanded", 4, 24, 0.5, "v"),
    diagram("08", *S["08_fold_inner_landscape_B"], "Inner landscape B, whole tray", "expanded", 4, 24, 0.5, "v"),
]
table = """<table><tr><th>Size class</th><th>Width dp</th><th>Columns</th><th>Margin</th><th>Gutter</th><th>Type base</th><th>Devices</th></tr>
<tr><td>compact</td><td>0 to 599</td><td>2</td><td>20</td><td>16</td><td>16 sp</td><td>phones, Fold8 cover (475)</td></tr>
<tr><td>medium</td><td>600 to 839</td><td>4</td><td>24</td><td>16</td><td>17 sp</td><td>Fold8 inner portrait (704)</td></tr>
<tr><td>expanded</td><td>840 to 1199</td><td>4 (2 panes of 2)</td><td>24</td><td>16, 48 at the crease</td><td>18 sp</td><td>Fold8 inner landscape (933)</td></tr></table>"""
rules = """<ul>
<li><b>Row unit</b> = column width (square 1x1). Tiles: 1x1, 2x1, 1x2 tall, 2x2 or 3x2 hero, full width.</li>
<li><b>Ma:</b> 48 dp above the first tile, 48 dp section gap, one empty or quiet cell per screen, nothing on the crease.</li>
<li><b>Crease:</b> a gutter (portrait B, landscape B) or a 48 dp pane gap (portrait A, landscape A) sits on the hinge.</li>
<li><b>Clay band</b> = screen margin. <b>Moss columns</b> = grid. <b>Dashed indigo</b> = floating glass (the only glass).</li>
</ul>"""
adapt = """<div class="adapt"><h2>How charts adapt</h2><table>
<tr><th>Tile</th><th>compact</th><th>medium</th><th>expanded</th></tr>
<tr><td>1x1</td><td>sparkline 14 pts, no axis</td><td>same, label shortened</td><td>sparkline 14 pts</td></tr>
<tr><td>2x1</td><td>7 bars or 48 h line, 2 ticks</td><td>3 ticks, end labels</td><td>5 ticks</td></tr>
<tr><td>hero</td><td>28 nights, 3 ticks, end label</td><td>28 nights, 5 ticks, n row</td><td>28 nights, 5 ticks</td></tr>
<tr><td>detail</td><td>full width, 1 sem / 1 mes / 3 m</td><td>full width</td><td>own pane, 7 ticks, scrub callout</td></tr>
<tr><td>text</td><td>chart 11/13 sp</td><td>12/14 sp</td><td>13/15 sp</td></tr></table>
<p>Aspect follows the tile, never stretched: a chart keeps 1.6:1 to 2.6:1 and gains ticks, not thickness.
Labels go direct at the line end; if they would collide, the lower priority label drops first.</p></div>"""
html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;background:{p['ground']};color:{p['ink']};font-family:"Schibsted Grotesk"}}
.wrap{{padding:40px 48px}} h1{{font-family:"Shippori Mincho";font-weight:500;font-size:30px;margin:0 0 6px}}
.sub{{font-size:14px;color:{p['ink-2']};margin:0 0 20px}}
.top{{display:flex;gap:40px;align-items:flex-start}} table{{border-collapse:collapse;font-size:13px}}
th,td{{text-align:left;padding:6px 14px 6px 0;border-bottom:1px solid {p['hairline']}}} th{{color:{p['ink-3']};font-weight:500}}
ul{{font-size:13px;line-height:20px;color:{p['ink-2']};margin:0;padding-left:18px;max-width:560px}}
.row{{display:flex;gap:36px;align-items:flex-end;margin-top:28px}} figure{{margin:0}} svg{{display:block}}
.adapt{{width:440px;align-self:flex-start;font-size:13px}} .adapt h2{{font-family:"Shippori Mincho";font-weight:500;font-size:20px;margin:0 0 8px}} .adapt p{{color:{p['ink-2']};line-height:19px}} .adapt td{{vertical-align:top}}
figcaption{{font-size:13px;margin-top:8px;display:flex;flex-direction:column;gap:2px}} figcaption span{{color:{p['ink-3']};font-feature-settings:"tnum"}}
</style></head><body><div class="wrap"><h1>Bento tray by size class</h1>
<p class="sub">Footprints are read from the mock screens. Dashed clay line = Fold8 hinge (y 466 portrait, x 466 landscape).</p>
<div class="top">{table}{rules}</div>
<div class="row">{''.join(figs_top)}</div><div class="row">{''.join(figs_bot)}{adapt}</div></div></body></html>"""
out = os.path.join(ROOT, "layout", "bento_grid.html")
open(out, "w").write(html)
render(out, os.path.join(ROOT, "layout", "bento_grid.png"), 1520, 1260, 2)
print("layout ok")
