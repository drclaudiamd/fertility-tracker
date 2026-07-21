#!/usr/bin/env python3
"""Render the fertility-tracker ledger as a self-contained HTML dashboard.

Reads record.md, computes the same status/prediction logic described in
SKILL.md (cycle day, fertile window, pregnancy mode), and writes a single
HTML file with inline CSS/JS — a status summary, a visual cycle timeline,
detailed test results (with photo thumbnails if the files exist locally),
and a condensed full log. Has a light/dark theme toggle and a Download PDF
button (opens the browser's print dialog — no server, no deps beyond the
stdlib, nothing leaves the machine).

Usage:
    dashboard.py RECORD.md [--out OUT.html] [--asof YYYY-MM-DD]
"""

import argparse
import html
import os
import re
from datetime import date, datetime, timedelta

ENTRY_RE = re.compile(r"^### (\d{4}-\d{2}-\d{2}) · (\w+)(?: · (\w+))?\s*$")

EVENT_COLORS = {
    "period": "#c0335a",
    "spotting": "#e59a6a",
    "LH-positive": "#3a9b5c",
    "LH-negative": "#9a9a9a",
    "note": "#7a6b73",
    "intercourse": "#4a4a4a",
    "ovulation-est": "#3d6f99",
}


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

    fertile_window = ovulation_est = None
    lh_tests = [t for t in tests if t.get("subtype") == "LH" and t.get("confirmed") == "POSITIVE"]
    if lh_tests:
        ovulation_est = max(t["date"] for t in lh_tests)
        fertile_window = (ovulation_est, ovulation_est + timedelta(days=1))
    elif starts and avg_len:
        next_period = starts[-1] + timedelta(days=avg_len)
        ovulation_est = next_period - timedelta(days=14)
        fertile_window = (ovulation_est - timedelta(days=5), ovulation_est)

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
        "ovulation_est": ovulation_est,
        "pregnancy_mode": pregnancy_mode,
        "due_date": due_date,
        "gestational_age": gestational_age,
        "last_test": last_test,
        "recent_symptoms": recent_symptoms,
    }


def fmt_date(d):
    return d.strftime("%b %-d, %Y") if d else "—"


def fmt_date_short(d):
    return d.strftime("%b %-d")


def render_card(label, value, sub="", accent=False):
    sub_html = f'<div class="card-sub">{html.escape(sub)}</div>' if sub else ""
    cls = "card-value accent" if accent else "card-value"
    return f"""
    <div class="card">
      <div class="card-label">{html.escape(label)}</div>
      <div class="{cls}">{html.escape(str(value))}</div>
      {sub_html}
    </div>"""


def status_banner(config, status, entries, asof):
    positive_tests = [e for e in entries if e["type"] == "test" and e.get("confirmed") == "POSITIVE"]
    if status["pregnancy_mode"]:
        last_positive = max((t for t in positive_tests if t.get("subtype") == "hCG"), key=lambda t: t["date"], default=None)
        parts = ["<strong>Pregnancy confirmed.</strong>"]
        if last_positive:
            parts.append(f'Positive hCG on {fmt_date(last_positive["date"])}.')
        if status["ovulation_est"]:
            parts.append(f'Estimated ovulation ~{fmt_date(status["ovulation_est"])}.')
        parts.append("Due date is a Naegele estimate from LMP — confirm with a clinician.")
        return "positive", " ".join(parts)
    if status["last_test"] and status["last_test"].get("confirmed") == "POSITIVE" and status["last_test"].get("subtype") == "LH":
        return "positive", f'<strong>LH surge detected</strong> on {fmt_date(status["last_test"]["date"])} — fertile window is now through the next ~2 days.'
    if status["fertile_window"]:
        lo, hi = status["fertile_window"]
        return "neutral", f'No confirmed surge yet. Estimated fertile window: <strong>{fmt_date(lo)} – {fmt_date(hi)}</strong> (based on average cycle length).'
    return "neutral", "Not enough data yet for a fertile-window estimate — log a period or two, or an LH test."


def render_timeline_bar(entries, status, asof):
    if not entries:
        return ""
    all_dates = [e["date"] for e in entries] + [asof]
    lo, hi = min(all_dates), max(all_dates)
    span = max((hi - lo).days, 1)

    def pct(d):
        return round((d - lo).days / span * 100, 2)

    segments = []
    dots = []
    for e in entries:
        if e["type"] == "period" and e.get("start"):
            start = e["date"]
            end = parse_date(e["end"]) if e.get("end") and re.match(r"\d{4}-\d{2}-\d{2}", e["end"]) else start
            segments.append((pct(start), pct(end), EVENT_COLORS["period"], "period"))
        elif e["type"] == "symptom" and "spotting" in e.get("items", "").lower():
            dots.append((pct(e["date"]), EVENT_COLORS["spotting"], "spotting", False))
        elif e["type"] == "test" and e.get("subtype") == "LH":
            if e.get("confirmed") == "POSITIVE":
                dots.append((pct(e["date"]), EVENT_COLORS["LH-positive"], "LH positive", False))
            else:
                dots.append((pct(e["date"]), EVENT_COLORS["LH-negative"], "LH negative", False))
        elif e["type"] == "note" and "intercourse" in e.get("notes", "").lower():
            dots.append((pct(e["date"]), EVENT_COLORS["intercourse"], "intercourse", False))
        elif e["type"] == "note":
            dots.append((pct(e["date"]), EVENT_COLORS["note"], "note", False))

    if status.get("ovulation_est"):
        dots.append((pct(status["ovulation_est"]), EVENT_COLORS["ovulation-est"], "ovulation (est.)", False))

    seg_html = "".join(
        f'<div class="tl-segment" style="left:{a}%;width:{max(b - a, 0.6)}%;background:{c}" title="{html.escape(label)}"></div>'
        for a, b, c, label in segments
    )

    tick_html = "".join(
        f'<div class="tl-tick" style="left:{round(day / span * 100, 2)}%">d{day + 1}</div>'
        for day in range(0, span + 1, 7)
    )

    bracket_html = ""
    if status.get("fertile_window"):
        blo, bhi = status["fertile_window"]
        a, b = pct(blo), pct(bhi)
        width = max(b - a, 3)
        bracket_html = f"""
        <div class="tl-bracket" style="left:{a}%;width:{width}%"></div>
        <div class="tl-bracket-cap" style="left:{a}%"></div>
        <div class="tl-bracket-cap" style="left:{a + width}%"></div>
        <div class="tl-bracket-label" style="left:{a + width / 2}%">ovulation</div>"""

    dots.sort(key=lambda d: d[0])
    dot_parts = []
    last_label_pct = None
    row = 0
    for p, c, label, show_label in dots:
        dot_parts.append(f'<div class="tl-dot" style="left:{p}%;background:{c}" title="{html.escape(label)}"></div>')
        if show_label:
            row = row + 1 if last_label_pct is not None and p - last_label_pct < 14 else 0
            last_label_pct = p
            top = 16 + row * 14
            dot_parts.append(f'<div class="tl-label" style="left:{p}%;top:{top}px">{html.escape(label)}</div>')
    dot_html = "".join(dot_parts)

    today_pct = pct(asof)
    legend_items = [
        ("period", EVENT_COLORS["period"]), ("spotting", EVENT_COLORS["spotting"]),
        ("LH positive", EVENT_COLORS["LH-positive"]), ("LH negative", EVENT_COLORS["LH-negative"]),
        ("ovulation (est.)", EVENT_COLORS["ovulation-est"]), ("intercourse", EVENT_COLORS["intercourse"]),
        ("note", EVENT_COLORS["note"]),
    ]
    legend_html = "".join(
        f'<span class="legend-item"><span class="legend-dot" style="background:{c}"></span>{html.escape(label)}</span>'
        for label, c in legend_items
    )

    return f"""
    <div class="section">
      <h2 class="section-title">Cycle Timeline</h2>
      <div class="tl-track">
        <div class="tl-ticks">{tick_html}</div>
        {bracket_html}
        <div class="tl-line"></div>
        {seg_html}
        {dot_html}
        <div class="tl-today" style="left:{today_pct}%"><span>today</span></div>
      </div>
      <div class="legend">{legend_html}</div>
    </div>"""


def render_test_results(entries, record_dir):
    tests = [e for e in entries if e["type"] == "test"]
    if not tests:
        return ""
    rows = []
    for t in sorted(tests, key=lambda e: e["date"], reverse=True):
        badge_cls = "badge-positive" if t.get("confirmed") == "POSITIVE" else "badge-negative" if t.get("confirmed") == "NEGATIVE" else "badge-neutral"
        thumb_html = ""
        photo = t.get("photo", "").split(" ")[0] if t.get("photo") else ""
        if photo:
            photo_path = os.path.join(record_dir, photo)
            if os.path.isfile(photo_path):
                thumb_html = f'<img class="thumb" src="{html.escape(photo)}" alt="test strip photo">'
        reasoning = t.get("vision", "")
        rows.append(f"""
        <div class="test-row">
          <div class="test-date">{fmt_date_short(t["date"])}</div>
          <div class="test-badge {badge_cls}">{html.escape(t.get("confirmed", "?"))}</div>
          <div class="test-body">
            <div class="test-title">{html.escape(t.get("subtype", ""))}</div>
            <div class="test-reasoning">{html.escape(reasoning)}</div>
            {thumb_html}
          </div>
        </div>""")
    return f"""
    <div class="section">
      <h2 class="section-title">Test Results</h2>
      {"".join(rows)}
    </div>"""


def render_full_log(entries):
    by_date = {}
    for e in entries:
        by_date.setdefault(e["date"], []).append(e)
    rows = []
    for d in sorted(by_date, reverse=True):
        day_entries = by_date[d]
        parts = []
        for e in day_entries:
            if e["type"] == "period":
                parts.append(f'period ({e.get("flow", "")})' if e.get("flow") else "period")
            elif e["type"] == "test":
                parts.append(f'{e.get("subtype", "test")} {e.get("confirmed", "?")}')
            elif e["type"] == "symptom":
                parts.append(e.get("items", "symptom"))
            elif e["type"] == "note":
                parts.append(e.get("notes", "note"))
        rows.append(f"""
        <div class="log-row">
          <div class="log-date">{fmt_date_short(d)}</div>
          <div class="log-summary">{html.escape("; ".join(parts))}</div>
        </div>""")
    return f"""
    <div class="section">
      <h2 class="section-title">Full Log</h2>
      {"".join(rows)}
    </div>"""


def render_html(config, entries, status, asof, record_dir):
    cards = []
    if status["pregnancy_mode"]:
        cards.append(render_card("Gestational age", f'{status["gestational_age"] // 7}w {status["gestational_age"] % 7}d' if status["gestational_age"] is not None else "—", accent=True))
        cards.append(render_card("Estimated due date", fmt_date(status["due_date"])))
        if status["last_test"]:
            t = status["last_test"]
            cards.append(render_card("Last test", f'{t.get("subtype", "")} · {t.get("confirmed", "?")}', fmt_date_short(t["date"])))
    else:
        cards.append(render_card("Cycle day", status["cycle_day"] if status["cycle_day"] else "—"))
        cards.append(render_card("Avg cycle length", f'{status["avg_len"]}d' if status["avg_len"] else "—"))
        if status["fertile_window"]:
            lo, hi = status["fertile_window"]
            cards.append(render_card("Fertile window", f"{fmt_date_short(lo)} – {fmt_date_short(hi)}"))

    banner_kind, banner_text = status_banner(config, status, entries, asof)
    lmp_html = f' · LMP {fmt_date(parse_date(config["lmp"]))}' if config.get("lmp") else ""

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Dr. Claudia — Dashboard</title>
<style>
  :root {{
    --bg: #f4f1ef; --card-bg: #ffffff; --ink: #24202a; --muted: #756e78;
    --accent: #c1694a; --border: #eae5e8;
    --pos-bg: #e6f4ea; --pos-ink: #1e7a3d; --neu-bg: #f1eef0; --neu-ink: #756e78;
  }}
  [data-theme="dark"] {{
    --bg: #1b1418; --card-bg: #251b21; --ink: #f1e7ea; --muted: #a5919b; --border: #3a2c33;
    --accent: #d98363;
    --pos-bg: #16301f; --pos-ink: #6fd190; --neu-bg: #2c232a; --neu-ink: #a5919b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--ink);
    max-width: 760px; margin: 0 auto; padding: 32px 20px 80px;
  }}
  .topbar {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 24px; }}
  h1 {{
    font-family: Georgia, "Iowan Old Style", "Palatino Linotype", "Book Antiqua", serif;
    font-size: 1.5rem; font-weight: 700; margin: 0 0 4px;
  }}
  .subtitle {{ color: var(--muted); font-size: 0.85rem; }}
  .buttons {{ display: flex; gap: 6px; flex-shrink: 0; }}
  .pill-btn {{
    background: var(--card-bg); color: var(--ink); border: 1px solid var(--border);
    border-radius: 999px; padding: 5px 11px; font-size: 0.75rem; cursor: pointer;
    white-space: nowrap;
  }}
  .pill-btn.primary {{ background: var(--accent); color: #fff; border: none; }}
  .section {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 20px; margin-bottom: 16px; }}
  .section-title {{ font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 14px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 12px; }}
  .card {{ padding: 4px 0; }}
  .card-label {{ font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.03em; }}
  .card-value {{ font-size: 1.35rem; font-weight: 600; margin-top: 4px; }}
  .card-value.accent {{ color: var(--pos-ink); }}
  .card-sub {{ font-size: 0.72rem; color: var(--muted); margin-top: 2px; }}
  .banner {{ border-radius: 10px; padding: 14px 16px; font-size: 0.9rem; line-height: 1.5; }}
  .banner.positive {{ background: var(--pos-bg); color: var(--pos-ink); }}
  .banner.neutral {{ background: var(--neu-bg); color: var(--neu-ink); }}
  .tl-track {{ position: relative; height: 3px; margin: 76px 10px 34px; }}
  .tl-bracket {{
    position: absolute; top: -46px; height: 2px; border-radius: 1px;
    background: {EVENT_COLORS["ovulation-est"]};
  }}
  .tl-bracket-cap {{
    position: absolute; top: -49px; width: 2px; height: 8px;
    background: {EVENT_COLORS["ovulation-est"]}; transform: translateX(-50%);
  }}
  .tl-bracket-label {{
    position: absolute; top: -60px; transform: translateX(-50%); font-size: 0.7rem;
    font-weight: 600; color: {EVENT_COLORS["ovulation-est"]}; white-space: nowrap;
  }}
  .tl-ticks {{ position: absolute; top: 16px; left: 0; right: 0; height: 14px; }}
  .tl-tick {{
    position: absolute; transform: translateX(-50%); font-size: 0.65rem;
    color: var(--muted); opacity: 0.7; white-space: nowrap;
  }}
  .tl-line {{ position: absolute; top: 50%; left: 0; right: 0; height: 3px; background: var(--border); border-radius: 2px; transform: translateY(-50%); }}
  .tl-segment {{ position: absolute; top: 50%; height: 7px; border-radius: 4px; transform: translateY(-50%); }}
  .tl-dot {{
    position: absolute; top: 50%; width: 9px; height: 9px; border-radius: 50%;
    transform: translate(-50%, -50%); border: 2px solid var(--card-bg);
  }}
  .tl-label {{
    position: absolute; top: 16px; transform: translateX(-50%); font-size: 0.65rem;
    color: var(--muted); white-space: nowrap; text-align: center;
  }}
  .tl-today {{ position: absolute; top: -50px; bottom: -20px; width: 2px; background: var(--accent); }}
  .tl-today span {{ position: absolute; top: -14px; left: 50%; transform: translateX(-50%); font-size: 0.7rem; color: var(--accent); font-weight: 600; white-space: nowrap; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 14px; margin-top: 22px; font-size: 0.75rem; color: var(--muted); }}
  .legend-item {{ display: flex; align-items: center; gap: 5px; }}
  .legend-dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
  .test-row {{ display: flex; gap: 14px; padding: 12px 0; border-bottom: 1px solid var(--border); }}
  .test-row:last-child {{ border-bottom: none; }}
  .test-date {{ width: 60px; flex-shrink: 0; font-size: 0.8rem; color: var(--muted); padding-top: 2px; }}
  .test-badge {{ flex-shrink: 0; height: fit-content; font-size: 0.7rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }}
  .badge-positive {{ background: var(--pos-bg); color: var(--pos-ink); }}
  .badge-negative {{ background: var(--neu-bg); color: var(--neu-ink); }}
  .badge-neutral {{ background: var(--neu-bg); color: var(--neu-ink); }}
  .test-title {{ font-weight: 600; font-size: 0.9rem; margin-bottom: 2px; }}
  .test-reasoning {{ font-size: 0.82rem; color: var(--muted); line-height: 1.4; }}
  .thumb {{ margin-top: 8px; max-width: 90px; border-radius: 6px; display: block; }}
  .log-row {{ display: flex; gap: 14px; padding: 7px 0; border-bottom: 1px solid var(--border); font-size: 0.85rem; }}
  .log-row:last-child {{ border-bottom: none; }}
  .log-date {{ width: 60px; flex-shrink: 0; color: var(--muted); }}
  .footer-note {{ font-size: 0.75rem; color: var(--muted); line-height: 1.5; margin-top: 24px; }}
  * {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  @media print {{
    :root, [data-theme="dark"] {{
      --bg: #f4f1ef; --card-bg: #ffffff; --ink: #24202a; --muted: #756e78;
      --accent: #c1694a; --border: #eae5e8;
      --pos-bg: #e6f4ea; --pos-ink: #1e7a3d; --neu-bg: #f1eef0; --neu-ink: #756e78;
    }}
    .buttons {{ display: none; }}
    body {{ max-width: none; }}
    .test-row, .log-row {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <h1>Dr. Claudia</h1>
      <div class="subtitle">Private · local only · updated {fmt_date(asof)} · mode: {html.escape(config.get("mode", "cycle"))}{lmp_html}</div>
    </div>
    <div class="buttons">
      <button class="pill-btn" onclick="toggleTheme()">◐ theme</button>
      <button class="pill-btn primary" onclick="window.print()" title="Opens the print dialog — choose Save as PDF">⬇ Print / Save as PDF</button>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Status</div>
    <div class="cards">{"".join(cards)}</div>
    <div class="banner {banner_kind}">{banner_text}</div>
  </div>

  {render_timeline_bar(entries, status, asof)}
  {render_test_results(entries, record_dir)}
  {render_full_log(entries)}

  <div class="footer-note">
    Personal informational tracker — not a medical device. Vision reads are an assist;
    the value you confirm is what's stored.<br>
    Data source: record.md. Regenerate this page any time by asking
    "update the dashboard".
  </div>

  <script>
    function toggleTheme() {{
      const root = document.documentElement;
      const current = root.getAttribute('data-theme') || 'light';
      const next = current === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      localStorage.setItem('dr-claudia-theme', next);
    }}
    const saved = localStorage.getItem('dr-claudia-theme');
    if (saved) document.documentElement.setAttribute('data-theme', saved);
  </script>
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
    record_dir = os.path.dirname(os.path.abspath(args.record))

    out_html = render_html(config, entries, status, asof, record_dir)
    with open(args.out, "w") as f:
        f.write(out_html)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
