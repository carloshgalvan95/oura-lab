# 0010. Phase 3 pre-registration

- Status: Accepted
- Date: 2026-12-01

## Context

Phase 3 hardens associations the brief already computes, and it states when a long-window trend and one before/after cut may turn on. I will not treat a result as confirmation until the reference, the candidates, the numeric rule, and the data rules are fixed. The history is only a few weeks long today, so a held-out set cannot exist yet. Phase 4 and phase 5 stay out of scope. No health values, tag names, identifiers, or host paths appear here.

## Decision

Phase 3 pre-registration, v1 locked.

- Status: v1 locked.
- Date: 2026-12-01 (America/Mexico_City).
- Scope: Phase 3 analytics only. Phase 4 forecast bake-off and phase 5 N-of-1 protocols are out of scope.
- Gate: I approve the reference, the candidates, the numeric rule, and the data rules before any confirmation run on the real warehouse. I accepted that gate on 2026-12-01. Thresholds do not move after a result is seen. A real-data confirmation run stays blocked until this gate and the held-out unlock.

### 1. Question and scope

**Question.** In this single-person daily series, which preregistered associations among night outcomes, lagged predictors, habits, calendar load, weekday, a configured dose-day label, and multi-week trends leave the personal baseline, with a stated n, uncertainty, and effect size?

**What phase 3 answers.** It hardens what the brief already computes (lagged rank correlations, habit contrasts, sleep gap versus configured targets, robust anomalies, weekday split, calendar join, dose-cycle phase) and it states when long-window trends and one before/after cut may turn on. Each computed result is an early signal or a reportable association under section 4.

**What it does not answer.** It does not claim causality. It does not give medical advice or suggest a change of dose. Official Oura app scores are not the headline. N=1 is not proof.

**Coverage honesty.** The history is only a few weeks long today. Valid nights may be fewer after the exclusions below. Until a candidate meets its minimum n, every result from it is exploratory and is flagged as an early signal. A configured dose-label change is a locked cut only, not treatment advice: a before/after cut at the date the dose label changes in the private context (the exact date is private and fixed in the private context file before any measurement). The post-cut window is still too short to evaluate.

### 2. Data and unit of analysis

**Grain.** One analytic row per local calendar `day` (`OURA_TIMEZONE`). The brief frame joins `sleep`, `daily_readiness`, `daily_activity`, `daily_stress`, and `ring_configuration`. Context comes from `v_context`: event count and minutes, tag labels or short aliases, weight in kg, dose label, experiment code. There is no `v_daily`. A missing context day stays null. Missing values are dropped and are never stored as zero.

**Shared outcomes.** `hrv`, `rhr_min`, `temp`, `readiness`, `lat_min`, `night_h`, `stress_high_min`. Named derived series: sleep gap versus the configured weekday/weekend targets, the fatigue index, and robust z-scores. Chart headlines must not use `DEFAULT_APP_METRICS` (including `score`, `steps`, `average_hrv`). A predictor such as `steps` may appear inside a lag cell. It must not be the brief headline.

**Exclusions (already in the frame).** Main night: longest `long_sleep`. Drop a night under 3 hours, a night on the ring setup date, and today's incomplete activity or stress. A `steps` value of 0 leaves activity missing. Confirmation uses complete nights only.

**Tags, dose, and privacy.** Any tag may enter a contrast. UUID codes are stored as `custom-` plus 8 hex characters (full 32 hex on a shared prefix). Optional private labels stay outside the repository. Sensitive codes are pooled as "Private habit" and are never named. The dose field is a short label, never an amount. `personal_info` stays private: email and other identifiers are never read. Profile weight, if used, is `weight` plus the sync day of `synced_at` only. Health rows, tokens, calendar titles, and host paths stay out of the public repository. Tests use synthetic data. A real-warehouse run is local, read-only, and happens only after this gate is approved and the held-out unlock is met.

### 3. Reference and candidates

**Reference (null).** The personal baseline is the robust z-score (median and MAD, with the configured floors). Fatigue is smoothed with `stats.ewma` at alpha 0.4. A night with `|z| > 2` is an anomaly. The permutation null is the existing seeded shuffle: for Spearman, shuffle `y` and compare `|rho|`; for two-group tests, a two-sided permutation of the mean difference. For Theil-Sen, the null is a slope consistent with zero (bootstrap interval; when a p-value is required, a day-order permutation with seed 11 and 1000 shuffles). The daily quiet-day rule stays an operational display rule. It is not the confirmation rule in section 4.

**Families.** Benjamini-Hochberg is applied inside each candidate family, not across all families. q-values follow the brief engine (`q_i` is the running minimum of `p_(k) * m / k`). Candidates are closed in v1. A later idea goes into a dated amendment, which I approve before the next run.

| ID | Candidate | Variables | Method (from `stats.py` and the brief engine) | Lag / cut | Effect size |
| --- | --- | --- | --- | --- | --- |
| C1 | Lagged predictor-outcome matrix (existing family) | Predictors: `steps`, `active_min`, `sed_min`, `stress_high_min`, `recovery_high_min`, `stress_bal`, `nap_h`. Outcomes: the shared list. Also `bed_min` with each outcome except `stress_high_min`. | `spearman`, 1000 permutations, seed 7 | Predictors at lags 1 and 2. `bed_min` at lag 0 only. | Spearman rho |
| C2 | Habit and tag two-group contrasts (existing family) | Each eligible tag (aliases or private labels; sensitive codes pooled). Outcomes: the shared list. | Hedges' g with pooled SD floored at half the metric floor; 1500-draw permutation p (seed 11); 500-draw bootstrap interval (seed 11). Not the normal interval from `hedges_g`. | Same exposure rule as the engine (including the 6 hour offset) | Hedges' g (with minus without) |
| C3 | Weekday versus weekend | Monday-Friday versus Saturday-Sunday, matching the target split. Outcomes: `night_h`, sleep gap, `hrv`, `bed_min`. | Same two-group method as C2 | Lag 0 (`day`) | Hedges' g |
| C4 | Calendar load | `v_context` `events` and `minutes`. Outcomes: `night_h`, `hrv`, `rhr_min`, `lat_min`, `stress_high_min`. | `spearman`, 1000 permutations, seed 7 | Lag 0 on `day` | Spearman rho |
| C5 | Configured dose-cycle phases | Label `dose` only. Outcomes: robust z of `hrv`, `rhr_min`, `temp`, `readiness`. Phases 0-1 versus 2-6. | Same two-group method as C2, once unlocked. The existing mean-z contrast of 0.4 is a chart rule, not confirmation. | Phase relative to the configured dose day | Hedges' g |
| C6 | Dose-label change, before versus after | Locked cut: a before/after cut at the date the dose label changes in the private context (the exact date is private and fixed in the private context file before any measurement). Outcomes: the same four z-scores, plus sleep gap. | Same two-group method as C2 | That cut only. No other cut in v1. | Hedges' g |
| C7 | Multi-week sleep-gap trend | Daily sleep gap versus configured targets, complete nights. | `theil_sen` of gap against days since the first point, as hours per week, bootstrap interval (400 draws, seed 11) | No lag. Long-window only. | Weekly Theil-Sen slope |
| C8 | Weight weekly slope (existing readout) | kg from the private weight log, with profile weight only as the brief already allows | `theil_sen`, weekly slope, 400-draw bootstrap interval, seed 11 | No lag | Weekly Theil-Sen slope |

Pearson is not a second test of the same pairs in v1. Forecasts stay in-sample fans and are not scored as confirmation here.

### 4. Numeric decision rule

These defaults are locked. I accepted them on 2026-12-01. A miss is recorded as a miss. It is not promoted, and the threshold is not relaxed to fit it.

**Early signal versus reportable association.**

- *Computable, early signal.* A method may run at the engine floors already in code (C1: at least 7 complete pairs; C2: the engine's minimum group size, with ranking still requiring at least 4 per side; C5 display: at least 3 nights per side; C7/C8: at least 3 points). Any result with `n < 14`, or with an arm below the reportable floor, is an early signal. While the history is only a few weeks long today, this is the only class that can exist.
- *Reportable association.* All of the following, on the discovery set (section 5), and only after that candidate's unlock:
  1. Minimum n: C1 and C4, at least 14 complete pairs. C2, C3, C5, and C6, at least 8 nights in each arm. C7, at least 28 complete nights. C8, at least 14 points.
  2. Two-sided permutation p, converted to a Benjamini-Hochberg q inside that family, with `q <= 0.10`. For C7 and C8, the bootstrap interval excludes 0, and a day-order permutation p enters the same BH family when more than one slope is tested.
  3. Effect-size floor: `|rho| >= 0.40` for C1 and C4; `|g| >= 0.50` for C2, C3, C5, and C6; for C7, `|weekly slope| >= 0.25` hours per week; for C8, `|weekly slope| >= 0.20` kg per week.
  4. Stability: the sign stays the same, and the result still meets (2) and (3), after dropping the last 3 complete nights of the discovery set. This check unlocks only when n still meets the minimum after that drop.

The brief's quiet-day "strong" bar (`q < 0.20`, or `p < 0.01` and `n >= 8`) and the `early: true` flag when `n < 14` stay as they are. Forest and lag-map charts stay `early: true` in the brief even when `n >= 14`. The reportable label here is a confirmation class for phase 3, not a silent brief change. CUSUM is not reset after a crossing. Quiet mode still blocks on any `|z| > 2` on the last night.

### 5. Held-out set

The held-out set is the last K=14 complete nights, in chronological order, once the warehouse has at least 42 valid nights. The discovery set is every earlier complete night (at least 28). Candidates are estimated only on discovery. The held-out set is scored once, with the same frozen rule, and that report is not revised.

It cannot exist yet. The history is only a few weeks long today. A shorter reserve now would leave discovery below the lag-pair floor and far below any reportable minimum. No confirmation evaluation runs until the 42-night unlock, or until a dated amendment that I approve first. Missing or excluded nights push that unlock out. The first held-out evaluation waits for the count, not for a calendar guess.

### 6. Reporting format

Charts only. No tables in the brief or in a public write-up of real results. Public docs use synthetic figures. Every finding shows integer `n` (and arm counts for a two-group test). `early` is true when `n < 14`. Uncertainty is shown: bootstrap interval, permutation p, and family q. Wording is observational ("is associated with", "coincided"), never causal, and never a suggestion to change a dose. No medical advice, no app-metric headline, no typographic long dashes, and no tag names or personal details in the public repository. A miss is reported as a miss. Silence (nothing leaves the baseline) remains a first-class outcome.

### 7. Risks and rollback

| Risk | Level | Mitigation | Rollback |
| --- | --- | --- | --- |
| Narrative overfit on a few weeks of history | High | Everything is early signal until unlock. | Do not promote any v1 result into confirmation language. |
| Adding cuts after seeing results | High | Closed candidate list. Amendments dated and approved before the next run. | Discard an unregistered cut. Do not amend a rule after a peek. |
| Large lag family | Medium | BH inside C1, plus the rho floor and the n floor. | A cell that fails q or the floor is a miss. |
| Dose-label post-cut arm is tiny today | High | C6 stays locked and is not reportable until both arms meet n. | Leave C6 early or unevaluable. Do not shrink the arm floor. |
| Morning Oura amendments | Medium | Today is incomplete. Confirmation uses complete nights only. | Rebuild after the day closes. |
| App scores or private fields | Medium | Validator metric set. Email is never read. | Drop the finding. Do not commit the value. |

Project rollback: keep the daily brief's current early-signal behavior. This pre-registration does not change the daily routine, does not rewrite thresholds in code, and does not run a real-warehouse confirmation until the gate and the held-out unlock are both met.

### 8. Iteration plan

This file is **v1**. Iteration after more data is expected. It is done by versioned amendments, not by moving a threshold after a result.

- **v1 (now):** lock the question, the candidates, the rule, and the unlocks. Compute only as early signal, or not at all, until n allows it. Synthetic method tests (a planted effect is detected; a non-effect is not sold; BH behaves as declared) can proceed in the public repo without this gate.
- **An amendment** (v1.1, v1.2, or v2) is dated, written, and approved by me before any new real-data measurement that uses the change. It may add a candidate, widen a lag range, or raise (not lower) a floor. It may not drop a miss, carve a new cut after seeing the series, or reuse the held-out set.
- **v2 (planned):** when valid nights reach the held-out unlock, or when I approve a later widening. The held-out evaluation is run once under the then-frozen rule.

### Accepted defaults

I accepted all nine defaults on 2026-12-01.

1. Reportable q-value: `q <= 0.10` for confirmation, and the brief's quiet-day bar stays at `q < 0.20` (or `p < 0.01` and `n >= 8`).
2. Effect-size floors: `|rho| >= 0.40`, `|g| >= 0.50`, sleep-gap slope `0.25` h/week, weight slope `0.20` kg/week.
3. Reportable minimum n: 14 complete pairs for correlations, 8 nights per arm for two-group tests, 28 nights for C7, 14 points for C8.
4. Held-out carve: last 14 complete nights, first evaluated when valid nights reach 42.
5. Stability check: re-test after dropping the last 3 complete discovery nights.
6. C6 stays locked in v1, unevaluable until both arms meet n, rather than dropped until later.
7. C4 uses both `events` and `minutes` in one BH family, lag 0 only.
8. The brief does not change in phase 3 v1 (quiet-day rule, always-early forest and lag-map, daily routine). Confirmation lives in this write-up until a later approved change.
9. First real-warehouse work after this approval: synthetic tests and docs first; no confirmation run until the held-out unlock, with at most a read-only early-signal inventory that cannot promote a finding.

## Consequences

- Real-data confirmation runs are blocked until the gate and the held-out unlock.
- The brief, the validator, and the daily routine do not change in v1. Thresholds in code stay as they are.
- Synthetic method tests may proceed in this repository. They do not use a real series.
- A later change is a dated amendment that I approve before the next real-data measurement.

## Risks

The table in section 7 is the v1 risk list. The high risks are a few weeks of history, a cut added after a result, and a dose-label arm that is still too small. Mitigation is the early-signal flag, a closed candidate list, and the arm floor. I do not lower a floor to fit a miss.

## Rollback

Keep the daily brief's current early-signal behavior. This record does not change the daily routine, does not rewrite thresholds in code, and does not run a real-warehouse confirmation until the gate and the held-out unlock. Revert this ADR before any real-data measurement if I discard v1.

## Alternatives considered

- Leave the rule unwritten until the series is long. I rejected this. A threshold chosen after seeing results is the failure this record exists to prevent.
- Start confirmation on the current history. I rejected this. The history is only a few weeks long today, and the held-out set needs 42 valid nights.
