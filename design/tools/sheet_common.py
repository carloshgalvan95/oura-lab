"""Shared CSS for the generated sheets (fonts, palette variables)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def font_css(rel="../fonts"):
    return f"""
@font-face{{font-family:"Shippori Mincho";src:url("{rel}/ShipporiMincho-Regular-latin.ttf");font-weight:400}}
@font-face{{font-family:"Shippori Mincho";src:url("{rel}/ShipporiMincho-Medium-latin.ttf");font-weight:500}}
@font-face{{font-family:"Shippori Mincho";src:url("{rel}/ShipporiMincho-SemiBold-latin.ttf");font-weight:600}}
@font-face{{font-family:"Schibsted Grotesk";src:url("{rel}/SchibstedGrotesk-VF.ttf");font-weight:400 900;font-style:normal}}
@font-face{{font-family:"Schibsted Grotesk";src:url("{rel}/SchibstedGrotesk-Italic-VF.ttf");font-weight:400 900;font-style:italic}}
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
