# Baseball Upside Workbook Build Notes

## Purpose

This repo builds a first-pass Excel workbook skeleton for the gross baseball-related upside model. The workbook is structured for @RISK and PrecisionTree review, but it does not attempt to generate Palisade internal hidden sheets or final empirical simulation results.

## Build Command

```powershell
node scripts/build_baseball_workbook.mjs
```

The script writes:

- `outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx`
- `outputs/logs/data_import_log.md`
- `outputs/logs/named_ranges.md`
- `outputs/logs/formula_audit.md`
- `outputs/logs/unresolved_data_gaps.md`

Optional rendered QA previews can be produced by setting `BASEBALL_RENDER_QA=1` before running the build script. Rendering is off by default because workbook generation and structural validation should remain stable even on machines where the local rendering backend is unavailable or unstable.

## Validation Command

```powershell
node scripts/validate_baseball_workbook.mjs outputs/workbooks/pro_baseball_upside_model_skeleton.xlsx
```

The validator checks required tabs, required named ranges, data import row counts, formula error markers, and TODO data-upgrade flags. Set `BASEBALL_RENDER_QA=1` before running validation to also render representative workbook tabs.

## Implementation Pattern

The builder follows the useful patterns found in earlier @RISK / PrecisionTree workbook projects:

- E-Dispo v4 workbook builder: Artifact Tool workbook construction, named ranges, inspect/render verification.
- E-Dispo @RISK v2 workbook: stochastic model surface separated from deterministic audit.
- Dog loss @RISK/PrecisionTree model: conditional branch link sheet plus terminal path audit.
- Existing Palisade workbooks: behavioral reference only for how @RISK and PrecisionTree materialize hidden sheets.

## Modeling Discipline

- Source CSVs remain in `pro_baseball_upside_model_codex_package/data/`.
- Source values, selected deterministic inputs, and selected stochastic inputs are kept separate.
- Constants are not buried in formulas; placeholder assumptions are visible and flagged.
- @RISK formulas are stored as activation text so the workbook opens cleanly without the add-in.
- PrecisionTree is supported through the `Tree Interface` tab, not by copying Palisade internal sheets.

## Manual Add-in Workflow

1. Open the generated workbook in desktop Excel with @RISK and PrecisionTree installed.
2. Review `Stochastic Inputs` and replace any placeholder inputs marked `TODO_DATA_UPGRADE` as needed.
3. Convert desired @RISK activation text into live formulas only after the add-in is loaded.
4. Build the visual PrecisionTree tree on the `Decision Tree` tab using the linked branch references from `Tree Interface`.
5. Reconcile PrecisionTree EV against the `Model` terminal path audit.
6. Generate @RISK histogram, CDF/exceedance, tornado, and sensitivity outputs into the reserved `Visuals` placeholders.
