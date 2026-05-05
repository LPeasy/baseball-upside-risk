## Data Acquisition Plan ~ Pro Baseball Upside Model

### Objective

Build a defensible empirical dataset for an @RISK + PrecisionTree model estimating the **gross baseball-related upside payoff for a U.S. high school baseball player**.

The current package is enough for the workbook skeleton. The acquisition effort should now upgrade weak assumptions into sourced empirical distributions.

---

# 1. Data acquisition goals

## Primary goal

Create a clean model-ready dataset that supports this pathway:

```text
U.S. high school baseball player
→ college / no college / direct draft
→ drafted / not drafted
→ signed / unsigned
→ minor league only / MLB appearance / regular MLB career / superstar
→ gross baseball earnings
```

## Required final datasets

| Dataset                                   | Purpose                     | Target quality |
| ----------------------------------------- | --------------------------- | -------------: |
| High school baseball denominator          | Starting population         |           High |
| HS → NCAA participation estimate          | College pathway probability |           High |
| Direct HS draft rate                      | Direct-to-pro branch        |    Medium-high |
| NCAA / college draft rate                 | College-to-draft branch     |           High |
| Draft source distribution                 | HS vs NCAA vs other         |           High |
| Signing probability by source/round       | Drafted → signed branch     |    Medium-high |
| Signing bonus distribution                | First major payout          |    Medium-high |
| Drafted → MLB probability by round/source | Pro success branch          |    Medium-high |
| Minor league salary and duration          | MiLB-only payoff            |         Medium |
| MLB salary distribution                   | MLB payoff                  |           High |
| MLB career length distribution            | Career payoff duration      |         Medium |
| Superstar-tail distribution               | Top-tail payoff             |    Medium-high |
| NIL distribution                          | College side payoff         |     Low-medium |

---

# 2. Core data sources already identified

The strongest denominator source is NCAA’s current probability table, which reports **472,598 boys high school baseball participants**, **41,580 NCAA baseball participants**, and an **8.8% high-school-to-NCAA baseball rate** for 2024–25. NCAA also reports **9,240 draft-eligible NCAA baseball players**, **615 MLB draft picks**, **452 NCAA draftees**, and a **4.9% NCAA-to-major-pro draft rate**. NCAA explicitly warns these are approximations, not exact cohort accounting. ([NCAA.org][1])

NFHS independently confirms that baseball was among the top boys high school sports in 2024–25, with **472,598 baseball participants**. ([NFHS][2])

The Baseball Cube’s 2025 MLB Draft page reports **615 picks**, **123 high school players**, **491 college players**, **576 signed**, and **39 unsigned**, which is directly useful for current-year draft source mix and signing rate. It also shows that some detailed values, including slot value and bonus fields, are premium-locked. ([thebaseballcube.com][3])

SABR’s Karcher study is the best ready-made source for **drafted-and-signed → MLB** probabilities by draft round and source. It covers drafted and signed players through the 20th round from 1996–2011 and defines MLB success as at least one MLB appearance or at-bat before August 1, 2016. ([Society for American Baseball Research][4])

For MiLB salary, MLB’s CBA summary gives first-contract salary ranges by level: Rookie **$20k–$29k**, Single-A **$26k–$33k**, High-A **$27k–$34k**, Double-A **$30k–$37k**, and Triple-A **$36k–$42k**. ([MLB.com][5])

For MLB salaries, Lahman provides a player salary table with `yearID`, `teamID`, `lgID`, `playerID`, and `salary`, but its salary coverage has no real coverage until 1985 and currently shows salary years through 2016 in the R package documentation. ([Cdalzell][6]) Current salary anchors should therefore use newer AP salary summaries, which report 2026 Opening Day average salary of **$5.34 million**, median salary of **$1.4 million**, 519 players at $1M+, 168 at $10M+, 74 at $20M+, and 19 at $30M+. ([The Washington Post][7])

For NIL, the College Sports Commission / NIL Go data are usable only as a proxy. Their March 2026 report says **21,025 cleared deals worth $166.50 million** had been cleared as of February 28, 2026, but this is all-sport Division I activity, not baseball-specific. ([NIL Newsstand][8])

---

# 3. Workstreams

## Workstream A ~ Denominator and transition probabilities

**Goal:** Build the defensible probability backbone.

### Acquire

| Field                      | Source                              | Method                       |
| -------------------------- | ----------------------------------- | ---------------------------- |
| HS baseball participants   | NCAA / NFHS                         | Manual source table          |
| NCAA baseball participants | NCAA                                | Manual source table          |
| HS → NCAA rate             | NCAA                                | Use published value          |
| NCAA draft eligible        | NCAA                                | Use published value          |
| NCAA draftees              | NCAA / MLB Draft Tracker            | Use published value          |
| Direct HS draftees         | Baseball Cube / MLB Draft Tracker   | Use current draft source mix |
| Signed / unsigned          | Baseball Cube / MLB signing tracker | Use 2025 draft summary       |

### Blockers

* NCAA’s HS-to-NCAA rate is an approximation, not a longitudinal cohort.
* The Baseball Cube has useful summary data, but detailed pick-level exports may require premium access.
* “American high schooler” is cleaner as **U.S. high school team participant**, not citizenship or birthplace.

### Success metrics

* Every branch probability has a source, year, and uncertainty rating.
* Branches at each node sum to 1.000.
* The model can reproduce published NCAA rates: 8.8% HS → NCAA and 4.9% NCAA → drafted.
* Direct HS draft probability is documented as a cohort approximation, not a claimed exact lifetime probability.

---

## Workstream B ~ Draft pick-level dataset

**Goal:** Create a model-ready draft dataset by pick.

### Target schema

```text
draft_year
round
overall_pick
player_name
draft_team
source_type
school_or_team
state_or_country
position
pitcher_flag
signed_flag
slot_value
signing_bonus
birth_date
hometown
highest_level_reached
mlb_appearance_flag
```

### Sources

Primary:

* MLB Draft Tracker.
* MLB Draft signing and bonus tracker.
* Baseball Cube draft pages.

Secondary:

* Baseball America / team signing trackers if free.
* Public team press releases.
* MLB Pipeline articles.

### Blockers

* Full signing bonus data are not always free for all picks.
* MLB’s public signing tracker may emphasize early picks and higher-profile bonuses.
* The Baseball Cube exposes summary data and first-round data but locks some bonus fields.

### Success metrics

Minimum acceptable:

* 2025 pick-level dataset with round, pick, player, source type, school, signed flag.
* At least **90% of picks classified** by source type.
* At least **90% of picks classified** signed vs unsigned.
* Signing bonuses available for first 2–3 rounds or enough to build a bonus-by-round distribution.

Preferred:

* Bonus data for at least **80% of signed players**.
* Source type separated into HS, NCAA D1, NCAA D2, NCAA D3, NAIA, JUCO, other college.
* Position split into pitcher vs position player.

---

## Workstream C ~ Signing bonus distribution

**Goal:** Replace rough slot-value assumptions with a usable empirical or semi-empirical signing bonus distribution.

### Acquisition strategy

1. Use MLB slot values as the deterministic baseline.
2. Use actual signing bonuses where available.
3. Calculate `bonus_to_slot_ratio = actual_bonus / slot_value`.
4. Estimate bonus distributions by pick bucket:

   * Pick 1–10
   * Pick 11–30
   * Round 2
   * Rounds 3–5
   * Rounds 6–10
   * Rounds 11–20

### Blockers

* Slot values only apply to the first 10 rounds.
* Later-round bonuses can be lumpy because teams use pool savings to sign high-risk high school players.
* Actual bonuses may be missing or paywalled.

### Success metrics

* Separate distribution for **actual bonus where available** and **slot-value proxy where not available**.
* All signing bonus inputs tagged as `actual`, `slot_proxy`, or `assumption`.
* No missing terminal payoff for any drafted-and-signed branch.

---

## Workstream D ~ Drafted-to-MLB outcome probabilities

**Goal:** Convert draft status into probability of MLB appearance and sustained MLB career.

### Baseline source

Use SABR/Karcher for historical round-based transition probabilities. It provides signed-player probabilities for:

* MLB appearance.
* More than three MLB seasons.
* Round buckets.
* HS / college and pitcher / position player detail for early rounds. ([Society for American Baseball Research][4])

### Optional upgrade

Build a modern validation set using draft cohorts from 2012–2018:

* Drafted players.
* Signed players.
* Highest level reached.
* MLB debut flag.
* MLB seasons.

### Blockers

* Recent draft cohorts need enough time to mature.
* The current 20-round draft is shorter than historical 40-round drafts, so historical probabilities need careful interpretation.
* “Reached MLB” is not the same as “earned meaningful MLB salary.”

### Success metrics

* At least one sourced probability for each draft bucket.
* Separate terminal states:

  * MiLB only.
  * MLB cup of coffee.
  * MLB 1–3 seasons.
  * MLB 3+ seasons.
  * Superstar.
* Historical probabilities clearly labeled as historical empirical priors.

---

## Workstream E ~ Minor league payoffs

**Goal:** Estimate gross MiLB earnings for players who sign but never make MLB or spend time in MiLB before MLB.

### Required fields

```text
level
annual_salary_low
annual_salary_mode
annual_salary_high
years_at_level_low
years_at_level_mode
years_at_level_high
```

### Sources

* MLB CBA salary ranges by level.
* Baseball Cube / FanGraphs / MiLB career data for level progression if accessible.
* If career duration data cannot be acquired quickly, use scenario assumptions by terminal state.

### Blockers

* Minor league career duration by player is harder than salary ranges.
* Minor league compensation has changed substantially, so older MiLB earnings data may not match current CBA conditions.

### Success metrics

* Every MiLB terminal state has an earnings distribution.
* CBA salary ranges are used for annual salary.
* Career duration is either empirical or explicitly marked as a scenario assumption.

---

## Workstream F ~ MLB salary and career payoff

**Goal:** Build an empirical MLB payoff distribution.

### Minimum approach

Use AP 2026 salary anchors for current annual MLB salary distribution:

* Mean.
* Median.
* Minimum.
* $1M+, $10M+, $20M+, $30M+ counts.
* Top 50 concentration. ([The Washington Post][7])

Use Lahman for historical player-level salary distribution through 2016, then inflate or ratio-adjust to current MLB salary anchors. Lahman has the correct schema for player-year salary modeling but does not provide current salary coverage through 2026. ([Cdalzell][6])

### Preferred approach

Acquire a current player-level salary dataset from:

* Spotrac, if accessible and allowed.
* Cot’s Contracts, if accessible and usable.
* USA Today salary database, if available.
* Kaggle only as a fallback and only if provenance is clear.

### Blockers

* Current player-level salary data may be paywalled or terms-restricted.
* Lahman salary data are historical and not current.
* MLB salaries are right-skewed; mean alone is not enough.

### Success metrics

Minimum:

* Model has a plausible annual MLB salary distribution calibrated to AP mean, median, and threshold counts.

Preferred:

* Model has player-level salary data with at least 900 current roster / IL records.
* Simulated salary distribution reproduces AP anchors within:

  * Mean ±10%.
  * Median ±10%.
  * $10M+ count ±15%.
  * $30M+ count ±20%.

---

## Workstream G ~ Career length and superstar-tail

**Goal:** Convert annual MLB salary into career earnings.

### Required distributions

| Terminal state     | Career length treatment                  |
| ------------------ | ---------------------------------------- |
| Cup of coffee      | 0.1–1 MLB season equivalent              |
| Short MLB career   | 1–3 seasons                              |
| Regular MLB career | 3–8 seasons                              |
| Long career        | 8–15 seasons                             |
| Superstar          | 10–20 seasons plus top-tail salary draws |

### Blockers

* Career length differs heavily by pitchers vs position players.
* A player can have MLB appearances but little service time.
* Superstar outcomes are better modeled as a separate top-tail state than as random draws from the whole salary distribution.

### Success metrics

* Each MLB terminal state has a career-length distribution.
* Superstar definition is explicit:

  * Top 1% career earnings, or
  * Top 5% annual salary, or
  * $100M+ career earnings.
* The model reports EV contribution by terminal state, showing how much the superstar tail drives the expected value.

---

## Workstream H ~ NIL side payoff

**Goal:** Add college NIL as a low-confidence side payoff without letting it dominate the model.

### Recommended treatment

Treat NIL as a scenario/stochastic side module:

```text
P(NIL deal | college baseball player)
× NIL amount given deal
× years receiving NIL
```

Use wide ranges and explicitly label as weak proxy. The College Sports Commission data show substantial aggregate deal flow but are all-sport Division I data, not baseball-specific. ([NIL Newsstand][8])

### Blockers

* Baseball-specific NIL data are sparse.
* Public NIL valuations are often promotional estimates, not verified payments.
* Post-House settlement rules have changed the NIL landscape.

### Success metrics

* NIL is included but flagged as `LOW_CONFIDENCE`.
* NIL sensitivity is shown separately.
* Model can run with NIL turned off, low, central, and high.

---

# 4. Data quality tiers

Use this classification in the `Data` and `Model Card` tabs.

| Tier   | Definition                                     | Model treatment                      |
| ------ | ---------------------------------------------- | ------------------------------------ |
| Tier 1 | Official/public empirical data                 | Deterministic or narrow stochastic   |
| Tier 2 | Credible empirical study or reputable database | Stochastic distribution              |
| Tier 3 | Proxy data with known limitations              | Wide stochastic or scenario          |
| Tier 4 | Explicit model assumption                      | Scenario only                        |
| Tier 5 | Missing / unsupported                          | Do not use in final unless disclosed |

Current likely tiering:

| Input                           |                                                                  Tier |
| ------------------------------- | --------------------------------------------------------------------: |
| HS baseball participants        |                                                                     1 |
| NCAA baseball participants      |                                                                     1 |
| HS → NCAA rate                  |                                             1 / 2 because approximate |
| NCAA → drafted rate             |                                             1 / 2 because approximate |
| Draft source mix                |                                                                     2 |
| Signed / unsigned               |                                                                     2 |
| Signing bonus by top picks      |                                                                     2 |
| Full signing bonus distribution |                                       3 unless complete data acquired |
| Drafted → MLB probability       |                                                                     2 |
| MiLB salary ranges              |                                                                     1 |
| MiLB career duration            |                                                                 3 / 4 |
| MLB annual salary distribution  | 2 if Lahman/AP calibrated, 1 if current player-level dataset acquired |
| MLB career length               |                                                                 2 / 3 |
| NIL distribution                |                                                                 3 / 4 |

---

# 5. Major blockers

## Blocker 1 ~ Cohort mismatch

The model mixes annual participation counts, draft-year counts, and career earnings. NCAA itself warns that its high-school-to-NCAA and NCAA-to-pro estimates are approximations because they are based on roster stocks and turnover assumptions. ([NCAA.org][1])

**Mitigation:** State clearly that the model is a cohort-style approximation using annual participation and draft data.

## Blocker 2 ~ Full draft bonus data

Slot values are available; actual bonuses may be incomplete or paywalled.

**Mitigation:** Use actual bonuses where available and slot values / bonus-to-slot ratios elsewhere.

## Blocker 3 ~ Minor league career duration

Salary ranges are available, but years spent at each level are not yet clean.

**Mitigation:** Use terminal-state scenarios first; upgrade if player-level MiLB career data are acquired.

## Blocker 4 ~ Current MLB salary distribution

Lahman salary data are historical, not current. Current AP salary summaries give excellent anchors but not a full player-level distribution.

**Mitigation:** Use Lahman for shape, AP for calibration, and pursue current player-level salary data as the preferred upgrade.

## Blocker 5 ~ NIL

NIL data are not baseball-specific enough for a clean empirical distribution.

**Mitigation:** Treat NIL as optional and sensitivity-tested.

## Blocker 6 ~ “American high schooler” definition

Nationality is not consistently reported across college rosters.

**Mitigation:** Define the target population as **players on U.S. high school baseball teams**, not U.S. citizens or U.S.-born players.

---

# 6. Success metrics for the whole effort

## Minimum viable final dataset

The model is ready for workbook construction when:

1. Every event-tree branch has a numeric probability.
2. Every probability has a source, proxy, or assumption flag.
3. Every terminal state has a payoff formula.
4. Salary and bonus values are inflation-year labeled.
5. The tree can calculate:

   * Mean expected payoff.
   * Median payoff.
   * 90th / 95th / 99th / 99.9th percentile.
   * Probability of earning more than $100k, $1M, $10M, $100M.
   * EV contribution by terminal state.
6. Weak areas are explicitly identified in the Model Card.

## Strong final dataset

The model becomes substantially stronger when:

1. Pick-level 2025 MLB draft dataset is complete.
2. Signing bonuses are available for most signed picks.
3. Draft source type is separated into HS / NCAA / NAIA / JUCO / other.
4. Drafted-to-MLB probabilities are round-specific and source-specific.
5. MLB annual salary distribution is calibrated to current AP salary anchors.
6. MiLB duration assumptions are either empirical or sensitivity-tested.
7. NIL is isolated so it cannot distort the core baseball pathway result.

---

# 7. Recommended acquisition order

## Step 1 ~ Lock probability backbone

Acquire/clean:

* HS baseball participants.
* NCAA participants.
* NCAA draft-eligible.
* NCAA draftees.
* HS draftees.
* Signed/unsigned.

**Success:** baseline transition table complete.

## Step 2 ~ Build draft dataset

Acquire/clean:

* 2025 MLB Draft pick list.
* Source type.
* Signed flag.
* Round / overall pick.
* Position.
* School / state.

**Success:** pick-level draft table usable in Excel.

## Step 3 ~ Build bonus distribution

Acquire:

* Slot values.
* Actual bonuses where public.
* Bonus-to-slot ratios.

**Success:** signing bonus distribution by draft bucket.

## Step 4 ~ Build pro outcome table

Acquire:

* SABR/Karcher round probabilities.
* Optional modern draft validation data.

**Success:** drafted-and-signed player can flow to MiLB-only, MLB appearance, 3+ MLB years, or superstar.

## Step 5 ~ Build payoff distributions

Acquire:

* MiLB salaries.
* MiLB duration assumptions.
* MLB annual salary distribution.
* MLB career length.
* Superstar-tail rule.

**Success:** every terminal state has gross earnings distribution.

## Step 6 ~ Add NIL module

Acquire:

* NIL aggregate data.
* Baseball-specific NIL if available.
* Otherwise define scenario ranges.

**Success:** NIL can be toggled off/on and sensitivity tested.

---

# 8. Stop/go criteria

## Good enough for class submission

Proceed if we have:

* NCAA/NFHS denominator.
* Draft source mix.
* Signing probability.
* Draft-to-MLB probability by round bucket.
* MiLB salary ranges.
* MLB salary distribution calibrated to AP/Lahman.
* Transparent assumptions for NIL and MiLB duration.

## Not good enough yet

Do not present as final if:

* Draft and signing probabilities are not source-tagged.
* The model uses only average MLB salary without distributional shape.
* NIL is treated as reliable baseball-specific empirical data.
* Direct-HS and college paths double-count players.
* Branch probabilities do not sum to 1 at each node.

---

## Bottom line

The acquisition effort should focus first on **draft pick-level data** and **payoff distributions**. The denominator and NCAA transition probabilities are already strong enough. The weakest parts are signing bonuses, MiLB duration, current MLB salary distribution, and NIL. The model will be defensible if those weak inputs are either upgraded or clearly marked as scenario/proxy assumptions.

[1]: https://www.ncaa.org/sports/2015/3/6/estimated-probability-of-competing-in-professional-athletics.aspx "Probability of Competing Beyond High School - NCAA.org"
[2]: https://nfhs.org/stories/participation-in-high-school-sports-hits-record-high-with-sizable-increase-in-2024-25 "High School Sports Participation Hits Record High in 2024-25"
[3]: https://www.thebaseballcube.com/content/draft_year/2025/ "2025 MLB Draft Results - The Baseball Cube"
[4]: https://sabr.org/journal/article/the-chances-of-a-drafted-baseball-player-making-the-major-leagues-a-quantitative-study/ "The Chances of a Drafted Baseball Player Making the Major Leagues: A Quantitative Study – Society for American Baseball Research"
[5]: https://www.mlb.com/amp/news/minor-leagues-new-collective-bargaining-agreement.html "MLB owners vote to ratify new CBA for Minor Leaguers"
[6]: https://cdalzell.github.io/Lahman/reference/Salaries.html "Salaries table — Salaries • Lahman"
[7]: https://www.washingtonpost.com/business/2026/04/09/mlb-payrolls-salaries-2026/56e708e2-3414-11f1-b85b-2cd751275c1d_story.html?utm_source=chatgpt.com "AP study: MLB average salary hits a record $5.34M as the Mets lead spending again - The Washington Post"
[8]: https://www.nilnewsstand.com/updates/college-sports-commission-nil-deal-report-march-2026 "CSC Releases NIL Deal Flow Report"
