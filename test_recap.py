"""Tests using a small sample file with known answers."""

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from recap import load_history, longest_streak, main, top_channels, top_words  # noqa: E402

SAMPLE = ROOT / "sample-watch-history.json"


@pytest.fixture
def events():
    """The cleaned sample, in UTC."""
    return load_history(SAMPLE, dt.timezone.utc)[0]


def test_cleaning():
    events, removed = load_history(SAMPLE, dt.timezone.utc)
    assert len(events) == 14
    assert removed == {"ads": 1, "YouTube Music plays": 1,
                       "unavailable videos": 2, "duplicates": 1}
    assert events[0].title == "Python Tutorial for Beginners"


def test_statistics(events):
    assert top_channels(events, 3) == [("TravelChan", 6), ("CodeChan", 5), ("CookChan", 3)]
    assert longest_streak(events) == (5, dt.date(2025, 1, 10), dt.date(2025, 1, 14))
    assert top_words([e for e in events if e.time.year == 2024])[0] == ("python", 4)


def test_time_zone():
    eastern = dt.timezone(dt.timedelta(hours=-5))
    assert load_history(SAMPLE, eastern)[0][0].time.hour == 5


def test_bad_entries_are_skipped(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(["text", {}, {"title": "Watched X",
                                             "subtitles": [{"name": "C"}], "time": "?"}]))
    events, removed = load_history(path)
    assert events == [] and removed["unreadable entries"] == 3


def test_report(tmp_path):
    out = tmp_path / "new" / "recap.html"
    assert main([str(SAMPLE), "--out", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    for heading in ["Top channels", "Year by year", "Videos per month", "When you watch"]:
        assert heading in html


def test_year_filter(tmp_path):
    out = tmp_path / "recap.html"
    assert main([str(SAMPLE), "--out", str(out), "--year", "2025"]) == 0
    assert "<h3>2024" not in out.read_text(encoding="utf-8")


@pytest.mark.parametrize("content", [None, b"", b"<html>", b"\xff\xfe", b"{}"])
def test_unreadable_file(tmp_path, content):
    path = tmp_path / "input.json"
    if content is not None:
        path.write_bytes(content)
    assert main([str(path)]) == 1
