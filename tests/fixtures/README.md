# Fixtures

Every file in this directory is synthetic. I invented the rows. They are not measurements from a real person, and they are not exported from a device.

`synthetic_valid_brief.json` is a synthetic brief used by the validator tests. It is not an operational export.

`synthetic_brief_charts.json` and `synthetic_brief_quiet.json` are invented briefs for the chart template. The numbers, habit names, and dates are not measurements.

Do not replace them with real data.

`api/` is written by `tests/generate_api_fixtures.py` with seed 20261201. `detail_derived.json`, `detail_derived_early.json`, `detail_long_90.json`, and `detail_sparse.json` carry the optional detail keys. The other files in `api/` stay as they were.
