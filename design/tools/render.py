"""Render HTML or SVG to PNG with headless Chrome, then strip metadata.

Usage: python3 tools/render.py input.html output.png WIDTH HEIGHT [SCALE] [--transparent]
WIDTH and HEIGHT are CSS pixels (dp); SCALE is the device scale factor (default 2).
"""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clean_png import clean

CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")

def render(src, out, w, h, scale=2, transparent=False):
    if not CHROME:
        raise RuntimeError("headless Chrome is not installed; set CHROME to the binary")
    src = os.path.abspath(src)
    profile = tempfile.mkdtemp(prefix="oura-lab-chrome-")
    cmd = [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
           "--disable-dev-shm-usage", f"--user-data-dir={profile}",
           "--allow-file-access-from-files", "--virtual-time-budget=4000",
           f"--force-device-scale-factor={scale}", f"--window-size={w},{h}",
           f"--screenshot={os.path.abspath(out)}", "file://" + src]
    if transparent:
        cmd.insert(5, "--default-background-color=00000000")
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except subprocess.TimeoutExpired:
        # Some headless builds write the screenshot and then do not exit.
        if not os.path.exists(out) or os.path.getsize(out) == 0:
            raise
    clean(out, dpi=72 * scale)

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--transparent"]
    render(a[0], a[1], int(a[2]), int(a[3]), float(a[4]) if len(a) > 4 else 2, "--transparent" in sys.argv)
