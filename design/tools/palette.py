"""Oura Lab palette: single source for hex values and WCAG contrast checks.

Run: python3 tools/palette.py   (writes palette/contrast.json and palette/contrast_report.md)
WCAG 2.x relative luminance and contrast ratio, sRGB.
"""
import json, os, sys

# Base: Mickey's approved "Washi tray" palette (brand_research_mickey.md, section 2.2).
# Changes by this package, all for legibility: ink-3 darkened in both themes so it passes 4.5:1 on tiles,
# plus sunken and sand added for wells and sleep-stage fills. Glass tints follow Mickey: canvas (light) or tile (dark).
PALETTE = {
    "light": {
        "ground":   "#F4F0E8",  # canvas, washi paper
        "tile":     "#ECE6DA",  # matte bento tile
        "sunken":   "#E2DACB",  # wells, segmented track, night bands
        "hairline": "#D9D1C1",  # 1dp tile edge, the only optional gridline
        "ink":      "#2B2A27",  # sumi: primary text, today stone
        "ink-2":    "#5E5A52",  # secondary text
        "ink-3":    "#625D55",  # tertiary text, axis labels (Mickey #6F6A60 fails on tile)
        "stone":    "#77716A",  # baselines, references, light sleep
        "moss":     "#4E5B49",  # default single series, push verdict
        "clay":     "#9A5B3A",  # recover verdict, brand stone, rare emphasis
        "indigo":   "#3F5A73",  # hold verdict, comparison series
        "ochre":    "#8F6A1F",  # 4th series, early-signal tag
        "sand":     "#B39A72",  # fills only: REM, weekend
        "glass-tint": "#F4F0E8",
    },
    "dark": {
        "ground":   "#1C1B19",
        "tile":     "#262421",
        "sunken":   "#302D29",
        "hairline": "#3A3733",
        "ink":      "#EAE5DC",
        "ink-2":    "#B5AEA2",
        "ink-3":    "#9A9488",  # Mickey #8F897E is 4.4 on tile
        "stone":    "#A39D91",
        "moss":     "#9DAE92",
        "clay":     "#D08A5C",
        "indigo":   "#8FAAC4",
        "ochre":    "#D0A754",
        "sand":     "#A48D67",
        "glass-tint": "#262421",
    },
}
GLASS_ALPHA = {"regular": 0.80, "dense": 0.90}  # dense when glass carries secondary text (Mickey's rule)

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
TEXT_BG = ["ground", "tile", "sunken"]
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
        out["themes"][theme] = {"palette": p, "checks": rows}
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

SEMANTIC_PAIRS = [("moss", "clay"), ("moss", "indigo"), ("clay", "indigo"), ("ochre", "clay")]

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
