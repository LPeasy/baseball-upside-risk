# Source Notes

This package is deterministic once raw/manual extracts exist. For the MLB salary upgrade, `python -m baseball_upside.acquire --build-all` may make a one-time public HTTP request if no repo-local salary extract is present, then writes the parsed CSV under `data/raw/manual_extracts/`.

## NCAA probability table

Used for the high school denominator, NCAA participant count, HS-to-NCAA rate, NCAA draft-eligible count, NCAA draftees, and NCAA-to-pro draft rate. NCAA explicitly describes the rates as approximations, not exact longitudinal cohort tracking.

## NFHS participation data

Used through the NCAA/NFHS high school baseball participant anchor. The target population is players on U.S. high school baseball teams, not citizenship or birthplace.

## Baseball Cube 2025 MLB Draft summary

Used for 615 total picks, 123 high school players, 491 college players, 576 signed players, and 39 unsigned players. After the MLB Stats API direct-HS upgrade, the 615 total picks and 123 high-school players remain the 2025 cross-check anchors for the Stats API numerator. Detailed pick-level exports, slot values, and bonus fields may be unavailable or premium-locked, so pick-level rows are not fabricated.

## MLB Stats API draft window for direct-HS numerator

The opt-in command

```bash
python -m baseball_upside.acquire --acquire-mlb-stats-api-draft-window
```

fetches exactly `https://statsapi.mlb.com/api/v1/draft/{year}` for each year from 2021 through 2025, writes raw JSON under `data/raw/source_artifacts/mlb_stats_api_draft/`, and normalizes the pick rows to `data/raw/manual_extracts/mlb_stats_api_draft_source_2021_2025.csv`.

The normalizer treats `school.schoolClass` values beginning with `HS` as high-school picks and separately counts `HS SR` and `HS JR`. The model-ready table `outputs/model_ready/direct_hs_draft_rate_inputs.csv` keeps one row per draft year. The selected baseline remains 2025: `hs_picks / (HS_BASEBALL_PARTICIPANTS_2024_25 / 4)`. Low/mode/high stochastic support in the workbook comes from the 2021-2025 minimum, median, and maximum direct-HS rates.

NFHS remains the denominator source through the NCAA/NFHS high-school participant anchor. The remaining upgrade is explicit: Acquire grade-level/senior baseball participant counts from NFHS or state associations.

## Spotrac 2025 MLB Draft Tracker PDF

The repo-local source artifact is `data/raw/source_artifacts/spotrac_2025_mlb_draft_picker.pdf`. Its canonical public provenance URL is `https://www.spotrac.com/mlb/draft/_/year/2025/sort/pick`.

The one-time import command parses the main draft table through pick 615, excludes forfeit rows, and writes source-faithful CSV extracts to `data/raw/manual_extracts/spotrac_2025_mlb_draft_picks.csv` and `data/raw/manual_extracts/spotrac_2025_mlb_bonus_pool.csv`. It also populates the signing-status, slot-value, and signing-bonus manual upgrade files in `data/manual/`.

Spotrac is now the preferred pick-level identity and bonus source when the parsed CSV exists. The signing-bonus model-ready distribution uses actual signed-player bonuses by bucket from this parsed table, with p10/median/p90 mapped to low/mode/high. The previous public JSON remains a fallback identity source, but it is identity-only and has documented reconciliation issues in `data/raw/manual_extracts/spotrac_2025_mlb_draft_reconciliation_report.csv`.

## SABR/Karcher drafted-to-MLB study

Retained as the historical prior/sensitivity source for signed-player MLB appearance and 3-plus-season probabilities by draft round. The extracted rounds 1-5 source/position detail tables remain useful audit context, but source-specific Karcher rows are not mixed into the production all-source branch set. The study uses 1996-2011 drafted-and-signed players and predates the current 20-round draft structure, so production all-source rows now prefer the modern signed-cohort evidence after its gates pass.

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

Important limitation: this is all-drafted validation, not signed-player validation. The public JSON does not contain historical signed/unsigned status, so this table remains audit/sensitivity context. Production signed-player probabilities come from `drafted_to_mlb_signed_modern_validation.csv` after the separate signed-status gate passes.

## Retrosheet MLB-side role validation

The opt-in command

```bash
python -m baseball_upside.acquire --acquire-retrosheet
```

downloads only the allowlisted Retrosheet ZIP files `https://www.retrosheet.org/downloads/biodata.zip` and `https://retrosheet.org/downloads/allplayers.zip` into `data/raw/source_artifacts/retrosheet/`. The acquisition writes `data/raw/manual_extracts/retrosheet_zip_inventory.csv` with source URL, local file, ZIP member inventory, file sizes, checksums, and HTTP metadata when downloaded.

The normalizer extracts `biofile0.csv` and `allplayers.csv` to `data/raw/manual_extracts/retrosheet_biofile0.csv` and `data/raw/manual_extracts/retrosheet_allplayers.csv`. It does not crawl Retrosheet `/boxesetc/` or `/gamelogs/` paths.

The model-ready output `outputs/model_ready/retrosheet_mlb_career_role_validation_2012_2016.csv` joins mature 2012-2016 rounds 1-20 draft outcomes through Chadwick Register `key_bbref -> key_retro`, then aggregates Retrosheet team-season games into pitcher, catcher, infield, outfield, DH/pinch-role, dominant-role, and two-way indicators. It also cross-checks Retrosheet career games against the Lahman-derived career-games field.

Retrosheet is MLB-only for this package. It validates MLB appearances, role splits, and bio fields; it is not a source for draft signing status, MiLB service days, exact MLB service time, salary, or NIL. Retrosheet rows carry the required attribution in metadata: the data were obtained free of charge from and are copyrighted by Retrosheet.

## Historical 2012-2025 draft signing-status acquisition gate

The build now writes `outputs/model_ready/historical_draft_signing_status_2012_2025.csv`, `outputs/model_ready/signing_probability_modern_by_source_round.csv`, `outputs/model_ready/drafted_to_mlb_signed_modern_validation.csv`, and `data/raw/manual_extracts/historical_draft_signing_status_2012_2025_validity_report.csv`. This table family is the explicit gate for production signed-player modern evidence. When it passes, `drafted_to_mlb_probability.csv` uses modern all-source signed-cohort rows, `signing_probability_by_source_round.csv` uses modern public current 20-round signing calibration, and SABR/Karcher is written separately as prior/sensitivity output.

Preferred public path: run the Baseball-Reference cache command and let it resume from existing artifacts. The normalizer uses `draft_year + overall_pick` first and carries `signed_flag`, `signing_bonus`, and source-conflict notes when present. A licensed The Baseball Cube Amateur Baseball Draft Register extract remains the cleanest later fallback at `data/raw/manual_extracts/tbc_amateur_draft_register_2012_2025.csv` or one of the documented `data/raw/source_artifacts/tbc_*draft_register*.csv` paths.

Public acquisition command:

```bash
python -m baseball_upside.acquire --acquire-draft-signing-status --source bref --start-year 2012 --end-year 2025 --bref-sleep-seconds 8 --bref-jitter-seconds 2
```

This writes raw HTML, per-round parsed CSVs, a combined CSV, and an acquisition-status CSV under `data/raw/source_artifacts/baseball_reference_draft_2012_2025/` and normalizes the public `Signed` and `Bonus` columns. It is opt-in and paced because Baseball-Reference can rate-limit aggressive requests.

Targeted public fallback command for BRef `Signed=Unk` rows:

```bash
python -m baseball_upside.acquire --acquire-tbc-public-draft-signing-gaps
```

This writes public TBC draft-round HTML, parsed round CSVs, and `data/raw/source_artifacts/tbc_public_draft_round_2012_2025/tbc_public_draft_signing_status_2012_2025.csv`. The current cache resolves nine BRef unknown rows. Another public fallback is a Perfect Game signing extract at `data/raw/manual_extracts/perfect_game_draft_signings_2012_2025.csv` after public browser/ASP.NET extraction.

Acceptance gates are explicit: at least `99%` signed-status coverage for all 2012-2025 draft rows, `100%` coverage for the 2012-2016 rounds 1-20 model cohort, no duplicate `draft_year + overall_pick` keys, reported source conflicts, and valid signed-conditioned branch sums. The current repo-local public acquisition passes these gates; SABR/Karcher prior rows are retained in `drafted_to_mlb_probability_sabr_karcher_prior.csv` and `signing_probability_sabr_karcher_prior.csv`.

## MLB minor league CBA ranges

Used for first-contract annual salary ranges by minor league level. These ranges define annual pay, not time spent in the minors.

## Chadwick Register MiLB duration proxy

The project now downloads the public Chadwick Register people files to `data/raw/source_artifacts/chadwick_register_people/` and matches the 2012-2016 model draft cohort to professional playing-year spans. For MLB players, the MiLB duration proxy is professional calendar years before first MLB year plus professional calendar years after final MLB year. For players with no Lahman MLB appearance, the proxy is total professional calendar years.

This replaces the prior MiLB duration scenario rows with empirical p10/median/p90 rows by terminal state. Current validity checks pass: 3,100 model-cohort rows, 87.97% unique match coverage, 2.19% ambiguous-register matches excluded, 1,863 MiLB-only matched players, minimum terminal-state count of 52, and 1.61% right-censoring for MiLB-only players.

Limitations: this is a calendar-year proxy, not exact level-by-level MiLB service time. It does not identify whether a player was at Rookie, Single-A, High-A, Double-A, or Triple-A in each season, and it does not estimate partial-season payroll days.

## MiLB level-progression acquisition

The build now writes `outputs/model_ready/milb_level_progression_2012_2016.csv`, `data/raw/manual_extracts/milb_level_progression_validity_report.csv`, `data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016.csv`, and `data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016_status.csv`.

The committed MLB Stats API cache covers 2,465 MLBAM-addressable 2012-2016 model-cohort players. Current acquisition status has 2,465 completed players, 0 failed players, 19,676 raw API-derived player-level stat rows, and 16,382 normalized model-ready level-season rows.

Preferred licensed cross-check path: place a licensed The Baseball Cube Minor League Stats History extract at `data/raw/manual_extracts/tbc_minor_league_stats_history_2012_2016.csv` or one of the documented `data/raw/source_artifacts/tbc_*minor_league_stats*.csv` paths. The normalizer expects player-season-level stats with some combination of `year`, `team`, `league`, `level`, `mlb-org`, `tbc-player-id`, `mlbamid`, player name, and games.

The opt-in MLB Stats API cache command is:

```bash
python -m baseball_upside.acquire --acquire-mlb-stats-api-milb --mlb-stats-api-max-players 25
```

Remove the player cap for a full run after a smoke test. The command is resumable, writes per-player acquisition status, retries transient API failures, and supports chunk controls with `--mlb-stats-api-start-index`, `--mlb-stats-api-max-players`, and `--mlb-stats-api-workers`. It uses Chadwick Register name/MLBAM matches and public minor-league sport IDs (`11=AAA`, `12=AA`, `13=High-A`, `14=Single-A`, `16=Rookie`) from the MLB Stats API sports endpoint.

Fallback B remains a public Baseball-Reference Register or public TBC player-page scrape saved as a normalized source extract. The build does not bypass access controls or paywalls.

The model rule is enforced in validation: rows are game-weighted player-season level fractions, levels must map to known MiLB categories, player-season fractions must sum to `<=1.0`, and the output is labeled as a `level-season proxy`, not exact payroll service time. The current validity report passes all checks. The existing Chadwick calendar-year proxy remains the active MiLB duration input until model impact is reviewed.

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

## Salary escalation acquisition

The opt-in command

```bash
python -m baseball_upside.acquire --acquire-salary-escalation
```

downloads and caches the lean source set used for future MLB salary escalation assumptions. It stores the CRAN Lahman package tarball, extracts `Salaries.RData` into a repo-local artifact, downloads Spotrac minimum-salary and CBA/tax-history pages, and downloads the MLBPA 2022-2026 Basic Agreement PDF. The build then writes:

- `data/raw/manual_extracts/lahman_mlb_salaries_1985_2016.csv`
- `data/raw/manual_extracts/mlb_team_payroll_by_year_1985_2016_2026.csv`
- `data/raw/manual_extracts/mlb_salary_distribution_by_year_1985_2016_2026.csv`
- `data/raw/manual_extracts/mlb_minimum_salary_by_year.csv`
- `data/raw/manual_extracts/mlb_cbt_thresholds_by_year.csv`
- `data/raw/manual_extracts/mlb_salary_escalation_validity_report.csv`

The model-ready output is `outputs/model_ready/salary_escalation_inputs.csv`. The v1 projection is a nominal annual escalation scenario: low is the 2022-2026 CBT threshold CAGR, mode is AP's current-year average-salary growth, and high is AP's reported current-CBA average annual salary growth. The current acquired values are approximately `1.49% / 3.40% / 5.60%`.

League revenue is documented as deferred context, not a core model input. Public revenue history is article/report based rather than a clean reusable table, so validation blocks revenue-labeled rows from being used as core salary escalation inputs.

## College Sports Commission / NIL Go aggregate NIL data

Used only as all-sport NIL context. Baseball-specific NIL data are not available in the local plan, so NIL remains optional, low-confidence, and sensitivity-tested.

## NCAA NIL Assist baseball-filtered dashboard

NCAA NIL Assist is now the preferred public baseball-specific NIL source. The dashboard was manually filtered to `Sport = Baseball` for `Jan. 1, 2025 - Jul. 31, 2025` and saved in `data/manual/nil_baseball_specific_anchors.csv`.

Captured baseball anchors: 12,082 disclosed deals, $1,067 average disclosure value, $40 median disclosure value, $4,140 average total athlete earnings, $246 median total athlete earnings, and disclosure-count buckets from `$0-$100` through `$10,000+`.

The dashboard is still a proxy for this model. It is self-reported disclosure data, can change over time, uses anonymity thresholds, and does not directly publish a unique count of baseball athletes with NIL earnings. The model derives an estimated NIL-earning probability from aggregate values and labels it `Tier 4` / `derived_proxy`.

## Opendorse baseball NIL anchors

Opendorse NIL at 3 supplies a top-end baseball anchor: NCAA Division I Baseball Top 25 earners at $47,710 expected annual NIL compensation. It also reports Baseball at 4.1% of competitive collective budget allocation. These are useful tail/proxy anchors but not a full public player-level distribution.

## Player-level baseball NIL acquisition gate

The build now writes `outputs/model_ready/nil_baseball_player_level_research_register.csv` and `data/raw/manual_extracts/nil_baseball_player_level_research_register.csv`.

Preferred source path: place a licensed or data-use player-level baseball NIL export at `data/raw/manual_extracts/baseball_nil_player_level_contracts.csv`. The required modeling shape is de-identified: anonymous athlete ID, sport, position, date, amount, duration, and deal type. The pipeline does not attempt to de-anonymize contracts.

Fallback A is On3 NIL Deal Tracker incidence research paired with NCAA NIL Assist baseball aggregate values. On3 public deal pages can support observed-deal incidence, but financial terms are generally private and must not be treated as actual contract values.

Fallback B is public-records requests to public universities for redacted or de-identified baseball NIL disclosure summaries. If individual values are withheld, only sport-level counts and amounts should be used.

Validation blocks mislabeled NIL actuals: actual contract amounts are model-eligible only from acquired licensed, FOIA-released, or explicitly public records. Otherwise NIL stays `Tier 4 derived_proxy`, optional, and sensitivity-only.

## 2025 draftee bio/current-status acquisition gate

The build now writes `outputs/model_ready/draft_pick_bio_status_2025.csv` and `data/raw/manual_extracts/draft_pick_bio_status_2025.csv`.

Preferred source path: place a 2025 TBC Draft Register extract at `data/raw/manual_extracts/tbc_draft_register_2025.csv` or `data/raw/manual_extracts/tbc_amateur_draft_register_2025.csv`. The build can fill `birth_date`, `hometown`, `height`, `weight`, `bats`, `throws`, `highest_level_reached`, `mlb_appearance_flag`, `tbc_player_id`, and `mlbam_id` when sourced.

Fallback A is a public TBC 2025 draft-page scrape saved to the same normalized extract shape. Fallback B is an MLB Stats API people cache plus Perfect Game or Baseball-Reference Register pages for missing amateur bios.

These fields are identity/current-status enrichment only. `too_recent_for_outcome_tracking` remains true for every 2025 draftee, and current 2025 status is not used as mature terminal-outcome evidence.
