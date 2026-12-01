# Privacy

This repository is public. The boundary below is the rule for every commit.

## What may enter

- Source code, tests, and tool configuration.
- Synthetic fixtures that I invented. They are not measurements from a real person.
- Documentation, issue templates, and architecture decision records.
- The lockfile and the empty variable names in `.env.example`.

## What must stay out

- Health data, and any export from a ring, a phone, or a backup.
- Tokens, client secrets, API keys, private keys, and session files.
- Calendar data.
- Personal identifiers.
- Host paths and machine-specific configuration, including `config.local.*`.
- Database files (`*.duckdb`, `*.db`, `*.sqlite`) and operational exports (`brief*.json`, `agenda*.json`).

## Text, logs, and tests

Sensitive labels never appear in prose, logs, tests, or commit messages. Sensitive labels include condition names, medication names, doses, and other personal categories. I do not list real ones in this file.

Do not print or log a secret. A test must not embed a token to make a call succeed.

## Models

A model sees precomputed aggregates only. It does not see a raw personal series, a calendar, or a token.

## Personal info

The Oura collection `personal_info` contains personal identifiers: age, weight, height, biological sex, and email. Sync does not request it unless `OURA_INCLUDE_PERSONAL_INFO` is set to true. Leave that variable unset on a machine that should not store those identifiers. When it is enabled, the rows stay in the private data directory. They are not fixtures, logs, or commits in this repository.

## Local data

Private files stay in a directory outside this repository. I point at that directory with `OURA_DATA_DIR`. The value belongs in `.env`, which is gitignored. I do not write the real path in the repository. The token file in that directory is `tokens.json`. Sync does not print or log the client id, the client secret, or token values.
