"""Mark concepts contact sheet: mark/concepts_contact_sheet.html and .png"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, read, sized
from render import render

CONCEPTS = [
    ("A", "Enso signal", "Chosen. One brush circle left open; the gap holds today's point.", "concepts/A_enso_signal.svg", None),
    ("B", "Ripple stone", "Rejected. A stone and open arcs. It reads as a radio glyph at 16 to 24 px.", "concepts/B_ripple_stone.svg", None),
    ("C", "Raked stone", "Rejected. The designer recommended this. Three raked lines lift over one stone.", "concepts/C_raked_stone.svg", None),
]

def recolor_dark(svg):
    return svg.replace("#2B2A27", "#EAE5DC").replace("#9A5B3A", "#D08A5C")

rows = []
for key, name, idea, path, small in CONCEPTS:
    s = read(os.path.join("mark", path))
    sm = read(os.path.join("mark", small)) if small else s
    sizes = "".join(f'<div class="sz"><div class="box" style="width:{p}px;height:{p}px">{sized(sm if p <= 24 else s, p)}</div><span>{p}</span></div>' for p in (64, 32, 24, 16))
    sizes_d = "".join(f'<div class="sz"><div class="box" style="width:{p}px;height:{p}px">{sized(recolor_dark(sm if p <= 24 else s), p)}</div><span>{p}</span></div>' for p in (64, 32, 24, 16))
    rec = '<b class="rec">Chosen</b>' if key == "A" else ""
    rows.append(f"""
<section class="row">
  <div class="meta"><div class="key">{key}</div><h2>{name}</h2>{rec}<p>{idea}</p></div>
  <div class="hero light">{sized(s, 200)}</div>
  <div class="hero dark">{sized(recolor_dark(s), 200)}</div>
  <div class="ladder light">{sizes}</div>
  <div class="ladder dark">{sizes_d}</div>
</section>""")

html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_css("../fonts")}
body{{margin:0;background:#F4F0E8;color:#2B2A27;font-family:"Schibsted Grotesk";}}
.wrap{{padding:48px 56px}}
h1{{font-family:"Shippori Mincho";font-weight:500;font-size:34px;margin:0 0 6px}}
.sub{{color:#5E5A52;font-size:15px;margin:0 0 32px}}
.row{{display:grid;grid-template-columns:230px 240px 240px 1fr 1fr;gap:16px;align-items:stretch;margin-bottom:16px}}
.meta{{padding:16px 0}}
.key{{font-size:13px;color:#625D55;letter-spacing:.08em}}
h2{{font-family:"Shippori Mincho";font-weight:500;font-size:23px;margin:4px 0 8px}}
.meta p{{font-size:14px;line-height:20px;color:#5E5A52;margin:8px 0 0}}
.rec{{display:inline-block;font-size:12px;font-weight:600;color:#2B2A27;border:1px solid #2B2A27;border-radius:3px;padding:2px 6px}}
.hero{{display:flex;align-items:center;justify-content:center;border-radius:6px;height:240px}}
.light{{background:#ECE6DA}} .dark{{background:#262421;color:#9A9488}}
.ladder{{display:flex;gap:22px;align-items:flex-end;justify-content:center;padding:0 16px 24px;border-radius:6px}}
.sz{{display:flex;flex-direction:column;align-items:center;gap:8px}}
.sz span{{font-size:11px;color:#625D55;font-feature-settings:"tnum"}} .dark .sz span{{color:#9A9083}}
.foot{{font-size:12px;color:#625D55;margin-top:20px}}
</style></head><body><div class="wrap">
<h1>Oura Lab, mark concepts</h1>
<p class="sub">Three marks on a 64 unit grid. Color, 200 px, then 64, 32, 24 and 16 px. A is the mark. B and C are a record only.</p>
{''.join(rows)}
<div class="foot">Ink #2B2A27 / washi ink #EAE5DC; stone in clay #9A5B3A (light) and #D08A5C (dark). No third-party marks referenced.</div>
</div></body></html>"""
out = os.path.join(ROOT, "mark", "concepts_contact_sheet.html")
open(out, "w").write(html)
render(out, os.path.join(ROOT, "mark", "concepts_contact_sheet.png"), 1400, 960, 2)
print("ok")
