# Dr. Claudia

A fully local, private fertility & pregnancy tracker — a skill for [Claude
Code](https://claude.com/claude-code). Log periods, symptoms, and test-strip
photos in a chat; get cycle status, fertile-window estimates, and a due date
back. Nothing syncs anywhere. The only data that leaves your machine is a
test-strip photo, sent to the model once for interpretation.

Not a real doctor.

## Install

Copy this folder into `~/.claude/skills/fertility-tracker/`.

## Key flow

1. **Upload a photo** of a test strip, with the date and time it was taken.
   Say what kind it is (ovulation/LH or pregnancy/hCG) or let it ask.
   ```
   /fertility-tracker test
   ```
   The strip is read, a result and confidence are given, you confirm or
   correct it, and it's appended to your local ledger
   (`~/.fertility-tracker/record.md`).

2. **Log periods, symptoms, and notes** the same way:
   ```
   /fertility-tracker period
   /fertility-tracker symptom
   /fertility-tracker note
   ```

3. **Open the dashboard** whenever you want the full picture, or **save it as
   a PDF**:
   ```
   /fertility-tracker dashboard
   ```
   This renders `~/.fertility-tracker/dashboard.html` — cycle day, fertile
   window, last test, and (in pregnancy mode) gestational age and estimated
   due date, plus the full timeline. Click **Save as PDF** on the page itself
   to export it — that's just the browser's print dialog, so nothing leaves
   your machine.

## Example output

*(Sample data shown below — not a real record.)*

![Dashboard example](assets/dashboard-example.jpg)

## Commands

| Command | What it does |
|---|---|
| `test` | Interpret and log a test-strip photo |
| `period` | Log a period (start/end/flow) |
| `symptom` | Log symptoms against a date |
| `note` | Log a free-text note |
| `status` | Cycle day, fertile window, last test, recent symptoms |
| `timeline` | Print the full ledger in order |
| `dashboard` | Render the HTML dashboard / Save as PDF |
| `help` | List commands |

## Design

- **Local-first.** Everything lives in `~/.fertility-tracker/` on your
  machine. Nothing is uploaded, synced, or stored remotely.
- **You confirm every read.** Vision reads of test strips are an assist —
  your confirmed value is what actually gets stored.
- **Append-only.** Entries are never silently overwritten; corrections are
  explicit and the prior value stays visible.
- **Ambiguous means it says so.** Low-confidence reads are flagged and ask
  you to confirm rather than guessing.
