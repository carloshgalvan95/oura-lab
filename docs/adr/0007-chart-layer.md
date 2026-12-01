# 0007. Chart layer on the brief contract

- Status: Accepted
- Date: 2026-12-01

## Context

`oura-lab brief` already writes a validator-shaped document. The registry classes are `trend`, `derived`, `balance`, `forecast`, `effect`, `correlation`, `dose_phase`, and `experiment`. `lint_canvas` accepts one TSX file with one `const DATA = ... as unknown as Brief;` line and rejects tables and typographic long dashes. It does not compile TypeScript. A public chart has to consume the `c` blocks `assemble.py` emits, including a regularity block that previously had minute fields and no dates.

## Decision

Charts live in one template, `canvas/brief.tsx`. `oura-lab canvas --from <brief.json> --out <file>` stamps a brief into that file with `serialized_data_line`. It does not write the file when `validate_document` or `lint_canvas` fails. CI does not run a TypeScript compiler.

The contract is [the chart spec](../chart_spec.md). Six types are allowed: `scatter`, `line`, `heatmap`, `bars`, `stacked`, and `columns`. `stacked` has no registry class. The primary types are `line` for fatigue, z-scores, forecast, and the configured cycle; `columns` for stress balance, sleep gap, and the experiment; `scatter` for regularity and weight; `bars` for habit tests; `heatmap` for lags.

Z-scores are four aligned lines, not one overplotted chart. Sleep draws the daily gap as columns and the cumulative gap as a separate line. The experiment draws night hours as columns and encodes adherence in the fill and the label. The weight line uses `weekly_slope` through the mean of the points, because the block has no intercept. A quiet day follows `meta.quiet`. An empty `angles` list does not by itself mean the day is quiet, because the engine always leaves that list empty.

The regularity block gains `days`: ISO dates for the valid nights, oldest first, aligned with `bed_min` and `wake_min`. No other brief field changes.

## Consequences

- A reader can stamp a synthetic brief and lint the canvas without a host renderer.
- Unknown keys on a block stay allowed, so `days` does not break an older reader.
- CI does not compile or render TypeScript. `lint-canvas` accepts a file with the wrong kit props. Rendering a synthetic page in the host showed the names that compile: `Section` uses `heading`, `Page` requires `title`, and `useGrokTheme()` returns objects (`text`, `border`, `dataviz`, `kind`, and the ink tuple `chart`). The template reads those objects and does not substitute hex colors.
- I will not add a table, an app-score headline, a second DATA line, an angles chart, or a `stacked` chart until a registry class needs one.
- I will not put a TypeScript build in CI for this template.

## Alternatives considered

- Draw every series in a single overplotted chart. I rejected this for z-scores and for the sleep cumulative line. Direct labels on a small multiple are easier to read, and the primary type does not change.
- Keep the experiment as adherence dots only. I rejected this. Night length is the comparison the caption already states, and adherence is still labeled on each column.
- Treat an empty `angles` list as a quiet day. I rejected this. `meta.quiet` is the flag the engine sets, and angles stay empty until a later step.
