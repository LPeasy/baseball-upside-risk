# Pro Baseball Upside Risk Model — Model Specification

## 1. Working title
**Expected Upside Value of the Baseball Pathway for a U.S. High School Baseball Player**

## 2. Risk question
For a player on a U.S. high school baseball team, what is the expected gross baseball-related upside payoff from the baseball pipeline, including potential NIL income, MLB draft signing bonus, minor league earnings, MLB salary, and top-tail superstar earnings?

## 3. Unit of analysis
One U.S. high school baseball participant.

The baseline denominator is the 2024–25 high school boys baseball participant count reported by NCAA from the NFHS participation survey: 472,598.

## 4. Scope
### Included
- NCAA baseball pathway
- Direct high-school-to-draft pathway
- MLB draft and signing
- Minor league salary
- MLB salary
- Superstar/top-tail MLB salary or career earnings
- Optional NIL side payoff for NCAA path

### Excluded from MVP
- Travel-ball costs
- Equipment and training costs
- Agent fees
- Taxes
- Opportunity cost
- Scholarship value
- Foreign professional leagues
- Independent leagues
- International amateur free-agent pathway
- Non-U.S. high-school-origin players except where captured in college/draft source data

## 5. Model type
The model is a hybrid:
1. **PrecisionTree event tree** for conditional pathway structure.
2. **@RISK Monte Carlo simulation** for parameter uncertainty and skewed payout distributions.

Expected value is calculated as:
EV = Σ[P(pathway) × Payoff(pathway)]

The simulation should also report distributional results because the expected value will be driven by rare high-payoff outcomes.

## 6. Baseline event tree
Start: U.S. high school baseball participant

1. Direct high-school-to-draft path?
   - Yes → drafted high school player → signs? → pro outcomes
   - No → continue

2. NCAA baseball path?
   - No → exit / no baseball payoff
   - Yes → optional NIL → drafted? → signs? → pro outcomes

3. Professional outcomes for signed players:
   - Minor league only
   - MLB appearance / cup of coffee
   - MLB 3+ seasons
   - Superstar/top-tail outcome

## 7. Recommended MVP branch order
Use this branch order to avoid double counting:

1. Sample whether player is directly drafted from high school.
2. If not directly drafted, sample whether player plays NCAA baseball.
3. If NCAA, sample whether the player has material NIL earnings.
4. If NCAA, sample whether player is drafted.
5. If drafted, sample draft round/pick bucket.
6. Sample whether player signs.
7. If signed, sample professional career outcome.
8. Calculate terminal payoff.

## 8. Terminal payoff formula
Total Payoff = NIL Earnings + Signing Bonus + Minor League Earnings + MLB Earnings

For no-payoff outcomes, terminal payoff equals zero.

## 9. Key stochastic parameters
- P_DIRECT_HS_DRAFT
- P_HS_TO_NCAA
- P_NCAA_TO_DRAFT
- P_DRAFTED_SIGNED
- Draft round/pick bucket
- Signing bonus by pick bucket
- NIL event and NIL amount
- MiLB career length and level salary
- MLB career outcome
- MLB salary distribution
- Superstar/top-tail salary/career earnings

## 10. Core outputs
- Expected gross payoff
- Median gross payoff
- 5th/50th/95th/99th/99.9th percentiles
- Probability of payoff > 0
- Probability of payoff > $100k
- Probability of payoff > $1M
- Probability of payoff > $10M
- Probability of payoff > $100M
- Probability drafted
- Probability signed
- Probability reaches MLB
- Probability MLB 3+ years
- EV contribution by terminal state
- Tornado sensitivity for expected value and P(payoff > $1M)

## 11. Important model limitations
- NCAA high-school-to-college rate is an approximation based on stock counts, not a true longitudinal player cohort.
- Direct high-school-to-draft probability is derived from annual draft counts and an estimated high school senior cohort.
- NCAA data classify college participation, not nationality.
- The best classification for this model is U.S. high-school-origin, not citizenship.
- MLB salary data are skewed; mean and median must both be shown.
- NIL data are not baseball-specific enough for a strong empirical distribution; NIL should be treated as a side scenario or weak stochastic assumption.
- Lahman salary data provide an empirical MLB salary table but have salary coverage limits; AP 2026 figures are better current anchors.
