"""Internal QA contact sheet of every PNG deliverable: _qa/contact_sheet.html and .png."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render

p = palette()["light"]
pngs = []
for d, _, fs in sorted(os.walk(ROOT)):
    if "/_qa" in d or "/fonts" in d:
        continue
    for f in sorted(fs):
        if f.endswith(".png"):
            pngs.append(os.path.relpath(os.path.join(d, f), ROOT))
cells = "".join(f'<figure><div class="im"><img src="../{r}"></div><figcaption>{r}</figcaption></figure>' for r in pngs)
cols = 7
rows = -(-len(pngs) // cols)
H = 120 + rows * 232
html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;background:{p['sunken']};font-family:"Schibsted Grotesk";color:{p['ink']}}} .wrap{{padding:32px 36px}}
h1{{font-family:"Shippori Mincho";font-weight:500;font-size:26px;margin:0 0 4px}} .sub{{font-size:13px;color:{p['ink-2']};margin:0 0 18px}}
.grid{{display:grid;grid-template-columns:repeat({cols},1fr);gap:16px}} figure{{margin:0}}
.im{{height:180px;background:repeating-conic-gradient(#d8d0c2 0 25%,#e6dfd2 0 50%) 0 0/12px 12px;border-radius:8px;display:flex;align-items:center;justify-content:center;overflow:hidden;outline:1px solid {p['hairline']}}}
img{{max-width:100%;max-height:180px;display:block}} figcaption{{font-size:11px;color:{p['ink-2']};margin-top:6px;word-break:break-all;line-height:14px}}
</style></head><body><div class="wrap"><h1>QA contact sheet (internal)</h1>
<p class="sub">{len(pngs)} PNG files · synthetic data only · checked for clipping, overlap and contrast by eye; chunks checked by tools/clean_png.py --check</p>
<div class="grid">{cells}</div></div></body></html>"""
os.makedirs(os.path.join(ROOT, "_qa"), exist_ok=True)
out = os.path.join(ROOT, "_qa", "contact_sheet.html")
open(out, "w").write(html)
render(out, os.path.join(ROOT, "_qa", "contact_sheet.png"), 1600, H, 1.5)
print(len(pngs), "files")
