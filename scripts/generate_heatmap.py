#!/usr/bin/env python3
"""Generate a GitHub-style contribution heatmap SVG from jogruber's API."""

import datetime as dt
import json
import os
import sys
import urllib.request

API = "https://github-contributions-api.jogruber.de/v4/lianghua1"
OUTPUT = "assets/contribution-heatmap.svg"
CELL = 11
GAP = 3
LEVELS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]


def fetch():
    req = urllib.request.Request(API, headers={"User-Agent": "profile-heatmap"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def generate(data):
    contribs = data.get("contributions", [])
    if not contribs:
        raise RuntimeError("no contribution data")

    by_date = {c["date"]: c["level"] for c in contribs}
    counts = {c["date"]: c["count"] for c in contribs}
    end = dt.date.fromisoformat(contribs[-1]["date"])
    start = dt.date.fromisoformat(contribs[0]["date"])
    # Align to weeks: start on the Sunday on/before the first date.
    grid_start = start - dt.timedelta(days=start.weekday() + 1)

    cols = ((end - grid_start).days // 7) + 1
    pad_left, pad_top = 34, 26
    width = pad_left + cols * (CELL + GAP) + 10
    height = pad_top + 7 * (CELL + GAP) + 10

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" fill="#0d1117"/>',
    ]
    # Month labels.
    last_month = None
    col = 0
    day = grid_start
    while day <= end:
        if day.month != last_month and day.day <= 7:
            x = pad_left + col * (CELL + GAP)
            parts.append(
                f'<text x="{x}" y="16" fill="#8b949e" font-family="sans-serif" font-size="10">'
                f'{day.strftime("%b")}</text>'
            )
            last_month = day.month
        day += dt.timedelta(days=1)
        if day.weekday() == 6:
            col += 1

    # Weekday labels (Mon, Wed, Fri).
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = pad_top + row * (CELL + GAP) + CELL - 1
        parts.append(
            f'<text x="2" y="{y}" fill="#8b949e" font-family="sans-serif" font-size="9">{label}</text>'
        )

    # Cells.
    total = 0
    day = grid_start
    while day <= end:
        iso = day.isoformat()
        level = by_date.get(iso, 0)
        total += counts.get(iso, 0)
        col = (day - grid_start).days // 7
        row = day.weekday()
        x = pad_left + col * (CELL + GAP)
        y = pad_top + row * (CELL + GAP)
        color = LEVELS[min(level, 4)]
        parts.append(
            f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{color}">'
            f'<title>{iso}</title></rect>'
        )
        day += dt.timedelta(days=1)

    parts.append('</svg>')
    return "\n".join(parts), total


def main():
    data = fetch()
    svg, total = generate(data)
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg + "\n")
    print(f"heatmap generated: {OUTPUT}, {total} contributions")


if __name__ == "__main__":
    main()
