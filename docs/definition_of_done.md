# Definition of done

A change is done when all of the following are true.

- `uv sync --locked` succeeds and `make check` passes.
- Pytest prints a coverage report for `oura_lab`.
- The diff contains no health data, token, calendar data, personal identifier, or host path.
- New examples and tests use synthetic data only.
- A required column that is missing or empty fails loudly. Missing is never stored as zero.
- The README, AGENTS.md, the runbook, and any rule that describes the change match the behavior I changed.
- An ADR exists when the decision is hard to reverse or sets a boundary. The ADR has Context, Decision, and Consequences.
- Commit messages are Conventional Commits in English, with one logical change each, and with no trailers.
- The author and the committer are Carlos Galván <carloshgalvan95@gmail.com>.
- A pull request uses the template: Done, Summary, Changes, Verification (evidence), Risks, and Rollback.
