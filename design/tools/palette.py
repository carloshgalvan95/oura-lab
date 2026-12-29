"""Oura Lab palette: single source for hex values and WCAG contrast checks.

Run: python3 tools/palette.py   (writes palette/contrast.json and palette/contrast_report.md)
WCAG 2.x relative luminance and contrast ratio, sRGB.
"""
import json, os, sys

# Direction 3, "Story feed": alabaster paper in light, espresso in dark. Warm neutrals, one moss
# series, clay for the low side, indigo only for the second series of a line chart. Roles that are
# not on this list are not used by the app.
PALETTE = {
    "light": {
        "ground":   "#FAF7F2",  # screen paper (alabaster)
        "tile":     "#FFFFFF",  # elevated card
        "well":     "#F3EDE3",  # sunken plot well, selected day, skeleton block (darker than the tile in dark)
        "hairline": "#E6DFD3",  # 1dp card border and gridline
        "ink":      "#23201C",  # primary text, today stone
        "ink-2":    "#59534A",  # secondary text
        "ink-3":    "#666057",  # tertiary text, ticks
        "stone":    "#756E64",  # hold, reference lines, raw points
        "moss":     "#3D6B52",  # main series, recover, primary action
        "clay":     "#AC4E30",  # push, below the zero line
        "indigo":   "#3B5378",  # second series of a line chart only
        "ochre":    "#8A5E12",  # stale banner and early signal edge
        "sand":     "#DDD5C6",  # skeleton pulse, empty-state lines
        "nav-active-pill-fg": "#2F5841",  # label and icon on the active nav pill
        "cta-on-moss": "#FFFFFF",  # text on a moss button
        "cta-on-clay": "#FFFFFF",  # text on a destructive clay button
        "glass-tint": "#FAF7F2",
    },
    "dark": {
        "ground":   "#171513",
        "tile":     "#221F1C",
        "well":     "#181513",
        "hairline": "#38332D",
        "ink":      "#F5F0E8",
        "ink-2":    "#B8B0A4",
        "ink-3":    "#A0988C",
        "stone":    "#A0988C",
        "moss":     "#86B89A",
        "clay":     "#E0896B",
        "indigo":   "#8EA9D6",
        "ochre":    "#E0B054",
        "sand":     "#3C3630",
        "nav-active-pill-fg": "#A8D5B9",
        "cta-on-moss": "#171513",
        "cta-on-clay": "#171513",
        "glass-tint": "#221F1C",
    },
}
# Colors that carry an alpha: role -> (base color, alpha). A base that is a palette role is named
# by it, any other base is a hex.
ALPHA = {
    "light": {
        "nav-active-pill-bg": ("moss", 0.14),
        "shadow-color": ("#211E1A", 0.045),    # soft ambient layer under a card
        "shadow-contact": ("#211E1A", 0.04),   # tight contact layer under a card
        "card-rim": ("#FFFFFF", 0.0),          # specular top rim, dark cards only
        "well-shadow": ("#211E1A", 0.07),      # inner top shadow of a well
        "moss-wash": ("moss", 0.14),           # area under the recovery mean and the weight trend
        "chip-recover": ("moss", 0.10),
        "chip-hold": ("stone", 0.10),
        "chip-push": ("clay", 0.10),
        "chip-trend": ("moss", 0.10),
        "scrim": ("#23201C", 0.32),
    },
    "dark": {
        "nav-active-pill-bg": ("moss", 0.18),
        "shadow-color": ("#000000", 0.28),
        "shadow-contact": ("#000000", 0.30),
        "card-rim": ("#F6F1E9", 0.07),
        "well-shadow": ("#000000", 0.35),
        "moss-wash": ("moss", 0.16),
        "chip-recover": ("moss", 0.14),
        "chip-hold": ("stone", 0.14),
        "chip-push": ("clay", 0.14),
        "chip-trend": ("moss", 0.14),
        "scrim": ("#000000", 0.56),
    },
}
# Text on a chip: the chip role -> the palette role of its words. Each pair must reach 4.5:1 on the chip.
CHIP_TEXT = {"chip-recover": "moss", "chip-hold": "ink-2", "chip-push": "clay", "chip-trend": "moss"}
# The hold band is a fill over the well. Dashed edges in the hold color carry the rest of the contrast.
HOLD_BAND_ALPHA = {"light": 0.08, "dark": 0.10}
# Marks drawn over a tile or a well: role -> (palette role, alpha). The dark alphas are the floor
# that keeps these marks at 3:1 or more on both surfaces.
MARK_ALPHA = {
    "light": {"raw-point": ("stone", 0.85), "early-hatch": ("stone", 0.82), "no-reading": ("stone", 0.85)},
    "dark": {"raw-point": ("stone", 0.82), "early-hatch": ("stone", 0.78), "no-reading": ("stone", 0.82)},
}
GLASS_ALPHA = {"regular": 0.80, "dense": 0.90}  # dense when glass carries secondary text

def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def luminance(hexv):
    h = hexv.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)

def blend(fg, bg, alpha):
    f = [int(fg.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)]
    b = [int(bg.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(alpha*x + (1-alpha)*y):02X}" for x, y in zip(f, b))

# (foreground role, background role, requirement, kind)
TEXT_FG = ["ink", "ink-2", "ink-3", "moss", "clay", "indigo", "ochre"]
TEXT_BG = ["ground", "tile", "well"]
GRAPHIC_FG = ["ink", "stone", "moss", "clay", "indigo", "sand", "ochre", "ink-3"]
GRAPHIC_BG = ["tile"]

def run():
    out = {"method": "WCAG 2.x relative luminance, sRGB; AA text 4.5:1 (large text 3:1); non-text graphics 3:1 (SC 1.4.11)",
           "themes": {}}
    ok_all = True
    for theme, p in PALETTE.items():
        p = dict(p)
        rows = []
        for fg in TEXT_FG:
            for bg in TEXT_BG:
                r = ratio(p[fg], p[bg])
                need = 4.5
                status = "AA" if r >= 4.5 else ("AA-large-only" if r >= 3 else "FAIL")
                rows.append({"kind": "text", "fg": fg, "bg": bg, "fg_hex": p[fg], "bg_hex": p[bg], "ratio": round(r, 2), "status": status})
                if fg in ("ink", "ink-2", "ink-3") and r < need:
                    ok_all = False
        for fg in GRAPHIC_FG:
            for bg in GRAPHIC_BG:
                r = ratio(p[fg], p[bg])
                status = "pass-3:1" if r >= 3 else ("fill-only" if fg == "sand" else "decorative-only")
                rows.append({"kind": "graphic", "fg": fg, "bg": bg, "fg_hex": p[fg], "bg_hex": p[bg], "ratio": round(r, 2), "status": status})
        for mark, (base, alpha) in MARK_ALPHA[theme].items():
            for bg in ("tile", "well"):
                shown = blend(p[base], p[bg], alpha)
                r = ratio(shown, p[bg])
                rows.append({"kind": "graphic", "fg": mark, "bg": bg, "fg_hex": shown, "bg_hex": p[bg], "ratio": round(r, 2),
                             "status": "pass-3:1" if r >= 3 else "below-3:1"})
                if r < 3:
                    ok_all = False
        pill = blend(p["moss"], p["tile"], ALPHA[theme]["nav-active-pill-bg"][1])
        banner = blend(p["ochre"], p["ground"], 0.08 if theme == "light" else 0.12)
        chips = tuple((CHIP_TEXT[name], name, blend(p.get(ALPHA[theme][name][0], ALPHA[theme][name][0]), p["tile"], ALPHA[theme][name][1]))
                      for name in CHIP_TEXT)
        for fg, bg, bg_hex in (("nav-active-pill-fg", "nav-pill", pill), ("cta-on-moss", "moss", p["moss"]),
                               ("cta-on-clay", "clay", p["clay"]),
                               ("ink", "stale-banner", banner), ("ink-2", "stale-banner", banner)) + chips:
            r = ratio(p[fg], bg_hex)
            rows.append({"kind": "text", "fg": fg, "bg": bg, "fg_hex": p[fg], "bg_hex": bg_hex, "ratio": round(r, 2),
                         "status": "AA" if r >= 4.5 else "FAIL"})
            if r < 4.5:
                ok_all = False
        out["themes"][theme] = {"palette": p, "alpha": {k: {"base": b, "alpha": a} for k, (b, a) in ALPHA[theme].items()},
                                "marks": {k: {"base": b, "alpha": a} for k, (b, a) in MARK_ALPHA[theme].items()}, "checks": rows}
    return out, ok_all

# Machado, Oliveira, Fernandes 2009 simulation matrices, severity 1.0, applied in linear RGB
CVD = {
    "protan": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deutan": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritan": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}

def simulate(hexv, kind):
    h = hexv.lstrip("#")
    lin = [_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)]
    m = CVD[kind]
    o = [max(0.0, min(1.0, sum(m[r][c] * lin[c] for c in range(3)))) for r in range(3)]
    enc = [(12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) for v in o]
    return "#" + "".join(f"{round(v * 255):02X}" for v in enc)

SEMANTIC_PAIRS = [("moss", "clay"), ("moss", "stone"), ("clay", "stone"), ("moss", "indigo")]

def glass_rows(p):
    """Text on glass, composited over worst-case backdrops (what can scroll under the nav or sheet)."""
    rows = []
    for name, a in GLASS_ALPHA.items():
        for bd in ("ground", "tile", "ink", "moss", "clay"):
            surf = blend(p["glass-tint"], p[bd], a)
            for fg in ("ink", "ink-2"):
                r = ratio(p[fg], surf)
                rows.append({"glass": name, "alpha": a, "backdrop": bd, "fg": fg, "surface": surf, "ratio": round(r, 2),
                             "status": "AA" if r >= 4.5 else "FAIL"})
    return rows

def cvd_rows(p):
    rows = []
    for a, b in SEMANTIC_PAIRS:
        for kind in ("normal", "protan", "deutan", "tritan"):
            ha = p[a] if kind == "normal" else simulate(p[a], kind)
            hb = p[b] if kind == "normal" else simulate(p[b], kind)
            rows.append({"pair": f"{a}/{b}", "vision": kind, "a": ha, "b": hb, "lum_ratio": round(ratio(ha, hb), 2)})
    return rows

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    out, ok = run()
    with open(os.path.join(root, "palette", "contrast.json"), "w") as f:
        json.dump(out, f, indent=2)
    lines = ["# Contrast report (generated by tools/palette.py)", "",
             "Method: " + out["method"] + ".", "",
             "Text roles ink, ink-2, ink-3 must reach 4.5:1 on every surface. Semantic text (moss, clay, indigo, ochre) is listed so you know where it may carry words; anything below 4.5:1 is restricted to large text (19sp semibold or 23sp+) or to marks.", ""]
    for theme, t in out["themes"].items():
        lines += [f"## {theme}", "", "| kind | foreground | background | fg hex | bg hex | ratio | status |", "|---|---|---|---|---|---|---|"]
        for r in t["checks"]:
            lines.append(f"| {r['kind']} | {r['fg']} | {r['bg']} | {r['fg_hex']} | {r['bg_hex']} | {r['ratio']}:1 | {r['status']} |")
        lines.append("")
        lines += [f"### {theme}: text on glass over worst-case backdrops", "",
                  "Rule from the table: regular glass (80%) carries primary ink only; any secondary text on glass uses dense glass (90%).", "",
                  "| glass | alpha | backdrop | text | composite surface | ratio | status |", "|---|---|---|---|---|---|---|"]
        for r in glass_rows(t["palette"]):
            lines.append(f"| {r['glass']} | {r['alpha']} | {r['backdrop']} | {r['fg']} | {r['surface']} | {r['ratio']}:1 | {r['status']} |")
        lines.append("")
        lines += [f"### {theme}: color-vision simulation of semantic pairs", "",
                  "Luminance ratio between the two simulated colors. Below about 1.3:1 the pair relies on hue alone, so the chart language always adds a redundant cue (dash, shape, position or direct label).", "",
                  "| pair | vision | a | b | luminance ratio |", "|---|---|---|---|---|"]
        for r in cvd_rows(t["palette"]):
            lines.append(f"| {r['pair']} | {r['vision']} | {r['a']} | {r['b']} | {r['lum_ratio']}:1 |")
        lines.append("")
    with open(os.path.join(root, "palette", "contrast_report.md"), "w") as f:
        f.write("\n".join(lines))
    for theme, t in out["themes"].items():
        for r in t["checks"]:
            if r["status"] in ("FAIL", "AA-large-only", "decorative-only"):
                print(theme, r["kind"], r["fg"], "on", r["bg"], r["ratio"], r["status"])
    print("core text roles pass AA everywhere:", ok)
    sys.exit(0 if ok else 1)
