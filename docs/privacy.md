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

## Validator rules file

The brief validator ships with neutral English patterns only. Those patterns are the causal phrases `causes`, `caused`, `because of`, and `thanks to`, plus a generic pattern for a suggestion to change a dose or a medication. The pattern does not name a product.

Sensitive labels, extra causal phrases, and extra dose patterns are not stored in this repository. They load from a JSON file whose path is `OURA_LAB_RULES_FILE`. The path belongs in `.env` and stays outside the repository. I do not write the real path, or a real label, in git.

The file is an object with optional lists of strings:

- `sensitive_labels`: literal phrases.
- `causal_phrases`: literal phrases, appended to the neutral list.
- `dose_patterns`: regular expressions, appended to the neutral pattern.

A missing file, or an unset variable, is not an error. The validator then uses the neutral patterns and an empty sensitive-label list. A file that exists but is not a usable object is an error. The validator does not print the matched sensitive label.

## Analytics file

The brief needs sleep targets. Those targets, and any optional paths to a protocol file or sleep-correction notes, load from a JSON file whose path is `OURA_LAB_ANALYTICS_FILE`. The path belongs in `.env` and stays outside the repository. I do not write the real path, or a real target, in git.

A missing file, or an unset variable, is an error when generating a brief. The brief cannot invent a sleep target. An example object, with placeholder targets only, is in the [runbook](runbook.md).

The file may name other private files. Those paths stay outside this repository. The brief command reads them and does not copy them into git. Tag names, schedules, and calendar content are not part of this command.
