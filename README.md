# Baseball Upside Risk Model

Source-tagged, reproducible inputs for an @RISK + PrecisionTree model estimating the gross baseball-related upside payoff for a player on a U.S. high school baseball team.

The model is designed for decision-tree and Monte Carlo workbook construction. It turns public and repo-local source extracts into Excel-ready CSVs with explicit provenance, quality tiers, uncertainty flags, and validation checks.

## Model Pathway

```text
U.S. high school baseball player
-> college / no college / direct draft
-> drafted / not drafted
-> signed / unsigned
-> minor league only / MLB appearance / regular MLB career / superstar
-> gross baseball earnings
```

The current package models gross baseball-related payoff only. It excludes taxes, agent fees, training costs, scholarship value, opportunity cost, foreign professional leagues, independent leagues, and international amateur free-agent paths.

## Current Status

- Reproducible build command: `python -m baseball_upside.acquire --build-all`
- Validation command: `python -m baseball_upside.validate`
- Test suite: `python -m pytest -q`
- Latest verified test status: `32 passed`
- Repo-local source artifacts and generated outputs are included for reproducibility.
- Workbook-ready model inputs are in [`outputs/model_ready/`](outputs/model_ready/).
- Workbook skeleton is in [`outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx`](outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx).

## Quick Start

Install the runtime dependencies:

```bash
python -m pip install pandas numpy openpyxl pydantic pytest requests beautifulsoup4 lxml pyarrow
```

Rebuild the model-ready inputs:

```bash
python -m baseball_upside.acquire --build-all
```

Validate the package:

```bash
python -m baseball_upside.validate
python -m pytest -q
```

## Key Outputs

| Output | Purpose |
| --- | --- |
| [`transition_probabilities.csv`](outputs/model_ready/transition_probabilities.csv) | PrecisionTree branch probabilities. |
| [`draft_pick_level_2025.csv`](outputs/model_ready/draft_pick_level_2025.csv) | 615-pick 2025 draft table with pick-level signing status, slot values, and bonuses where signed. |
| [`signing_bonus_distribution.csv`](outputs/model_ready/signing_bonus_distribution.csv) | Actual 2025 signing-bonus distributions by pick bucket. |
| [`drafted_to_mlb_probability.csv`](outputs/model_ready/drafted_to_mlb_probability.csv) | Signed-player MLB outcome probabilities from SABR/Karcher historical priors. |
| [`drafted_to_mlb_modern_validation.csv`](outputs/model_ready/drafted_to_mlb_modern_validation.csv) | Modern all-drafted validation using 2012-2018 draft data matched to SABR/Lahman MLB appearances. |
| [`milb_payoff_inputs.csv`](outputs/model_ready/milb_payoff_inputs.csv) | MiLB salary ranges and Chadwick Register duration proxies. |
| [`mlb_salary_distribution_inputs.csv`](outputs/model_ready/mlb_salary_distribution_inputs.csv) | Current MLB annual salary distribution inputs from the AP player-level salary list. |
| [`career_length_distribution.csv`](outputs/model_ready/career_length_distribution.csv) | MLB career-length parameters from SABR/Lahman mature debut cohorts. |
| [`superstar_tail_inputs.csv`](outputs/model_ready/superstar_tail_inputs.csv) | Superstar payoff tail from Spotrac top-100 MLB career earnings. |
| [`nil_scenario_inputs.csv`](outputs/model_ready/nil_scenario_inputs.csv) | Optional baseball NIL sensitivity scenarios. |
| [`data_quality_register.csv`](outputs/model_ready/data_quality_register.csv) | Dataset-level readiness and limitation summary. |

## Data Sources

| Source | Model use |
| --- | --- |
| NCAA probability table and NFHS participation data | High school denominator, NCAA participation, NCAA-to-draft anchors. |
| Baseball Cube 2025 draft summary | Draft source mix and aggregate signed/unsigned counts. |
| Spotrac 2025 MLB Draft Tracker PDF | Pick-level 2025 draft identity, slot values, signed/unsigned status, and signing bonuses. |
| SABR/Karcher drafted-to-MLB study | Historical signed-player MLB appearance and 3-plus-season probabilities by round/source/position. |
| SABR/Lahman Baseball Database | MLB career-length distributions and modern draft outcome validation. |
| Chadwick Register | Professional playing-span proxy for MiLB duration by terminal state. |
| AP 2026 MLB salary list and AP/Washington Post anchors | Current player-level MLB annual salary distribution and calibration anchors. |
| Spotrac and Baseball-Reference career earnings/salary leaders | Superstar career-earnings tail and cross-source validation. |
| NCAA NIL Assist, NIL Go, and Opendorse | Baseball NIL scenario anchors and low-confidence sensitivity inputs. |

Detailed source notes are in [`docs/SOURCE_NOTES.md`](docs/SOURCE_NOTES.md).

## Methods

The package favors deterministic, auditable tables over opaque formulas or aggressive scraping:

- Every model-ready row includes source metadata: source name, source path or URL, source year, quality tier, confidence label, input type, `needs_upgrade`, and limitation note.
- Event-tree branch probabilities are validated to sum to `1.000` at each node.
- Monetary fields are nonnegative and carry a reference year.
- Distribution rows use model-ready parameters such as `low`, `mode`, `high`, `mean`, `median`, `p90`, `p95`, and `p99`.
- Signing bonus distributions use actual Spotrac 2025 signed-player bonuses by pick bucket.
- MLB salary inputs use 942 AP player-level opening-day roster / injured-list records calibrated to AP summary anchors.
- MLB career length uses SABR/Lahman appearance-season data for mature 1985-2005 debut cohorts.
- MiLB duration uses Chadwick Register professional calendar spans as a proxy, not exact level-by-level service time.
- NIL is optional and can be turned off without breaking the core baseball pathway.

## Uncertainty Characterization

The model uses five quality tiers:

| Tier | Meaning | Model treatment |
| --- | --- | --- |
| Tier 1 | Official/public empirical data | Deterministic or narrow stochastic input. |
| Tier 2 | Credible empirical study or reputable database | Stochastic distribution. |
| Tier 3 | Proxy data with known limits | Wide stochastic or scenario input. |
| Tier 4 | Explicit model assumption | Scenario only. |
| Tier 5 | Missing or unsupported | Do not use unless disclosed. |

Important caveats:

- The model is a cohort-style approximation. It mixes annual high school participation counts, annual draft counts, and long-run career payoff outcomes.
- NCAA rates are useful approximations, not exact longitudinal cohort tracking.
- Modern draft outcome validation is all-drafted, not signed-player conditional, because historical signed/unsigned status is not available in the public 2012-2018 draft JSON.
- MiLB duration is a professional calendar-year proxy, not level-by-level MiLB service time or payroll days.
- NIL remains sensitivity-only because public baseball NIL data are aggregate disclosure data, not player-level contracts.
- The model estimates gross baseball-related upside, not net present value or after-tax take-home income.

See [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md) and [`docs/data_gaps.md`](docs/data_gaps.md) for the full assumptions and blocker list.

## Repository Structure

```text
baseball_upside/   Python acquisition, transform, validation, and export code
data/              Raw artifacts, manual source tables, interim and processed folders
docs/              Model card, source notes, data dictionary, data gaps
outputs/           Model-ready CSVs, workbook skeleton, logs, rendered workbook checks
scripts/           Workbook build and validation scripts
tests/             Pytest coverage for schemas, probabilities, imports, and outputs
```

The output schema is documented in [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md).

## Highest-Value Next Upgrades

1. Acquire historical signed/unsigned status for 2012-2018 draft cohorts so modern draft outcome data can replace or recalibrate SABR/Karcher signed-player probabilities.
2. Acquire level-by-level MiLB progression by player to connect duration to Rookie, Single-A, High-A, Double-A, and Triple-A salary ranges.
3. Split career-length and salary outcome assumptions by pitcher versus position player.
4. Improve NIL only if player-level baseball NIL contracts or a direct unique-athlete denominator becomes available.
5. Expand career earnings below the current Spotrac top-100 superstar tail.

## License

Code and documentation in this repository are licensed under the [Apache License 2.0](LICENSE).

Raw source artifacts and derived datasets are included for reproducibility and retain any restrictions, attribution requirements, or usage terms from their original data providers. This repository does not override third-party data-source terms.

## Maintainer

Maintained by [`LPeasy`](https://github.com/LPeasy).
