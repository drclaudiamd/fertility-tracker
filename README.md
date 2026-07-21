<img src="assets/logo.png" alt="Claudia.md" width="200">

# Claudia.md

Claude skills for ovulation and pregnancy tracking.

A fully local, private fertility & pregnancy tracker — a skill for [Claude
Code](https://claude.com/claude-code). Log periods, symptoms, and test-strip
photos in a chat; get cycle status, fertile-window estimates, and a due date
back. Nothing syncs anywhere. The only data that leaves your machine is a
test-strip photo, sent to the model once for interpretation.

✳ Not a real doctor.

## Install

```
git clone https://github.com/drclaudiamd/fertility-tracker ~/.claude/skills/fertility-tracker
```

## Key flow

In practice, you don't need to think about commands much. Just drop in a
photo of your test strip, say the date and time, and mention whatever else
is going on — symptoms, activity, anything:

> *"here's today's test, 4/12 around 8am, also had some cramping and felt pretty tired"*

That's it. It reads the strip, gives you a result and confidence, checks with
you before logging anything ambiguous, and appends the test **and** the
symptoms to your local ledger (`~/.fertility-tracker/record.md`) in one go.
Periods and free-text notes work the same way — just say what happened and
when.

If you'd rather be explicit, the underlying commands are there too:
`/fertility-tracker test`, `period`, `symptom`, `note`.

The point isn't just logging — it's combining everything you've got
(ovulation/LH tests, period history, cervical mucus, symptoms) to actually
figure out when you're most fertile, not just guessing from a generic
28-day calendar.

**Open the dashboard** whenever you want the full picture, or **download it
as a PDF**:
   ```
   /fertility-tracker dashboard
   ```
   This renders `~/.fertility-tracker/dashboard.html` — a status summary
   (cycle day and fertile window, or gestational age and due date in
   pregnancy mode), a visual cycle timeline, detailed test results with
   photos, and a condensed full log. Light/dark theme toggle built in.

   For a PDF, there are two ways: click **Print / Save as PDF** on the page
   itself (that's the browser's print dialog — always a manual step, browsers
   don't allow a silent one-click save), or run
   `python3 scripts/export_pdf.py ~/.fertility-tracker/dashboard.html` for a
   real file written directly with no dialog at all (uses Chrome's built-in
   headless PDF export, so nothing leaves your machine either way).

## Example output

*(Sample data shown below — not a real record.)*

![Dashboard example](assets/dashboard-example.jpg)

Want to see the whole thing, not just a screenshot? Download
[`example/demo-dashboard.html`](example/demo-dashboard.html) and open it in
your browser, or view [`example/demo-dashboard.pdf`](example/demo-dashboard.pdf)
right here on GitHub — both are the real rendered output from
[`example/demo-record.md`](example/demo-record.md), fake data end to end.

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
  your confirmed value is what actually gets stored. In practice the model
  reads faint lines conservatively (it'll call a borderline line negative or
  low-confidence more often than not) — trust your own eyes on close calls
  and correct it. Your confirmation always wins.
- **Append-only.** Entries are never silently overwritten; corrections are
  explicit and the prior value stays visible.
- **Ambiguous means it says so.** Low-confidence reads are flagged and ask
  you to confirm rather than guessing.
