# Daily context

`v_daily` does not exist in this package. `v_context` is the daily grain I join on `day`. A day that is not in the JSON is absent from the view, so a left join leaves the context columns null. I do not store a zero in their place.

The files live in the directory named by `OURA_LAB_CONTEXT_DIR`, outside this repository. A missing file means that source is absent. Unknown keys are rejected. Labels are one or two words of letters and digits. An experiment note is a short code, not a sentence.

```bash
uv run oura-lab context
```

## calendar.json

Counts and total minutes only. No titles and no attendees.

```json
{"days": [{"day": "2024-06-03", "events": 2, "minutes": 90}]}
```

## tags.json

Non-sensitive labels only.

```json
{"days": [{"day": "2024-06-03", "tags": ["Habit A"]}]}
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
