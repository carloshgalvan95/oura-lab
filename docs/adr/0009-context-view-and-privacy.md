# 0009. Context view and its privacy boundary

- Status: Proposed
- Date: 2026-12-01

## Context

The brief and the warehouse have no `v_daily`. Date collections use a `day` column, and `enhanced_tag` and `rest_mode_period` use `start_day`. I want a local daily row for calendar load, non-sensitive tags, weight, a dose-day label, and an experiment code, joined to those days. The JSON stays outside this repository. Free text, titles, attendees, and dose amounts do not belong in the warehouse view.

## Decision

`oura-lab context` replaces the table `context_day` and the view `v_context`. The join key is `day`. I do not create `v_daily` here. A missing input day is absent, so a left join stays null. Unknown JSON keys are rejected. The dose field is a short label. The experiment field is a short code, not a note body.

A tag is the tag code. It may use letters, including accents, digits, spaces, hyphens, and underscores, up to 32 characters. A value that does not fit is stored as `unnamed`, and the command reports how many were replaced. It never prints the value. A UUID-shaped code is stored as `custom-` plus its first 8 hex characters. If two different UUIDs in one run share those 8 characters, both are stored as `custom-` plus the full 32 hex characters. The alias does not depend on order. Optional `tag_labels.json` maps a code to a label. The JSON stays outside this repository. The app will label custom tags later, in phase 7. This package does not build that.

What goes in: event count, total minutes, tag labels or short aliases, weight in kilograms, dose label, experiment code.

What never goes in: event titles, attendees, dose amounts, the original invalid tag text, and any file from the private directory committed to this repo.

## Consequences

- Re-running the command replaces the view. It does not download history and it does not read the token file.
- A later `v_daily` can left-join `v_context` on `day` without a second copy of the rules.
- Risk: a label that passes the pattern can still be personal. I keep the files outside the repo and I do not log their values. Custom tag text waits for the app.
- Rollback: drop `v_context` and `context_day`, or revert the merge. The Oura tables are untouched.

## Alternatives considered

- Build `v_daily` in this change. I set this aside. The package has no single daily fact table yet, and inventing one would copy biometric columns into a new view before I need them.
