# Data Dictionary

All model-ready CSV files live in `outputs/model_ready/`. Every row carries the shared metadata fields below.

## Shared metadata fields

| Field | Type | Allowed values | Description |
| --- | --- | --- | --- |
| record_id | string | unique per file | Stable row identifier. |
| source_name | string | non-empty | Human-readable source name. |
| source_url_or_file | string | URL or local file | Source URL or local source file path. |
| source_year | string | non-empty | Source year or cohort period. |
| quality_tier | enum | Tier 1, Tier 2, Tier 3, Tier 4, Tier 5 | Data quality tier from the acquisition plan. |
| confidence_label | enum/string | High, Medium-high, Medium, Low-medium, Low | Practical confidence label. |
| input_type | enum | empirical, derived, derived_proxy, complement, proxy, slot_proxy, assumption, assumption_proxy, missing | How the input enters the model. |
| needs_upgrade | boolean | True, False | True when the row should be replaced by stronger empirical data. |
| limitation_note | string | any | Specific limitation or usage warning. |

## Output files

| File | Key fields | Description |
| --- | --- | --- |
| draft_pick_level_2025.csv | draft_year, round, overall_pick, player_name, draft_team, source_type, school_or_team, position | 2025 draft pick table normalized to the target pick-level schema. Uses Spotrac parsed PDF data when available, with the public JSON as fallback. Bio and mature career outcome fields stay blank until sourced. |
| transition_probabilities.csv | node_id, branch_id, probability | PrecisionTree branch probabilities. Branches sum to 1.000 by node. |
| direct_hs_draft_rate_inputs.csv | draft_year, total_picks, hs_picks, hs_participants_total, cohort_denominator, direct_hs_draft_rate, baseline_year_flag | Direct high-school draft numerator support table from MLB Stats API draft data for 2021-2025, using the NFHS high-school participant denominator proxy. The 2025 row is the selected baseline and is cross-checked against Baseball Cube anchors. |
| draft_source_distribution.csv | draft_year, source_type, player_count, probability | 2025 draft source mix from Baseball Cube anchors. |
| signing_probability_by_source_round.csv | source_type, position_group, round_bucket, p_signed, p_unsigned | Production all-source signing probabilities by round bucket from modern public signed/unsigned status, preferring 2021-2025 current 20-round signing calibration when available. |
| signing_probability_sabr_karcher_prior.csv | source_type, position_group, round_bucket, p_signed, p_unsigned | Retained SABR/Karcher signing-rate prior and source/position sensitivity rows. Not mixed into production signing rows. |
| signing_bonus_distribution.csv | bonus_bucket, pick_min, pick_max, distribution_type, low, mode, high, currency, reference_year, bonus_basis | @RISK-ready bonus parameters. Uses Spotrac actual signing bonuses by bucket when available, with p10/median/p90 as low/mode/high. |
| drafted_to_mlb_probability.csv | source_type, position_group, round_bucket, terminal_state, probability, probability_basis | Production all-source signed-player terminal outcome probabilities from modern 2012-2016 signed cohorts after signed-status coverage gates pass. |
| drafted_to_mlb_probability_sabr_karcher_prior.csv | source_type, position_group, round_bucket, terminal_state, probability, probability_basis | Retained SABR/Karcher drafted-to-MLB prior and source/position sensitivity rows. |
| drafted_to_mlb_probability_modern_vs_karcher.csv | round_bucket, signed_count, karcher_mlb_pct, modern_mlb_pct, delta_mlb_pct, karcher_3plus_pct, modern_3plus_pct, delta_3plus_pct | Compact round-bucket comparison of production modern signed-cohort outcomes against the retained SABR/Karcher prior. |
| drafted_to_mlb_modern_validation.csv | cohort_start, cohort_end, observation_through_year, source_type, round_bucket, drafted_count, p_reached_mlb_all_drafted, p_mlb_3plus_seasons_all_drafted, p_signed_milb_only, p_signed_mlb_cup, p_signed_mlb_1_to_3, p_signed_mlb_3plus, p_signed_mlb_superstar, match_ambiguity_share, source_table, validation_report, limitation | Modern all-drafted draft-to-MLB validation from public 2012-2018 draft JSON matched to SABR/Lahman appearances. This is validation/sensitivity data, not a direct replacement for signed-player probabilities. |
| historical_draft_signing_status_2012_2025.csv | draft_year, overall_pick, signed_flag, signing_bonus, cohort_role, source_conflict_flag, acquisition_path, validation_report | Public-first acquisition table for historical/current signed/unsigned status. Baseball-Reference is the active public source; TBC and Perfect Game remain accepted fallbacks. The current repo-local table passes the production signed-player replacement gates. |
| signing_probability_modern_by_source_round.csv | cohort_role, cohort_start, cohort_end, source_type, round_bucket, drafted_count, signed_count, unsigned_count, p_signed, p_unsigned, coverage_share | Modern empirical signing-rate calibration by cohort role, source type, and round bucket. |
| drafted_to_mlb_signed_modern_validation.csv | cohort_start, cohort_end, observation_through_year, source_type, round_bucket, signed_count, p_reached_mlb_signed, p_mlb_3plus_seasons_signed, terminal probabilities, source_table, validation_report | Signed-conditioned modern draft-to-MLB validation for the mature 2012-2016 rounds 1-20 model cohort after signed-status coverage passes. |
| retrosheet_mlb_career_role_validation_2012_2016.csv | draft_year, overall_pick, retrosheet_id, dominant_role, games_pitcher, games_position_player, career_games_reconciliation_flag | Retrosheet MLB-side validation and role enrichment for mature 2012-2016 rounds 1-20 draftees. This validates career games and role splits only; it is not signing, MiLB service-time, salary, or NIL evidence. |
| milb_payoff_inputs.csv | input_kind, terminal_state, level, distribution_type, low, mode, high, unit, currency, reference_year | MiLB salary and duration inputs. Annual salaries use CBA ranges; duration uses Chadwick Register professional-span proxies when available. |
| milb_level_progression_2012_2016.csv | draft_year, overall_pick, season, level, games, game_weighted_level_fraction, duration_basis | Acquired MLB Stats API level-progression table for the 2012-2016 model cohort. Rows are game-weighted level-season proxies, not exact service days. |
| mlb_salary_distribution_inputs.csv | metric, distribution_type, value, mean, median, min, max, p90, p95, p99, threshold_usd, player_count, share, total_salary_usd, calibration_anchor_value, calibration_tolerance_pct, calibration_passed, currency, reference_year | MLB annual salary distribution inputs. Uses a current AP player-level extract when available and keeps AP summary rows as calibration anchors. |
| salary_escalation_inputs.csv | metric, distribution_type, low, mode, high, unit, currency, reference_year, derivation_note | Nominal annual MLB salary escalation scenario. Low/mode/high use recent CBT threshold CAGR, AP current-year salary growth, and AP current-CBA average salary growth. |
| career_length_distribution.csv | terminal_state, distribution_type, low, mode, high, unit, player_count, mean, median, p90, observed_min, observed_max, cohort_start, cohort_end, censoring_share, source_table, derivation_note | MLB career-length parameters. Uses SABR/Lahman appearance-season data for MLB terminal states when available; MiLB-only remains fixed at zero MLB seasons. |
| superstar_tail_inputs.csv | metric, distribution_type, low, mode, high, currency, reference_year, player_count, mean, median, p90, p95, p99, observed_min, observed_max, count_100m_plus, count_250m_plus, count_500m_plus, source_table, validation_report, derivation_note | Superstar threshold and top-tail payoff inputs. Uses Spotrac top-100 MLB career earnings when available, with Baseball-Reference salary leaders as a cross-check. |
| nil_scenario_inputs.csv | scenario, enabled, p_nil_deal, amount_low, amount_mode, amount_high, years_low, years_mode, years_high | Optional NIL sensitivity scenarios. |
| nil_baseball_player_level_research_register.csv | nil_data_mode, provider, acquisition_path, amount_level, actual_amount_allowed, allowed_model_use, status | Decision register for NIL acquisition paths. Actual contract amounts are allowed only from acquired licensed, FOIA-released, or explicitly public records; public proxies stay sensitivity-only. |
| draft_pick_bio_status_2025.csv | draft_year, overall_pick, player_name, birth_date, hometown, highest_level_reached, mlb_appearance_flag, too_recent_for_outcome_tracking | 2025 draftee bio/current-status research table. Populated values can enrich identity/status fields but remain too recent for mature terminal-outcome modeling. |
| data_quality_register.csv | dataset_name, record_count, status | Dataset-level quality summary. |
| model_card_inputs.csv | card_section, item_id, statement, model_treatment | Structured model-card notes. |

## Draft pick-level target schema

The Spotrac PDF import writes `data/raw/manual_extracts/spotrac_2025_mlb_draft_picks.csv`, which is preferred for pick identity, signing status, slot values, and signing bonuses. The public 2025 draft JSON in `data/raw/baseball_upside_raw_datasets/raw/external_downloads/` remains a fallback identity source and round-label helper.

The current pick-level package does not claim complete birth-date, hometown, highest-level, or MLB-appearance facts for 2025 draftees.

The target schema is:

`draft_year`, `round`, `overall_pick`, `player_name`, `draft_team`, `source_type`, `school_or_team`, `state_or_country`, `position`, `pitcher_flag`, `signed_flag`, `slot_value`, `signing_bonus`, `birth_date`, `hometown`, `highest_level_reached`, `mlb_appearance_flag`.

Additional row-level provenance fields:

| Field | Type | Description |
| --- | --- | --- |
| signed_flag_source / signed_flag_confidence | string | Source and confidence for pick-level signing status. |
| slot_value_source / slot_value_confidence | string | Source and confidence for pick-level slot value. |
| signing_bonus_source / signing_bonus_confidence | string | Source and confidence for actual signing bonus. |
| bio_source / bio_confidence | string | Source and confidence for birth date and hometown. |
| career_status_source / career_status_confidence | string | Source and confidence for highest level and MLB appearance status. |
| missing_data_reason | string | Semicolon-separated blockers for still-missing pick-level fields. |

## Raw/manual extract files

| File | Description |
| --- | --- |
| data/raw/source_artifacts/spotrac_2025_mlb_draft_picker.pdf | Repo-local source artifact copied from the user-provided Spotrac PDF. |
| data/raw/manual_extracts/spotrac_2025_mlb_draft_picks.csv | Source-faithful parsed main draft table through pick 615. Excludes forfeit rows. |
| data/raw/manual_extracts/spotrac_2025_mlb_bonus_pool.csv | Parsed bonus-pool audit table, deduplicated by team and metric. |
| data/raw/manual_extracts/spotrac_2025_mlb_draft_reconciliation_report.csv | Differences between Spotrac parsed identity rows and the fallback public JSON. |
| data/raw/manual_extracts/ap_2026_mlb_player_salaries_thescore.csv | Preferred AP/theScore player-level salary extract if the public article exposes the full 942-player list. |
| data/raw/manual_extracts/ap_2026_mlb_player_salaries_nola.csv | Complete AP agate mirror extract used when theScore is incomplete; one row per opening-day roster / injured-list player. |
| outputs/logs/mlb_salary_source_access_report.csv | Acquisition audit showing each attempted public salary source, HTTP status, parsed row count, and whether it was used. |
| data/raw/source_artifacts/salary_escalation/ | Cached Lahman package tarball, extracted `Salaries.RData`, Spotrac CBA/minimum-salary HTML, and MLBPA CBA PDF. |
| data/raw/manual_extracts/lahman_mlb_salaries_1985_2016.csv | Player-level Lahman salary table extracted from the CRAN Lahman package and filtered to the documented 1985-2016 salary coverage period. |
| data/raw/manual_extracts/mlb_team_payroll_by_year_1985_2016_2026.csv | Team-year payroll summaries from Lahman salaries plus AP 2026 opening-day team salary totals. |
| data/raw/manual_extracts/mlb_salary_distribution_by_year_1985_2016_2026.csv | Year-level salary distribution summaries from Lahman salaries plus AP 2026. |
| data/raw/manual_extracts/mlb_minimum_salary_by_year.csv | MLB minimum salary by year, 1990-2026, with 2022-2026 CBA cross-check flags. |
| data/raw/manual_extracts/mlb_cbt_thresholds_by_year.csv | MLB base Competitive Balance Tax thresholds by year, 2003-2026, with 2022-2026 CBA cross-check flags. |
| data/raw/manual_extracts/mlb_salary_escalation_validity_report.csv | Coverage, schema, CBA cross-check, AP current-salary, and projection-ordering checks for salary escalation. |
| data/raw/source_artifacts/lahman_1871_2025_Appearances.csv | Repo-local copy of SABR/Lahman appearances table from the 1871-2025 CSV release. |
| data/raw/source_artifacts/lahman_1871_2025_People.csv | Repo-local copy of SABR/Lahman people table used for names and debut/final-game fields. |
| data/raw/manual_extracts/lahman_mlb_career_lengths_1985_2015.csv | Player-level modern MLB career-length extract with appearance seasons, games, role flag, and model-cohort flag. |
| data/raw/manual_extracts/lahman_mlb_career_length_validity_report.csv | Statistical validity checks for sample size, source coverage, right-censoring, and era stability. |
| data/raw/manual_extracts/spotrac_mlb_career_earnings_top100.csv | Public Spotrac top-100 MLB career earnings ranking used for superstar tail payoff calibration. |
| data/raw/manual_extracts/baseball_reference_mlb_career_salary_top100.csv | Baseball-Reference top-100 career salary leaders used as an independent scale/rank cross-check. |
| data/raw/manual_extracts/mlb_career_earnings_top_tail_validity_report.csv | Top-tail validity report for row count, rank order, top-100 floor, source overlap, and cross-source differences. |
| data/raw/source_artifacts/modern_draft_json_2012_2018/mlb_draft_YYYY.json | Repo-local copies of public draft identity JSON files for 2012-2018. |
| data/raw/manual_extracts/modern_draft_lahman_mlb_outcomes_2012_2018.csv | Player-level modern draft outcome validation table matched to Lahman MLB appearances. |
| data/raw/manual_extracts/modern_draft_lahman_outcome_validity_report.csv | Validity report for modern draft row count, matching ambiguity, round-gradient sanity checks, and signed-status blocker. |
| data/raw/source_artifacts/baseball_reference_draft_2012_2025/ | Raw HTML, parsed per-round CSVs, combined CSV, and acquisition status for the public Baseball-Reference signed-status cache. |
| data/raw/source_artifacts/tbc_public_draft_round_2012_2025/ | Targeted public TBC draft-round HTML, parsed pages, and normalized rows for BRef unknown signed-status gaps. |
| data/raw/manual_extracts/historical_draft_signing_status_2012_2025.csv | Normalized historical/current signed/unsigned acquisition table. Uses TBC licensed extract first when provided, then Baseball-Reference cache, then Perfect Game extract. |
| data/raw/manual_extracts/historical_draft_signing_status_2012_2025_validity_report.csv | Acceptance-gate report for historical/current signed-status coverage, duplicate keys, conflicts, and signed-conditioned branch-sum readiness. |
| data/raw/source_artifacts/retrosheet/biodata.zip | Allowlisted Retrosheet bio ZIP downloaded by `--acquire-retrosheet`. |
| data/raw/source_artifacts/retrosheet/allplayers.zip | Allowlisted Retrosheet allplayers ZIP downloaded by `--acquire-retrosheet`. |
| data/raw/manual_extracts/retrosheet_zip_inventory.csv | ZIP member inventory with source URL, local path, file size, checksum, and HTTP metadata when downloaded. |
| data/raw/manual_extracts/retrosheet_biofile0.csv | Normalized Retrosheet `biofile0.csv` used for player bio and Retrosheet IDs. |
| data/raw/manual_extracts/retrosheet_allplayers.csv | Normalized Retrosheet `allplayers.csv` used for MLB team-season role and game-count aggregation. |
| data/raw/manual_extracts/retrosheet_mlb_career_role_validation_2012_2016.csv | Player-level Retrosheet MLB-side validation table for the 2012-2016 rounds 1-20 model cohort. |
| data/raw/manual_extracts/retrosheet_mlb_career_role_validation_validity_report.csv | Retrosheet schema, coverage, cross-source reconciliation, attribution, and robots-compliance checks. |
| data/raw/source_artifacts/mlb_stats_api_draft/mlb_stats_api_draft_YYYY.json | Raw opt-in MLB Stats API draft endpoint cache for 2021-2025 direct high-school numerator support. |
| data/raw/manual_extracts/mlb_stats_api_draft_source_2021_2025.csv | Normalized MLB Stats API draft pick source table with `school.schoolClass` high-school classification flags. |
| data/raw/source_artifacts/chadwick_register_people/people-*.csv | Repo-local Chadwick Register people files used for professional playing spans. |
| data/raw/manual_extracts/chadwick_register_milb_duration_2012_2016.csv | Modern draft cohort matched to Chadwick Register pro/MLB playing-year spans for MiLB duration proxy. |
| data/raw/manual_extracts/chadwick_register_milb_duration_validity_report.csv | Validity report for match coverage, ambiguity, sample size, right-censoring, and duration sanity checks. |
| data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016.csv | Acquired MLB Stats API player-level minor-league stat cache for matched 2012-2016 model-cohort MLBAM IDs. |
| data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016_status.csv | Per-player acquisition status for the resumable MLB Stats API MiLB cache. |
| data/raw/manual_extracts/milb_level_progression_2012_2016.csv | Normalized player-season-level MiLB progression table from the MLB Stats API source cache or a future licensed TBC cross-check extract. |
| data/raw/manual_extracts/milb_level_progression_validity_report.csv | Validity report for known level mappings and player-season fraction sums. |
| data/manual/nil_baseball_specific_anchors.csv | Baseball-specific NIL anchors captured from NCAA NIL Assist plus Opendorse top-end baseball NIL references. |
| data/raw/manual_extracts/nil_baseball_player_level_research_register.csv | NIL acquisition-path register distinguishing licensed actuals, incidence-only public data, aggregate proxies, and public-records requests. |
| data/raw/manual_extracts/draft_pick_bio_status_2025.csv | 2025 draftee bio/current-status research table used to enrich pick-level output when source extracts are present. |

## MLB salary raw extract schema

`ap_2026_mlb_player_salaries_*.csv` files use:

| Field | Type | Description |
| --- | --- | --- |
| salary_year | integer | Salary season, currently 2026. |
| team | string | AP team header. |
| player_name | string | Player name, with `il-` injury-list prefix removed. |
| injured_list_flag | boolean | True when AP prefixed the name with `il-`. |
| salary_usd | integer | AP salary value in USD. |
| salary_text_raw | string | Source-faithful player/salary line used for audit. |
| source_name, source_url_or_file, source_year, quality_tier, confidence_label, input_type, needs_upgrade, limitation_note | metadata | Same metadata rules as model-ready outputs. |

## Manual upgrade input files

Production templates live in `data/manual/`. The Spotrac import populates signing status, slot values, and signing bonuses. Bio and career-status files remain manual/source-specific upgrade inputs. Examples are documented in `data/manual/README.md`.

| File | Populates | Required key |
| --- | --- | --- |
| draft_pick_signing_status_2025.csv | signed_flag | `draft_year + overall_pick`, or secondary normalized player/team/school key |
| draft_slot_values_2025.csv | slot_value | same |
| signing_bonuses_2025.csv | signing_bonus | same |
| draft_pick_player_bio_2025.csv | birth_date, hometown | same |
| draft_pick_career_status_2025.csv | highest_level_reached, mlb_appearance_flag | same |

Manual rows must include `source_name`, `source_url_or_file`, `source_local_file`, `source_canonical_url`, `source_year`, `confidence_label`, and `limitation_note`. Duplicate keys fail validation.

## Career length derivation fields

`career_length_distribution.csv` uses `empirical_p10_median_p90` rows for MLB terminal states. `low`, `mode`, and `high` are the 10th percentile, median, and 90th percentile from the mature 1985-2005 debut cohort. `SIGNED_MLB_CUP` uses career games divided by 162 because one-appearance-season careers can range from one game to a partial season. Other MLB terminal states use observed MLB appearance seasons.

## Superstar tail derivation fields

`superstar_tail_inputs.csv` keeps the model-defined `$100M` threshold row and, when available, replaces the prior scenario distribution with `empirical_top100_p10_median_p90`. `low`, `mode`, and `high` are the 10th percentile, median, and 90th percentile of the Spotrac top-100 MLB career earnings list. The row also carries observed min/max and counts above `$100M`, `$250M`, and `$500M`.

## Modern Draft Outcome Validation

`drafted_to_mlb_modern_validation.csv` is built by matching public 2012-2018 draft identity records to SABR/Lahman MLB appearances through 2025. The model validation cohort is restricted to 2012-2016 rounds 1-20 to reduce outcome immaturity. Probabilities are conditional on all drafted players, not signed players, because the public JSON does not include historical signed/unsigned status; this table remains audit/sensitivity context.

`historical_draft_signing_status_2012_2025.csv` is the explicit replacement gate. It must reach at least `99%` signed-status coverage for all 2012-2025 draft rows and `100%` coverage for 2012-2016 rounds 1-20 before signed-conditioned modern outcomes can become production. The current repo-local acquisition passes those gates, so `drafted_to_mlb_probability.csv` uses `all_signed` rows from `drafted_to_mlb_signed_modern_validation.csv` for production all-source terminal probabilities. `signing_probability_by_source_round.csv` uses modern public signing-rate calibration, while SABR/Karcher is preserved in separate prior/sensitivity outputs.

## Retrosheet Role Validation

`retrosheet_mlb_career_role_validation_2012_2016.csv` joins the mature modern draft outcome cohort to Chadwick Register `key_bbref -> key_retro`, then to Retrosheet `biofile0.csv` and `allplayers.csv`. It aggregates MLB games by pitcher, catcher, infield, outfield, and DH/pinch role, assigns a dominant role, flags two-way evidence, and cross-checks Retrosheet career games against the Lahman-derived career-games value.

Retrosheet rows are validation/enrichment only. They must not be treated as historical signed status, MiLB service days, exact MLB service time, salary, or NIL evidence. Retrosheet attribution is required in row metadata.

## MiLB Duration Derivation Fields

`milb_payoff_inputs.csv` duration rows use `empirical_p10_median_p90` when the Chadwick Register match succeeds. For players who reached MLB, the proxy is professional calendar years before first MLB year plus professional calendar years after final MLB year. For players with no Lahman MLB appearance, the proxy is total professional calendar years. This is stronger than the prior scenario but still not exact level-by-level MiLB service time.

`milb_level_progression_2012_2016.csv` is the acquired level-by-level support table. Player-season rows compute `game_weighted_level_fraction` by level and season. The unit is still a `level-season proxy`; it must not be described as exact MiLB service days.
