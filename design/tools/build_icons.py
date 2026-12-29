"""App icons: Android adaptive layers (SVG, VectorDrawable XML, 432 px PNG) and PWA icons, light and dark.

Android launchers do not swap icons by theme; the light set is the default launcher icon,
the monochrome layer feeds Android 13+ themed icons, and the dark set is offered for the
dark launcher preview and the dark favicon. Geometry is reused from build_marks.py.
Run: python3 tools/build_icons.py
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_marks import CLAY, CLAY_D, DOT_R, DOT_X, DOT_Y, ENSO_D, INK, WASHI
from sheet_common import ROOT

# The icon keeps the concept A colors on purpose. The app palette changes with the design
# direction; the icon does not, so these values are pinned and not read from the palette.
THEMES = {
    "light": dict(bg="#F4F0E8", line=INK, stone=CLAY),
    "dark": dict(bg="#1C1B19", line=WASHI, stone=CLAY_D),
}
CX, CY = 32.0, 32.0  # center of the enso on its 64 grid
A = os.path.join(ROOT, "icons", "android"); W_ = os.path.join(ROOT, "icons", "pwa"); PNG = os.path.join(ROOT, "icons", "png")

def mark_group(line, stone, cx, cy, s, small=False, sw=3.2):
    """Place the enso mark. small and sw stay in the signature so callers do not change."""
    del small, sw
    return (
        f'<g transform="translate({cx} {cy}) scale({s}) translate({-CX} {-CY})">'
        f'<path d="{ENSO_D}" fill="{line}"/>'
        f'<circle cx="{DOT_X:.1f}" cy="{DOT_Y:.1f}" r="{DOT_R}" fill="{stone}"/></g>'
    )

def circle_path(cx, cy, r):
    """Two arcs, because a VectorDrawable has no circle element."""
    return (
        f"M{cx - r:.1f},{cy} "
        f"A{r:.1f},{r:.1f} 0 1 0 {cx + r:.1f},{cy} "
        f"A{r:.1f},{r:.1f} 0 1 0 {cx - r:.1f},{cy} Z"
    )

def svg(vb, body, w=None):
    size = f' width="{w}" height="{w}"' if w else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}"{size}>{body}</svg>\n'

def write(path, s):
    open(path, "w").write(s)
    return path

def to_png(svg_path, png_path, px, transparent=True):
    from render import render
    html = png_path + ".tmp.html"
    open(html, "w").write(f'<!doctype html><html><body style="margin:0;background:transparent"><img src="file://{svg_path}" width="{px}" height="{px}" style="display:block"></body></html>')
    render(html, png_path, px, px, 1, transparent)
    os.remove(html)

# Android adaptive icon: 108 dp canvas, 66 dp safe circle. Mark is 48 dp wide, diagonal 59 dp.
S_ADAPT = 0.88
def vector_drawable(t, layer):
    """VectorDrawable XML for one layer (Android resources, 108 dp)."""
    hdr = '<?xml version="1.0" encoding="utf-8"?>\n<vector xmlns:android="http://schemas.android.com/apk/res/android"\n    android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n'
    if layer == "background":
        return hdr + f'    <path android:fillColor="{t["bg"]}" android:pathData="M0,0h108v108h-108z"/>\n</vector>\n'
    line, stone = (t["line"], t["stone"]) if layer == "foreground" else ("#FFFFFFFF", "#FFFFFFFF")
    tx, ty = 54 - CX * S_ADAPT, 54 - CY * S_ADAPT
    body = f'    <group android:translateX="{tx:.3f}" android:translateY="{ty:.3f}" android:scaleX="{S_ADAPT}" android:scaleY="{S_ADAPT}">\n'
    body += f'        <path android:pathData="{ENSO_D}" android:fillColor="{line}"/>\n'
    body += f'        <path android:pathData="{circle_path(DOT_X, DOT_Y, DOT_R)}" android:fillColor="{stone}"/>\n    </group>\n'
    return hdr + body + "</vector>\n"

def brand_vector(layer):
    """VectorDrawable of one in-app mark layer on the 64 unit grid. White, so the app tints it from the palette."""
    hdr = '<?xml version="1.0" encoding="utf-8"?>\n<vector xmlns:android="http://schemas.android.com/apk/res/android"\n    android:width="64dp" android:height="64dp" android:viewportWidth="64" android:viewportHeight="64">\n'
    path = ENSO_D if layer == "lines" else circle_path(DOT_X, DOT_Y, DOT_R)
    return hdr + f'    <path android:pathData="{path}" android:fillColor="#FFFFFFFF"/>\n</vector>\n'

def build(svg_only=False):
    out = []
    for th, t in THEMES.items():
        bg = write(f"{A}/ic_launcher_background_{th}.svg", svg(108, f'<rect width="108" height="108" fill="{t["bg"]}"/>'))
        fg = write(f"{A}/ic_launcher_foreground_{th}.svg", svg(108, mark_group(t["line"], t["stone"], 54, 54, S_ADAPT)))
        write(f"{A}/ic_launcher_background_{th}.xml", vector_drawable(t, "background"))
        write(f"{A}/ic_launcher_foreground_{th}.xml", vector_drawable(t, "foreground"))
        if not svg_only:
            to_png(bg, f"{PNG}/android_background_{th}_432.png", 432)
            to_png(fg, f"{PNG}/android_foreground_{th}_432.png", 432)
        # PWA any: rounded square, mark 62 % wide; maskable: full bleed, mark inside the 80 % safe circle.
        anyi = write(f"{W_}/icon-any-{th}.svg", svg(512, f'<rect width="512" height="512" rx="112" fill="{t["bg"]}"/>' + mark_group(t["line"], t["stone"], 256, 256, 6.1)))
        mask = write(f"{W_}/icon-maskable-{th}.svg", svg(512, f'<rect width="512" height="512" fill="{t["bg"]}"/>' + mark_group(t["line"], t["stone"], 256, 256, 5.0)))
        apple = write(f"{W_}/apple-touch-icon-{th}.svg", svg(180, f'<rect width="180" height="180" fill="{t["bg"]}"/>' + mark_group(t["line"], t["stone"], 90, 90, 1.95)))
        if not svg_only:
            for px in (192, 512):
                to_png(anyi, f"{W_}/icon-{px}-{th}.png", px)
                to_png(mask, f"{W_}/icon-maskable-{px}-{th}.png", px)
            to_png(apple, f"{W_}/apple-touch-icon-180-{th}.png", 180)
    write(f"{A}/brand_mark_lines.xml", brand_vector("lines"))
    write(f"{A}/brand_mark_stone.xml", brand_vector("stone"))
    mono = write(f"{A}/ic_launcher_monochrome.svg", svg(108, mark_group("#000", "#000", 54, 54, S_ADAPT)))
    write(f"{A}/ic_launcher_monochrome.xml", vector_drawable(THEMES["light"], "monochrome"))
    if not svg_only:
        to_png(mono, f"{PNG}/android_monochrome_432.png", 432)
    write(f"{A}/ic_launcher.xml", """<?xml version="1.0" encoding="utf-8"?>
<!-- res/mipmap-anydpi-v26/ic_launcher.xml. Copy ic_launcher_background_light.xml and
     ic_launcher_foreground_light.xml into res/drawable as ic_launcher_background.xml and
     ic_launcher_foreground.xml. The monochrome layer powers Android 13+ themed icons. -->
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background"/>
    <foreground android:drawable="@drawable/ic_launcher_foreground"/>
    <monochrome android:drawable="@drawable/ic_launcher_monochrome"/>
</adaptive-icon>
""")
    # Favicon: small variant, follows the browser color scheme.
    L, D = THEMES["light"], THEMES["dark"]
    fav = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><style>'
           f'.l{{fill:{L["line"]}}} .s{{fill:{L["stone"]}}} .b{{fill:{L["bg"]}}}'
           f'@media (prefers-color-scheme: dark){{.l{{fill:{D["line"]}}} .s{{fill:{D["stone"]}}} .b{{fill:{D["bg"]}}}}}</style>'
           f'<rect class="b" width="64" height="64" rx="14"/>'
           f'<g transform="translate(32 32) scale(0.86) translate(-32 -32)">'
           f'<path class="l" d="{ENSO_D}"/><circle class="s" cx="{DOT_X:.1f}" cy="{DOT_Y:.1f}" r="{DOT_R}"/></g></svg>\n')
    write(f"{W_}/favicon.svg", fav)
    write(f"{W_}/manifest.webmanifest.example.json", """{
  "name": "Oura Lab",
  "short_name": "Oura Lab",
  "lang": "en",
  "display": "standalone",
  "start_url": "/",
  "background_color": "#F4F0E8",
  "theme_color": "#F4F0E8",
  "icons": [
    { "src": "icon-192-light.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
    { "src": "icon-512-light.png", "sizes": "512x512", "type": "image/png", "purpose": "any" },
    { "src": "icon-maskable-192-light.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable" },
    { "src": "icon-maskable-512-light.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
""")

if __name__ == "__main__":
    build(svg_only="--svg-only" in sys.argv)
    print("icons ok")
