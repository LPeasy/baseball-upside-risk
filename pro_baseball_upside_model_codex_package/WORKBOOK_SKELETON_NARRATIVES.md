# Workbook Skeleton and Narrative Plan

Use the user's existing workbook architecture.

## Narrative and Question
Draft narrative:
This model estimates the gross upside financial payoff associated with the baseball pathway for a U.S. high school baseball participant. The model does not estimate net lifetime utility, expected welfare, or the financial value of participating in baseball. It asks a narrower quantitative risk question: given that a player is part of the U.S. high school baseball population, what is the distribution of potential baseball-related earnings through college NIL, MLB draft signing bonus, minor league salary, MLB salary, and superstar-tail outcomes?

## POOCs
Pathways:
- High school only / exits pathway
- NCAA baseball pathway
- Direct high-school-to-draft pathway
- Drafted but unsigned
- Signed pro / MiLB only
- Signed pro / reaches MLB briefly
- Signed pro / reaches MLB 3+ seasons
- Superstar/top-tail MLB outcome

Outcomes:
- Gross payoff in dollars
- Draft status
- Signing status
- MLB status
- Superstar-tail status

Objectives:
- Estimate expected gross upside payoff
- Characterize uncertainty
- Identify drivers of expected value
- Provide a transparent, course-aligned event-tree model

Consequences:
- Financial payoff, not harm or safety loss. The risk is upside opportunity risk.

## Technical Documentation
Include:
- Formal branch equations
- Probability source table
- Distribution source table
- Definitions for each terminal state
- Treatment of uncertainty vs variability
- Why NIL is scenario/weak-proxy
- Why high school is the starting denominator

## Controls
Recommended controls:
- Simulation iterations: 10,000 baseline
- Sampling: Latin Hypercube if available
- Random seed: user-set
- NIL toggle: on/off
- Non-NCAA college path: off for MVP, scenario optional
- MLB salary model: AP anchor / Lahman empirical / hybrid
- Superstar definition: top 1%, top 50 current salaries, or career earnings > $100M

## Checks
- Branch probabilities sum to 1 at every node
- No probability < 0 or > 1
- Terminal state payoff >= 0
- P_SIGNED <= P_DRAFTED
- P_REACH_MLB <= P_SIGNED
- P_SUPERSTAR <= P_REACH_MLB
- NIL appears only on NCAA path
- Direct HS draft and NCAA draft paths are mutually exclusive
- Salary values are in common year dollars if inflation is applied
