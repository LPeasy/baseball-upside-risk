# Codex Task Package — Pro Baseball Upside Risk Model

## Objective
Create a workbook skeleton and data-loading framework for an @RISK + PrecisionTree model that estimates the gross upside payoff of the baseball pathway for a U.S. high school baseball participant.

Do not build a polished final model yet. Build the skeleton, named ranges, input/output tables, and formulas needed for the model to be filled and reviewed.

## Inputs available in this package
- data/seed_inputs.csv
- data/transition_probabilities_seed.csv
- data/draft_source_summary_2025.csv
- data/draft_to_mlb_by_round_karcher.csv
- data/draft_slot_value_ranges_2025.csv
- data/minor_league_salary_ranges.csv
- data/mlb_salary_anchors_2026.csv
- data/terminal_states.csv
- data/outputs_spec.csv
- data/source_register.csv
- data/workbook_tabs.csv
- MODEL_SPEC.md
- WORKBOOK_SKELETON_NARRATIVES.md

## Build requirements
1. Create an Excel workbook with these tabs in order:
   Narrative and Question
   POOCs
   Technical Documentation
   Data
   Model Card
   Controls
   Deterministic Inputs
   Stochastic Inputs
   Model
   Outputs
   Tree Interface
   Decision Tree
   Visuals
   Summary and Narrative
   Recommendations
   Checks

2. Load the CSV files into the Data tab or into separate hidden/import tables.

3. Populate Deterministic Inputs from seed_inputs.csv where evidence_tier is published_current or derived_current.

4. Populate Stochastic Inputs from transition_probabilities_seed.csv.
   Include columns for:
   parameter_id
   description
   low
   mode
   high
   suggested_atrisk_formula
   selected_value
   source_notes

5. Create named ranges for key parameters:
   P_DIRECT_HS_DRAFT
   P_HS_TO_NCAA
   P_NCAA_TO_DRAFT
   P_DRAFTED_SIGNED
   NIL_AMOUNT_IF_ANY
   HS_BASEBALL_PARTICIPANTS
   NCAA_BASEBALL_PARTICIPANTS
   NCAA_DRAFT_ELIGIBLE
   MLB_AVG_SALARY
   MLB_MEDIAN_SALARY
   MLB_MIN_SALARY

6. Model tab should calculate a single simulated player pathway:
   - Direct HS draft event
   - NCAA event if not directly drafted
   - NIL event if NCAA
   - NCAA draft event if NCAA
   - Draft round/pick bucket
   - Sign event
   - Professional outcome
   - Terminal payoff

7. Tree Interface tab should translate model parameters into a clean PrecisionTree-ready branch table:
   parent_node
   branch_name
   probability_reference
   payoff_reference
   notes

8. Checks tab should include:
   - Each event-node probability sum
   - Probability lower/upper bound checks
   - Mutually exclusive path checks
   - Terminal payoff non-negative checks
   - Missing source check
   - Missing named range check

9. Visuals tab should include placeholders only:
   - Payoff histogram
   - CDF/exceedance curve
   - Tornado chart
   - EV contribution by terminal state
   - Pathway funnel chart

## Formulas / pseudo-logic
Pathway logic:

IF(DirectHSDraft=TRUE,
    Path = "Direct HS Draft",
    IF(NCAA=TRUE,
        Path = "NCAA",
        Path = "Exit After HS"
    )
)

For terminal payoff:
TotalPayoff = NILPayoff + SigningBonus + MiLBEarnings + MLBEarnings

For NCAA:
NILPayoff = IF(NIL_Event, Sampled_NIL_Amount, 0)

For drafted:
SigningBonus = IF(Signed, Sampled_Bonus_By_Round, 0)

For pro:
MiLBEarnings = IF(Signed, Sampled_MiLB_Career_Length * Sampled_MiLB_Annual_Salary, 0)

MLBEarnings = IF(ReachesMLB, Sampled_MLB_Career_Length * Sampled_MLB_Annual_Salary, 0)

## Important modeling discipline
Keep source values separate from selected model inputs.
Keep deterministic and stochastic inputs separate.
Do not bury constants inside formulas.
Do not duplicate raw values across tabs.
Do not overwrite data-source tables with formulas.

## Final deliverables for this Codex task
- Excel workbook skeleton (.xlsx)
- Data import log
- Named range list
- Formula audit notes
- Any unresolved data gaps
