# Named Ranges

| name | sheet | cell | notes |
|---|---|---|---|
| HS_BASEBALL_PARTICIPANTS | Deterministic Inputs | $C$7 | Mapped from HS_BASEBALL_PARTICIPANTS_2024_25 |
| NCAA_BASEBALL_PARTICIPANTS | Deterministic Inputs | $C$8 | Mapped from NCAA_BASEBALL_PARTICIPANTS_2024_25 |
| NCAA_DRAFT_ELIGIBLE | Deterministic Inputs | $C$10 | Mapped from NCAA_DRAFT_ELIGIBLE_BASEBALL_2025 |
| MLB_AVG_SALARY | Deterministic Inputs | $C$17 | Mapped from MLB_AVERAGE_SALARY_OPENING_DAY_2026 |
| MLB_MEDIAN_SALARY | Deterministic Inputs | $C$18 | Mapped from MLB_MEDIAN_SALARY_OPENING_DAY_2026 |
| MLB_MIN_SALARY | Deterministic Inputs | $C$19 | Mapped from MLB_MINIMUM_SALARY_2026 |
| P_DIRECT_HS_DRAFT | Stochastic Inputs | $G$7 | Selected stochastic input from P_DIRECT_HS_DRAFT |
| P_HS_TO_NCAA | Stochastic Inputs | $G$8 | Selected stochastic input from P_HS_TO_NCAA |
| P_NCAA_TO_DRAFT | Stochastic Inputs | $G$9 | Selected stochastic input from P_NCAA_TO_DRAFT |
| P_DRAFTED_SIGNED | Stochastic Inputs | $G$10 | Selected stochastic input from P_DRAFTED_SIGNED |
| NIL_AMOUNT_IF_ANY | Stochastic Inputs | $G$12 | Selected stochastic input from NIL_AMOUNT_IF_ANY |
| P_NIL_ANY_NCAA_BASEBALL | Stochastic Inputs | $G$11 | Selected stochastic input from P_NIL_ANY_NCAA_BASEBALL |
| SIGNING_BONUS_PROXY | Model | $B$20 | Model anchor: Weighted mean of actual signed-player bonuses |
| MILB_ANNUAL_SALARY_PROXY | Model | $B$21 | Model anchor: Average of model-ready annual salary modes by level |
| MILB_YEARS_SIGNED_MILB_ONLY | Model | $B$22 | Model anchor: Chadwick pro-span duration mode by terminal state |
| MILB_YEARS_SIGNED_MLB_CUP | Model | $B$23 | Model anchor: Chadwick pro-span duration mode by terminal state |
| MILB_YEARS_SIGNED_MLB_1_TO_3 | Model | $B$24 | Model anchor: Chadwick pro-span duration mode by terminal state |
| MILB_YEARS_SIGNED_MLB_3PLUS | Model | $B$25 | Model anchor: Chadwick pro-span duration mode by terminal state |
| MILB_YEARS_SIGNED_MLB_SUPERSTAR | Model | $B$26 | Model anchor: Chadwick pro-span duration mode by terminal state |
| MLB_CAREER_YEARS_CUP | Model | $B$27 | Model anchor: Modern signed-cohort career-length mode |
| MLB_CAREER_YEARS_1_TO_3 | Model | $B$28 | Model anchor: Modern signed-cohort career-length mode |
| MLB_CAREER_YEARS_3PLUS | Model | $B$29 | Model anchor: Modern signed-cohort career-length mode |
| MLB_CAREER_YEARS_SUPERSTAR | Model | $B$30 | Model anchor: Modern signed-cohort career-length mode |
| MLB_SALARY_ESCALATION_MODE | Model | $B$31 | Model anchor: Current salary escalation sensitivity mode |
| SUPERSTAR_CAREER_SALARY_PROXY | Model | $B$32 | Model anchor: Spotrac top-100 career earnings mode |
| P_REACH_MLB_PROXY | Model | $B$33 | Model anchor: Weighted modern signed-cohort MLB reach probability |
| P_MLB_3PLUS_PROXY | Model | $B$34 | Model anchor: Weighted modern signed-cohort MLB 3+ or superstar probability |
| P_MILB_ONLY_BRANCH | Model | $B$35 | Model anchor: Signed-player pro outcome branch |
| P_CUP_BRANCH | Model | $B$36 | Model anchor: Signed-player pro outcome branch |
| P_MLB_1_TO_3_BRANCH | Model | $B$37 | Model anchor: Signed-player pro outcome branch |
| P_REGULAR_BRANCH | Model | $B$38 | Model anchor: Signed-player pro outcome branch |
| P_SUPERSTAR_BRANCH | Model | $B$39 | Model anchor: Signed-player pro outcome branch |
| P_EXIT_AFTER_HS_PROXY | Model | $B$46 | Model summary metric: Exit after high school |
| P_NCAA_ANY_PROXY | Model | $B$47 | Model summary metric: Any NCAA path after no direct draft |
| P_NCAA_DRAFTED_PROXY | Model | $B$48 | Model summary metric: NCAA-origin drafted path |
| P_EVER_DRAFTED_PROXY | Model | $B$49 | Model summary metric: Direct or NCAA drafted |
| P_SIGNED_PROXY | Model | $B$50 | Model summary metric: Ever signs pro contract |
| P_REACH_MLB_STARTING_PLAYER_PROXY | Model | $B$51 | Model summary metric: Starting player reaches MLB proxy |
| P_MLB_3PLUS_STARTING_PLAYER_PROXY | Model | $B$52 | Model summary metric: Starting player MLB 3+ years proxy |
| PATH_PROB_SUM | Model | $C$84 | Terminal path probability audit sum |
| EXPECTED_GROSS_PAYOFF | Model | $C$85 | Expected gross payoff proxy from terminal path audit |
| P_PAYOFF_GT_0_PROXY | Model | $C$86 | Terminal path probability with positive payoff |
| P_PAYOFF_GT_100K_PROXY | Model | $C$87 | Terminal path probability with payoff over $100k |
| P_PAYOFF_GT_1M_PROXY | Model | $C$88 | Terminal path probability with payoff over $1M |
