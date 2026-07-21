#!/usr/bin/env python3
"""Render the fertility-tracker ledger as a self-contained HTML dashboard.

Reads record.md, computes the same status/prediction logic described in
SKILL.md (cycle day, fertile window, pregnancy mode), and writes a single
HTML file with inline CSS/JS. The page has a "Save as PDF" button that
triggers the browser's print dialog (Save as PDF) — no server, no deps
beyond the stdlib.

Usage:
    dashboard.py RECORD.md [--out OUT.html] [--asof YYYY-MM-DD]
"""

import argparse
import html
import re
from datetime import date, datetime, timedelta

ENTRY_RE = re.compile(r"^### (\d{4}-\d{2}-\d{2}) · (\w+)(?: · (\w+))?\s*$")


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def parse_kv_block(lines):
    kv = {}
    notes = []
    for line in lines:
        m = re.match(r"^(\w+):\s*(.*)$", line)
        if m:
            kv[m.group(1)] = m.group(2).strip()
        elif line.strip():
            notes.append(line.strip())
    if notes:
        kv.setdefault("notes", " ".join(notes))
    return kv


def parse_record(text):
    lines = text.splitlines()
    config = {"mode": "cycle", "lmp": ""}
    entries = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip() == "## Config":
            i += 1
            while i < len(lines) and not lines[i].startswith("##") and not lines[i].startswith("###"):
                m = re.match(r"^-\s*(\w+):\s*(.*?)\s*(?:<!--.*-->)?\s*$", lines[i])
                if m:
                    config[m.group(1)] = m.group(2).strip()
                i += 1
            continue
        m = ENTRY_RE.match(line)
        if m:
            entry_date, entry_type, subtype = m.groups()
            i += 1
            block = []
            while i < len(lines) and not lines[i].startswith("### "):
                block.append(lines[i])
                i += 1
            fields = parse_kv_block(block)
            entries.append({
                "date": parse_date(entry_date),
                "type": entry_type,
                "subtype": subtype,
                **fields,
            })
            continue
        i += 1
    entries.sort(key=lambda e: e["date"])
    return config, entries


def compute_status(config, entries, asof):
    periods = [e for e in entries if e["type"] == "period"]
    tests = [e for e in entries if e["type"] == "test"]
    symptoms = [e for e in entries if e["type"] == "symptom"]

    starts = sorted(p["date"] for p in periods if p.get("start"))
    cycle_day = None
    avg_len = None
    if starts:
        cycle_day = (asof - starts[-1]).days + 1
    if len(starts) >= 2:
        gaps = [(b - a).days for a, b in zip(starts, starts[1:])]
        avg_len = round(sum(gaps) / len(gaps))

    fertile_window = None
    lh_tests = [t for t in tests if t.get("subtype") == "LH" and t.get("confirmed") == "POSITIVE"]
    if lh_tests:
        peak = max(t["date"] for t in lh_tests)
        fertile_window = (peak, peak + timedelta(days=1))
    elif starts and avg_len:
        next_period = starts[-1] + timedelta(days=avg_len)
        ovulation = next_period - timedelta(days=14)
        fertile_window = (ovulation - timedelta(days=5), ovulation)

    pregnancy_mode = config.get("mode") == "pregnancy"
    due_date = gestational_age = None
    if pregnancy_mode and config.get("lmp"):
        lmp = parse_date(config["lmp"])
        due_date = lmp + timedelta(days=280)
        gestational_age = (asof - lmp).days

    last_test = max(tests, key=lambda t: t["date"]) if tests else None
    recent_symptoms = [s for s in symptoms if (asof - s["date"]).days <= 7]

    return {
        "cycle_day": cycle_day,
        "avg_len": avg_len,
        "fertile_window": fertile_window,
        "pregnancy_mode": pregnancy_mode,
        "due_date": due_date,
        "gestational_age": gestational_age,
        "last_test": last_test,
        "recent_symptoms": recent_symptoms,
    }


def fmt_date(d):
    return d.strftime("%b %-d, %Y") if d else "—"


def render_card(label, value, sub=""):
    sub_html = f'<div class="card-sub">{html.escape(sub)}</div>' if sub else ""
    return f"""
    <div class="card">
      <div class="card-label">{html.escape(label)}</div>
      <div class="card-value">{html.escape(str(value))}</div>
      {sub_html}
    </div>"""


def render_timeline_entry(e):
    tag = e["type"] if not e.get("subtype") else f'{e["type"]} · {e["subtype"]}'
    detail_parts = []
    for key in ("start", "end", "flow", "items", "confirmed", "notes"):
        if e.get(key):
            detail_parts.append(f'<span class="field"><b>{key}:</b> {html.escape(e[key])}</span>')
    details = " ".join(detail_parts)
    return f"""
    <div class="entry">
      <div class="entry-date">{fmt_date(e["date"])}</div>
      <div class="entry-body">
        <span class="entry-tag entry-tag--{e["type"]}">{html.escape(tag)}</span>
        {details}
      </div>
    </div>"""


def render_html(config, entries, status, asof):
    cards = []
    if status["pregnancy_mode"]:
        cards.append(render_card("Gestational age", f'{status["gestational_age"] // 7}w {status["gestational_age"] % 7}d' if status["gestational_age"] is not None else "—"))
        cards.append(render_card("Estimated due date", fmt_date(status["due_date"]), "Naegele estimate — confirm with a clinician"))
    else:
        cards.append(render_card("Cycle day", status["cycle_day"] if status["cycle_day"] else "—"))
        cards.append(render_card("Avg cycle length", f'{status["avg_len"]}d' if status["avg_len"] else "—"))
        if status["fertile_window"]:
            lo, hi = status["fertile_window"]
            cards.append(render_card("Fertile window", f"{fmt_date(lo)} – {fmt_date(hi)}"))
    if status["last_test"]:
        t = status["last_test"]
        cards.append(render_card("Last test", f'{t.get("subtype", "")} · {t.get("confirmed", "?")}', fmt_date(t["date"])))

    timeline_html = "\n".join(render_timeline_entry(e) for e in reversed(entries))

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Dr. Claudia — Dashboard</title>
<style>
  :root {{
    --bg: #faf7f5; --card-bg: #ffffff; --ink: #2a1f2b; --muted: #7a6b73;
    --accent: #b3597a; --border: #ece2e6;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --bg: #1b1418; --card-bg: #251b21; --ink: #f1e7ea; --muted: #a5919b; --border: #3a2c33; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--ink);
    max-width: 720px; margin: 0 auto; padding: 32px 20px 80px;
  }}
  h1 {{ font-size: 1.4rem; margin-bottom: 4px; }}
  .subtitle {{ color: var(--muted); font-size: 0.9rem; margin-bottom: 28px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 32px; }}
  .card {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
  .card-label {{ font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.03em; }}
  .card-value {{ font-size: 1.3rem; font-weight: 600; margin-top: 4px; }}
  .card-sub {{ font-size: 0.75rem; color: var(--muted); margin-top: 4px; }}
  .entry {{ display: flex; gap: 16px; padding: 10px 0; border-bottom: 1px solid var(--border); }}
  .entry-date {{ width: 100px; flex-shrink: 0; color: var(--muted); font-size: 0.85rem; }}
  .entry-tag {{ display: inline-block; font-size: 0.75rem; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: var(--border); margin-right: 8px; }}
  .field {{ font-size: 0.85rem; color: var(--muted); margin-right: 10px; }}
  #save-pdf {{
    position: fixed; top: 20px; right: 20px; background: var(--accent); color: #fff;
    border: none; border-radius: 8px; padding: 10px 16px; font-size: 0.9rem;
    cursor: pointer;
  }}
  @media print {{ #save-pdf {{ display: none; }} body {{ max-width: none; }} }}
</style>
</head>
<body>
  <button id="save-pdf" onclick="window.print()">Save as PDF</button>
  <h1>Dr. Claudia</h1>
  <div class="subtitle">As of {fmt_date(asof)}</div>
  <div class="cards">{"".join(cards)}</div>
  <h2 style="font-size:1rem;color:var(--muted);text-transform:uppercase;letter-spacing:.03em;">Timeline</h2>
  {timeline_html}
</body>
</html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("record")
    ap.add_argument("--out", default="dashboard.html")
    ap.add_argument("--asof")
    args = ap.parse_args()

    with open(args.record) as f:
        text = f.read()
    config, entries = parse_record(text)
    asof = parse_date(args.asof) if args.asof else date.today()
    status = compute_status(config, entries, asof)

    out_html = render_html(config, entries, status, asof)
    with open(args.out, "w") as f:
        f.write(out_html)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
