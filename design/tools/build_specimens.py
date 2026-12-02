"""Type specimen (type/type_scale.html/.png) and palette swatches (palette/palette.html/.png), light and dark."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render
import build_tokens as T

P = palette()
SAMPLES = {
    "display": "Dormiste 38 min más que tu base", "title-screen": "Tu pulso en reposo bajó 3 lpm",
    "title-section": "Cinco noches seguidas sobre tu base", "title-tile": "Recuperación, 28 noches",
    "body": "Faltan 5 noches. Hasta entonces, todo es provisional.", "body-strong": "Observacional: asociación, no causa.",
    "label": "Pulso en reposo", "caption": "base completa, 14 de 14", "annotation": "Discontinuo es provisional.",
    "micro": "4 nov  11 nov  18 nov  n 28", "metric-m": "18 min", "metric-l": "52 lpm", "metric-xl": "+0.42", "metric-2xl": "7 h 23",
}

def type_sheet():
    rows = []
    for role, (sc, st, fam, wt, lhm, tr, tnum) in T.ROLES.items():
        sizes = " · ".join(f"{T.role_size(role, b)}/{T.role_lh(role, b)}" for b in T.BASES.values())
        family = {"serif": "Shippori Mincho", "sans": "Schibsted Grotesk", "sans-italic": "Schibsted Grotesk Italic"}[fam]
        ff = "'Shippori Mincho'" if fam == "serif" else "'Schibsted Grotesk'"
        style = "italic" if fam == "sans-italic" else "normal"
        feat = "'tnum','lnum'" if tnum else "'pnum','lnum'"
        sz, lh = T.role_size(role, 16), T.role_lh(role, 16)
        rows.append(f'<tr><td class="r">{role}<br><span>{family} {wt}</span></td><td class="m">{sc} step {st:+d}<br>{"tnum" if tnum else "pnum"}</td>'
                    f'<td class="m">{sizes}</td><td><div style="font-family:{ff};font-style:{style};font-weight:{wt};font-size:{sz}px;line-height:{lh}px;'
                    f'letter-spacing:{tr}em;font-feature-settings:{feat}">{SAMPLES[role]}</div></td></tr>')
    p = P["light"]
    html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;background:{p['ground']};color:{p['ink']};font-family:"Schibsted Grotesk"}} .wrap{{padding:40px 48px}}
h1{{font-family:"Shippori Mincho";font-weight:500;font-size:30px;margin:0 0 6px}} .sub{{font-size:14px;line-height:21px;color:{p['ink-2']};margin:0 0 20px;max-width:1200px}}
table{{border-collapse:collapse;width:100%}} td,th{{border-bottom:1px solid {p['hairline']};padding:12px 16px 12px 0;vertical-align:middle;text-align:left}}
th{{font-size:12px;color:{p['ink-3']};font-weight:500}} .r{{font-size:14px;font-weight:600;width:200px}} .r span{{font-weight:400;color:{p['ink-3']};font-size:12px}}
.m{{font-size:12px;color:{p['ink-2']};width:150px;font-feature-settings:"tnum"}}
.tn{{display:flex;gap:48px;margin-top:22px;font-size:13px;color:{p['ink-2']}}} .tn b{{display:block;font-size:28px;color:{p['ink']};font-weight:500;line-height:34px}}
.foot{{font-size:11px;color:{p['ink-3']};margin-top:18px}}
</style></head><body><div class="wrap"><h1>Type scale</h1>
<p class="sub">Shippori Mincho (serif, titles that state the finding) with Schibsted Grotesk (sans, labels and numbers). Both SIL OFL 1.1. Two modular scales from one base: text ratio 1.2 (minor third), numerals ratio 1.333 (perfect fourth). Base 16 / 17 / 18 sp for compact / medium / expanded. Sizes column = size/line height in sp for compact · medium · expanded. Samples render at compact.</p>
<table><tr><th>Role</th><th>Scale</th><th>Size/line, C · M · E</th><th>Sample</th></tr>{''.join(rows)}</table>
<div class="tn"><div><b style="font-feature-settings:'tnum'">11.08 · 9.41</b>tnum: axes, n, values that change in place (scrub)</div>
<div><b style="font-feature-settings:'pnum'">+0.42 · 7 h 23</b>pnum: static hero numbers, no gaps around the point</div>
<div><b style="font-feature-settings:'zero','tnum'">0 10 100</b>slashed zero is off; lining figures always</div></div>
<div class="foot">synthetic data · sample strings only</div></div></body></html>"""
    out = os.path.join(ROOT, "type", "type_scale.html")
    open(out, "w").write(html)
    render(out, os.path.join(ROOT, "type", "type_scale.png"), 1400, 1240, 2)

def palette_sheet():
    data = json.load(open(os.path.join(ROOT, "palette", "contrast.json")))
    ROLE_NOTE = {"ground": "screen paper", "tile": "bento tile", "sunken": "wells, plot area", "hairline": "borders, gridlines",
                 "ink": "primary text, today stone", "ink-2": "secondary text", "ink-3": "tertiary text, ticks", "stone": "reference, base",
                 "moss": "main series, above base", "clay": "brand stone, below base", "indigo": "second series, hold",
                 "ochre": "early signal edge", "sand": "REM, warm fill", "glass-tint": "glass at 80 / 90 %"}
    def panel(th):
        p = P[th]
        checks = {(c["fg"], c["bg"]): c for c in data["themes"][th]["checks"]}
        cards = []
        for k, v in p.items():
            if k not in ROLE_NOTE:
                continue
            on_t = checks.get((k, "tile"))
            r = f'{on_t["ratio"]:.2f}:1 on tile' if on_t else ""
            cards.append(f'<div class="sw"><div class="chip" style="background:{v}"></div><b>{k}</b><span>{v}</span><span>{ROLE_NOTE[k]}</span><span class="r">{r}</span></div>')
        return (f'<section style="background:{p["ground"]};color:{p["ink"]};--c3:{p["ink-3"]};--hl:{p["hairline"]}"><h2>{th.capitalize()}</h2>'
                f'<div class="grid">{"".join(cards)}</div></section>')
    p = P["light"]
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;font-family:"Schibsted Grotesk";display:flex}} section{{width:700px;padding:36px 40px;box-sizing:border-box}}
h2{{font-family:"Shippori Mincho";font-weight:500;font-size:28px;margin:0 0 18px}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:18px 14px}}
.sw{{display:flex;flex-direction:column;font-size:12px;line-height:17px}} .sw b{{font-size:13px;margin-top:8px}}
.sw span{{color:var(--c3)}} 
.chip{{height:64px;border-radius:12px;outline:1px solid var(--hl)}}
</style></head><body>{panel("light")}{panel("dark")}</body></html>"""
    out = os.path.join(ROOT, "palette", "palette.html")
    open(out, "w").write(html)
    render(out, os.path.join(ROOT, "palette", "palette.png"), 1400, 720, 2)

if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "type"), exist_ok=True)
    type_sheet(); palette_sheet(); print("specimens ok")
