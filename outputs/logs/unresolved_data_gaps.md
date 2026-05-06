# Unresolved Data Gaps

| data_gap | why_it_matters | status |
|---|---|---|
| Direct high-school draft denominator | MLB Stats API supplies the 2021-2025 draft numerator, but the denominator still uses total NFHS participants divided by four. Acquire grade-level/senior baseball participant counts from NFHS or state associations. | TODO_DATA_UPGRADE |
| Exact MiLB service time | MLB Stats API level-season progression is now acquired, but it is still a game-weighted level-season proxy rather than exact payroll service days. | TODO_DATA_UPGRADE |
| Pitcher / position-player splits | Retrosheet role validation is imported for review, but production probabilities and career-length assumptions remain all-player. | TODO_DATA_UPGRADE |
| Player-level baseball NIL actuals | NIL remains a sensitivity-only input because public player-level baseball amounts are incomplete. | TODO_DATA_UPGRADE |
| 2025 draftee bio/current status enrichment | Imported 2025 bio/status should not be used as mature outcome evidence. | TODO_DATA_UPGRADE |
| College baseball domestic-origin filter | Needed to isolate U.S. high-school-origin players more carefully. | TODO_DATA_UPGRADE |
| Non-NCAA pathway treatment | JUCO, NAIA, undrafted free agents, and other paths need either data or scenario treatment. | TODO_DATA_UPGRADE |
| Complete MLB career earnings below top 100 | Superstar tail is anchored to Spotrac top-100 career earnings; lower-tail career earnings still use current salary and career-length proxies. | TODO_DATA_UPGRADE |
