# Daily context

`v_daily` does not exist in this package. `v_context` is the daily grain I join on `day`. A day that is not in the JSON is absent from the view, so a left join leaves the context columns null. I do not store a zero in their place.

The files live in the directory named by `OURA_LAB_CONTEXT_DIR`, outside this repository. A missing file means that source is absent. Unknown keys are rejected. The dose label is one or two words of letters and digits. An experiment note is a short code, not a sentence. Tag values are never printed.

```bash
uv run oura-lab context
```

## calendar.json

Counts and total minutes only. No titles and no attendees.

```json
{"days": [{"day": "2024-06-03", "events": 2, "minutes": 90}]}
```

## tags.json

A tag is a code or a label: letters (including accents), digits, spaces, hyphens, and underscores, up to 32 characters. A value that does not fit is stored as `unnamed`. The command prints `unnamed tags` and the count. It does not print the value.

A value that is a UUID (36 characters, hex and hyphens) is stored as `custom-` plus its first 8 hex characters, lowercase, with the hyphens removed. The same UUID always yields that alias. If two different UUIDs in one run share those 8 characters, both are stored as `custom-` plus the full 32 hex characters. The app will label custom tags later. That is phase 7, and this package does not build it.

Optional `tag_labels.json` maps a code to a label. The label uses the same 32 character rule. A missing file leaves codes unchanged. Unknown keys are rejected.

```json
{"days": [{"day": "2024-06-03", "tags": ["Habit A", "tag_generic_walk"]}]}
```

```json
{"labels": {"tag_generic_walk": "Habit A"}}
```

## weight.json

One number per day. The example is invented.

```json
{"days": [{"day": "2024-06-03", "kg": 70.4}]}
```

## dose.json

A day flag as a label. No amount.

```json
{"days": [{"day": "2024-06-03", "label": "Cycle A"}]}
```

## experiment.json

A short code for the day's note.

```json
{"days": [{"day": "2024-06-03", "code": "window-a"}]}
```
