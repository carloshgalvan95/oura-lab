# 0001. Public repository and privacy boundary

- Status: Accepted
- Date: 2026-12-01

## Context

Oura Lab is a public portfolio repository. Exports from an Oura ring are health data. A public git history cannot be treated as private after a push. I need a boundary that later pull requests can test, not only a note in a README.

## Decision

This repository stays public and holds code, docs, and synthetic fixtures only. Health data, tokens, calendar data, personal identifiers, and host paths stay out. Tests and examples use data I invented. A model that reads this repository sees precomputed aggregates only, never a raw personal series. Sensitive labels (condition names, medication names, doses, and other personal categories) do not appear in text, logs, tests, or commits.

The private directory that holds real exports is configured with `OURA_DATA_DIR` and lives outside the repository.

## Consequences

- CI and a local test fail when a tracked file looks like a database, a token file, a brief export, or a filled env file, and when tracked text contains a host path or a typographic long dash.
- `.gitignore` refuses operational csv and json outside `tests/fixtures/`, with an explicit allowlist for those fixtures and for `.cursor/environment.json`.
- I cannot reproduce a chart from real rows inside this repository. Demos use synthetic rows with a known shape.
- A leak means I rotate the secret and rewrite history. Deleting the file in a later commit is not enough.

## Alternatives considered

- A private repository. I rejected this. The portfolio has to be readable without granting access to personal data.
- Redacted real exports as fixtures. I rejected this. Redaction is easy to get wrong, and a partial series can still identify a person.
