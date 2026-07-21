---
name: fertility-tracker
description: "Local, private fertility & pregnancy tracker. Log periods, symptoms, and test-strip photos (LH ovulation / hCG pregnancy) into a markdown ledger; interpret strips with vision; report cycle status, fertile window, and due date. Use when the user says 'log my period', 'log a symptom', 'read this test strip', 'ovulation/pregnancy test', 'where am I in my cycle', 'fertile window', 'due date', or '/fertility-tracker'."
argument-hint: "<command> — test, period, symptom, note, status, timeline, dashboard, help"
user-invocable: true
---

# Fertility & Pregnancy Tracker

A lightweight, **fully local, private** tracker. Everything lives on this laptop
in `~/.fertility-tracker/`. Nothing syncs anywhere. The only data that leaves the
machine is a test-strip photo sent to the model for interpretation.

**This is a personal informational tracker, not a medical device.** Never state a
diagnosis. Vision reads of test strips are an *assist* — the user's confirmed
value is what gets stored. When a photo is ambiguous, say so and ask; never
guess with false confidence.

## Storage

- Ledger: `~/.fertility-tracker/record.md` (single append-only file)
- Photos: `~/.fertility-tracker/photos/`
- On first use, create the folder, `photos/`, and `record.md` with the header
  in "Ledger header" below. Never delete or silently overwrite entries — edits
  are explicit and leave the prior value visible.

## Commands

### `/fertility-tracker test`
Interpret an attached test-strip photo and record it. The user attaches the
image into the session (they will not give a file path). Steps:
1. **Save the photo** to `~/.fertility-tracker/photos/<date>-<type>.jpg` (or the
   image's real extension). Use Read to view it, then write bytes / copy as
   available; if you cannot persist the bytes, record the entry anyway and note
   `photo: (not saved)`.
2. **Determine type** — LH (ovulation) or hCG (pregnancy) — from the user or the
   strip markings. If unclear, ask.
3. **Read the strip** (see "Interpreting strips"): is the **control line**
   present? Is a **test line** present? How dark is the test line **relative to
   the control**?
4. **Apply the rule** for that type and produce: result, confidence (high /
   medium / low), and one line of reasoning.
5. **Confirm with the user** — show your read, ask them to confirm or correct.
   The confirmed value is authoritative.
6. **Append** a `test` entry (see "Entry formats").
7. If the confirmed result is a **positive hCG**, offer to switch to
   **pregnancy mode** (auto-switch is the default; user can decline/undo).
8. After logging, mention any relevant **trend**: for LH, whether this looks
   like the surge peak vs prior strips; for hCG, whether the line is progressing
   (darkening) vs prior strips.

Default date = today. The user may set any date ("...for yesterday",
"...dated 2026-07-01").

### `/fertility-tracker period`
Log a period. Parse start date (default today), optional end date, optional flow
(spotting / light / medium / heavy). If an open period exists (no end date),
allow adding the end date / flow to it rather than creating a duplicate.

### `/fertility-tracker symptom`
Log one or more symptoms against a date (default today) with optional severity/
notes. Common presets: cramps, nausea, sore breasts, fatigue, headache,
spotting, cervical mucus (dry/sticky/creamy/egg-white), mood, bloating.

### `/fertility-tracker note`
Log a free-text note against a date.

### `/fertility-tracker status`
Synthesize from the ledger and report, each line citing the dated entries it
came from:
- Current **cycle day** and average cycle length (from logged period starts).
- **Fertile-window** estimate — see "Predictions".
- **Last test** result (type, result, date).
- **Recent symptoms** (last ~7 days).
- If in pregnancy mode: **gestational age** and **estimated due date**.
Never assert anything not backed by an entry.

### `/fertility-tracker timeline`
Print all entries in chronological order (or a date range if asked).

### `/fertility-tracker dashboard`
Render the ledger as a local HTML dashboard: `python3 scripts/dashboard.py
~/.fertility-tracker/record.md --out ~/.fertility-tracker/dashboard.html`, then
open it (`open` on macOS). The page has: a status summary (current
type/result, gestational age + due date in pregnancy mode, or cycle day +
fertile window otherwise) with a plain-language banner; a visual cycle
timeline (period bars, spotting/LH/note dots, a "today" marker); detailed
test results with reasoning and a photo thumbnail when the file exists
locally; and a condensed full log grouped by day. Light/dark theme toggle,
and a **Download PDF** button (opens the browser's print dialog — no
server, no upload, stays local).

If asked to regenerate or update the dashboard after logging something new,
just re-run the same script — it always renders fresh from the current
ledger.

### `/fertility-tracker help`
List commands.

## Interpreting strips

A valid strip shows a **control (C) line**. If no control line is visible, the
test is **INVALID** — report that and recommend re-testing; do not read the
result line.

**Ovulation (LH) strips:**
- POSITIVE only when the **test line is as dark as OR darker than the control
  line**.
- A faint LH test line is **NEGATIVE** (unlike pregnancy tests).
- A positive = LH surge → ovulation typically in ~12–36 hours → that day and the
  next are peak fertility.
- Across a cycle, the darkest strip marks the **surge peak** day.

**Pregnancy (hCG) strips:**
- POSITIVE when **any** visible test line appears next to a valid control line —
  even a very faint one.
- No control line = **INVALID**.
- **Line progression:** in early pregnancy the hCG line usually darkens over
  successive days; note the trend vs prior strips.

**Always** report confidence and reasoning. Lighting, angle, timing, and strip
type distort apparent intensity — when the call is close (e.g. LH test line
*about* equal to control, or a very faint possible hCG line), rate confidence
low/medium and ask the user to confirm.

Vision reads skew conservative on faint lines — more likely to call a
borderline or low-signal line negative/ambiguous than the user's own eyes do.
When the user reports seeing a line the read didn't resolve, don't argue from
the photo alone; their direct visual report outweighs a marginal negative
read, especially at low signal levels. Their confirmed value is always what
gets stored.

### Densitometry

Whenever a call is close, run `scripts/densitometry.py` rather than eyeballing
it. It profiles the pink channel along the strip against a rolling-median
baseline and reports each line as a peak with an amplitude:

```
python3 scripts/densitometry.py PHOTO --box X0 Y0 X1 Y1 --along y
```

Crop `--box` to the result window only. A wider box picks up the strip edges as
spurious peaks.

Notes that matter for reading the output:
- Amplitudes are comparable **within one photo only**, never across photos.
  Exposure and white balance shift between shots.
- A **narrow peak** is a line. A **broad step** is the membrane/pad junction —
  the grey band mid-window that the eye often mistakes for a faint line.
- When one strip in the photo shows a faint line and another shows none, the
  faint one is an **internal control**: it proves the method resolves lines at
  that exposure, so an absence on the other strip is a real absence.
- HEIC photos need converting first: `sips -s format png IN.HEIC --out OUT.png`.

## Predictions

- **Cycle day** = days since most recent period start + 1.
- **Average cycle length** = mean gap between consecutive period starts (need ≥2).
- **Fertile window:**
  - Strong signal: a positive/peak **LH** result → fertile now through ~2 days.
  - Fallback (no LH data): estimate ovulation ~14 days before the *next* expected
    period (next period start = last start + avg cycle length); fertile window ≈
    the 5 days before ovulation plus ovulation day. Label it an estimate.
- **Pregnancy mode** (after confirmed positive hCG):
  - Estimated due date via **Naegele**: LMP (last menstrual period start) + 280
    days. If the user knows their ovulation/conception date instead, use
    ovulation date + 266 days.
  - **Gestational age** = days since LMP, shown as weeks + days.
  - State these as estimates; recommend confirming with a clinician.

## Ledger header

Create `record.md` with:

```markdown
---
name: fertility-tracker-record
description: Private local fertility & pregnancy ledger. Do not sync or commit.
type: reference
---

# Fertility & Pregnancy Record

<!-- Append-only. Newest entries at the bottom. Do not delete past entries. -->
<!-- Private health data. Lives only on this laptop. -->

## Config
- mode: cycle    <!-- cycle | pregnancy -->
- lmp:           <!-- last menstrual period start, YYYY-MM-DD, set on pregnancy mode -->
```

## Entry formats

Append entries in chronological order (newest at the bottom). Use these exact
shapes so `status`/`timeline` can parse them.

**Period:**
```markdown
### 2026-07-07 · period
start: 2026-07-07
end:            <!-- fill when known -->
flow: medium
```

**Symptom:**
```markdown
### 2026-07-07 · symptom
items: cramps (mild), egg-white cervical mucus
notes: 
```

**Test:**
```markdown
### 2026-07-07 · test · LH
photo: photos/2026-07-07-lh.jpg
vision: test line darker than control → POSITIVE (surge). confidence: high
confirmed: POSITIVE
```

**Note:**
```markdown
### 2026-07-07 · note
Started prenatal vitamins.
```

When editing an existing entry (e.g. adding a period end date, or correcting a
test result), keep the original line visible with a strikethrough or an
`edited:` line noting the prior value and date — never silently overwrite.

## Instructions summary

1. Ensure `~/.fertility-tracker/` and `record.md` exist (create if missing).
2. Read `record.md` before status/timeline/prediction work and before editing.
3. For `test`: save photo → determine type → read → apply rule → confirm with
   user → append → surface trend → offer pregnancy mode on positive hCG.
4. Every entry carries a date (default today; user can override).
5. Never overwrite; edits are explicit and traceable.
6. Never overstate a read. Ambiguous → low confidence + ask.
7. Keep everything local. Do not commit `~/.fertility-tracker/` to any repo.
