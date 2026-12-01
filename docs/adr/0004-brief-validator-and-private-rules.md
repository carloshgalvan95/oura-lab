# 0004. Brief validator and private rules file

- Status: Accepted
- Date: 2026-12-01

## Context

A daily brief is chart-only text plus a small JSON payload. Before any brief is shown, something has to reject a payload that breaks the product rules: a table, a metric the Oura app already shows, a missing sample size, an early signal that is not flagged, causal language, a suggestion to change a dose, a sensitive label, or a canvas that is not a single data line.

This repository is public. [ADR 0001](0001-public-repo-and-privacy-boundary.md) keeps sensitive labels out of git. The validator still has to enforce them on a private machine. The statistics used later have to be testable here without a new runtime dependency and without a real series.

## Decision

`src/oura_lab/stats.py` is pure Python and uses the standard library only. Missing values are dropped and are never stored as zero. Each result reports `n`.

`src/oura_lab/validate.py` is the gate. It checks one brief object and, separately, lints a canvas file. The neutral rules (causal phrases and a generic dose-change pattern) live in the package. Sensitive labels and any extra phrases load from the JSON file named by `OURA_LAB_RULES_FILE`. If that variable is unset, or the file is missing, the validator still runs: the sensitive-label list is empty and the neutral rules stay in force. A file that exists but is not usable is an error. The commands are `oura-lab validate` and `oura-lab lint-canvas`.

The default app-metric set is a configurable list of endpoint field names the Oura app already shows. Chart class names are a fixed allowed set.

## Consequences

- Tests use synthetic briefs and placeholder labels such as `sensitiveword1`. They do not contain a real label list.
- A later brief engine has to emit this JSON shape. This ADR does not build that engine, the charts, or a forecast.
- I will not commit a filled rules file, a host path, or a personal phrase pack.
- The canvas cannot import or render `Table`, `Properties`, or `Metrics`. The serialized `const DATA = ... as unknown as Brief;` line is at most 32000 bytes.
- Adding a statistics dependency would be a new decision. The helpers stay on the standard library until that decision.

## Alternatives considered

- Put every phrase and label in the repository. I rejected this. A public history would then contain the private list.
- Treat a missing rules file as a hard error. I rejected this. The public package has to validate a synthetic brief with no private file present.
- Depend on a statistics library. I rejected this. The functions are small, and a known-answer test does not need one.
