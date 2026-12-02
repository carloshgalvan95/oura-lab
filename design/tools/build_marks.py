"""Writes the mark concept SVGs, the final mark set and the lockups.

All geometry lives here as plain numbers on a 64 x 64 grid, so every SVG is readable and editable by hand.
Run: python3 tools/build_marks.py
"""
import math, os
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = os.path.join(ROOT, "mark")
INK, WASHI, CLAY, CLAY_D = "#2B2A27", "#EAE5DC", "#9A5B3A", "#D08A5C"  # ink, washi ink, clay stone (light, dark)

def svg(body, vb="0 0 64 64", w=None, h=None, title="Oura Lab mark"):
    size = f' width="{w}" height="{h}"' if w else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}"{size} role="img" aria-label="{title}">\n'
            f'  <title>{title}</title>\n{body}\n</svg>\n')

# ---------- Concept C: Raked stone (record only; not the mark) ----------
# Three raked gravel lines; the stone displaces the nearest line most, the effect fades upward (ma).
def raked_line(y, amp, cx=42.0, sigma=7.5, x0=6.0, x1=58.0, n=14):
    """A raked gravel line lifted by a gaussian bump over the stone. Returns a smooth cubic path."""
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    pts = [(x, y - amp * math.exp(-((x - cx) ** 2) / (2 * sigma ** 2))) for x in xs]
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d

# Three raked lines; the stone lifts the nearest line most and the lift fades upward (ma).
C_LINES = [raked_line(17, 1.4), raked_line(27, 3.6), raked_line(37, 7.4)]
# River stone, slightly irregular and flatter at the base, right of center (fukinsei, asymmetry).
C_STONE = "M34.2 45.4 C34.2 41.6 37.6 39.4 42.3 39.4 C47.2 39.4 50.2 41.7 50.2 45.3 C50.2 48.6 47 50.2 42.1 50.2 C37.3 50.2 34.2 48.7 34.2 45.4 Z"
# Small-size variant (16 to 24 px): two lines, heavier stroke, bigger stone.
C_SMALL_LINES = [raked_line(20, 2.5, cx=43, sigma=7, x0=5, x1=59), raked_line(36, 9.0, cx=43, sigma=7, x0=5, x1=59)]
C_SMALL_STONE = "M32.4 47.2 C32.4 42.6 36.8 40 43 40 C49.4 40 53.4 42.8 53.4 47.2 C53.4 51.4 49.2 53.6 42.8 53.6 C36.4 53.6 32.4 51.4 32.4 47.2 Z"

def concept_c(line, stone, sw=3.2, small=False):
    ls, st = (C_SMALL_LINES, C_SMALL_STONE) if small else (C_LINES, C_STONE)
    sw = 6.2 if small else sw
    paths = "\n".join(f'    <path d="{d}"/>' for d in ls)
    return (f'  <g fill="none" stroke="{line}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">\n{paths}\n  </g>\n'
            f'  <path d="{st}" fill="{stone}"/>')

# ---------- Concept A: Ensō signal ----------
def _catmull(points, closed=True):
    n = len(points)
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = points[(i - 1) % n]; p1 = points[i]; p2 = points[(i + 1) % n]; p3 = points[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d + " Z"

def enso_path():
    a0, sweep, steps = math.radians(70), math.radians(300), 40
    outer, inner = [], []
    for i in range(steps + 1):
        t = i / steps
        a = a0 + sweep * t
        r = 22.0 + 0.9 * math.sin(3.1 * math.pi * t)
        base = max(0.0, math.sin(math.pi * min(t * 1.08, 0.999)))
        w = 1.2 + 5.2 * base ** 0.7
        if t > 0.8:
            w *= 1 - 0.55 * (t - 0.8) / 0.2
        w = max(w, 1.3)
        outer.append((32 + math.cos(a) * (r + w / 2), 32 - math.sin(a) * (r + w / 2)))
        inner.append((32 + math.cos(a) * (r - w / 2), 32 - math.sin(a) * (r - w / 2)))
    pts = outer + inner[::-1]
    return _catmull(pts)

ENSO_D = enso_path()
_DOT_ANGLE = math.radians(40)
DOT_X = 32 + math.cos(_DOT_ANGLE) * 22
DOT_Y = 32 - math.sin(_DOT_ANGLE) * 22
DOT_R = 3.6

def concept_a(ink, dot):
    """The chosen mark: an enso stroke and one clay dot."""
    return (
        f'  <path d="{ENSO_D}" fill="{ink}"/>\n'
        f'  <circle cx="{DOT_X:.1f}" cy="{DOT_Y:.1f}" r="{DOT_R}" fill="{dot}"/>'
    )

# ---------- Concept B: Ripple stone (mizumon) ----------
def arc(cx, cy, r, a1, a2):
    x1, y1 = cx + r * math.cos(math.radians(a1)), cy - r * math.sin(math.radians(a1))
    x2, y2 = cx + r * math.cos(math.radians(a2)), cy - r * math.sin(math.radians(a2))
    large = 1 if (a2 - a1) % 360 > 180 else 0
    return f"M{x1:.1f} {y1:.1f} A{r} {r} 0 {large} 0 {x2:.1f} {y2:.1f}"

def concept_b(ink, stone):
    cx, cy = 26, 38
    rings = [arc(cx, cy, 14, -40, 200), arc(cx, cy, 23, -25, 160)]
    paths = "\n".join(f'    <path d="{d}"/>' for d in rings)
    st = "M18.6 38.4 C18.6 34.2 21.8 31.6 26.2 31.6 C30.8 31.6 33.6 34.4 33.6 38.4 C33.6 42.2 30.6 44.6 26 44.6 C21.6 44.6 18.6 42.4 18.6 38.4 Z"
    return (f'  <g fill="none" stroke="{ink}" stroke-width="4" stroke-linecap="round">\n{paths}\n  </g>\n'
            f'  <path d="{st}" fill="{stone}"/>')

# ---------- Wordmark as outlines ----------
def text_path(text, font_path, size, x=0, y=0, tracking=0):
    blob = hb.Blob.from_file_path(font_path)
    face = hb.Face(blob); font = hb.Font(face)
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    tt = TTFont(font_path)
    upem = tt["head"].unitsPerEm
    gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
    scale = size / upem
    pen = SVGPathPen(gs)
    cx = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        g = order[info.codepoint]
        tp = TransformPen(pen, (scale, 0, 0, -scale, x + (cx + pos.x_offset) * scale, y - pos.y_offset * scale))
        gs[g].draw(tp)
        cx += pos.x_advance + tracking * upem
    width = cx * scale
    return pen.getCommands(), width

def write(name, content):
    with open(os.path.join(MARK, name), "w") as f:
        f.write(content)

def main():
    os.makedirs(os.path.join(MARK, "concepts"), exist_ok=True)
    # concepts (color, light ground)
    write("concepts/A_enso_signal.svg", svg(concept_a(INK, CLAY), title="Concept A, enso signal"))
    write("concepts/B_ripple_stone.svg", svg(concept_b(INK, CLAY), title="Concept B, ripple stone"))
    write("concepts/C_raked_stone.svg", svg(concept_c(INK, CLAY), title="Concept C, raked stone"))
    # The mark is concept A. A filled enso holds at 16 px, so the small files use the same geometry.
    write("oura-lab-mark-color-light.svg", svg(concept_a(INK, CLAY)))
    write("oura-lab-mark-color-dark.svg", svg(concept_a(WASHI, CLAY_D)))
    write("oura-lab-mark-mono.svg", svg(concept_a("currentColor", "currentColor")))
    write("oura-lab-mark-mono-ink.svg", svg(concept_a(INK, INK)))
    write("oura-lab-mark-mono-washi.svg", svg(concept_a(WASHI, WASHI)))
    write("oura-lab-mark-small-color-light.svg", svg(concept_a(INK, CLAY), title="Oura Lab mark, small sizes"))
    write("oura-lab-mark-small-color-dark.svg", svg(concept_a(WASHI, CLAY_D), title="Oura Lab mark, small sizes"))
    write("oura-lab-mark-small-mono.svg", svg(concept_a("currentColor", "currentColor"), title="Oura Lab mark, small sizes"))
    # lockups: wordmark in Shippori Mincho Medium, outlined
    font = os.path.join(ROOT, "fonts", "ShipporiMincho-Medium-latin.ttf")
    for theme, ink, stone, sfx in (("light", INK, CLAY, "light"), ("dark", WASHI, CLAY_D, "dark")):
        d, w = text_path("Oura Lab", font, 40, x=0, y=0, tracking=0.01)
        # horizontal: mark 64 tall, text baseline aligned to the stone baseline
        mark = concept_a(ink, stone)
        total_w = 64 + 18 + w + 4
        body = (f'  <g>\n{mark}\n  </g>\n'
                f'  <path transform="translate(82 46)" d="{d}" fill="{ink}"/>')
        write(f"oura-lab-lockup-horizontal-{sfx}.svg", svg(body, vb=f"0 0 {total_w:.0f} 64", title="Oura Lab"))
        # stacked
        d2, w2 = text_path("Oura Lab", font, 30, tracking=0.01)
        sw = max(w2, 96) + 8
        body2 = (f'  <g transform="translate({(sw - 96) / 2:.1f} 0) scale(1.5)">\n{mark}\n  </g>\n'
                 f'  <path transform="translate({(sw - w2) / 2:.1f} 128)" d="{d2}" fill="{ink}"/>')
        write(f"oura-lab-lockup-stacked-{sfx}.svg", svg(body2, vb=f"0 0 {sw:.0f} 140", title="Oura Lab"))
        # wordmark only
        write(f"oura-lab-wordmark-{sfx}.svg", svg(f'  <path transform="translate(2 38)" d="{d}" fill="{ink}"/>', vb=f"0 0 {w + 4:.0f} 50", title="Oura Lab"))
    print("marks written")

if __name__ == "__main__":
    main()
