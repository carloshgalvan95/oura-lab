#!/usr/bin/env bash
# Rebuild generated files. Headless Chrome is required for PNG sheets and mocks.
# The CI drift check is check_drift.py and does not render pixels.
set -euo pipefail
cd "$(dirname "$0")"
python3 palette.py
python3 build_tokens.py
python3 build_marks.py
python3 build_concept_sheet.py
python3 build_chart_sheet.py
python3 build_mocks.py
python3 build_layout.py
python3 build_icons.py
python3 build_icon_preview.py
python3 build_specimens.py
find .. -name "*.png" -not -path "../fonts/*" -print0 | xargs -0 python3 clean_png.py --check
