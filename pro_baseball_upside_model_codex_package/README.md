# Pro Baseball Upside Risk Model — Codex Package

This package contains the model specification and seed data tables needed to start a workbook skeleton for an @RISK + PrecisionTree model.

## Model question
For a player on a U.S. high school baseball team, what is the expected gross baseball-related upside payoff from the baseball pathway?

## Start here
1. Read `MODEL_SPEC.md`.
2. Read `WORKBOOK_SKELETON_NARRATIVES.md`.
3. Give `CODEX_TASKS.md` to Codex with the `/data` folder.
4. Use the CSVs in `/data` as the first-pass data package.

## Data status
The package includes current, source-backed seed values for:
- U.S. high school baseball participants
- NCAA baseball participants
- HS-to-NCAA rate
- NCAA draft-eligible count
- NCAA-to-MLB-draft rate
- 2025 MLB draft source mix
- 2025 draft signing rate
- Historical drafted-to-MLB transition rates by round
- 2025 draft slot value ranges
- Minor league salary ranges
- 2026 MLB salary anchors
- NIL context/proxy values

## Known gaps
- Baseball-specific NIL distribution remains weak.
- Full empirical MLB salary distribution should be downloaded from Lahman or another salary table.
- Full draft pick/bonus table may need MLB Draft Tracker or Baseball Cube extraction.
- Non-NCAA college pathway is not included in the MVP except as a scenario extension.
