# Baseball Upside Risk Model

Source-tagged, reproducible inputs for an @RISK + PrecisionTree model estimating the gross baseball-related upside payoff for a player on a U.S. high school baseball team.

The model is designed for decision-tree and Monte Carlo workbook construction. It turns public and repo-local source extracts into Excel-ready CSVs with explicit provenance, quality tiers, uncertainty flags, and validation checks.

## Model Pathway

```text
U.S. high school baseball player
-> college / no college / direct draft
-> drafted / not drafted
-> signed / unsigned
-> minor league only / MLB cup / MLB 1-3 seasons / MLB 3+ seasons / superstar
-> gross baseball earnings
```

The current package models gross baseball-related payoff only. It excludes taxes, agent fees, training costs, scholarship value, opportunity cost, foreign professional leagues, independent leagues, and international amateur free-agent paths.

## Current Status

- Reproducible build command: `python -m baseball_upside.acquire --build-all`
- Validation command: `python -m baseball_upside.validate`
- Test suite: `python -m pytest -q`
- Latest verified test status: `53 passed`
- Repo-local source artifacts and generated outputs are included for reproducibility.
- Workbook-ready model inputs are in [`outputs/model_ready/`](outputs/model_ready/).
- Workbook skeleton is in [`outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx`](outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx).

## Quick Start

Install the runtime dependencies:

```bash
python -m pip install pandas numpy openpyxl pydantic pytest requests beautifulsoup4 lxml pyarrow pyreadr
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
| [`direct_hs_draft_rate_inputs.csv`](outputs/model_ready/direct_hs_draft_rate_inputs.csv) | 2021-2025 MLB Stats API direct high-school draft numerator rates using the NFHS participant denominator proxy. |
| [`draft_pick_level_2025.csv`](outputs/model_ready/draft_pick_level_2025.csv) | 615-pick 2025 draft table with pick-level signing status, slot values, and bonuses where signed. |
| [`signing_bonus_distribution.csv`](outputs/model_ready/signing_bonus_distribution.csv) | Actual 2025 signing-bonus distributions by pick bucket. |
| [`signing_probability_by_source_round.csv`](outputs/model_ready/signing_probability_by_source_round.csv) | Production all-source signing rates from modern public signed/unsigned status, using 2021-2025 current 20-round calibration where available. |
| [`signing_probability_sabr_karcher_prior.csv`](outputs/model_ready/signing_probability_sabr_karcher_prior.csv) | Retained SABR/Karcher signing-rate prior for audit and sensitivity. |
| [`drafted_to_mlb_probability.csv`](outputs/model_ready/drafted_to_mlb_probability.csv) | Production all-source signed-player MLB outcome probabilities from modern 2012-2016 signed cohorts. |
| [`drafted_to_mlb_probability_sabr_karcher_prior.csv`](outputs/model_ready/drafted_to_mlb_probability_sabr_karcher_prior.csv) | Retained SABR/Karcher drafted-to-MLB prior for audit and sensitivity. |
| [`drafted_to_mlb_probability_modern_vs_karcher.csv`](outputs/model_ready/drafted_to_mlb_probability_modern_vs_karcher.csv) | Compact round-bucket comparison of modern signed-cohort MLB rates against the SABR/Karcher prior. |
| [`drafted_to_mlb_modern_validation.csv`](outputs/model_ready/drafted_to_mlb_modern_validation.csv) | Modern all-drafted validation using 2012-2018 draft data matched to SABR/Lahman MLB appearances. |
| [`historical_draft_signing_status_2012_2025.csv`](outputs/model_ready/historical_draft_signing_status_2012_2025.csv) | Source-tagged public-first acquisition table for 2012-2025 signed/unsigned status. |
| [`signing_probability_modern_by_source_round.csv`](outputs/model_ready/signing_probability_modern_by_source_round.csv) | Modern signed/unsigned rates by cohort role, source type, and round bucket. |
| [`drafted_to_mlb_signed_modern_validation.csv`](outputs/model_ready/drafted_to_mlb_signed_modern_validation.csv) | Signed-conditioned 2012-2016 rounds 1-20 draft-to-MLB validation used for production all-source outcome rows after coverage gates pass. |
| [`retrosheet_mlb_career_role_validation_2012_2016.csv`](outputs/model_ready/retrosheet_mlb_career_role_validation_2012_2016.csv) | Retrosheet MLB-side validation and role enrichment for the mature 2012-2016 model cohort. |
| [`milb_payoff_inputs.csv`](outputs/model_ready/milb_payoff_inputs.csv) | MiLB salary ranges and Chadwick Register duration proxies. |
| [`milb_level_progression_2012_2016.csv`](outputs/model_ready/milb_level_progression_2012_2016.csv) | MLB Stats API level-season progression proxy for the 2012-2016 model cohort. Validated as game-weighted level-season data, not exact service days. |
| [`mlb_salary_distribution_inputs.csv`](outputs/model_ready/mlb_salary_distribution_inputs.csv) | Current MLB annual salary distribution inputs from the AP player-level salary list. |
| [`salary_escalation_inputs.csv`](outputs/model_ready/salary_escalation_inputs.csv) | Nominal future MLB salary escalation scenario from CBA/CBT growth, AP salary growth, and Lahman salary/payroll context. |
| [`career_length_distribution.csv`](outputs/model_ready/career_length_distribution.csv) | MLB career-length parameters from SABR/Lahman mature debut cohorts. |
| [`superstar_tail_inputs.csv`](outputs/model_ready/superstar_tail_inputs.csv) | Superstar payoff tail from Spotrac top-100 MLB career earnings. |
| [`nil_scenario_inputs.csv`](outputs/model_ready/nil_scenario_inputs.csv) | Optional baseball NIL sensitivity scenarios. |
| [`nil_baseball_player_level_research_register.csv`](outputs/model_ready/nil_baseball_player_level_research_register.csv) | Decision register for licensed NIL actuals, On3 incidence-only fallback, NCAA NIL Assist aggregate proxy, and public-records fallback. |
| [`draft_pick_bio_status_2025.csv`](outputs/model_ready/draft_pick_bio_status_2025.csv) | 2025 draftee bio/current-status acquisition table. Current-status fields remain too recent for terminal outcome modeling. |
| [`data_quality_register.csv`](outputs/model_ready/data_quality_register.csv) | Dataset-level readiness and limitation summary. |

## Data Sources

| Source | Model use |
| --- | --- |
| NCAA probability table and NFHS participation data | High school denominator, NCAA participation, NCAA-to-draft anchors. |
| MLB Stats API draft endpoint | Primary public direct high-school draft numerator for the modern 2021-2025 20-round window. |
| Baseball Cube 2025 draft summary | Cross-check for 2025 MLB Stats API total and high-school pick counts; draft source mix and aggregate signed/unsigned counts. |
| The Baseball Cube licensed extracts | Preferred source path for historical draft signing status, 2025 draftee bio/status fields, and level-by-level MiLB progression when acquired. |
| Spotrac 2025 MLB Draft Tracker PDF | Pick-level 2025 draft identity, slot values, signed/unsigned status, and signing bonuses. |
| SABR/Karcher drafted-to-MLB study | Retained historical prior/sensitivity source for signed-player MLB appearance and 3-plus-season probabilities by round/source/position. |
| SABR/Lahman Baseball Database | MLB career-length distributions and modern draft outcome validation. |
| Chadwick Register | Professional playing-span proxy for MiLB duration by terminal state. |
| Retrosheet biofile and allplayers CSVs | MLB-side career game cross-checks, bio fields, and pitcher/position role enrichment. |
| Baseball-Reference, Perfect Game, and MLB Stats API | Public acquisition paths for historical signed status, 2025 bio/status fields, and MLB Stats API MiLB level progression where accessible. |
| AP 2026 MLB salary list and AP/Washington Post anchors | Current player-level MLB annual salary distribution and calibration anchors. |
| SABR/Lahman salaries, MLBPA CBA, MLB CBT glossary, and Spotrac CBA tables | Salary escalation context: historical salary distributions, team payrolls, minimum salaries, and CBT thresholds. |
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
- Salary escalation uses a lean nominal rate scenario: recent CBT threshold CAGR as low, AP current-year salary growth as mode, and AP current-CBA salary growth as high.
- MLB career length uses SABR/Lahman appearance-season data for mature 1985-2005 debut cohorts.
- Production all-source drafted-to-MLB terminal probabilities use signed-conditioned modern 2012-2016 cohorts after the public signed-status gates pass; SABR/Karcher is preserved in separate prior/sensitivity outputs.
- Production all-source signing rates use modern public 2021-2025 current 20-round signing calibration where available.
- The direct high-school draft probability uses the 2025 MLB Stats API high-school numerator, cross-checked to Baseball Cube, and uses 2021-2025 MLB Stats API rates for stochastic support.
- Retrosheet validates MLB career games and role splits for modern draftees, but it is not used as draft signing, MiLB service-time, salary, or NIL evidence.
- MiLB duration uses Chadwick Register professional calendar spans as a proxy; MLB Stats API level progression is validated as game-weighted level-season data, not exact service days.
- NIL is optional and can be turned off without breaking the core baseball pathway.

## Residual Research Acquisition Commands

The default build does not silently run large public scrapes. It normalizes already-acquired source files and exposes opt-in acquisition commands for public fallbacks:

```bash
python -m baseball_upside.acquire --acquire-draft-signing-status --source bref --start-year 2012 --end-year 2025 --bref-sleep-seconds 8 --bref-jitter-seconds 2
python -m baseball_upside.acquire --acquire-mlb-stats-api-draft-window
python -m baseball_upside.acquire --acquire-mlb-stats-api-milb --mlb-stats-api-max-players 25
python -m baseball_upside.acquire --acquire-retrosheet
python -m baseball_upside.acquire --acquire-salary-escalation
python -m baseball_upside.acquire --build-all
```

Preferred paid/licensed source files can be dropped into `data/raw/manual_extracts/` using the documented filenames in [`docs/SOURCE_NOTES.md`](docs/SOURCE_NOTES.md); the build will use them before public fallback caches.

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
- Direct high-school draft numerator evidence is improved with MLB Stats API 2021-2025 draft data, but the denominator still uses total NFHS participants divided by four. Acquire grade-level/senior baseball participant counts from NFHS or state associations.
- NCAA rates are useful approximations, not exact longitudinal cohort tracking.
- The all-drafted modern outcome table remains audit/sensitivity context. Production all-source outcome rows now come from signed-conditioned modern evidence after the signed-status gate passes; source/position-specific SABR/Karcher detail remains sensitivity-only.
- MiLB duration is a professional calendar-year proxy. The new MLB Stats API level-progression output is acquired and validated, but it is still a level-season proxy, not exact payroll days.
- NIL remains sensitivity-only because public baseball NIL data are aggregate disclosure data, not player-level contracts. Actual amounts are allowed only from licensed, FOIA-released, or explicitly public records.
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

1. Acquire or cache level-by-level MiLB progression by player to connect duration to Rookie, Single-A, High-A, Double-A, and Triple-A salary ranges.
2. Add defensible modern source/position outcome splits before promoting any source-specific branch detail back into production.
3. Split career-length and salary outcome assumptions by pitcher versus position player.
4. Improve NIL only if player-level baseball NIL contracts or a direct unique-athlete denominator becomes available.
5. Expand career earnings below the current Spotrac top-100 superstar tail.

## License

Code and documentation in this repository are licensed under the [Apache License 2.0](LICENSE).

Raw source artifacts and derived datasets are included for reproducibility and retain any restrictions, attribution requirements, or usage terms from their original data providers. This repository does not override third-party data-source terms.

## Maintainer

Maintained by [`LPeasy`](https://github.com/LPeasy).
