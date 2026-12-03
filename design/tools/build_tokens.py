"""Single source for Oura Lab tokens. Writes:
  tokens/design-tokens.json W3C Design Tokens (DTCG Format Module 2025.10)
  tokens/tokens.css         CSS custom properties for the PWA and the HTML mocks
  tokens/OuraLabTokens.kt   Compose reference snippet (Color, Type, Motion, Shape, Space)
Run: python3 tools/build_tokens.py   (after tools/palette.py)
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette import PALETTE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- type ----------------
# Two modular scales (Mickey's dual-ratio idea, Etesie): text ratio 1.2 (minor third), numeral ratio 1.333 (perfect fourth).
# Base rises with the window size class: 16 compact, 17 medium, 18 expanded. Ratios never change.
TEXT_RATIO, NUM_RATIO = 1.2, 1.333
BASES = {"compact": 16, "medium": 17, "expanded": 18}
BASE = 16
# role: (scale, step, family, weight, line-height multiplier, tracking em, tnum)
ROLES = {
    "display":       ("text", 4, "serif", 500, 1.18, -0.005, False),  # 33 compact: screen title on expanded and medium
    "title-screen":  ("text", 3, "serif", 500, 1.28, 0.0,    False),  # 28: the finding, phone and cover
    "title-section": ("text", 2, "serif", 500, 1.32, 0.0,    False),  # 23: detail chart title
    "title-tile":    ("text", 1, "serif", 500, 1.30, 0.0,    False),  # 19: hero tile heading
    "body":          ("text", 0, "sans",  400, 1.50, 0.0,    False),  # 16
    "body-strong":   ("text", 0, "sans",  600, 1.50, 0.0,    False),
    "label":         ("text", -1, "sans", 500, 1.38, 0.01,   False),  # 13: tile labels
    "caption":       ("text", -1, "sans", 400, 1.46, 0.005,  False),  # 13: captions on paper
    "annotation":    ("text", -1, "sans-italic", 400, 1.38, 0.0, False),
    "micro":         ("text", -2, "sans", 500, 1.45, 0.02,   True),   # 11: axis ticks, n, never smaller
    "metric-m":      ("num", 1, "sans", 500, 1.15, 0.0,     True),    # 21
    "metric-l":      ("num", 2, "sans", 500, 1.15, -0.01,   False),    # 28: 1x1 tile number
    "metric-xl":     ("num", 3, "sans", 500, 1.12, -0.01,   False),    # 38: hero tile number
    "metric-2xl":    ("num", 4, "sans", 500, 1.10, -0.015,  False),    # 51: detail pane number on expanded
}
FAMILIES = {
    "serif": ["Shippori Mincho", "Noto Serif", "serif"],
    "sans": ["Schibsted Grotesk", "Roboto", "Helvetica Neue", "sans-serif"],
    "sans-italic": ["Schibsted Grotesk", "Roboto", "Helvetica Neue", "sans-serif"],
}

def role_size(role, base=BASE):
    sc, st, *_ = ROLES[role]
    return round(base * (TEXT_RATIO if sc == "text" else NUM_RATIO) ** st)

def role_lh(role, base=BASE):
    sz = role_size(role, base)
    return int(math.ceil(sz * ROLES[role][4] / 2.0) * 2)  # round up to the 2dp half-grid

# ---------------- space, radius, layout ----------------
SPACE = {"0": 0, "2xs": 2, "xs": 4, "s": 8, "m": 12, "l": 16, "xl": 20, "2xl": 24, "3xl": 32, "4xl": 48, "5xl": 64}
LAYOUT = {"gutter": 16, "tile-padding": 20, "section-gap": 48, "title-gap": 24, "screen-top-ma": 48,
          "crease-ma": 48, "nav-height": 56, "nav-clearance": 96, "rail-width": 88}
PLOT_ASPECT = {"compact": 1.8, "medium": 2.2, "expanded": 2.0}
SIZE = {"column-min": 10}
RADIUS = {"none": 0, "xs": 4, "inner": 8, "m": 12, "tile": 28, "sheet": 28, "full": 999}
# Window size classes (Android, Verified): width compact < 600, medium 600..839, expanded 840..1199
SIZE_CLASSES = {
    "compact":  {"min": 0,   "max": 599,  "columns": 2, "margin": 20, "gutter": 16, "type-base": 16,
                 "targets": "phones 360 to 430 dp, Fold8 cover 475 x 751 dp"},
    "medium":   {"min": 600, "max": 839,  "columns": 4, "margin": 24, "gutter": 16, "type-base": 17,
                 "targets": "Fold8 inner portrait 704 x 933 dp (hinge horizontal at y 466)"},
    "expanded": {"min": 840, "max": 1199, "columns": 4, "margin": 24, "gutter": 16, "type-base": 18,
                 "targets": "Fold8 inner landscape 933 x 704 dp (hinge vertical at x 466), two panes of 2 columns"},
}

# ---------------- chart strokes ----------------
STROKE = {"hairline": 1, "data-secondary": 1.5, "sparkline": 1.5, "data-primary": 2, "hero": 2.5,
          "point": 5, "point-halo": 1.5, "today": 9, "today-halo": 2, "dash-on": 6, "dash-off": 4,
          "ref-dash-on": 3, "ref-dash-off": 4, "hatch-gap": 4, "hatch-width": 1, "pebble": 4}

# ---------------- motion ----------------
DURATION = {"instant": 0, "quick": 120, "out": 150, "short": 200, "sheet": 320, "mist-in": 350,
            "rake-sweep": 360, "bloom-pane": 400, "bloom": 500, "rake-draw": 650, "ripple": 700,
            "rake-stagger": 90, "stone-stagger": 70, "stone-pause": 100, "ripple-stagger": 60}
EASING = {
    "sumi-out": [0.3, 0.0, 0.2, 1.0],        # mist in, content entering
    "brush":    [0.55, 0.0, 0.25, 1.0],      # rake line draw: slow load, long glide
    "rake":     [0.15, 0.45, 0.25, 1.0],     # rake sweep and ripple rings: quick start, long decay
    "bloom":    [0.05, 0.7, 0.1, 1.0],       # ink bloom; equals M3 emphasized decelerate
    "shoji":    [0.32, 0.72, 0.0, 1.0],      # glass sheet slide
    "exit":     [0.4, 0.0, 1.0, 1.0],        # anything leaving
}
SPRING = {"stone": {"dampingRatio": 1.0, "stiffness": 240.0},   # stone placement: critically damped, no bounce
          "reflow": {"dampingRatio": 1.0, "stiffness": 170.0}}  # fold and unfold tile reflow

def spring_curve(zeta, k, m=1.0, eps=0.002, dt=1 / 240):
    """Analytic spring from 0 to 1 (unit mass), critically damped when zeta == 1. Returns samples and settle ms."""
    w0 = math.sqrt(k / m)
    xs, t = [], 0.0
    while True:
        if abs(zeta - 1.0) < 1e-9:
            x = 1 - math.exp(-w0 * t) * (1 + w0 * t)
        else:
            wd = w0 * math.sqrt(1 - zeta ** 2)
            x = 1 - math.exp(-zeta * w0 * t) * (math.cos(wd * t) + zeta * w0 / wd * math.sin(wd * t))
        xs.append(x)
        if t > 0.05 and abs(1 - x) < eps:
            break
        t += dt
    return xs, round(t * 1000)

def css_linear(xs, n=20):
    idx = [round(i * (len(xs) - 1) / (n - 1)) for i in range(n)]
    vals = [xs[i] for i in idx]
    vals[0], vals[-1] = 0.0, 1.0
    return "linear(" + ", ".join(f"{v:.3f}" for v in vals) + ")"

SPRING_CURVES = {k: spring_curve(v["dampingRatio"], v["stiffness"]) for k, v in SPRING.items()}

# ---------------- glass (floating layer only; minSdk 33, so no non-blur fallback) ----------------
GLASS = {"light": {"tint": PALETTE["light"]["glass-tint"], "regular": 0.80, "dense": 0.90, "blur": 24,
                   "border": ("#FFFFFF", 0.24), "highlight": ("#FFFFFF", 0.40), "scrim": ("#2B2A27", 0.36)},
         "dark":  {"tint": PALETTE["dark"]["glass-tint"], "regular": 0.80, "dense": 0.90, "blur": 24,
                   "border": ("#EAE5DC", 0.16), "highlight": ("#EAE5DC", 0.10), "scrim": ("#000000", 0.40)}}

def color(hexv, alpha=None):
    h = hexv.lstrip("#")
    comps = [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]
    v = {"colorSpace": "srgb", "components": comps, "hex": "#" + h.lower()}
    if alpha is not None and alpha < 1:
        v["alpha"] = alpha
    return {"$type": "color", "$value": v}

def dim(v, unit="px"):
    return {"$type": "dimension", "$value": {"value": v, "unit": unit}}

def dur(v):
    return {"$type": "duration", "$value": {"value": v, "unit": "ms"}}

def build_json():
    t = {"$description": "Oura Lab design tokens, DTCG Format Module 2025.10. 1 px here equals 1 dp (Android) or 1 CSS px (PWA); type sizes are sp on Android.",
         "color": {}}
    for theme, p in PALETTE.items():
        g = {k: color(v) for k, v in p.items() if k != "glass-tint"}
        gl = GLASS[theme]
        g["glass"] = {
            "regular": color(gl["tint"], gl["regular"]),
            "dense": color(gl["tint"], gl["dense"]),
            "border": color(gl["border"][0], gl["border"][1]),
            "highlight": color(gl["highlight"][0], gl["highlight"][1]),
            "scrim": color(gl["scrim"][0], gl["scrim"][1]),
        }
        ref = lambda k: {"$type": "color", "$value": "{color.%s.%s}" % (theme, k)}
        g["data"] = {
            "series": ref("moss"), "series-2": ref("indigo"), "series-3": ref("stone"), "series-4": ref("ochre"),
            "today": ref("ink"), "reference": ref("stone"),
            "push": ref("moss"), "hold": ref("indigo"), "recover": ref("clay"),
            "early-hatch": color(p["moss"], 0.55),
            "early-region": color(p["ink-3"], 0.28),
            "raw-point": color(p["ink-3"], 0.55),
            "weekend-hatch": color(p["ink-3"], 0.6),
            "band": color(p["moss"], 0.18), "base-band": color(p["ink"], 0.05 if theme == "light" else 0.07),
            "sleep-deep": ref("ink"), "sleep-light": ref("stone"), "sleep-rem": ref("sand"), "sleep-awake": ref("tile"),
        }
        g["brand"] = {"mark-lines": ref("ink"), "mark-stone": ref("clay")}
        t["color"][theme] = g
    t["font"] = {"family": {k: {"$type": "fontFamily", "$value": v} for k, v in FAMILIES.items() if k != "sans-italic"},
                 "weight": {"regular": {"$type": "fontWeight", "$value": 400}, "medium": {"$type": "fontWeight", "$value": 500},
                            "semibold": {"$type": "fontWeight", "$value": 600}}}
    typo = {}
    for cls, base in BASES.items():
        typo[cls] = {"$description": f"{cls} width class, base {base}, text ratio {TEXT_RATIO}, numeral ratio {NUM_RATIO}"}
        for role, (sc, st, fam, w, lhm, ls, tnum) in ROLES.items():
            sz, lh = role_size(role, base), role_lh(role, base)
            v = {"fontFamily": "{font.family.%s}" % ("serif" if fam == "serif" else "sans"),
                 "fontSize": {"value": sz, "unit": "px"}, "fontWeight": w,
                 "letterSpacing": {"value": round(ls * sz, 2), "unit": "px"}, "lineHeight": round(lh / sz, 4)}
            ext = {"lineHeightPx": lh, "scale": sc, "step": st}
            if tnum:
                ext["fontFeatureSettings"] = "tnum"
            if fam == "sans-italic":
                ext["fontStyle"] = "italic"
            typo[cls][role] = {"$type": "typography", "$value": v, "$extensions": {"com.ouralab.type": ext}}
    t["typography"] = typo
    t["space"] = {k: dim(v) for k, v in SPACE.items()}
    t["layout"] = {k: dim(v) for k, v in LAYOUT.items()}
    t["layout"]["size-class"] = {cls: {"$description": d["targets"],
                                       "min-width": dim(d["min"]), "max-width": dim(d["max"]),
                                       "columns": {"$type": "number", "$value": d["columns"]},
                                       "margin": dim(d["margin"]), "gutter": dim(d["gutter"])} for cls, d in SIZE_CLASSES.items()}
    t["radius"] = {k: dim(v) for k, v in RADIUS.items()}
    t["stroke"] = {k: dim(v) for k, v in STROKE.items()}
    t["stroke"]["selected"] = {"$type": "dimension", "$value": "{stroke.data-secondary}"}
    t["size"] = {k: dim(v) for k, v in SIZE.items()}
    t["layout"]["plot-aspect"] = {"detail": {k: {"$type": "number", "$value": v} for k, v in PLOT_ASPECT.items()}}
    t["elevation"] = {
        "$description": "Matte everywhere: tiles are separated by tone and a 1dp hairline, never by shadow. Glass floats by blur, border and highlight only.",
        "glass-blur": dim(24),
        "max-blurred-layers": {"$type": "number", "$value": 2},
    }
    tr = lambda d, e, delay=0: {"$type": "transition", "$value": {"duration": d, "delay": {"value": delay, "unit": "ms"}, "timingFunction": e}}
    t["motion"] = {
        "duration": {k: dur(v) for k, v in DURATION.items()},
        "easing": {k: {"$type": "cubicBezier", "$value": v} for k, v in EASING.items()},
        "spring": {k: {"$type": "duration", "$value": {"value": SPRING_CURVES[k][1], "unit": "ms"},
                       "$description": "Perceived settle time; physical parameters in $extensions",
                       "$extensions": {"com.ouralab.spring": {**v, "css": css_linear(SPRING_CURVES[k][0])}}} for k, v in SPRING.items()},
        "transition": {
            "rake-sweep": tr("{motion.duration.rake-sweep}", "{motion.easing.rake}"),
            "rake-draw": tr("{motion.duration.rake-draw}", "{motion.easing.brush}", 180),
            "stone-placement": {**tr({"value": SPRING_CURVES["stone"][1], "unit": "ms"}, [0.25, 0.1, 0.25, 1.0]),
                                "$extensions": {"com.ouralab.spring": "{motion.spring.stone}"}},
            "ripple": tr("{motion.duration.ripple}", "{motion.easing.rake}"),
            "ink-bloom": tr("{motion.duration.bloom}", "{motion.easing.bloom}"),
            "mist-out": tr("{motion.duration.out}", "{motion.easing.exit}"),
            "mist-in": tr("{motion.duration.mist-in}", "{motion.easing.sumi-out}", 60),
            "sheet": tr("{motion.duration.sheet}", "{motion.easing.shoji}"),
            "reduced": tr("{motion.duration.quick}", [0.0, 0.0, 1.0, 1.0]),
            "bloom-close": tr("{motion.duration.sheet}", "{motion.easing.exit}"),
        },
        "back": {"scale-min": {"$type": "number", "$value": 0.9}},
    }
    return t

def hexa(hexv, a):
    return f"rgb({int(hexv[1:3],16)} {int(hexv[3:5],16)} {int(hexv[5:7],16)} / {a})"

def build_css():
    L = ["/* Oura Lab tokens, generated by tools/build_tokens.py. Do not edit by hand. */", ":root {"]
    def theme_vars(theme):
        p = PALETTE[theme]; gl = GLASS[theme]; out = []
        for k, v in p.items():
            if k != "glass-tint":
                out.append(f"  --ol-{k}: {v};")
        out += [f"  --ol-glass: {hexa(gl['tint'], gl['regular'])};",
                f"  --ol-glass-dense: {hexa(gl['tint'], gl['dense'])};",
                f"  --ol-glass-border: {hexa(gl['border'][0], gl['border'][1])};",
                f"  --ol-glass-highlight: {hexa(gl['highlight'][0], gl['highlight'][1])};",
                f"  --ol-scrim: {hexa(gl['scrim'][0], gl['scrim'][1])};",
                f"  --ol-band: {hexa(p['moss'], 0.18)};",
                f"  --ol-base-band: {hexa(p['ink'], 0.05 if theme == 'light' else 0.07)};",
                f"  --ol-early-region: {hexa(p['ink-3'], 0.28)};",
                f"  --ol-raw-point: {hexa(p['ink-3'], 0.55)};",
                f"  --ol-weekend-hatch: {hexa(p['ink-3'], 0.6)};",
                f"  --ol-wash-a: {hexa(p['moss'], 0.05)};",
                f"  --ol-wash-b: {hexa(p['clay'], 0.04)};"]
        return out
    L += theme_vars("light")
    q = lambda fams: ", ".join(f'"{f}"' if " " in f else f for f in fams)
    L.append(f"  --ol-font-serif: {q(FAMILIES['serif'])};")
    L.append(f"  --ol-font-sans: {q(FAMILIES['sans'])};")
    def type_vars(base, indent="  "):
        out = []
        for role, (sc, st, fam, w, lhm, ls, tnum) in ROLES.items():
            f = "serif" if fam == "serif" else "sans"
            style = "italic " if fam == "sans-italic" else ""
            out.append(f"{indent}--ol-type-{role}: {style}{w} {role_size(role, base)}px/{role_lh(role, base)}px var(--ol-font-{f});")
        return out
    L += type_vars(BASES["compact"])
    for role, r in ROLES.items():
        L.append(f"  --ol-tracking-{role}: {r[5]}em;")
    for k, v in SPACE.items():
        L.append(f"  --ol-space-{k}: {v}px;")
    for k, v in LAYOUT.items():
        L.append(f"  --ol-{k}: {v}px;")
    L.append(f"  --ol-margin: {SIZE_CLASSES['compact']['margin']}px;")
    L.append(f"  --ol-columns: {SIZE_CLASSES['compact']['columns']};")
    for k, v in RADIUS.items():
        L.append(f"  --ol-radius-{k}: {v}px;")
    for k, v in STROKE.items():
        L.append(f"  --ol-stroke-{k}: {v}px;")
    L.append("  --ol-stroke-selected: var(--ol-stroke-data-secondary);")
    for k, v in SIZE.items():
        L.append(f"  --ol-size-{k}: {v}px;")
    for k, v in PLOT_ASPECT.items():
        L.append(f"  --ol-plot-aspect-detail-{k}: {v};")
    L.append("  --ol-back-scale-min: 0.9;")
    for k, v in DURATION.items():
        L.append(f"  --ol-dur-{k}: {v}ms;")
    for k, v in EASING.items():
        L.append(f"  --ol-ease-{k}: cubic-bezier({', '.join(str(x) for x in v)});")
    for k in SPRING:
        L.append(f"  --ol-dur-spring-{k}: {SPRING_CURVES[k][1]}ms;")
        L.append(f"  --ol-ease-spring-{k}: {css_linear(SPRING_CURVES[k][0])};")
    L.append(f"  --ol-blur-glass: {GLASS['light']['blur']}px;")
    L.append("}")
    for cls in ("medium", "expanded"):
        d = SIZE_CLASSES[cls]
        L.append(f"@media (min-width: {d['min']}px) {{")
        L.append(f"  :root {{ --ol-margin: {d['margin']}px; --ol-columns: {d['columns']}; }}")
        L.append("  :root {")
        L += type_vars(d["type-base"], "    ")
        L.append("  }")
        L.append("}")
    L.append('[data-theme="dark"] {')
    L += theme_vars("dark")
    L.append("}")
    L.append("@media (prefers-color-scheme: dark) {")
    L.append('  :root:not([data-theme="light"]) {')
    L += ["  " + x for x in theme_vars("dark")]
    L.append("  }")
    L.append("}")
    L.append("@media (prefers-reduced-motion: reduce) {")
    L.append("  :root { --ol-dur-rake-sweep: 0ms; --ol-dur-rake-draw: 0ms; --ol-dur-ripple: 0ms; --ol-dur-bloom: 120ms; --ol-dur-bloom-pane: 120ms;")
    L.append("          --ol-dur-mist-in: 120ms; --ol-dur-out: 120ms; --ol-dur-sheet: 120ms; --ol-dur-spring-stone: 120ms; --ol-dur-spring-reflow: 120ms;")
    L.append("          --ol-dur-stone-stagger: 0ms; --ol-dur-rake-stagger: 0ms; --ol-dur-ripple-stagger: 0ms; }")
    L.append("}")
    return "\n".join(L) + "\n"

def kname(k):
    return "".join(x.capitalize() for x in k.replace("-", " ").split())

def build_kotlin():
    L = ["// Oura Lab tokens for Jetpack Compose (minSdk 33). Generated by tools/build_tokens.py.",
         "// Do not edit by hand. Fonts are packaged from design/fonts (SIL OFL 1.1).",
         "package lab.oura.design", "",
         "import lab.oura.app.R", "",
         "import androidx.compose.animation.core.CubicBezierEasing",
         "import androidx.compose.animation.core.spring",
         "import androidx.compose.animation.core.tween",
         "import androidx.compose.ui.graphics.Color",
         "import androidx.compose.ui.text.TextStyle",
         "import androidx.compose.ui.text.font.Font",
         "import androidx.compose.ui.text.font.FontFamily",
         "import androidx.compose.ui.text.font.FontStyle",
         "import androidx.compose.ui.text.font.FontVariation",
         "import androidx.compose.ui.text.font.FontWeight",
         "import androidx.compose.ui.unit.Dp",
         "import androidx.compose.ui.unit.dp",
         "import androidx.compose.ui.unit.em",
         "import androidx.compose.ui.unit.sp",
         "import kotlin.math.pow",
         "import kotlin.math.roundToInt", ""]
    for theme, p in PALETTE.items():
        gl = GLASS[theme]
        L.append(f"object OuraLab{theme.capitalize()}Colors {{")
        for k, v in p.items():
            if k != "glass-tint":
                L.append(f"    val {kname(k)} = Color(0xFF{v[1:].upper()})")
        L.append(f"    val GlassRegular = Color(0xFF{gl['tint'][1:].upper()}).copy(alpha = {gl['regular']}f)")
        L.append(f"    val GlassDense = Color(0xFF{gl['tint'][1:].upper()}).copy(alpha = {gl['dense']}f) // when glass carries secondary text")
        L.append(f"    val GlassBorder = Color(0xFF{gl['border'][0][1:].upper()}).copy(alpha = {gl['border'][1]}f)")
        L.append(f"    val GlassHighlight = Color(0xFF{gl['highlight'][0][1:].upper()}).copy(alpha = {gl['highlight'][1]}f)")
        L.append(f"    val Scrim = Color(0xFF{gl['scrim'][0][1:].upper()}).copy(alpha = {gl['scrim'][1]}f)")
        L.append("    val Band = Moss.copy(alpha = 0.18f)")
        L.append(f"    val BaseBand = Ink.copy(alpha = {0.05 if theme == 'light' else 0.07}f)")
        L.append("    val EarlyRegion = Ink3.copy(alpha = 0.28f)")
        L.append("    val RawPoint = Ink3.copy(alpha = 0.55f)")
        L.append("    val WeekendHatch = Ink3.copy(alpha = 0.6f)")
        L.append("    val Push = Moss")
        L.append("    val Hold = Indigo")
        L.append("    val Recover = Clay")
        L.append("}")
        L.append("")
    L += ["object OuraLabFonts {",
          "    val Serif = FontFamily(",
          "        Font(R.font.shippori_mincho_regular, FontWeight.Normal),",
          "        Font(R.font.shippori_mincho_medium, FontWeight.Medium),",
          "        Font(R.font.shippori_mincho_semibold, FontWeight.SemiBold),",
          "    )",
          "    val Sans = FontFamily(",
          "        Font(R.font.schibsted_grotesk, FontWeight.Normal, variationSettings = FontVariation.Settings(FontVariation.weight(400))),",
          "        Font(R.font.schibsted_grotesk, FontWeight.Medium, variationSettings = FontVariation.Settings(FontVariation.weight(500))),",
          "        Font(R.font.schibsted_grotesk, FontWeight.SemiBold, variationSettings = FontVariation.Settings(FontVariation.weight(600))),",
          "        Font(R.font.schibsted_grotesk_italic, FontWeight.Normal, FontStyle.Italic),",
          "    )",
          "}", "",
          "enum class OuraLabSizeClass(val columns: Int, val margin: Dp, val typeBase: Float) {"]
    items = [f"    {cls.upper()}({d['columns']}, {d['margin']}.dp, {d['type-base']}f)" for cls, d in SIZE_CLASSES.items()]
    L.append(",\n".join(items) + ";")
    L += ["    companion object {",
          "        /** Width breakpoints from the Android window size classes: 600 and 840 dp. */",
          "        fun fromWidth(widthDp: Float) = when { widthDp < 600f -> COMPACT; widthDp < 840f -> MEDIUM; else -> EXPANDED }",
          "    }", "}", "",
          f"/** Dual modular scale: text ratio {TEXT_RATIO}, numerals ratio {NUM_RATIO}; base from the size class. Numbers always use tnum. */",
          "class OuraLabType(private val base: Float) {",
          f"    private fun t(step: Int) = (base * {TEXT_RATIO}.pow(step)).roundToInt().toFloat()",
          f"    private fun n(step: Int) = (base * {NUM_RATIO}.pow(step)).roundToInt().toFloat()",
          "    private fun lh(size: Float, m: Float) = (kotlin.math.ceil(size * m / 2f) * 2f)"]
    wk = {400: "FontWeight.Normal", 500: "FontWeight.Medium", 600: "FontWeight.SemiBold"}
    for role, (sc, st, fam, w, lhm, ls, tnum) in ROLES.items():
        famk = "OuraLabFonts.Serif" if fam == "serif" else "OuraLabFonts.Sans"
        fn = "t" if sc == "text" else "n"
        extra = ', fontFeatureSettings = "tnum"' if tnum else ""
        if fam == "sans-italic":
            extra += ", fontStyle = FontStyle.Italic"
        L.append(f"    val {kname(role)[0].lower() + kname(role)[1:]} = {fn}({st}).let {{ s -> TextStyle(fontFamily = {famk}, fontWeight = {wk[w]}, fontSize = s.sp, lineHeight = lh(s, {lhm}f).sp, letterSpacing = {ls}.em{extra}) }}")
    L += ["}", "", "object OuraLabSpace {"]
    for k, v in {**SPACE, **LAYOUT}.items():
        L.append(f"    val {('S' + kname(k)) if k[0].isdigit() else kname(k)} = {v}.dp")
    L += ["}", "", "object OuraLabRadius {"]
    for k, v in RADIUS.items():
        L.append(f"    val {kname(k)} = {v}.dp")
    L += ["}", "", "object OuraLabStroke {"]
    for k, v in STROKE.items():
        L.append(f"    val {kname(k)} = {v}.dp")
    L.append("    val Selected = DataSecondary")
    L += ["}", "", "object OuraLabSize {"]
    for k, v in SIZE.items():
        L.append(f"    val {kname(k)} = {v}.dp")
    L += ["}", "", "object OuraLabPlotAspect {"]
    for k, v in PLOT_ASPECT.items():
        L.append(f"    const val Detail{kname(k)} = {v}f")
    L += ["}", "", "object OuraLabMotion {"]
    for k, v in DURATION.items():
        L.append(f"    const val {kname(k)}Ms = {v}")
    for k, v in EASING.items():
        L.append(f"    val {kname(k)} = CubicBezierEasing({v[0]}f, {v[1]}f, {v[2]}f, {v[3]}f)")
    for k, v in SPRING.items():
        L.append(f"    /** {k}: settles in about {SPRING_CURVES[k][1]} ms, no overshoot. */")
        L.append(f"    fun <T> {k}Spring() = spring<T>(dampingRatio = {v['dampingRatio']}f, stiffness = {v['stiffness']}f)")
    L += ["    fun <T> rakeSweep(line: Int) = tween<T>(RakeSweepMs, delayMillis = line * RakeStaggerMs, easing = Rake)",
          "    fun <T> rakeDraw() = tween<T>(RakeDrawMs, delayMillis = 180, easing = Brush)",
          "    fun <T> ripple(ring: Int) = tween<T>(RippleMs, delayMillis = ring * RippleStaggerMs, easing = Rake)",
          "    fun <T> inkBloom(inPane: Boolean) = tween<T>(if (inPane) BloomPaneMs else BloomMs, easing = Bloom)",
          "    fun <T> mistOut() = tween<T>(OutMs, easing = Exit)",
          "    fun <T> mistIn() = tween<T>(MistInMs, delayMillis = 60, easing = SumiOut)",
          "    fun <T> sheet() = tween<T>(SheetMs, easing = Shoji)",
          "    fun <T> bloomClose() = tween<T>(SheetMs, easing = Exit)",
          "    fun <T> reduced() = tween<T>(QuickMs)",
          "    const val BackScaleMin = 0.9f",
          "    /** Stone placement order: hero first, then triads at 0, 70, 140 ms, a 100 ms pause, max 5 staggered tiles. */",
          "    fun stoneDelay(index: Int): Int = if (index < 3) index * StoneStaggerMs else 2 * StoneStaggerMs + StonePauseMs + (index - 2) * StoneStaggerMs",
          "    // Compose UI 1.2+ scales these by the system animator duration scale. When",
          "    // Settings.Global.ANIMATOR_DURATION_SCALE is 0, skip rake and ripple (draw the final frame) and use reduced().",
          "}"]
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "tokens"), exist_ok=True)
    with open(os.path.join(ROOT, "tokens", "design-tokens.json"), "w") as f:
        json.dump(build_json(), f, indent=2, ensure_ascii=False)
    with open(os.path.join(ROOT, "tokens", "tokens.css"), "w") as f:
        f.write(build_css())
    kotlin = build_kotlin()
    with open(os.path.join(ROOT, "tokens", "OuraLabTokens.kt"), "w") as f:
        f.write(kotlin)
    android_kt = os.path.join(
        ROOT, "..", "android", "app", "src", "main", "java", "lab", "oura", "design", "OuraLabTokens.kt"
    )
    os.makedirs(os.path.dirname(android_kt), exist_ok=True)
    with open(android_kt, "w") as f:
        f.write(kotlin)
    print("springs", {k: v[1] for k, v in SPRING_CURVES.items()})
    for cls, b in BASES.items():
        print(cls, {r: (role_size(r, b), role_lh(r, b)) for r in ROLES})
