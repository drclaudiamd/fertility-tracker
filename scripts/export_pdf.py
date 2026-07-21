#!/usr/bin/env python3
"""Export a dashboard HTML file straight to a PDF, no dialog.

window.print() in the browser always requires a manual "Save as PDF" click —
that's a browser limitation, not something JS can bypass. This uses Chrome's
own headless print-to-pdf instead, which writes the file directly.

Usage:
    export_pdf.py DASHBOARD.html [--out OUT.pdf]
"""

import argparse
import os
import shutil
import subprocess
import sys

CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def find_chrome():
    for path in CHROME_PATHS:
        if os.path.isfile(path):
            return path
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--out")
    args = ap.parse_args()

    html_path = os.path.abspath(args.html)
    if not os.path.isfile(html_path):
        sys.exit(f"error: {html_path} not found")

    out_path = os.path.abspath(args.out) if args.out else os.path.splitext(html_path)[0] + ".pdf"

    chrome = find_chrome()
    if not chrome:
        sys.exit(
            "error: no Chrome/Chromium/Edge install found at the usual paths. "
            "Install one of them, or use the in-page 'Print / Save as PDF' button instead."
        )

    result = subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu",
            f"--print-to-pdf={out_path}", "--no-pdf-header-footer",
            f"file://{html_path}",
        ],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"error: chrome headless export failed:\n{result.stderr}")

    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
