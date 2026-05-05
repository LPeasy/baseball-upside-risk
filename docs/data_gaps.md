# Baseball Upside Model Data Gaps

The current package is a seed model package upgraded with a repo-local Spotrac PDF import for the 2025 draft table, a current AP player-level MLB salary extract, empirical MLB career-length inputs from SABR/Lahman, a Spotrac top-100 career earnings tail, a modern all-drafted outcome validation table, and Chadwick Register MiLB duration proxies. It is strong enough for workbook structure, first-pass transition probabilities, source register, terminal state definitions, @RISK placeholders, draft-source summary, pick-level 2025 signing/bonus fields, actual-bonus distribution inputs, MiLB salary ranges, empirical MiLB duration proxies, MLB annual salary distribution inputs, MLB salary calibration anchors, MLB appearance-season career length, a sourced superstar payoff tail, and draft-to-MLB sensitivity checks.

## Ready For Baseline Skeleton

- High school denominator
- HS to NCAA participation rate
- NCAA to drafted rate
- Direct high-school draft proxy
- Drafted to signed proxy
- 2025 pick-level signed/unsigned status
- 2025 pick-level slot values and actual signing bonuses where signed
- Signing bonus distribution from actual 2025 signed-player bonuses
- Draft round to MLB probability proxy
- MiLB salary ranges
- MiLB duration proxy from Chadwick Register professional playing spans
- MLB player-level annual salary distribution plus AP calibration anchors
- MLB appearance-season career length from SABR/Lahman modern mature cohorts
- Superstar career-earnings tail from Spotrac top-100 MLB career earnings
- Modern all-drafted draft-to-MLB validation for 2012-2018, with model cohort 2012-2016 rounds 1-20
- Baseball-specific NIL aggregate anchors from NCAA NIL Assist

## TODO_DATA_UPGRADE Items

| Gap | Why it matters | Workbook treatment |
|---|---|---|
| Player bio for 2025 draftees | Birth date and hometown are not in the Spotrac PDF parse. | Blank with row-level blocker metadata. |
| Mature career status for 2025 draftees | The draft class is too recent for stable highest-level and MLB-appearance tracking. | Blank with `too_recent_for_outcome_tracking`. |
| Historical signed/unsigned status for 2012-2018 draft cohorts | Needed before modern draft outcomes can replace SABR/Karcher signed-player probabilities. | Current modern table is all-drafted validation only. |
| College domestic-origin filter | Needed for stricter U.S. high-school-origin modeling. | Baseline uses NCAA counts with limitation notes. |
| Player-level baseball NIL data | NCAA NIL Assist gives aggregate baseball disclosures but not individual contracts or a direct unique-athlete denominator. | NIL probability and amount use baseball-specific proxy anchors and remain sensitivity-tested. |
| MiLB level progression | Chadwick gives professional calendar-span duration but not seasons by Rookie, Single-A, High-A, Double-A, and Triple-A. | Annual salary by level remains separate from all-level duration proxy. |
| MLB service-time career length and pitcher/position splits | Lahman gives appearance seasons, not exact service time. Pitcher and position-player career length may differ. | Current model uses empirical all-player appearance-season rows; future upgrade can split by role and service time. |
| Complete career earnings below top 100 | Spotrac top 100 anchors the elite tail but not every player above `$100M`. | Current superstar distribution is an empirical top-100 tail, not a complete `$100M+` distribution. |
| Non-NCAA pathway treatment | JUCO, NAIA, UDFAs, and other paths may affect completeness. | MVP excludes or treats as future scenario branch. |

## Rule For Future Updates

Do not silently replace a `TODO_DATA_UPGRADE` input with an unreviewed value. Add the source, document the derivation, update the source register, and only then change the workbook status.
