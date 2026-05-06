# Model Card

## Intended use

This package builds source-tagged, Excel-ready inputs for an @RISK + PrecisionTree model estimating gross baseball-related upside for one player on a U.S. high school baseball team.

## Scope

Included: NCAA path, direct high-school draft path, draft/signing, signing bonus, MiLB salary, MLB salary, career length, superstar tail, and optional NIL side payoff.

Excluded: taxes, agent fees, training costs, scholarship value, opportunity cost, foreign professional leagues, independent leagues, and international amateur free-agent paths.

## Data quality tiers

| Tier | Definition | Treatment |
| --- | --- | --- |
| Tier 1 | Official/public empirical data | Deterministic or narrow stochastic input. |
| Tier 2 | Credible empirical study or reputable database | Stochastic distribution. |
| Tier 3 | Proxy data with known limits | Wide stochastic or scenario input. |
| Tier 4 | Explicit model assumption | Scenario only. |
| Tier 5 | Missing or unsupported | Do not use unless disclosed. |

## Key assumptions and warnings

The model is a cohort-style approximation. It mixes annual high school participation counts, annual draft counts, and long-run career payoff outcomes. NCAA rates are treated as useful approximations, not exact cohort transitions.

The target population is players on U.S. high school baseball teams. It is not restricted by citizenship or birthplace.

The direct high-school draft numerator uses MLB Stats API draft endpoints for the modern 2021-2025 20-round window. The selected baseline is the 2025 high-school pick count divided by `HS_BASEBALL_PARTICIPANTS_2024_25 / 4`, and the 2025 Stats API total/high-school counts are cross-checked against Baseball Cube anchors. The remaining denominator upgrade is explicit: Acquire grade-level/senior baseball participant counts from NFHS or state associations.

The Spotrac PDF import now supplies 615 unique pick identity rows, 615 slot values, 576 signed rows with signing bonuses, and 39 unsigned rows. The source artifact is stored repo-locally and paired with the canonical Spotrac URL in provenance fields.

The public 2025 draft JSON is retained as a fallback identity source, but it is identity-only and has documented reconciliation issues. Birth dates, hometowns, and mature 2025 career status remain weak or missing. These rows are marked with `needs_upgrade=True` where an empirical upgrade is still needed.

The signing-bonus distribution now uses actual Spotrac signed-player bonuses by pick bucket when the repo-local PDF parse is available. This replaces the old broad slot-proxy/late-round assumption rows and validates against the 576 signed / 39 unsigned draft summary.

MiLB duration now uses Chadwick Register professional playing spans matched to the 2012-2016 modern draft cohort. This replaces the prior pure scenario duration rows with empirical p10/median/p90 terminal-state rows. The proxy is still calendar-year based and not exact MiLB service time. The `milb_level_progression_2012_2016.csv` table is now acquired from the MLB Stats API as game-weighted level-season data for Rookie, Single-A, High-A, Double-A, and Triple-A. It is validation and model-support evidence, not exact payroll service days, and Chadwick duration remains active until model-impact review.

The MLB annual salary distribution now uses a current AP player-level salary extract when available. The complete AP agate mirror parsed to 942 opening-day roster / injured-list players and is calibrated against AP summary anchors for mean, median, salary thresholds, and top-50 concentration. AP/Washington Post summary values remain as calibration rows and as the fallback proxy if the player-level extract is unavailable.

Future salary escalation now uses a lean nominal scenario rather than an unsupported revenue forecast. The low case is recent CBT threshold CAGR, the mode is AP current-year average salary growth, and the high case is AP's reported current-CBA average annual salary growth. Lahman salary and team-payroll history are retained as historical context and sanity checks. League revenue is not used as a core input in v1.

MLB career length now uses SABR/Lahman appearance-season data for modern mature debut cohorts. The model parameters use 1985-2005 debuts to reduce right-censoring and produce empirical p10/median/p90 rows for cup-of-coffee, short, regular, and long-career terminal states. This is stronger than the prior pure scenario assumption, but it is still appearance-season length rather than exact MLB service time.

The superstar-tail payoff now uses a public Spotrac top-100 MLB career earnings extract, with Baseball-Reference career salary leaders used as a cross-source validity check. This replaces the prior arbitrary `$100M/$250M/$600M` scenario for the tail distribution, while preserving the `$100M` threshold as an explicit model definition.

Modern 2012-2018 draft outcomes are acquired and matched to SABR/Lahman MLB appearances for validation. The all-drafted validation table remains an audit/sensitivity check. The public-first 2012-2025 signed-status table and signed-conditioned 2012-2016 rounds 1-20 validation table now pass the production gates, so all-source `drafted_to_mlb_probability.csv` rows use modern signed-cohort evidence. SABR/Karcher priors are retained separately for audit/sensitivity and source/position context.

The NIL module now uses baseball-specific public anchors from NCAA NIL Assist where available, supplemented by Opendorse baseball top-end NIL references. NIL remains a sensitivity module because the dashboard is aggregate disclosure data, can update over time, and does not publish a direct unique baseball NIL-earner denominator.

Aggregate probabilities are usable for the event tree. They are not pick-level facts. In particular, the aggregate 2025 signing rate is not written into `signed_flag`; that column is populated only from pick-level signing-status data.

NIL is optional. The core baseball pathway must run with the NIL scenario set to `off`.

## Stop/go criteria

Good enough for class submission: denominator anchors, draft source mix, signing probability, draft-to-MLB probabilities, MiLB salary ranges, MLB salary anchors, and transparent weak assumptions exist and validate.

Not final enough for a strong empirical model: historical/current signed status is now acquired and promoted for production all-source signing/outcome rows, but source/position-specific modern outcome detail, level-by-level MiLB progression, player-level baseball NIL actuals, and 2025 draftee bio/current-status enrichment remain incomplete. Pitcher-vs-position-player career-length splits, complete career earnings below the top 100, and player-level salary trajectory by career year are also still missing or weak.

## Validation checks

The build validates required columns, metadata fields, probability bounds, branch sums, monetary reference years, NCAA anchors, Baseball Cube anchors, MLB Stats API direct-HS numerator cross-checks, terminal payoff inputs, and the NIL-off scenario.
