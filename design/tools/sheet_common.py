"""Shared CSS for the generated sheets (fonts, palette variables)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def font_css(rel="../fonts"):
    return f"""
@font-face{{font-family:"Fraunces";src:url("{rel}/Fraunces-Medium-latin.ttf");font-weight:500}}
@font-face{{font-family:"Fraunces";src:url("{rel}/Fraunces-SemiBold-latin.ttf");font-weight:600}}
@font-face{{font-family:"DM Sans";src:url("{rel}/DMSans-Regular-latin.ttf");font-weight:400;font-style:normal}}
@font-face{{font-family:"DM Sans";src:url("{rel}/DMSans-Medium-latin.ttf");font-weight:500;font-style:normal}}
@font-face{{font-family:"DM Sans";src:url("{rel}/DMSans-SemiBold-latin.ttf");font-weight:600;font-style:normal}}
@font-face{{font-family:"DM Sans";src:url("{rel}/DMSans-Bold-latin.ttf");font-weight:700;font-style:normal}}
@font-face{{font-family:"DM Sans";src:url("{rel}/DMSans-Italic-latin.ttf");font-weight:400;font-style:italic}}
"""

def palette():
    with open(os.path.join(ROOT, "palette", "contrast.json")) as f:
        return {k: v["palette"] for k, v in json.load(f)["themes"].items()}

def read(rel):
    with open(os.path.join(ROOT, rel)) as f:
        s = f.read()
    return s[s.index("<svg"):]

def sized(svg, px):
    return svg.replace("<svg ", f'<svg width="{px}" height="{px}" ', 1)
