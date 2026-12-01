# Runbook

## Local setup

Python is 3.13. I use uv, and I install dependencies from the lockfile:

```bash
uv sync --locked
```

Copy `.env.example` to `.env` and fill the values on the machine that runs the pipeline. `.env` is gitignored. The names are:

- `OURA_CLIENT_ID`
- `OURA_CLIENT_SECRET`
- `OURA_REDIRECT_URI`
- `OURA_DATA_DIR`
- `LLM_API_KEY`

Set `OURA_DATA_DIR` to a directory outside this repository. I do not record the real path in git. There is no pipeline command in phase 0. The variable is reserved so later phases read private data from one place.

## Checks

```bash
make lint
make format
make typecheck
make test
make check
```

`make check` runs the linter (including `ruff format --check`), mypy, and pytest. Pytest reports coverage for `oura_lab`.

## Secrets

I run secret scanning myself:

```bash
make secrets
```

The target runs gitleaks when the binary is installed, and it reads only this repository. It does not need an API token. If gitleaks is missing, the target prints a skip message and exits 0. CI runs the same scanner on every pull request and every push, over the full history, and fails when it finds a leak.

A coding agent does not handle real secret values and does not fill `.env`.

## Project rules and the cloud agent environment

`.cursor/rules/` holds short rules for coding agents. `.cursor/environment.json` holds the install command, which is `uv sync --locked` after uv is on `PATH`.

I change those files only in a pull request from a `docs/` branch. The long-form guide is [AGENTS.md](../AGENTS.md). A rule must stay consistent with that guide. I do not put secrets in either place.
