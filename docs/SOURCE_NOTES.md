# Source Notes

This package is deterministic once raw/manual extracts exist. For the MLB salary upgrade, `python -m baseball_upside.acquire --build-all` may make a one-time public HTTP request if no repo-local salary extract is present, then writes the parsed CSV under `data/raw/manual_extracts/`.

## NCAA probability table

Used for the high school denominator, NCAA participant count, HS-to-NCAA rate, NCAA draft-eligible count, NCAA draftees, and NCAA-to-pro draft rate. NCAA explicitly describes the rates as approximations, not exact longitudinal cohort tracking.

## NFHS participation data

Used through the NCAA/NFHS high school baseball participant anchor. The target population is players on U.S. high school baseball teams, not citizenship or birthplace.

## Baseball Cube 2025 MLB Draft summary

Used for 615 total picks, 123 high school players, 491 college players, 576 signed players, and 39 unsigned players. Detailed pick-level exports, slot values, and bonus fields may be unavailable or premium-locked, so pick-level rows are not fabricated.

## Spotrac 2025 MLB Draft Tracker PDF

The repo-local source artifact is `data/raw/source_artifacts/spotrac_2025_mlb_draft_picker.pdf`. Its canonical public provenance URL is `https://www.spotrac.com/mlb/draft/_/year/2025/sort/pick`.

The one-time import command parses the main draft table through pick 615, excludes forfeit rows, and writes source-faithful CSV extracts to `data/raw/manual_extracts/spotrac_2025_mlb_draft_picks.csv` and `data/raw/manual_extracts/spotrac_2025_mlb_bonus_pool.csv`. It also populates the signing-status, slot-value, and signing-bonus manual upgrade files in `data/manual/`.

Spotrac is now the preferred pick-level identity and bonus source when the parsed CSV exists. The signing-bonus model-ready distribution uses actual signed-player bonuses by bucket from this parsed table, with p10/median/p90 mapped to low/mode/high. The previous public JSON remains a fallback identity source, but it is identity-only and has documented reconciliation issues in `data/raw/manual_extracts/spotrac_2025_mlb_draft_reconciliation_report.csv`.

## SABR/Karcher drafted-to-MLB study

Used as the historical prior for signed-player MLB appearance and 3-plus-season probabilities by draft round. The extracted rounds 1-5 source/position detail tables are also used for source/position-specific early-round outcome rows. The study uses 1996-2011 drafted-and-signed players and predates the current 20-round draft structure, so modern validation remains a priority.

## Public 2025 MLB Draft JSON pointer

The raw package included a public GitHub raw URL and downloader. The downloaded JSON contains 615 draft pick identity records with round, pick, player, team, position, and drafted-from text. It does not contain signed flags, signing bonuses, slot values, birth dates, hometowns, highest level reached, or MLB appearance flags.

When the Spotrac parsed table exists, the build uses Spotrac for pick identity because it has unique pick values from 1 through 615 and supplies signing/bonus data. The JSON is still useful as a fallback and round-label helper, but its identity differences are documented rather than silently merged.

## Pick-level upgrade files

The package now supports manual/public upgrade files in `data/manual/` for signing status, slot values, signing bonuses, player bio, and career status. These files are left-joined by `draft_year + overall_pick`; if `overall_pick` is absent, the fallback key is normalized `player_name + draft_team + school_or_team`.

Signing status and bonus values must be pick-specific. The Baseball Cube aggregate `576 signed / 615 picks` remains valid for model probabilities, but it is not copied into individual `signed_flag` rows.

Unsigned pick rows keep `signing_bonus` blank with `signing_bonus:not_applicable_unsigned`. Bio and mature career-status fields remain blank until separate player-level sources are acquired.

Career status for 2025 draftees is generally immature. `highest_level_reached` and `mlb_appearance_flag` should stay blank with `too_recent_for_outcome_tracking` unless a real player-level career-status source is provided.

## Modern draft-to-MLB validation

The project now downloads public 2012-2018 MLB Draft JSON files from the same CollegeBaseballStatsPackage source pattern used for the 2025 identity file. These files are saved under `data/raw/source_artifacts/modern_draft_json_2012_2018/`.

The validation pipeline matches player names to SABR/Lahman `People.csv` and `Appearances.csv` records through the 2025 Lahman release. It writes `data/raw/manual_extracts/modern_draft_lahman_mlb_outcomes_2012_2018.csv` and a model-ready summary at `outputs/model_ready/drafted_to_mlb_modern_validation.csv`.

Validity checks pass for row count, matching ambiguity, first-round MLB rate, and round-gradient sanity. Current validity anchors: 8,531 total draft rows, 3,100 model-cohort rows for 2012-2016 rounds 1-20, 0.13% ambiguous name matches, 76.7% first-round all-drafted MLB appearance rate, and 0.964 rank correlation for the rounds 1-10 MLB appearance gradient.

Important blocker: this is all-drafted validation, not signed-player validation. The public JSON does not contain historical signed/unsigned status, so these rows do not replace the SABR/Karcher signed-player probabilities. They are used to test whether the historical prior is directionally plausible and to support workbook sensitivity checks.

## MLB minor league CBA ranges

Used for first-contract annual salary ranges by minor league level. These ranges define annual pay, not time spent in the minors.

## Chadwick Register MiLB duration proxy

The project now downloads the public Chadwick Register people files to `data/raw/source_artifacts/chadwick_register_people/` and matches the 2012-2016 model draft cohort to professional playing-year spans. For MLB players, the MiLB duration proxy is professional calendar years before first MLB year plus professional calendar years after final MLB year. For players with no Lahman MLB appearance, the proxy is total professional calendar years.

This replaces the prior MiLB duration scenario rows with empirical p10/median/p90 rows by terminal state. Current validity checks pass: 3,100 model-cohort rows, 87.97% unique match coverage, 2.19% ambiguous-register matches excluded, 1,863 MiLB-only matched players, minimum terminal-state count of 52, and 1.61% right-censoring for MiLB-only players.

Limitations: this is a calendar-year proxy, not exact level-by-level MiLB service time. It does not identify whether a player was at Rookie, Single-A, High-A, Double-A, or Triple-A in each season, and it does not estimate partial-season payroll days.

## Lahman salary table

Used as a schema and historical-shape reference only. The package does not treat Lahman as current 2026 salary data.

## SABR/Lahman appearances and people tables

The project now uses the official SABR/Lahman CSV release for empirical MLB career length. SABR describes the release as covering complete batting and pitching statistics from 1871 to 2025. The build stores repo-local copies of `Appearances.csv` and `People.csv` in `data/raw/source_artifacts/`.

The model-ready career-length rows are derived from modern mature MLB debut cohorts, 1985-2005. That window gives about 20 years of observation through the 2025 Lahman release and keeps right-censoring low. The broader 1985-2015 player-level extract is retained for audit, but the model parameters use 1985-2005.

Validation checks are saved in `data/raw/manual_extracts/lahman_mlb_career_length_validity_report.csv`. Current checks pass: 3,817 model-cohort players, 0.05% possible active/right-censored share, and a 6.3 percentage-point maximum bucket-share shift between 1985-1995 and 1996-2005 debut cohorts.

Limitations: Lahman appearance seasons are not exact MLB service time. A player with one MLB appearance season may have only days or weeks of paid service, so the cup-of-coffee row uses career games divided by 162 as a game-equivalent season proxy. Pitchers and position players are both included; pitcher-specific career length remains a possible future refinement.

## Spotrac MLB career earnings ranking

Spotrac's public `MLB Career Earnings` ranking is now used as the primary empirical source for the superstar-tail payoff distribution. The build parses the public top-100 table and saves it to `data/raw/manual_extracts/spotrac_mlb_career_earnings_top100.csv`.

The model uses the top-100 distribution as a top-tail payoff calibration, not as a complete distribution of every player above `$100M`. Current parsed values show all 100 ranked players above the model's `$100M` superstar threshold, but the table does not identify lower-tail `$100M-$146M` earners outside the top 100.

## Baseball-Reference career salary leaders

Baseball-Reference's public career salary leaders table is saved as `data/raw/manual_extracts/baseball_reference_mlb_career_salary_top100.csv` and used only as a cross-check. It is not expected to match Spotrac exactly because salary and earnings definitions differ. The validity report checks source overlap, rank correlation, and median absolute percentage difference rather than requiring exact equality.

## AP player-level 2026 MLB salary list

The preferred player-level salary source is the AP salary list hosted by theScore at `https://www.thescore.com/news/3518598`. During acquisition, that page was accessible but exposed only 424 parsed player rows in the article HTML, despite its own text describing a 942-player list.

The complete public AP agate mirror at `https://www.nola.com/ap/sports/agate/2026-major-league-baseball-salaries/article_26a58127-6ee8-591e-8ee8-69b389a1cff6.html` parsed to 942 rows, 30 teams, and exact AP threshold counts. The build saves the complete extract as `data/raw/manual_extracts/ap_2026_mlb_player_salaries_nola.csv` and records source attempts in `outputs/logs/mlb_salary_source_access_report.csv`.

The list covers opening-day roster and injured-list players. It is suitable for current annual MLB salary distribution modeling, but not for career earnings by draft pick or by player origin.

## AP/Washington Post 2026 MLB salary anchors

Used as calibration anchors for the player-level salary extract: mean, median, minimum, threshold counts, top salary, and top-50 concentration. If the player-level extract is unavailable, these anchors remain the fallback proxy.

## College Sports Commission / NIL Go aggregate NIL data

Used only as all-sport NIL context. Baseball-specific NIL data are not available in the local plan, so NIL remains optional, low-confidence, and sensitivity-tested.

## NCAA NIL Assist baseball-filtered dashboard

NCAA NIL Assist is now the preferred public baseball-specific NIL source. The dashboard was manually filtered to `Sport = Baseball` for `Jan. 1, 2025 - Jul. 31, 2025` and saved in `data/manual/nil_baseball_specific_anchors.csv`.

Captured baseball anchors: 12,082 disclosed deals, $1,067 average disclosure value, $40 median disclosure value, $4,140 average total athlete earnings, $246 median total athlete earnings, and disclosure-count buckets from `$0-$100` through `$10,000+`.

The dashboard is still a proxy for this model. It is self-reported disclosure data, can change over time, uses anonymity thresholds, and does not directly publish a unique count of baseball athletes with NIL earnings. The model derives an estimated NIL-earning probability from aggregate values and labels it `Tier 4` / `derived_proxy`.

## Opendorse baseball NIL anchors

Opendorse NIL at 3 supplies a top-end baseball anchor: NCAA Division I Baseball Top 25 earners at $47,710 expected annual NIL compensation. It also reports Baseball at 4.1% of competitive collective budget allocation. These are useful tail/proxy anchors but not a full public player-level distribution.
