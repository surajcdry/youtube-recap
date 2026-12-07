# YouTube Recap

A "Wrapped" style summary of your YouTube watch history. It reads the
`watch-history.json` file from Google Takeout and writes one HTML report with
your top channels, longest streak, busiest day, title words for each year,
videos per month, and the hours you watch most.

It runs entirely on your computer. Nothing is sent anywhere.

## Get your data

1. Go to takeout.google.com and click "Deselect all".
2. Select "YouTube and YouTube Music".
3. Click "All YouTube data included" and keep only "history".
4. Click "Multiple formats" and change history to **JSON**.
5. Export, download, and find `watch-history.json`.

## Run it

Needs Python 3.9 or newer. There is nothing to install.

```bash
python3 recap.py watch-history.json
```

Open `recap.html` in a browser. Options:

| Option | What it does |
| --- | --- |
| `--out FILE` | Name of the report (default `recap.html`) |
| `--year 2025` | Only include one year |

To try it without your own data:

```bash
python3 recap.py sample-watch-history.json --out sample.html
```

## Tests

Tests need pytest (`pip install -r requirements.txt`).

```bash
python3 -m pytest
```

## Limitations

* Counts are videos opened, not time watched.
* Interests are guessed from title words only.
* Needs an English export (titles start with "Watched ").
