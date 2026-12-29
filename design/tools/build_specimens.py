"""Type specimen (type/type_scale.html/.png) and palette swatches (palette/palette.html/.png), light and dark."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render
import build_tokens as T

P = palette()
SAMPLES = {
    "title-screen": "Recovery held through the week", "title-card": "9 of 28 nights in the push zone",
    "metric-xl": "\u22120.85", "metric-l": "1.23 kg",
    "body-strong": "Sleep timing coincided with a higher index.", "body": "Nights with habit-a sat higher on average.",
    "caption": "n 28 \u00b7 Last sync Dec 28, 07:40", "annotation": "An association, not a cause.",
    "kicker": "Recovery \u00b7 n 28", "micro": "Dec 1   Dec 14   Today",
}

def type_sheet():
    rows = []
    for role, (fam, wt, sizes, tr, feat, upper) in T.ROLES.items():
        size_text = " \u00b7 ".join(f"{a}/{b}" for a, b in sizes)
        family = {"serif": "Fraunces", "sans": "DM Sans", "sans-italic": "DM Sans Italic"}[fam]
        ff = "'Fraunces'" if fam == "serif" else "'DM Sans'"
        style = "italic" if fam == "sans-italic" else "normal"
        features = ",".join(f"'{x.strip()}'" for x in feat.split(",")) if feat else "normal"
        sz, lh = sizes[0]
        case = "uppercase" if upper else "none"
        rows.append(f'<tr><td class="r">{role}<br><span>{family} {wt}</span></td><td class="m">{feat or "default figures"}<br>{tr:+.3f} em</td>'
                    f'<td class="m">{size_text}</td><td><div style="font-family:{ff};font-style:{style};font-weight:{wt};font-size:{sz}px;line-height:{lh}px;'
                    f'letter-spacing:{tr}em;text-transform:{case};font-feature-settings:{features}">{SAMPLES[role]}</div></td></tr>')
    p = P["light"]
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;background:{p['ground']};color:{p['ink']};font-family:"DM Sans"}} .wrap{{padding:40px 48px}}
h1{{font-family:"Fraunces";font-weight:600;font-size:30px;margin:0 0 6px}} .sub{{font-size:14px;line-height:21px;color:{p['ink-2']};margin:0 0 20px;max-width:1200px}}
table{{border-collapse:collapse;width:100%}} td,th{{border-bottom:1px solid {p['hairline']};padding:12px 16px 12px 0;vertical-align:middle;text-align:left}}
th{{font-size:12px;color:{p['ink-3']};font-weight:500}} .r{{font-size:14px;font-weight:600;width:200px}} .r span{{font-weight:400;color:{p['ink-3']};font-size:12px}}
.m{{font-size:12px;color:{p['ink-2']};width:150px}}
.foot{{font-size:11px;color:{p['ink-3']};margin-top:18px}}
</style></head><body><div class="wrap"><h1>Type scale</h1>
<p class="sub">Fraunces (serif, titles that state the finding) with DM Sans (labels, numbers, body). Both SIL OFL 1.1. Sizes are written out per size class: size/line height in sp for compact \u00b7 medium \u00b7 expanded. Samples render at compact. The minus sign is U+2212.</p>
<table><tr><th>Role</th><th>Figures, tracking</th><th>Size/line, C \u00b7 M \u00b7 E</th><th>Sample</th></tr>{''.join(rows)}</table>
<div class="foot">synthetic data \u00b7 sample strings only</div></div></body></html>"""
    out = os.path.join(ROOT, "type", "type_scale.html")
    open(out, "w").write(html)
    render(out, os.path.join(ROOT, "type", "type_scale.png"), 1400, 900, 2)

def palette_sheet():
    data = json.load(open(os.path.join(ROOT, "palette", "contrast.json")))
    ROLE_NOTE = {"ground": "screen paper", "tile": "story card", "well": "plot wells, selected day", "hairline": "borders, gridlines",
                 "ink": "primary text, today stone", "ink-2": "secondary text", "ink-3": "tertiary text, ticks", "stone": "hold, raw points",
                 "moss": "recover, main series", "clay": "push, below zero", "indigo": "second line series only",
                 "ochre": "stale banner, early signal", "sand": "skeleton, empty lines", "nav-active-pill-fg": "active nav label",
                 "cta-on-moss": "text on a moss button"}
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
body{{margin:0;font-family:"DM Sans";display:flex}} section{{width:700px;padding:36px 40px;box-sizing:border-box}}
h2{{font-family:"Fraunces";font-weight:600;font-size:28px;margin:0 0 18px}}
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
