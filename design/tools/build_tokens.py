"""Single source for Oura Lab tokens. Writes:
  tokens/design-tokens.json W3C Design Tokens (DTCG Format Module 2025.10)
  tokens/tokens.css         CSS custom properties for the PWA and the HTML mocks
  tokens/OuraLabTokens.kt   Compose tokens (Color, Palette, Type, Motion, Shape, Space), copied into the Android module
Run: python3 tools/build_tokens.py   (after tools/palette.py)
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette import ALPHA, HOLD_BAND_ALPHA, MARK_ALPHA, PALETTE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------- type (Direction 3) ----------------
# Fraunces (titles) and DM Sans (everything else), both SIL OFL 1.1, packaged as static Latin instances.
# Sizes are written out per size class, not derived from a ratio: (sp, line height sp) for compact, medium, expanded.
CLASSES = ["compact", "medium", "expanded"]
BASES = {"compact": 16, "medium": 17, "expanded": 18}  # only the PWA body size reads this
# role: (family, weight, [(size, line) x 3], tracking em, font features, upper case)
ROLES = {
    "title-screen": ("serif", 600, [(28, 34), (30, 36), (32, 38)], -0.015, "pnum, lnum", False),
    "title-card":   ("serif", 500, [(20, 25), (21, 26), (22, 28)], -0.010, "pnum, lnum", False),
    "metric-xl":    ("sans",  700, [(32, 36), (36, 40), (38, 42)], -0.020, "pnum, lnum", False),
    "metric-l":     ("sans",  600, [(25, 29), (26, 30), (28, 32)], -0.020, "pnum, lnum", False),
    "body-strong":  ("sans",  600, [(14, 20), (14, 20), (15, 21)], 0.0,    None,        False),
    "body":         ("sans",  400, [(14, 20), (14, 20), (15, 21)], 0.0,    None,        False),
    "caption":      ("sans",  400, [(13, 18)] * 3,                 0.0,    "tnum, lnum", False),
    "annotation":   ("sans-italic", 400, [(12, 17)] * 3,           0.0,    None,        False),
    "kicker":       ("sans",  700, [(11, 14)] * 3,                 0.060,  "tnum, lnum", True),
    "micro":        ("sans",  500, [(11, 15)] * 3,                 0.010,  "tnum, lnum", False),
}
FAMILIES = {
    "serif": ["Fraunces", "Noto Serif", "serif"],
    "sans": ["DM Sans", "Roboto", "sans-serif"],
    "sans-italic": ["DM Sans", "Roboto", "sans-serif"],
}

def role_size(role, cls="compact"):
    return ROLES[role][2][CLASSES.index(cls)][0]

def role_lh(role, cls="compact"):
    return ROLES[role][2][CLASSES.index(cls)][1]

# ---------------- space, radius, layout ----------------
SPACE = {"0": 0, "2xs": 2, "xs": 4, "s": 8, "m": 12, "l": 16, "xl": 20, "2xl": 24, "3xl": 32, "4xl": 48, "5xl": 64}
# Fluid margins: 18 on a phone, 20 on the Fold8 cover, 24 from the medium class up.
LAYOUT = {"gutter": 16, "margin-compact": 18, "margin-cover": 20, "margin-medium": 24, "margin-expanded": 24,
          "card-padding": 18, "card-gap": 14, "week-gap": 6, "crease-ma": 48, "nav-height": 76,
          "nav-clearance": 96, "rail-width": 80, "touch-target": 48}
PLOT_ASPECT = {"compact": 1.8, "medium": 2.2, "expanded": 2.0}
SIZE = {"column-min": 10, "nav-icon": 20, "stone-slot": 36, "brand-mark": 22, "brand-mark-clear": 11,
        "brand-mark-consent": 48}
RADIUS = {"none": 0, "xs": 4, "inner": 8, "cell": 12, "well": 16, "banner": 20, "mini": 22, "story": 24, "full": 999}
# Window size classes (Android): width compact < 600, medium 600..839, expanded 840..1199.
# The Fold8 cover (450..599) is compact with a 20 dp margin.
SIZE_CLASSES = {
    "compact":  {"min": 0,   "max": 599,  "columns": 1, "margin": 18, "gutter": 16, "type-base": 16,
                 "targets": "phones 360 to 430 dp, Fold8 cover 475 x 751 dp (margin 20 from 450 dp)"},
    "medium":   {"min": 600, "max": 839,  "columns": 2, "margin": 24, "gutter": 16, "type-base": 17,
                 "targets": "Fold8 inner portrait 704 x 933 dp (hinge horizontal at y 466)"},
    "expanded": {"min": 840, "max": 1199, "columns": 2, "margin": 24, "gutter": 16, "type-base": 18,
                 "targets": "Fold8 inner landscape 933 x 704 dp (hinge vertical at x 466), rail plus list and detail"},
}
# Marks of the story feed. The three stones are the zone code: a recover circle, a hold dot and a push oval.
STONE = {"recover-radius": 4, "hold-radius": 3, "push-rx": 5.5, "push-ry": 2.8}
# Chart sizes that are not a space step. Plots are fluid in width, fixed in height.
CHART = {"recovery-height": 160, "detail-height": 232, "compact-detail-height": 148, "mini-height": 64,
         "forest-row": 44, "lag-row": 48,
         "zone-bar": 14, "week-stone-box": 36, "raw-point-radius": 2.5, "today-radius": 5, "forest-dot-radius": 4.5,
         "stat-icon": 20, "skeleton-line": 12, "banner-min": 72, "callout-lane": 32, "axis-margin": 68,
         "axis-gap": 10, "curve-end-radius": 3.5, "balance-label-lane": 16, "refresh-spinner": 24,
         "account-column-max": 560, "well-inset": 3, "range-track": 48}

# ---------------- chart strokes ----------------
STROKE = {"hairline": 1, "data-secondary": 1.5, "sparkline": 1.5, "data-primary": 2, "hero": 2.5,
          "point": 5, "point-halo": 1.5, "today": 9, "today-halo": 2, "dash-on": 6, "dash-off": 4,
          "ref-dash-on": 3, "ref-dash-off": 4, "hatch-gap": 5, "hatch-width": 1, "pebble": 4, "nav-icon": 1.75}

# ---------------- elevation ----------------
# Two warm shadow layers under a story card: a tight contact layer and a soft ambient one, each a blur and a
# vertical offset. The card also has a hairline border, which is the whole separation when the platform draws no blur.
ELEVATION = {"light": {"blur": 14, "offset-y": 4, "contact-blur": 2, "contact-offset-y": 1},
             "dark": {"blur": 12, "offset-y": 2, "contact-blur": 2, "contact-offset-y": 1}}

# ---------------- motion ----------------
DURATION = {"instant": 0, "quick": 120, "out": 150, "short": 200, "feed-enter": 280, "sheet": 320, "mist-in": 350,
            "rake-sweep": 360, "bloom-pane": 400, "bloom": 500, "rake-draw": 650, "ripple": 700,
            "rake-stagger": 90, "stone-stagger": 70, "stone-pause": 100, "ripple-stagger": 60,
            "feed-stagger": 60, "skeleton-pulse": 1200}
EASING = {
    "sumi-out": [0.3, 0.0, 0.2, 1.0],        # content entering
    "brush":    [0.55, 0.0, 0.25, 1.0],      # long glide
    "rake":     [0.15, 0.45, 0.25, 1.0],     # quick start, long decay
    "bloom":    [0.05, 0.7, 0.1, 1.0],       # equals M3 emphasized decelerate
    "shoji":    [0.32, 0.72, 0.0, 1.0],      # sheet slide
    "exit":     [0.4, 0.0, 1.0, 1.0],        # anything leaving
    "pulse":    [0.45, 0.0, 0.55, 1.0],      # skeleton breathing, in and out
}
SPRING = {"stone": {"dampingRatio": 1.0, "stiffness": 240.0},   # critically damped, no bounce
          "reflow": {"dampingRatio": 1.0, "stiffness": 170.0}}  # fold and unfold reflow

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

# ---------------- glass (the scrub callout only; minSdk 33, so no non-blur fallback) ----------------
GLASS = {"light": {"tint": PALETTE["light"]["glass-tint"], "regular": 0.80, "dense": 0.90, "blur": 24,
                   "border": ("#FFFFFF", 0.24), "highlight": ("#FFFFFF", 0.40)},
         "dark":  {"tint": PALETTE["dark"]["glass-tint"], "regular": 0.80, "dense": 0.90, "blur": 24,
                   "border": (PALETTE["dark"]["ink"], 0.16), "highlight": (PALETTE["dark"]["ink"], 0.10)}}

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

def base_hex(theme, base):
    return PALETTE[theme][base] if base in PALETTE[theme] else base

def build_json():
    t = {"$description": "Oura Lab design tokens, DTCG Format Module 2025.10. Direction 3, Story feed. 1 px here equals 1 dp (Android) or 1 CSS px (PWA); type sizes are sp on Android.",
         "color": {}}
    for theme, p in PALETTE.items():
        g = {k: color(v) for k, v in p.items() if k != "glass-tint"}
        for k, (base, alpha) in ALPHA[theme].items():
            g[k] = color(base_hex(theme, base), alpha)
        gl = GLASS[theme]
        g["glass"] = {
            "regular": color(gl["tint"], gl["regular"]),
            "dense": color(gl["tint"], gl["dense"]),
            "border": color(gl["border"][0], gl["border"][1]),
            "highlight": color(gl["highlight"][0], gl["highlight"][1]),
        }
        ref = lambda k: {"$type": "color", "$value": "{color.%s.%s}" % (theme, k)}
        marks = MARK_ALPHA[theme]
        g["data"] = {
            "series": ref("moss"), "series-2": ref("indigo"), "series-3": ref("stone"), "series-4": ref("ochre"),
            "today": ref("ink"), "reference": ref("stone"),
            "recover": ref("moss"), "hold": ref("stone"), "push": ref("clay"),
            "early-hatch": color(p[marks["early-hatch"][0]], marks["early-hatch"][1]),
            "early-region": color(p["ink-3"], 0.28),
            "raw-point": color(p[marks["raw-point"][0]], marks["raw-point"][1]),
            "no-reading": color(p[marks["no-reading"][0]], marks["no-reading"][1]),
            "band": color(p["moss"], 0.18), "hold-band": color(p["ink"], HOLD_BAND_ALPHA[theme]),
            "sleep-deep": ref("ink"), "sleep-light": ref("stone"), "sleep-rem": ref("sand"), "sleep-awake": ref("tile"),
        }
        g["brand"] = {"mark-lines": ref("ink"), "mark-stone": ref("clay")}
        t["color"][theme] = g
    t["font"] = {"family": {k: {"$type": "fontFamily", "$value": v} for k, v in FAMILIES.items() if k != "sans-italic"},
                 "weight": {"regular": {"$type": "fontWeight", "$value": 400}, "medium": {"$type": "fontWeight", "$value": 500},
                            "semibold": {"$type": "fontWeight", "$value": 600}, "bold": {"$type": "fontWeight", "$value": 700}}}
    typo = {}
    for cls in CLASSES:
        typo[cls] = {"$description": f"{cls} width class; sizes are sp and line heights are sp"}
        for role, (fam, w, sizes, ls, feat, upper) in ROLES.items():
            sz, lh = role_size(role, cls), role_lh(role, cls)
            v = {"fontFamily": "{font.family.%s}" % ("serif" if fam == "serif" else "sans"),
                 "fontSize": {"value": sz, "unit": "px"}, "fontWeight": w,
                 "letterSpacing": {"value": round(ls * sz, 2), "unit": "px"}, "lineHeight": round(lh / sz, 4)}
            ext = {"lineHeightPx": lh, "trackingEm": ls}
            if feat:
                ext["fontFeatureSettings"] = feat
            if fam == "sans-italic":
                ext["fontStyle"] = "italic"
            if upper:
                ext["textTransform"] = "uppercase"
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
    t["stone"] = {k: dim(v) for k, v in STONE.items()}
    t["chart"] = {k: dim(v) for k, v in CHART.items()}
    t["layout"]["plot-aspect"] = {"detail": {k: {"$type": "number", "$value": v} for k, v in PLOT_ASPECT.items()}}
    t["elevation"] = {
        "$description": "A story card floats on two warm shadow layers (contact and ambient) and keeps a 1dp hairline border, which is the fallback when no blur is drawn. A dark card also carries a specular top rim. Glass is the scrub callout only.",
        "story-card": {th: {k: dim(x) for k, x in v.items()} for th, v in ELEVATION.items()},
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
            "feed-enter": tr("{motion.duration.feed-enter}", "{motion.easing.sumi-out}"),
            "tab-change": tr("{motion.duration.short}", "{motion.easing.sumi-out}"),
            "skeleton-pulse": tr("{motion.duration.skeleton-pulse}", "{motion.easing.pulse}"),
        },
        "back": {"scale-min": {"$type": "number", "$value": 0.9}},
        "press": {"scale": {"$type": "number", "$value": 0.985}},
    }
    return t

def hexa(hexv, a):
    return f"rgb({int(hexv[1:3],16)} {int(hexv[3:5],16)} {int(hexv[5:7],16)} / {a})"

def build_css():
    L = ["/* Oura Lab tokens, generated by tools/build_tokens.py. Do not edit by hand. */", ":root {"]
    def theme_vars(theme):
        p = PALETTE[theme]; gl = GLASS[theme]; out = []
        marks = MARK_ALPHA[theme]
        for k, v in p.items():
            if k != "glass-tint":
                out.append(f"  --ol-{k}: {v};")
        for k, (base, alpha) in ALPHA[theme].items():
            out.append(f"  --ol-{k}: {hexa(base_hex(theme, base), alpha)};")
        out += [f"  --ol-glass: {hexa(gl['tint'], gl['regular'])};",
                f"  --ol-glass-dense: {hexa(gl['tint'], gl['dense'])};",
                f"  --ol-glass-border: {hexa(gl['border'][0], gl['border'][1])};",
                f"  --ol-glass-highlight: {hexa(gl['highlight'][0], gl['highlight'][1])};",
                f"  --ol-band: {hexa(p['moss'], 0.18)};",
                f"  --ol-hold-band: {hexa(p['ink'], HOLD_BAND_ALPHA[theme])};",
                f"  --ol-early-region: {hexa(p['ink-3'], 0.28)};",
                f"  --ol-early-hatch: {hexa(p[marks['early-hatch'][0]], marks['early-hatch'][1])};",
                f"  --ol-raw-point: {hexa(p[marks['raw-point'][0]], marks['raw-point'][1])};",
                f"  --ol-no-reading: {hexa(p[marks['no-reading'][0]], marks['no-reading'][1])};",
                f"  --ol-shadow-blur: {ELEVATION[theme]['blur']}px;",
                f"  --ol-shadow-offset-y: {ELEVATION[theme]['offset-y']}px;",
                f"  --ol-shadow-contact-blur: {ELEVATION[theme]['contact-blur']}px;",
                f"  --ol-shadow-contact-offset-y: {ELEVATION[theme]['contact-offset-y']}px;"]
        return out
    L += theme_vars("light")
    q = lambda fams: ", ".join(f'"{f}"' if " " in f else f for f in fams)
    L.append(f"  --ol-font-serif: {q(FAMILIES['serif'])};")
    L.append(f"  --ol-font-sans: {q(FAMILIES['sans'])};")
    def type_vars(cls, indent="  "):
        out = []
        for role, (fam, w, sizes, ls, feat, upper) in ROLES.items():
            f = "serif" if fam == "serif" else "sans"
            style = "italic " if fam == "sans-italic" else ""
            out.append(f"{indent}--ol-type-{role}: {style}{w} {role_size(role, cls)}px/{role_lh(role, cls)}px var(--ol-font-{f});")
        return out
    L += type_vars("compact")
    for role, r in ROLES.items():
        L.append(f"  --ol-tracking-{role}: {r[3]}em;")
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
    for k, v in STONE.items():
        L.append(f"  --ol-stone-{k}: {v}px;")
    for k, v in CHART.items():
        L.append(f"  --ol-chart-{k}: {v}px;")
    for k, v in PLOT_ASPECT.items():
        L.append(f"  --ol-plot-aspect-detail-{k}: {v};")
    L.append("  --ol-back-scale-min: 0.9;")
    L.append("  --ol-press-scale: 0.985;")
    for k, v in DURATION.items():
        L.append(f"  --ol-dur-{k}: {v}ms;")
    for k, v in EASING.items():
        L.append(f"  --ol-ease-{k}: cubic-bezier({', '.join(str(x) for x in v)});")
    for k in SPRING:
        L.append(f"  --ol-dur-spring-{k}: {SPRING_CURVES[k][1]}ms;")
        L.append(f"  --ol-ease-spring-{k}: {css_linear(SPRING_CURVES[k][0])};")
    L.append(f"  --ol-blur-glass: {GLASS['light']['blur']}px;")
    L.append("}")
    L.append("@media (min-width: 450px) {")
    L.append(f"  :root {{ --ol-margin: {LAYOUT['margin-cover']}px; }}")
    L.append("}")
    for cls in ("medium", "expanded"):
        d = SIZE_CLASSES[cls]
        L.append(f"@media (min-width: {d['min']}px) {{")
        L.append(f"  :root {{ --ol-margin: {d['margin']}px; --ol-columns: {d['columns']}; }}")
        L.append("  :root {")
        L += type_vars(cls, "    ")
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
    L.append("          --ol-dur-feed-enter: 120ms; --ol-dur-short: 120ms; --ol-dur-skeleton-pulse: 0ms;")
    L.append("          --ol-dur-stone-stagger: 0ms; --ol-dur-rake-stagger: 0ms; --ol-dur-ripple-stagger: 0ms; --ol-dur-feed-stagger: 0ms; }")
    L.append("}")
    return "\n".join(L) + "\n"

def kname(k):
    return "".join(x.capitalize() for x in k.replace("-", " ").split())

def kfield(k):
    n = kname(k)
    return n[0].lower() + n[1:]

def argb(hexv, alpha):
    return f"Color(0x{round(alpha * 255):02X}{hexv[1:].upper()})"

def kotlin_colors(theme):
    """Ordered (Kotlin name, expression) pairs for one theme. The palette data class has the same fields."""
    p = PALETTE[theme]; gl = GLASS[theme]; marks = MARK_ALPHA[theme]
    rows = []
    for k, v in p.items():
        if k != "glass-tint":
            rows.append((kname(k), f"Color(0xFF{v[1:].upper()})"))
    for k, (base, alpha) in ALPHA[theme].items():
        rows.append((kname(k), argb(base_hex(theme, base), alpha)))
    tint = f"Color(0xFF{gl['tint'][1:].upper()})"
    rows += [("GlassRegular", f"{tint}.copy(alpha = {gl['regular']}f)"),
             ("GlassDense", f"{tint}.copy(alpha = {gl['dense']}f)"),
             ("GlassBorder", f"Color(0xFF{gl['border'][0][1:].upper()}).copy(alpha = {gl['border'][1]}f)"),
             ("GlassHighlight", f"Color(0xFF{gl['highlight'][0][1:].upper()}).copy(alpha = {gl['highlight'][1]}f)"),
             ("Band", "Moss.copy(alpha = 0.18f)"),
             ("HoldBand", f"Ink.copy(alpha = {HOLD_BAND_ALPHA[theme]}f)"),
             ("EarlyRegion", "Ink3.copy(alpha = 0.28f)"),
             ("RawPoint", f"{kname(marks['raw-point'][0])}.copy(alpha = {marks['raw-point'][1]}f)"),
             ("NoReading", f"{kname(marks['no-reading'][0])}.copy(alpha = {marks['no-reading'][1]}f)"),
             ("EarlyHatch", f"{kname(marks['early-hatch'][0])}.copy(alpha = {marks['early-hatch'][1]}f)"),
             ("Recover", "Moss"), ("Hold", "Stone"), ("Push", "Clay")]
    return rows

def build_kotlin():
    L = ["// Oura Lab tokens for Jetpack Compose (minSdk 33). Generated by tools/build_tokens.py.",
         "// Do not edit by hand. Fonts are packaged from design/fonts (SIL OFL 1.1).",
         "package lab.oura.design", "",
         "import lab.oura.app.R", "",
         "import androidx.compose.animation.core.CubicBezierEasing",
         "import androidx.compose.animation.core.spring",
         "import androidx.compose.animation.core.tween",
         "import androidx.compose.runtime.Immutable",
         "import androidx.compose.ui.graphics.Color",
         "import androidx.compose.ui.text.TextStyle",
         "import androidx.compose.ui.text.font.Font",
         "import androidx.compose.ui.text.font.FontFamily",
         "import androidx.compose.ui.text.font.FontStyle",
         "import androidx.compose.ui.text.font.FontWeight",
         "import androidx.compose.ui.unit.Dp",
         "import androidx.compose.ui.unit.dp",
         "import androidx.compose.ui.unit.em",
         "import androidx.compose.ui.unit.sp", ""]
    for theme in PALETTE:
        L.append(f"object OuraLab{theme.capitalize()}Colors {{")
        for name, expr in kotlin_colors(theme):
            L.append(f"    val {name} = {expr}")
        L.append("}")
        L.append("")
    names = [n for n, _ in kotlin_colors("light")]
    L.append("/** Every color role of one theme. [OuraLabPalettes] fills it from the generated color objects. */")
    L.append("@Immutable")
    L.append("data class OuraLabPalette(")
    L.append("    val dark: Boolean,")
    for n in names:
        L.append(f"    val {n[0].lower() + n[1:]}: Color,")
    L.append(")")
    L.append("")
    L.append("object OuraLabPalettes {")
    for theme in PALETTE:
        L.append(f"    val {theme.capitalize()} = OuraLabPalette(")
        L.append(f"        dark = {'true' if theme == 'dark' else 'false'},")
        for n in names:
            L.append(f"        {n[0].lower() + n[1:]} = OuraLab{theme.capitalize()}Colors.{n},")
        L.append("    )")
    L.append("    fun of(dark: Boolean): OuraLabPalette = if (dark) Dark else Light")
    L.append("}")
    L.append("")
    L += ["object OuraLabFonts {",
          "    val Serif = FontFamily(",
          "        Font(R.font.fraunces_medium, FontWeight.Medium),",
          "        Font(R.font.fraunces_semibold, FontWeight.SemiBold),",
          "    )",
          "    val Sans = FontFamily(",
          "        Font(R.font.dm_sans_regular, FontWeight.Normal),",
          "        Font(R.font.dm_sans_medium, FontWeight.Medium),",
          "        Font(R.font.dm_sans_semibold, FontWeight.SemiBold),",
          "        Font(R.font.dm_sans_bold, FontWeight.Bold),",
          "        Font(R.font.dm_sans_italic, FontWeight.Normal, FontStyle.Italic),",
          "    )",
          "}", "",
          "enum class OuraLabSizeClass(val columns: Int, val margin: Dp) {"]
    items = [f"    {cls.upper()}({d['columns']}, {d['margin']}.dp)" for cls, d in SIZE_CLASSES.items()]
    L.append(",\n".join(items) + ";")
    L += ["    companion object {",
          "        /** Width breakpoints from the Android window size classes: 600 and 840 dp. */",
          "        fun fromWidth(widthDp: Float) = when { widthDp < 600f -> COMPACT; widthDp < 840f -> MEDIUM; else -> EXPANDED }",
          "",
          f"        /** Fluid margin: {LAYOUT['margin-compact']} dp on a phone, {LAYOUT['margin-cover']} dp from 450 dp (Fold8 cover), {LAYOUT['margin-medium']} dp from 600 dp. */",
          f"        fun marginFor(widthDp: Float): Dp = when {{ widthDp < 450f -> {LAYOUT['margin-compact']}.dp; widthDp < 600f -> {LAYOUT['margin-cover']}.dp; else -> {LAYOUT['margin-medium']}.dp }}",
          "    }", "}", "",
          "/** The Direction 3 scale. Sizes are written per size class, not derived from a ratio. */",
          "class OuraLabType(sizeClass: OuraLabSizeClass) {",
          "    private val index = sizeClass.ordinal"]
    wk = {400: "FontWeight.Normal", 500: "FontWeight.Medium", 600: "FontWeight.SemiBold", 700: "FontWeight.Bold"}
    for role, (fam, w, sizes, ls, feat, upper) in ROLES.items():
        famk = "OuraLabFonts.Serif" if fam == "serif" else "OuraLabFonts.Sans"
        size_list = ", ".join(f"{a}f" for a, _ in sizes)
        line_list = ", ".join(f"{b}f" for _, b in sizes)
        extra = f', fontFeatureSettings = "{feat}"' if feat else ""
        if fam == "sans-italic":
            extra += ", fontStyle = FontStyle.Italic"
        L.append(f"    val {kfield(role)} = TextStyle(fontFamily = {famk}, fontWeight = {wk[w]}, fontSize = floatArrayOf({size_list})[index].sp, lineHeight = floatArrayOf({line_list})[index].sp, letterSpacing = {ls}.em{extra})")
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
    L += ["}", "", "/** The zone stones: a recover circle, a hold dot and a push oval (radii in dp). */", "object OuraLabStone {"]
    for k, v in STONE.items():
        L.append(f"    val {kname(k)} = {v}.dp")
    L += ["}", "", "object OuraLabChart {"]
    for k, v in CHART.items():
        L.append(f"    val {kname(k)} = {v}.dp")
    L += ["}", "", "/** The two warm card shadow layers, ambient and contact: blur and vertical offset per theme. The card also keeps its hairline border. */", "object OuraLabElevation {"]
    for th, v in ELEVATION.items():
        L.append(f"    val {th.capitalize()}Blur = {v['blur']}.dp")
        L.append(f"    val {th.capitalize()}OffsetY = {v['offset-y']}.dp")
        L.append(f"    val {th.capitalize()}ContactBlur = {v['contact-blur']}.dp")
        L.append(f"    val {th.capitalize()}ContactOffsetY = {v['contact-offset-y']}.dp")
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
          "    /** A feed card arriving: fade and rise, staggered by [feedDelay]. */",
          "    fun <T> feedEnter(index: Int) = tween<T>(FeedEnterMs, delayMillis = feedDelay(index), easing = SumiOut)",
          "    /** Tab change and the detail screen opening. */",
          "    fun <T> tab() = tween<T>(ShortMs, easing = SumiOut)",
          "    fun <T> skeletonPulse() = tween<Float>(SkeletonPulseMs, easing = Pulse)",
          "    const val BackScaleMin = 0.9f",
          "    /** An interactive card under a finger. */",
          "    const val PressScale = 0.985f",
          "    /** Feed card order: at most four cards are staggered, the rest arrive with the fourth. */",
          "    fun feedDelay(index: Int): Int = index.coerceIn(0, 3) * FeedStaggerMs",
          "    /** Stone placement order: hero first, then triads at 0, 70, 140 ms, a 100 ms pause, max 5 staggered tiles. */",
          "    fun stoneDelay(index: Int): Int = if (index < 3) index * StoneStaggerMs else 2 * StoneStaggerMs + StonePauseMs + (index - 2) * StoneStaggerMs",
          "    // Compose UI scales these by the system animator duration scale. When",
          "    // Settings.Global.ANIMATOR_DURATION_SCALE is 0 the app uses reduced(), a 120 ms fade, and no pulse.",
          "}"]
    return "\n".join(L) + "\n"

def build_colors_xml(theme):
    """Android color resources. The window paints these before Compose draws, so a dark phone has no light flash."""
    p = PALETTE[theme]
    L = ['<?xml version="1.0" encoding="utf-8"?>', "<!-- Generated by design/tools/build_tokens.py. Do not edit by hand. -->", "<resources>"]
    for k, v in p.items():
        if k != "glass-tint":
            L.append(f'    <color name="oura_{k.replace("-", "_")}">{v.upper()}</color>')
    for k, (base, alpha) in ALPHA[theme].items():
        L.append(f'    <color name="oura_{k.replace("-", "_")}">#{round(alpha * 255):02X}{base_hex(theme, base)[1:].upper()}</color>')
    L.append("</resources>")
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
    res = os.path.join(ROOT, "..", "android", "app", "src", "main", "res")
    for folder, theme in (("values", "light"), ("values-night", "dark")):
        with open(os.path.join(res, folder, "colors.xml"), "w") as f:
            f.write(build_colors_xml(theme))
    print("springs", {k: v[1] for k, v in SPRING_CURVES.items()})
    for cls in CLASSES:
        print(cls, {r: (role_size(r, cls), role_lh(r, cls)) for r in ROLES})
