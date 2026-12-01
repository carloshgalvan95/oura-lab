# Contributing

I keep this repository small and reviewable. A change lands through a pull request from a branch with an allowed prefix.

## Workflow

1. Start from `main`.
2. Create a branch with one of these prefixes: `feat/`, `fix/`, `docs/`, `chore/`, `ci/`, `test/`, `refactor/`, `perf/`, `build/`.
3. Run `uv sync --locked`.
4. Make the change. Stay inside the task.
5. Run `make check`.
6. Commit with [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/), in English, one logical change per commit.
7. Push the branch and open a pull request. Use the pull request template.

Coding agents follow [AGENTS.md](AGENTS.md). An agent pushes only the branch named in its task. I open and update pull requests myself.

## Commits and pull requests

A commit subject looks like `feat: add daily sync` or `fix(sync): handle an empty page`. The type is one of `feat`, `fix`, `docs`, `chore`, `ci`, `test`, `refactor`, `perf`, or `build`.

I prefer a medium-sized pull request: one concern, atomic commits, and a diff I can revert without undoing unrelated work.

Do not add a `Co-authored-by` trailer or any other trailer. Do not mention a tool or product in the commit message.

## Review checklist

- The scope matches the task.
- `make check` passed, and the verification section shows the evidence.
- No secrets, health data, calendar data, or personal identifiers.
- No host paths.
- Tests and examples use synthetic data only.
- The author and committer are Carlos Galván <carloshgalvan95@gmail.com>.
- README.md, AGENTS.md, the runbook, and any rule that describes the change match the behavior, and an ADR exists when the decision is hard to reverse.

## Project rules

Short rules for coding agents live in `.cursor/rules/`. The long-form guide is [AGENTS.md](AGENTS.md). The cloud agent install command is `.cursor/environment.json`.

A pull request that changes something a rule describes updates that rule in the same pull request. A change that only edits the rules still comes from a `docs/` branch. A rule stays shorter than `AGENTS.md` and must not contradict it.

## Labels

I have not created GitHub labels from this branch. Repository settings are handled separately. When labels exist, I expect these names:

- `bug`
- `enhancement`
- `documentation`
- `adr`
- `preregistration`
- `dependencies`

Issue templates do not set a label, so a missing label does not block the issue.
