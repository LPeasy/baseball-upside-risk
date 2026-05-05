# Baseball Upside Model — Raw Dataset Package

Packaged date: 2026-05-05

This package contains source-faithful raw extracts and source pointers for the pro baseball upside model research plan.

## What is included

- `raw/manual_extracts/`: manually extracted public tables from NCAA, NFHS, The Baseball Cube, SABR/Karcher, MLB.com, Lahman docs, AP salary summaries, and NIL Newsstand.
- `raw/source_pointers/`: URLs for source pages and the identified public 2025 MLB draft raw JSON.
- `metadata/manifest.csv`: row-by-row inventory of included datasets and limitations.
- `metadata/data_gaps_and_blockers.csv`: full raw datasets that still require external download, licensing, premium access, or manual collection.
- `scripts/download_external_raw_sources.py`: helper script to download the public GitHub raw 2025 draft JSON locally.

## Important limitation

This is not a claim that every needed raw source is fully copied into the ZIP. In particular, the package does **not** contain:

- premium-locked Baseball Cube pick-level details;
- a complete public player-level signing bonus table;
- a complete public current player-level MLB salary table;
- baseball-specific NIL player-level deal data;
- player-level MiLB career duration data.

Those are listed in `metadata/data_gaps_and_blockers.csv`.

## Suggested next step

Run this locally from the unzipped folder to fetch the public 2025 MLB draft JSON pointer:

```bash
python scripts/download_external_raw_sources.py
```

The downloaded file will be written to:

```text
raw/external_downloads/mlb_draft_2025_github_raw.json
```

## Raw vs model-ready

The CSVs here are raw/source-faithful extracts. They are not yet cleaned into final @RISK or PrecisionTree distributions.
