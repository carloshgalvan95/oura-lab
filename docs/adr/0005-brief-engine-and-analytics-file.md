# 0005. Brief engine layout and private analytics file

- Status: Accepted
- Date: 2026-12-01

## Context

The validator in [ADR 0004](0004-brief-validator-and-private-rules.md) already defines the brief JSON. The warehouse already stores Oura collections in DuckDB. A brief has to be built from that warehouse without a model call and without putting sleep targets, protocol notes, or host paths in git.

The validator rules file is optional: a missing `OURA_LAB_RULES_FILE` still validates. Sleep targets are different. Without them the verdict cannot be computed, and a default target in the repository would be someone's real number or a fake that looks like one.

## Decision

The brief engine lives in `src/oura_lab/brief/`. The command is `oura-lab brief --out <path>`. It opens `oura.duckdb` read-only, using `OURA_DATA_DIR` and `OURA_TIMEZONE`, and it does not read the OAuth client id or secret.

Sleep targets and optional private paths load from the JSON file named by `OURA_LAB_ANALYTICS_FILE`. A missing file is an error. The package has no default targets. Optional MAD floors have generic numeric defaults that are not personal targets.

The document follows the validator: `meta` has only `slot` and `quiet`, `c` is a list, and angles stay empty. Run details stay in memory. Habit effects, forecasts, and candidate ranking are not part of this command. The strong-finding input of the quiet-day rule stays false until that work exists.

## Consequences

- A brief requires the analytics file, the data directory, and at least five valid nights.
- Tests use placeholder targets of 8 hours and invented dates. They do not open a personal database.
- I will not commit a filled analytics file, a host path, or a protocol that names a person.
- Charts are still a separate step. This ADR does not draw them.
- Adding forecasts or habit tests is a later change in this package, not a second brief builder. [ADR 0006](0006-brief-inference.md) is that change.

## Alternatives considered

- Put example targets in code and override them from the environment. I rejected this. A committed target is easy to mistake for a real one, and the verdict should fail closed when the file is absent.
- Require the OAuth client id to build a brief. I rejected this. The command only reads the local warehouse, so it should not load secrets it does not use.
- Store the engine in the existing flat modules. I rejected this. The frame, the indices, and the document assembly are one feature and should stay together.
