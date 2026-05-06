# Baseball Upside Model Data Gaps

The current package is a seed model package upgraded with a repo-local Spotrac PDF import for the 2025 draft table, a current AP player-level MLB salary extract, a salary escalation acquisition path, empirical MLB career-length inputs from SABR/Lahman, a Spotrac top-100 career earnings tail, public 2012-2025 signed-status acquisition, modern signed-cohort production all-source draft-to-MLB outcomes, Chadwick Register MiLB duration proxies, MLB Stats API MiLB level-season progression, Retrosheet MLB-side role validation, and explicit residual-risk acquisition gates for exact MiLB service time, player-level NIL, and 2025 bio/current status. It is strong enough for workbook structure, first-pass transition probabilities, source register, terminal state definitions, @RISK placeholders, draft-source summary, pick-level 2025 signing/bonus fields, actual-bonus distribution inputs, modern production signing/outcome probabilities, MiLB salary ranges, empirical MiLB duration proxies, MiLB level-season progression support, MLB annual salary distribution inputs, MLB salary calibration anchors, nominal future salary escalation, MLB appearance-season career length, a sourced superstar payoff tail, MLB role validation, and draft-to-MLB sensitivity checks.

## Ready For Baseline Skeleton

- High school denominator
- HS to NCAA participation rate
- NCAA to drafted rate
- Direct high-school draft proxy numerator from MLB Stats API 2021-2025, with 2025 selected baseline and Baseball Cube cross-check
- Drafted to signed modern public calibration
- 2025 pick-level signed/unsigned status
- 2025 pick-level slot values and actual signing bonuses where signed
- Signing bonus distribution from actual 2025 signed-player bonuses
- Draft round to MLB probability from modern signed-cohort all-source evidence
- MiLB salary ranges
- MiLB duration proxy from Chadwick Register professional playing spans
- MiLB level-season progression proxy from the MLB Stats API cache
- MLB player-level annual salary distribution plus AP calibration anchors
- Nominal future MLB salary escalation scenario from CBA/CBT and AP salary-growth anchors
- MLB appearance-season career length from SABR/Lahman modern mature cohorts
- Superstar career-earnings tail from Spotrac top-100 MLB career earnings
- Modern all-drafted draft-to-MLB validation for 2012-2018, with model cohort 2012-2016 rounds 1-20
- Modern signed-conditioned production draft-to-MLB outcome rows for 2012-2016 rounds 1-20
- Retrosheet MLB career game and role validation for mature modern draftees when the allowlisted ZIPs are acquired
- Baseball-specific NIL aggregate anchors from NCAA NIL Assist
- Residual-risk research outputs with acceptance gates and opt-in public fallback acquisition commands

## TODO_DATA_UPGRADE Items

| Gap | Why it matters | Workbook treatment |
|---|---|---|
| Direct high-school draft denominator refinement | The numerator now uses MLB Stats API draft data, but the denominator still uses total NFHS participants divided by four instead of actual senior/grade-level baseball participant counts. | `direct_hs_draft_rate_inputs.csv` keeps the 2021-2025 support table and selected 2025 rate, while transition rows remain `needs_upgrade=True`. Acquire grade-level/senior baseball participant counts from NFHS or state associations. |
| Player bio for 2025 draftees | Birth date and hometown are not in the Spotrac PDF parse. | `draft_pick_bio_status_2025.csv` exists and can ingest TBC/MLB Stats API/manual extracts; current repo rows remain blank with source-file blockers. |
| Mature career status for 2025 draftees | The draft class is too recent for stable highest-level and MLB-appearance tracking. | Current status can be filled when sourced, but `too_recent_for_outcome_tracking` remains true and terminal-outcome modeling ignores 2025 status. |
| Historical/current signed/unsigned status for 2012-2025 draft cohorts | Needed for modern signed-player outcomes and current signing-rate calibration. | Resolved from public sources: Baseball-Reference cached 425 year/round pages and public TBC draft-round pages resolved nine BRef unknowns. `historical_draft_signing_status_2012_2025.csv`, `signing_probability_modern_by_source_round.csv`, and `drafted_to_mlb_signed_modern_validation.csv` pass coverage and branch-sum gates; production all-source probability files now use these modern rows. |
| College domestic-origin filter | Needed for stricter U.S. high-school-origin modeling. | Baseline uses NCAA counts with limitation notes. |
| Player-level baseball NIL data | NCAA NIL Assist gives aggregate baseball disclosures but not individual contracts or a direct unique-athlete denominator. | `nil_baseball_player_level_research_register.csv` separates licensed actuals, On3 incidence, NCAA aggregate proxy, and FOIA fallback; proxy NIL remains sensitivity-only. |
| Exact MiLB service time | MLB Stats API now supplies game-weighted level-season progression by Rookie, Single-A, High-A, Double-A, and Triple-A, but not exact payroll service days. | `milb_level_progression_2012_2016.csv` is acquired and validated as a level-season proxy. Chadwick duration remains the active duration input until model-impact review. |
| MLB service-time career length and pitcher/position splits | Lahman gives appearance seasons, not exact service time. Pitcher and position-player career length may differ. | `retrosheet_mlb_career_role_validation_2012_2016.csv` now validates role splits and career games when Retrosheet is acquired; core career-length distributions remain all-player until a role-split promotion is reviewed. |
| Complete career earnings below top 100 | Spotrac top 100 anchors the elite tail but not every player above `$100M`. | Current superstar distribution is an empirical top-100 tail, not a complete `$100M+` distribution. |
| Historical league revenue time series | Useful for broader economics context, but public historical revenue is not a clean reusable table. | Deferred for v1. Validation blocks revenue-labeled rows from becoming core salary escalation inputs. |
| Non-NCAA pathway treatment | JUCO, NAIA, UDFAs, and other paths may affect completeness. | MVP excludes or treats as future scenario branch. |

## Rule For Future Updates

Do not silently replace a `TODO_DATA_UPGRADE` input with an unreviewed value. Add the source, document the derivation, update the source register, and only then change the workbook status.
