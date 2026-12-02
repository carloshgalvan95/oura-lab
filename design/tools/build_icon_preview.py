"""Icon previews: icons/icon_previews.html and .png (launcher masks, themed icon, PWA, favicon sizes)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_common import ROOT, font_css, palette
from render import render

P = palette()
def rd(rel):
    s = open(os.path.join(ROOT, rel)).read()
    return s[s.index("<svg"):]

def adaptive(th, mask, px=96, themed=False):
    clip = {"circle": "50%", "squircle": "32%", "rounded": "18%"}[mask]
    if themed:
        bg = "#D8E0CF" if th == "light" else "#2E3529"
        fg = rd("icons/android/ic_launcher_monochrome.svg").replace("#000", "#3B4A35" if th == "light" else "#C9D6BD")
    else:
        bg = None; fg = rd(f"icons/android/ic_launcher_foreground_{th}.svg")
    back = f'<div style="position:absolute;inset:0;background:{bg}"></div>' if bg else f'<div style="position:absolute;inset:0">{rd(f"icons/android/ic_launcher_background_{th}.svg")}</div>'
    # the 108 canvas is shown at 72/108 of the icon: launchers crop to the inner 72 dp
    big = px * 108 / 72
    off = -(big - px) / 2
    return (f'<div class="ic" style="width:{px}px;height:{px}px;border-radius:{clip}">'
            f'<div style="position:absolute;left:{off}px;top:{off}px;width:{big}px;height:{big}px">{back}<div style="position:absolute;inset:0">{fg}</div></div></div>')

def panel(th):
    p = P[th]
    row1 = "".join(f'<figure>{adaptive(th, m)}<figcaption>{m}</figcaption></figure>' for m in ("circle", "squircle", "rounded"))
    row1 += f'<figure>{adaptive(th, "circle", themed=True)}<figcaption>themed (monochrome)</figcaption></figure>'
    pwa = (f'<figure><img src="pwa/icon-192-{th}.png" width="96"><figcaption>PWA any 192</figcaption></figure>'
           f'<figure><img src="pwa/icon-maskable-192-{th}.png" width="96" style="border-radius:50%"><figcaption>maskable, circle crop</figcaption></figure>'
           f'<figure><img src="pwa/apple-touch-icon-180-{th}.png" width="96" style="border-radius:22%"><figcaption>apple-touch 180</figcaption></figure>')
    fav = "".join(f'<figure><div class="fav" style="width:{s}px;height:{s}px">{rd("icons/pwa/favicon.svg")}</div><figcaption>{s} px</figcaption></figure>' for s in (16, 24, 32, 48))
    layers = (f'<figure><div class="lay">{rd(f"icons/android/ic_launcher_background_{th}.svg")}</div><figcaption>background</figcaption></figure>'
              f'<figure><div class="lay chk">{rd(f"icons/android/ic_launcher_foreground_{th}.svg")}<i class="safe"></i></div><figcaption>foreground, 66 dp safe circle</figcaption></figure>'
              f'<figure><div class="lay chk">{rd("icons/android/ic_launcher_monochrome.svg")}<i class="safe"></i></div><figcaption>monochrome</figcaption></figure>')
    return (f'<section class="{th}" style="background:{"#D2C9B9" if th == "light" else "#0E0D0C"};color:{p["ink"]};--cap:{p["ink-2"]};--hl:{p["hairline"]};--sk:{p["sunken"]}">'
            f'<h2>{th.capitalize()} set, shown on a {th} wallpaper</h2><h3>Android adaptive, launcher masks</h3><div class="row">{row1}</div>'
            f'<h3>Layers, 108 dp canvas</h3><div class="row">{layers}</div>'
            f'<h3>PWA and iPhone home screen</h3><div class="row">{pwa}</div>'
            f'<h3>Favicon, small mark (rendered in the light scheme; it swaps colors under prefers-color-scheme: dark)</h3><div class="row fv">{fav}</div></section>')

html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{font_css("../fonts")}
body{{margin:0;font-family:"Schibsted Grotesk";display:flex}}
section{{width:700px;padding:36px 40px;box-sizing:border-box}} h2{{font-family:"Shippori Mincho";font-weight:500;font-size:28px;margin:0 0 8px}}
h3{{font-size:13px;font-weight:600;margin:24px 0 12px;letter-spacing:.02em}}
.row{{display:flex;gap:28px;align-items:flex-end}} figure{{margin:0;display:flex;flex-direction:column;align-items:center}}
figcaption{{font-size:12px;color:var(--cap);margin-top:8px;text-align:center;max-width:130px}}
.ic{{position:relative;overflow:hidden}} .ic svg,.lay svg,.fav svg{{width:100%;height:100%;display:block}}
.lay{{position:relative;width:108px;height:108px;outline:1px solid var(--hl)}}
.chk{{background:repeating-conic-gradient(var(--sk) 0 25%,transparent 0 50%) 0 0/12px 12px}}
.safe{{position:absolute;left:21px;top:21px;width:66px;height:66px;border-radius:50%;outline:1px dashed #9A5B3A}}
.dark .safe{{outline-color:#D08A5C}}
.fv{{align-items:flex-end}}
</style></head><body>{panel("light")}{panel("dark")}</body></html>"""
out = os.path.join(ROOT, "icons", "icon_previews.html")
open(out, "w").write(html)
render(out, os.path.join(ROOT, "icons", "icon_previews.png"), 1400, 800, 2)
print("preview ok")
