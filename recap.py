"""YouTube Recap: turn a Google Takeout watch history into an HTML report.

Usage:
    python3 recap.py watch-history.json
    python3 recap.py watch-history.json --year 2025 --out recap_2025.html
"""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from html import escape
from pathlib import Path

# Common words that say nothing about a person's interests.
STOP_WORDS = set("""
the and for you your with this that are was what how why who when where from
into about not but all can will just get its our new one two more most best top
video videos full part episode official shorts review explained guide tutorial
""".split())

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

STYLE = """
body { font-family: sans-serif; max-width: 800px; margin: auto; padding: 16px; }
h2 { border-bottom: 2px solid #e5322d; margin-top: 32px; }
table { border-collapse: collapse; width: 100%; }
td, th { padding: 2px 4px; text-align: left; font-size: 14px; }
.bar { background: #e5322d; height: 12px; }
.grid td { border: 1px solid #fff; height: 18px; }
"""


@dataclass
class WatchEvent:
    """One video that was opened."""

    title: str
    channel: str
    time: datetime  # local time


def load_history(path, tz=None):
    """Read and clean a watch history file.

    Args:
        path: The watch-history.json file.
        tz: Time zone for the timestamps (default: this computer's).

    Returns:
        (events sorted oldest first, Counter of removed entries by reason)

    Raises:
        ValueError or OSError: if the file cannot be read as a JSON list.
    """
    entries = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list):
        raise ValueError("expected a list of history entries")

    events, removed, seen = [], Counter(), set()
    for entry in entries:
        try:
            title = entry["title"]
            if "From Google Ads" in str(entry.get("details")):
                removed["ads"] += 1
            elif entry.get("header") == "YouTube Music":
                removed["YouTube Music plays"] += 1
            elif not title.startswith("Watched "):
                removed["other entries"] += 1
            elif not entry.get("subtitles") or title.startswith("Watched http"):
                removed["unavailable videos"] += 1
            else:
                # Drop fractions of a second, which older Pythons cannot parse.
                stamp = re.sub(r"\.\d+", "", entry["time"]).replace("Z", "+00:00")
                key = (entry.get("titleUrl", title), stamp)
                if key in seen:
                    removed["duplicates"] += 1
                    continue
                seen.add(key)
                events.append(WatchEvent(
                    title[len("Watched "):],
                    str(entry["subtitles"][0]["name"]),
                    datetime.fromisoformat(stamp).astimezone(tz),
                ))
        except (AttributeError, KeyError, TypeError, ValueError):
            removed["unreadable entries"] += 1

    events.sort(key=lambda event: event.time)
    return events, removed


def top_channels(events, n):
    """The n most watched channels as (name, count) pairs."""
    return Counter(event.channel for event in events).most_common(n)


def top_words(events, n=5):
    """The n most common meaningful title words, counted once per title."""
    words = Counter()
    for event in events:
        found = set(re.findall(r"[a-z][a-z0-9']{2,}", event.title.lower()))
        words.update(found - STOP_WORDS)
    return words.most_common(n)


def longest_streak(events):
    """Most days in a row with a video, as (length, first day, last day)."""
    days = sorted({event.time.date() for event in events})
    best = (1, days[0], days[0])
    start = days[0]
    for previous, day in zip(days, days[1:]):
        if day - previous > timedelta(days=1):
            start = day
        length = (day - start).days + 1
        if length > best[0]:
            best = (length, start, day)
    return best


def bar_chart(pairs):
    """An HTML table with one horizontal bar per (label, count) pair."""
    largest = max(count for _, count in pairs)
    rows = "".join(
        f"<tr><td>{escape(label)}</td><td>{count}</td><td style='width:60%'>"
        f"<div class='bar' style='width:{100 * count / largest:.0f}%'></div></td></tr>"
        for label, count in pairs
    )
    return f"<table>{rows}</table>"


def activity_grid(events):
    """A weekday by hour table where darker squares mean more videos."""
    counts = Counter((e.time.weekday(), e.time.hour) for e in events)
    largest = max(counts.values())
    rows = "<tr><th></th>" + "".join(f"<th>{hour}</th>" for hour in range(24)) + "</tr>"
    for day, name in enumerate(WEEKDAYS):
        cells = "".join(
            f"<td title='{counts[day, hour]} videos' "
            f"style='background:rgba(229,50,45,{counts[day, hour] / largest:.2f})'></td>"
            for hour in range(24)
        )
        rows += f"<tr><th>{name}</th>{cells}</tr>"
    return f"<table class='grid'>{rows}</table>"


def build_html(events, removed):
    """Return the whole report as one HTML page."""
    first = events[0]
    day, day_count = Counter(e.time.date() for e in events).most_common(1)[0]
    streak, streak_start, streak_end = longest_streak(events)
    months = Counter(e.time.strftime("%Y-%m") for e in events)

    years = ""
    for year in sorted({e.time.year for e in events}):
        watched = [e for e in events if e.time.year == year]
        channels = ", ".join(f"{escape(name)} ({n})" for name, n in top_channels(watched, 5))
        words = ", ".join(escape(word) for word, _ in top_words(watched))
        years += (f"<h3>{year}: {len(watched):,} videos</h3>"
                  f"<p>Top channels: {channels}<br>Common title words: {words}</p>")

    cleaned = ", ".join(f"{n:,} {reason}" for reason, n in removed.items()) or "nothing"

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>YouTube Recap</title><style>{STYLE}</style></head>
<body>
<h1>Your YouTube Recap</h1>
<p>{first.time.date()} to {events[-1].time.date()}</p>
<ul>
<li><b>{len(events):,}</b> videos opened from <b>{len({e.channel for e in events}):,}</b> channels</li>
<li>Longest streak: <b>{streak} days</b> ({streak_start} to {streak_end})</li>
<li>Busiest day: <b>{day}</b> with {day_count} videos</li>
<li>First video: <b>{escape(first.title)}</b> by {escape(first.channel)}</li>
</ul>
<h2>Top channels</h2>{bar_chart(top_channels(events, 10))}
<h2>Year by year</h2>{years}
<h2>Videos per month</h2>{bar_chart(sorted(months.items()))}
<h2>When you watch</h2>{activity_grid(events)}
<p><small>Counts are videos opened, not time watched. Removed while cleaning: {cleaned}.</small></p>
</body></html>"""


def main(argv=None):
    """Run the program. Returns an exit code."""
    parser = argparse.ArgumentParser(description="Make a recap of your YouTube history.")
    parser.add_argument("input", help="watch-history.json from Google Takeout")
    parser.add_argument("--out", default="recap.html", help="output HTML file")
    parser.add_argument("--year", type=int, help="only include this year")
    args = parser.parse_args(argv)

    try:
        events, removed = load_history(args.input)
    except (OSError, ValueError) as error:
        print(f"Could not read {args.input} (is it the JSON export?): {error}")
        return 1

    print(f"Kept {len(events):,} videos, removed {sum(removed.values()):,} entries.")
    if args.year:
        events = [e for e in events if e.time.year == args.year]
    if not events:
        print("No videos to summarize.")
        return 1

    try:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(build_html(events, removed), encoding="utf-8")
    except OSError as error:
        print(f"Could not write {args.out}: {error}")
        return 1
    print(f"Recap written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
