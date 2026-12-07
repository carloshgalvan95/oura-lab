# Chart spec

The daily brief is chart-only. `oura-lab brief --out` writes the JSON. `canvas/brief.tsx` draws it. `oura-lab canvas --from <brief.json> --out <file>` stamps that JSON into the template with `serialized_data_line`. The command writes the file only when `validate_document` and `lint_canvas` both pass.

`c` is a list of blocks. A chart finds its block with `id`. It does not treat `c` as a record. A missing block hides its section. A present block with nothing to draw shows a one-line caption.

Numbers are the values the engine emits. Missing points are JSON `null` and are drawn as gaps: a line stops and starts again, and a missing column or cell stays empty. Every chart shows `n` and, when `early` is true, the words "early signal". Captions stay observational.

## Types

| Type | What it draws |
| --- | --- |
| `scatter` | Points, with an optional reference line. |
| `line` | Polylines on a shared x-axis. A gap splits the stroke. |
| `heatmap` | A grid whose fill encodes a signed value. |
| `bars` | Horizontal intervals. A forest plot is this type. |
| `stacked` | Segments stacked in one bar. No registry class uses this type. It stays in the contract for a later chart. |
| `columns` | Vertical bars from a baseline, including bars that diverge around zero. |

## Registry mapping

The id and class are the ones `assemble.py` emits. The type is the primary encoding in `canvas/brief.tsx`. Metrics, in that same order, are `fatigue_index`, `z_adverse`, `stress_recovery_balance`, `sleep_cumulative_balance`, `bedtime_wake_regularity`, `next_nights`, `tag_effects`, `lag_spearman`, `dose_cycle_z`, `weight_trend`, and `active_experiment`.

| Registry id | Class | Type | Block fields |
| --- | --- | --- | --- |
| `fatigue` | `trend` | `line` | `id`, `n`, `early`, `days`, `index`, `ewma`, `debt3`, `cited`, `regime` (`dir`, `i`) |
| `zlines` | `trend` | `line` | `id`, `n`, `early`, `days`, `hrv`, `rhr_min`, `temp`, `readiness`, `anomalies` (`metric`, `i`, `z`, `adv`) |
| `stress_balance` | `derived` | `columns` | `id`, `n`, `early`, `days`, `stress_min`, `recovery_min`, `balance` |
| `sleep_goal` | `balance` | `columns` | `id`, `n`, `early`, `days`, `gap_h`, `cumulative_h`, `weekday_net_h`, `weekend_net_h`, `weekday_met`, `weekend_met`, `weekday_nights`, `weekend_nights` |
| `regularity` | `derived` | `scatter` | `id`, `n`, `early`, `days`, `bed_min`, `wake_min`, `bed_sd_min`, `wake_sd_min`, `bed_median_min`, `wake_median_min`, `social_jet_lag_min` |
| `forecast` | `forecast` | `line` | `id`, `n`, `early`, `method`, `sleep_method`, `readiness`, `hrv`, `total_h` |
| `forest` | `effect` | `bars` | `id`, `n`, `early`, `tests` (`exposure`, `outcome`, `n_with`, `n_without`, `n`, `g`, `ci_low`, `ci_high`, `p`, `q`, `early`) |
| `lagmap` | `correlation` | `heatmap` | `id`, `n`, `early`, `cells` (`predictor`, `outcome`, `lag`, `n`, `rho`, `p`, `q`, `early`) |
| `dose` | `dose_phase` | `line` | `id`, `n`, `early`, `note`, `means` (`outcome`, `amount`, `phase`, `mean_z`, `n`), `contrasts` (`outcome`, `diff`, `n_early`, `n_rest`, `mean_early`, `mean_rest`) |
| `weight` | `trend` | `scatter` | `id`, `n`, `early`, `days`, `kg`, `weekly_slope`, `slope_low`, `slope_high`, optional `note` |
| `experiment` | `experiment` | `columns` | `id`, `n`, `early`, `experiment_id`, `title`, `protocol`, `start`, `end`, `status`, `day`, `of`, `slots` (`day`, `adherence`, `lat_min`, `night_h`), `baseline_lat_min`, `baseline_night_h`, `pre_naps`, `eval_lat_min`, `eval_night_h`, `adherent`, `tracked`, `review`, optional `note` |

`calendar` is `{id, note}` and `periods` is `{id, items: [{name, end, before, after}]}`. They are captions, not charts. Period names in fixtures are invented, such as Period A.

A forecast payload that is present has `days`, `yhat`, `low`, and `high` for the future horizon. An EWMA payload (`readiness`, `hrv`) also has `n`, `early`, `alpha`, `mae`, `mae_naive`, and `scale`. A sleep payload also has `target_h` and `p_goal`. There is no observed history in the block.

## How each chart is drawn

- Fatigue is two lines, `index` and `ewma`, with the last point marked today. A band from -0.5 to 0.75 is hold. Above it is recover and below it is push. `regime.i` is a vertical level-shift marker. `debt3` is named in the caption.
- Z-scores are four aligned line charts, one per field, clipped to -3 to 3. Higher is worse. An anomaly is a ring on that panel. A heavier ring means `adv` is true. This is still type `line`. Four panels are easier to read than one overplotted chart.
- Stress balance is one column per day from zero to `balance`. The stress and recovery minute counts are labeled under the day. Positive is more recovery than stress.
- Sleep gap is columns around zero. Weekend columns (Saturday or Sunday on `days`, the same rule as the engine) are outlined and weekday columns are filled. The cumulative gap is a second line chart under the columns, not a second axis on the same plot. The primary type stays `columns`. The caption reports met counts and net hours and does not repeat a target hour.
- Regularity is two scatter panels, bedtime and wake. `bed_min` is minutes after 18:00, modulo 1440. `wake_min` is minutes since midnight. A dashed line marks the median. Weekend nights are squares. `days` are the valid nights, oldest first, aligned with those minute lists.
- Forecast is one small line chart per present payload. A band runs from `low` to `high` and a line runs through `yhat`. Sleep may add a dashed target line. The caption compares `mae` with `mae_naive` and may show `p_goal` as a percentage.
- The forest plot is horizontal intervals from `ci_low` to `ci_high`, with a moss dot at `g`. The interval is ink. A hollow dashed mark means `n` is below 5. The ends read less and more. `p` and `q` are not drawn. The caption calls these associations. The engine interval is the 5th to 95th percentile, 90 percent. An API snapshot carries `ci_level` 0.90. The canvas template does not read `ci_level`.
- The lag map is one heatmap. Rows are predictor and outcome pairs and columns are lags 0 to 2, or, on a wide screen, rows are predictors and columns are outcomes with a control that switches lag. A stone's area encodes the size of `rho` and its shape and color encode the sign. A missing `rho` leaves the cell empty and may show `n`. `p` and `q` are not drawn.
- The configured cycle is mean z against phase 0 to 6, one line per amount, for the selected outcome. Point size follows `n`. A control switches outcome. Amounts are configuration levels, not a unit of mass. Contrasts sit in the caption. The section says configured cycle and does not advise a change of amount.
- Weight is points at (`days`, `kg`). When `weekly_slope` is present, the canvas template draws a line with that weekly slope through the mean of the points. The brief block has no intercept, so the mean is the anchor. An API snapshot that carries `anchor_day` and `anchor_kg` draws that line through the anchor. The slope interval is the 10th to 90th percentile, 80 percent, and the snapshot carries `ci_level` 0.80. The caption reports `slope_low` and `slope_high`. The canvas template is unchanged.
- A line block other than the fatigue hero may carry `base_low` and `base_high`. The center is the median of the present values. The half width is 1.4826 times the median absolute deviation, and it is never below a floor passed in by the caller. Fewer than 14 present values omit the keys. The fatigue hero uses `hold_low` and `hold_high` instead. The band is descriptive and says nothing about cause.
- The experiment is columns of `night_h` in day order. Filled means `ok`, a solid outline means `outside`, a dashed outline means `none`, and an open outline or an empty marker means `null`. A missing `night_h` is a gap. The caption names the protocol, status, baseline, evaluation, and adherent count. The protocol text in fixtures is generic.

`meta.quiet` true shows a Quiet day section and still draws the charts that are present. An empty `angles` list on a brief that is not quiet shows a short empty state, not a quiet label. The engine leaves `angles` empty on every brief, so an empty list is not the same fact as `meta.quiet`. Angles, when present, show title, takeaway, and caveat, and they have no chart of their own. Candidates are not drawn.

The template imports `Callout`, `Grid`, `Page`, `Section`, `Segmented`, `Text`, `useGrokTheme`, and `useState` from `grok/canvas`. Charts are inline SVG with `role="img"` and an English `aria-label`. `Section` takes `heading`, not `title`. `Page` requires `title`. This template uses `Oura Lab daily brief`, and it passes `summary` only for the loaded brief, from `verdict.line`.

CI does not compile or render TypeScript, so `lint-canvas` does not catch a wrong prop. The template was checked by rendering a synthetic page in the host. Theme values are objects: `text.primary`, `text.secondary`, and `text.tertiary`; `border.default` and `border.subtle`; `dataviz.categorical`, plus `dataviz.other` and `dataviz.negative`. `theme.kind` is `light` or `dark`. `theme.chart` is a 4-tuple of ink shades and is not used for marks. There is no hex fallback.
