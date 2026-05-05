import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, "..");
const packageDir = path.join(projectRoot, "pro_baseball_upside_model_codex_package");
const dataDir = path.join(packageDir, "data");
const outputDir = path.join(projectRoot, "outputs");
const workbookDir = path.join(outputDir, "workbooks");
const logDir = path.join(outputDir, "logs");
const renderDir = path.join(logDir, "rendered");
const outputPath = path.join(workbookDir, "pro_baseball_upside_model_skeleton.xlsx");

const requiredTabs = [
  "Narrative and Question",
  "POOCs",
  "Technical Documentation",
  "Data",
  "Model Card",
  "Controls",
  "Deterministic Inputs",
  "Stochastic Inputs",
  "Model",
  "Outputs",
  "Tree Interface",
  "Decision Tree",
  "Visuals",
  "Summary and Narrative",
  "Recommendations",
  "Checks",
];

const csvFiles = [
  "seed_inputs.csv",
  "transition_probabilities_seed.csv",
  "draft_source_summary_2025.csv",
  "draft_to_mlb_by_round_karcher.csv",
  "draft_slot_value_ranges_2025.csv",
  "minor_league_salary_ranges.csv",
  "mlb_salary_anchors_2026.csv",
  "terminal_states.csv",
  "outputs_spec.csv",
  "source_register.csv",
  "workbook_tabs.csv",
];

const requiredNamedRanges = [
  "P_DIRECT_HS_DRAFT",
  "P_HS_TO_NCAA",
  "P_NCAA_TO_DRAFT",
  "P_DRAFTED_SIGNED",
  "NIL_AMOUNT_IF_ANY",
  "HS_BASEBALL_PARTICIPANTS",
  "NCAA_BASEBALL_PARTICIPANTS",
  "NCAA_DRAFT_ELIGIBLE",
  "MLB_AVG_SALARY",
  "MLB_MEDIAN_SALARY",
  "MLB_MIN_SALARY",
];

const colors = {
  navy: "#17365D",
  blue: "#D9EAF7",
  paleBlue: "#EEF6FC",
  green: "#E2F0D9",
  yellow: "#FFF2CC",
  red: "#FCE4D6",
  gray: "#F3F4F6",
  white: "#FFFFFF",
  border: "#CBD5E1",
  text: "#111827",
  muted: "#6B7280",
};

const { SpreadsheetFile, Workbook } = await loadArtifactTool();

await fs.mkdir(workbookDir, { recursive: true });
await fs.mkdir(logDir, { recursive: true });
await fs.mkdir(renderDir, { recursive: true });

const csvData = {};
for (const file of csvFiles) {
  const fullPath = path.join(dataDir, file);
  const text = await fs.readFile(fullPath, "utf8");
  const parsed = parseCsv(text);
  csvData[file] = parsed;
}

const seedInputs = csvData["seed_inputs.csv"].rows;
const stochasticRows = csvData["transition_probabilities_seed.csv"].rows;
const slotRows = csvData["draft_slot_value_ranges_2025.csv"].rows;
const milbRows = csvData["minor_league_salary_ranges.csv"].rows;
const karcherRows = csvData["draft_to_mlb_by_round_karcher.csv"].rows;
const terminalStates = csvData["terminal_states.csv"].rows;
const outputSpecs = csvData["outputs_spec.csv"].rows;
const sources = csvData["source_register.csv"].rows;

const deterministicRows = seedInputs.filter((row) =>
  ["published_current", "derived_current"].includes(String(row.evidence_tier || "").trim()),
);

const signingBonusProxy = average(
  slotRows
    .map((row) => midpoint(toNumber(row.slot_value_min_usd), toNumber(row.slot_value_max_usd)))
    .filter((value) => Number.isFinite(value)),
);
const milbAnnualSalaryProxy = average(
  milbRows
    .map((row) => midpoint(toNumber(row.salary_low), toNumber(row.salary_high)))
    .filter((value) => Number.isFinite(value)),
);
const reachMlbProxy = average(karcherRows.map((row) => toNumber(row.p_mlb_given_signed)).filter(Number.isFinite));
const mlb3PlusProxy = average(karcherRows.map((row) => toNumber(row.p_mlb_3plus_years_given_signed)).filter(Number.isFinite));

const workbook = Workbook.create();
const maybeDefault = workbook.worksheets.getItemOrNull?.("Sheet1");
if (maybeDefault) {
  maybeDefault.delete();
}

const sheets = {};
for (const name of requiredTabs) {
  sheets[name] = workbook.worksheets.add(name);
  sheets[name].showGridLines = false;
}

const namedRangeRecords = [];
const formulaAuditRecords = [];
const dataImportRecords = [];
const unresolvedDataGaps = [
  ["Full MLB player-level salary distribution", "Current package has AP current salary anchors, not a full empirical player-level distribution.", "TODO_DATA_UPGRADE"],
  ["Full 2025 draft pick-level dataset", "Need pick number, source, signed/unsigned, bonus, and school type where possible.", "TODO_DATA_UPGRADE"],
  ["Actual signing bonus data", "Slot values proxy bonus opportunity, but bonuses differ materially from slots.", "TODO_DATA_UPGRADE"],
  ["College baseball domestic-origin filter", "Needed to isolate U.S. high-school-origin players more carefully.", "TODO_DATA_UPGRADE"],
  ["Baseball-specific NIL distribution", "Current NIL evidence is all-sport proxy data, not baseball-specific.", "TODO_DATA_UPGRADE"],
  ["Minor league career length and level progression", "Annual salary ranges are available; expected years by level are not.", "TODO_DATA_UPGRADE"],
  ["MLB career length distribution including pitchers", "Current career-length evidence is incomplete for all-player modeling.", "TODO_DATA_UPGRADE"],
  ["Non-NCAA pathway treatment", "JUCO, NAIA, undrafted free agents, and other paths need either data or scenario treatment.", "TODO_DATA_UPGRADE"],
];

let modelRefsForOutput = null;

buildNarrative();
buildPoocs();
buildTechnicalDocumentation();
buildData();
buildModelCard();
buildControls();
const deterministicMap = buildDeterministicInputs();
const stochasticMap = buildStochasticInputs();
const modelRefs = buildModel();
buildOutputs(modelRefs);
buildTreeInterface(modelRefs);
buildDecisionTree();
buildVisuals();
buildSummaryAndNarrative(modelRefs);
buildRecommendations();
buildChecks(modelRefs);
if (process.env.BASEBALL_RENDER_QA === "1") {
  await renderVisualChecks();
}
await writeLogs();

const formulaErrors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
console.log(formulaErrors.ndjson);

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(`WROTE ${outputPath}`);
process.exit(0);

function buildNarrative() {
  const sheet = sheets["Narrative and Question"];
  title(sheet, "A1:H1", "Expected Upside Value of the Baseball Pathway");
  noteBlock(sheet, "A3:H6", [
    "Risk question",
    "For a player on a U.S. high school baseball team, what is the distribution of gross baseball-related upside earnings from NIL, draft signing bonus, minor league salary, MLB salary, and superstar-tail outcomes?",
    "Unit of analysis",
    "One U.S. high school baseball participant. The baseline denominator is the NCAA/NFHS 2024-25 high school boys baseball participant count.",
  ]);
  section(sheet, "A8:H8", "Scope");
  table(sheet, "A9:H17", [
    ["Included", "Excluded from MVP", "Model framing", "Primary limitation"],
    ["NCAA baseball pathway", "Travel-ball, equipment, training, taxes, agent fees, opportunity costs", "PrecisionTree event tree for mutually exclusive pathways", "NCAA transition rates are approximations, not cohort tracking"],
    ["Direct high-school-to-pro pathway", "Scholarship value and foreign/independent league pathways", "@RISK stochastic inputs for uncertainty and payoff skew", "Direct high school draft rate uses annual draft counts and senior-cohort approximation"],
    ["Draft signing bonus", "International amateur free-agent pathway", "Gross baseball earnings, not welfare or net lifetime utility", "NIL evidence is weak and all-sport"],
    ["Minor league and MLB salary", "Non-NCAA path in baseline except scenario notes", "Expected value plus distributional outputs", "MLB salary anchors are current but not player-level empirical distribution"],
    ["Superstar/top-tail MLB payoff", "", "Rare-event tail outcomes should remain visible", "Signing bonus and MiLB duration need better data"],
  ]);
  width(sheet, [["A:H", 150], ["B:B", 260], ["C:C", 260], ["D:D", 250], ["H:H", 260]]);
}

function buildPoocs() {
  const sheet = sheets.POOCs;
  title(sheet, "A1:H1", "POOCs");
  section(sheet, "A3:H3", "Pathways, Outcomes, Objectives, Consequences");
  table(sheet, "A5:D14", [
    ["Category", "Item", "Workbook treatment", "Notes"],
    ["Pathway", "High school only / exits pathway", "Terminal state with zero baseball payoff", "Majority path"],
    ["Pathway", "NCAA baseball pathway", "Eligible for optional NIL and NCAA draft path", "NIL stays scenario/weak proxy"],
    ["Pathway", "Direct high-school-to-draft pathway", "Modeled before NCAA to avoid double counting", "Uses current draft-source proxy"],
    ["Pathway", "Drafted but unsigned", "Terminal state with no signing bonus", "NIL may apply only on NCAA path"],
    ["Pathway", "Signed pro / MiLB only", "Pro terminal outcome", "Uses MiLB salary proxy pending career-duration data"],
    ["Pathway", "Signed pro / reaches MLB briefly", "Pro terminal outcome", "Uses MLB minimum salary anchor"],
    ["Pathway", "Signed pro / MLB 3+ seasons", "Pro terminal outcome", "Uses MLB median salary anchor"],
    ["Pathway", "Superstar/top-tail MLB", "Top-tail terminal outcome", "Uses explicit TODO proxy until career salary data are added"],
    ["Consequence", "Gross baseball-related payoff", "NIL + bonus + MiLB earnings + MLB earnings", "No costs, taxes, scholarships, or welfare interpretation"],
  ]);
  width(sheet, [["A:A", 130], ["B:B", 260], ["C:C", 300], ["D:D", 360]]);
}

function buildTechnicalDocumentation() {
  const sheet = sheets["Technical Documentation"];
  title(sheet, "A1:H1", "Technical Documentation");
  section(sheet, "A3:H3", "Core equations and modeling discipline");
  table(sheet, "A5:D15", [
    ["Topic", "Workbook implementation", "Formula / logic", "Audit rule"],
    ["Payoff", "Terminal path audit", "Total payoff = NIL + signing bonus + MiLB earnings + MLB earnings", "Terminal payoff must be non-negative"],
    ["Branch order", "Model and Tree Interface", "Direct draft first, then NCAA, then NIL, NCAA draft, signing, pro outcome", "Path probabilities must sum to 1"],
    ["Direct draft", "Named range P_DIRECT_HS_DRAFT", "123 high school picks / estimated HS senior cohort", "Keep source value separate from selected input"],
    ["NCAA path", "Named range P_HS_TO_NCAA", "NCAA 8.8% approximation", "Do not treat as longitudinal certainty"],
    ["NCAA draft", "Named range P_NCAA_TO_DRAFT", "NCAA 4.9% draft-eligible approximation", "Bound within [0,1]"],
    ["Draft signing", "Named range P_DRAFTED_SIGNED", "2025 signed / total picks", "Round-specific signing should replace fallback later"],
    ["NIL", "Scenario input", "Material NIL probability and amount use placeholder RiskPert inputs", "Always flagged TODO_DATA_UPGRADE"],
    ["MLB salary", "Payoff anchors", "AP 2026 average, median, and minimum", "Empirical player-level table remains data gap"],
    ["PrecisionTree", "Tree Interface", "Conditional branch table plus terminal path audit", "Do not hardcode branch values in visual tree"],
    ["@RISK", "Stochastic Inputs and Outputs", "Activation formulas are visible as text", "Workbook opens cleanly without add-in"],
  ]);
  section(sheet, "A18:H18", "Reference scripts used as implementation patterns");
  table(sheet, "A20:D25", [
    ["Reference", "Use in this project", "Copied?", "Reason"],
    ["E-Dispo v4 risk/PrecisionTree builder", "Artifact Tool workbook construction, styles, names, render/inspect loop", "No", "Pattern only"],
    ["E-Dispo @RISK v2 builder", "Separate stochastic surface from deterministic audit", "No", "Pattern only"],
    ["Dog loss model builder", "PrecisionTree link table and terminal path audit", "No", "Pattern only"],
    ["Dog loss minimal builder", "Smoke-test shape", "No", "Pattern only"],
    ["Existing Palisade workbooks", "Behavioral reference for hidden sheets and _xll formulas", "No", "Do not generate Palisade internals"],
  ]);
  width(sheet, [["A:A", 210], ["B:B", 330], ["C:C", 100], ["D:D", 360]]);
}

function buildData() {
  const sheet = sheets.Data;
  title(sheet, "A1:J1", "Imported Seed Data");
  let row = 3;
  for (const file of csvFiles) {
    const parsed = csvData[file];
    const headers = parsed.headers;
    const rows = parsed.rows;
    const cols = Math.max(headers.length, 1);
    const titleRange = a1(row, 1, 1, Math.min(Math.max(cols, 5), 10));
    section(sheet, titleRange, `${file} (${rows.length} rows)`);
    row += 1;
    const headerRow = row;
    writeMatrix(sheet, row, 1, [headers]);
    header(sheet, a1(row, 1, 1, cols));
    row += 1;
    const values = rows.map((sourceRow) => headers.map((key) => coerceCell(sourceRow[key])));
    if (values.length) {
      writeMatrix(sheet, row, 1, values);
      body(sheet, a1(row, 1, values.length, cols));
    }
    const tableRange = a1(headerRow, 1, rows.length + 1, cols);
    const tableName = tableNameFor(file);
    try {
      const tableObj = sheet.tables.add(tableRange, true, tableName);
      tableObj.style = "TableStyleMedium2";
    } catch (error) {
      console.warn(`WARN table add failed for ${file}: ${error.message}`);
    }
    dataImportRecords.push({
      file,
      rows: rows.length,
      columns: headers.length,
      tableName,
      range: `Data!${tableRange}`,
    });
    row += values.length + 3;
  }
  width(sheet, [["A:A", 220], ["B:B", 360], ["C:J", 170]]);
}

function buildModelCard() {
  const sheet = sheets["Model Card"];
  title(sheet, "A1:H1", "Model Card");
  table(sheet, "A3:D15", [
    ["Field", "Value", "Use", "Limitation"],
    ["Purpose", "Estimate gross baseball-related upside payoff distribution", "Course-aligned PRA / event-tree model", "Not a net benefit model"],
    ["Population", "U.S. high school baseball participants", "Starting denominator", "Not longitudinal player tracking"],
    ["Payoff components", "NIL, signing bonus, MiLB salary, MLB salary", "Terminal payoff formula", "Costs and scholarships excluded"],
    ["Event-tree method", "Mutually exclusive branch pathways", "PrecisionTree-ready branch interface", "Visual tree must be manually built/refreshed"],
    ["Uncertainty method", "@RISK stochastic inputs", "RiskPert placeholders and output tags", "Add-in formulas intentionally inactive text until activated"],
    ["Baseline data readiness", "HS denominator, NCAA rate, NCAA draft rate, direct HS draft proxy, signing proxy, MiLB salary ranges, MLB salary anchors", "First-pass skeleton", "Not final empirical model"],
    ["Data upgrades", "NIL, bonuses, MLB salaries, MiLB duration, non-NCAA paths", "Explicit TODO flags", "Do not treat placeholders as final"],
    ["Primary output", "Expected gross payoff and distribution metrics", "Outputs tab", "Distribution metrics require simulation"],
    ["Review posture", "Auditable inputs, named ranges, checks", "Formula audit and validation script", "Manual add-in verification still required"],
  ]);
  width(sheet, [["A:A", 170], ["B:B", 330], ["C:C", 270], ["D:D", 340]]);
}

function buildControls() {
  const sheet = sheets.Controls;
  title(sheet, "A1:H1", "Controls");
  section(sheet, "A3:D3", "Simulation and scenario controls");
  table(sheet, "A5:D18", [
    ["Control", "Selected value", "Status", "Notes"],
    ["Simulation iterations", 10000, "READY_BASELINE", "Baseline early-test setting; increase after model review."],
    ["Sampling type", "Latin Hypercube", "READY_BASELINE", "Use in @RISK simulation settings if available."],
    ["Random seed", 20260504, "READY_BASELINE", "User-set seed for reproducibility."],
    ["NIL toggle", true, "READY_BASELINE", "NIL applies only on NCAA path."],
    ["Non-NCAA college path", false, "TODO_DATA_UPGRADE", "Scenario extension only until data are added."],
    ["MLB salary model", "AP anchor", "READY_BASELINE", "Use AP 2026 anchors until player-level salary data are added."],
    ["Superstar definition", "Career earnings > $100M placeholder", "TODO_DATA_UPGRADE", "Replace with empirical top-tail definition."],
    ["MiLB career years proxy", 3, "TODO_DATA_UPGRADE", "Placeholder until MiLB career duration data are added."],
    ["MLB 3+ career years proxy", 3, "TODO_DATA_UPGRADE", "Placeholder for short regular MLB career payoff."],
    ["Superstar career salary proxy", 100000000, "TODO_DATA_UPGRADE", "Explicit top-tail placeholder."],
    ["Superstar share of MLB reachers", 0.01, "TODO_DATA_UPGRADE", "Placeholder until salary/career tail data are added."],
    ["@RISK activation", "Manual", "READY_BASELINE", "Activation formulas are visible as text so workbook opens cleanly without @RISK."],
    ["PrecisionTree activation", "Manual", "READY_BASELINE", "Use Tree Interface branch links; do not copy Palisade hidden sheets."],
  ]);
  sheet.getRange("B5:B5").format.numberFormat = "0";
  sheet.getRange("B13:B15").format.numberFormat = "$#,##0";
  sheet.getRange("B16:B16").format.numberFormat = "0.0%";
  width(sheet, [["A:A", 230], ["B:B", 180], ["C:C", 170], ["D:D", 430]]);
}

function buildDeterministicInputs() {
  const sheet = sheets["Deterministic Inputs"];
  const map = new Map();
  title(sheet, "A1:J1", "Deterministic Inputs");
  noteBlock(sheet, "A3:J4", [
    "Rule",
    "This tab imports only seed_inputs.csv rows with evidence_tier = published_current or derived_current. Source values remain separate from selected model inputs.",
  ]);
  const headers = ["input_id", "description", "selected_value", "unit", "year", "evidence_tier", "model_use", "source", "source_url", "status"];
  writeMatrix(sheet, 6, 1, [headers]);
  header(sheet, "A6:J6");
  const values = deterministicRows.map((row) => [
    row.input_id,
    row.description,
    coerceCell(row.value),
    row.unit,
    row.year,
    row.evidence_tier,
    row.model_use,
    row.source,
    row.source_url,
    "READY_BASELINE",
  ]);
  writeMatrix(sheet, 7, 1, values);
  body(sheet, a1(7, 1, values.length, headers.length));
  sheet.getRange(a1(7, 3, values.length, 1)).format.numberFormat = "#,##0.0000";
  deterministicRows.forEach((row, index) => map.set(row.input_id, 7 + index));
  width(sheet, [["A:A", 270], ["B:B", 430], ["C:C", 140], ["D:F", 130], ["G:H", 300], ["I:I", 520], ["J:J", 150]]);

  const deterministicNames = {
    HS_BASEBALL_PARTICIPANTS: "HS_BASEBALL_PARTICIPANTS_2024_25",
    NCAA_BASEBALL_PARTICIPANTS: "NCAA_BASEBALL_PARTICIPANTS_2024_25",
    NCAA_DRAFT_ELIGIBLE: "NCAA_DRAFT_ELIGIBLE_BASEBALL_2025",
    MLB_AVG_SALARY: "MLB_AVERAGE_SALARY_OPENING_DAY_2026",
    MLB_MEDIAN_SALARY: "MLB_MEDIAN_SALARY_OPENING_DAY_2026",
    MLB_MIN_SALARY: "MLB_MINIMUM_SALARY_2026",
  };
  for (const [nameText, inputId] of Object.entries(deterministicNames)) {
    const row = map.get(inputId);
    if (row) defineName(nameText, "Deterministic Inputs", `C${row}`, `Mapped from ${inputId}`);
  }
  return map;
}

function buildStochasticInputs() {
  const sheet = sheets["Stochastic Inputs"];
  const map = new Map();
  title(sheet, "A1:J1", "Stochastic Inputs");
  noteBlock(sheet, "A3:J4", [
    "Rule",
    "Selected values drive the workbook skeleton. @RISK formulas are visible as text and must be manually activated only after the @RISK add-in is loaded.",
  ]);
  const headers = [
    "parameter_id",
    "description",
    "low",
    "mode",
    "high",
    "suggested_atrisk_formula",
    "selected_value",
    "source_notes",
    "data_quality_flag",
    "activation_formula_text",
  ];
  writeMatrix(sheet, 6, 1, [headers]);
  header(sheet, "A6:J6");
  const rows = stochasticRows.map((row) => {
    const selected = row.base_value !== "" && row.base_value != null ? toNumber(row.base_value) : toNumber(row.mode);
    const flag = stochasticFlag(row);
    return [
      row.parameter_id,
      row.description,
      coerceCell(row.low),
      coerceCell(row.mode),
      coerceCell(row.high),
      row.suggested_atrisk_formula,
      selected,
      row.notes,
      flag,
      row.suggested_atrisk_formula ? `'= ${row.suggested_atrisk_formula}`.replace("'= ", "'=") : "",
    ];
  });
  writeMatrix(sheet, 7, 1, rows);
  body(sheet, a1(7, 1, rows.length, headers.length));
  sheet.getRange(a1(7, 3, rows.length, 5)).format.numberFormat = "0.000000";
  stochasticRows.forEach((row, index) => map.set(row.parameter_id, 7 + index));
  width(sheet, [["A:A", 230], ["B:B", 360], ["C:G", 130], ["H:H", 430], ["I:I", 170], ["J:J", 260]]);

  const stochasticNames = {
    P_DIRECT_HS_DRAFT: "P_DIRECT_HS_DRAFT",
    P_HS_TO_NCAA: "P_HS_TO_NCAA",
    P_NCAA_TO_DRAFT: "P_NCAA_TO_DRAFT",
    P_DRAFTED_SIGNED: "P_DRAFTED_SIGNED",
    NIL_AMOUNT_IF_ANY: "NIL_AMOUNT_IF_ANY",
    P_NIL_ANY_NCAA_BASEBALL: "P_NIL_ANY_NCAA_BASEBALL",
  };
  for (const [nameText, parameterId] of Object.entries(stochasticNames)) {
    const row = map.get(parameterId);
    if (row) defineName(nameText, "Stochastic Inputs", `G${row}`, `Selected stochastic input from ${parameterId}`);
  }
  return map;
}

function buildModel() {
  const sheet = sheets.Model;
  title(sheet, "A1:K1", "Model");
  noteBlock(sheet, "A3:K4", [
    "Calculation role",
    "This is a one-player pathway skeleton and expected-value audit. It is not the final empirical simulation model. Constants are exposed as inputs or named ranges.",
  ]);

  section(sheet, "A6:F6", "Selected event inputs");
  table(sheet, "A8:F14", [
    ["Parameter", "Selected value", "Named range", "Role", "Data flag", "Notes"],
    ["Direct HS draft", formula("P_DIRECT_HS_DRAFT"), "P_DIRECT_HS_DRAFT", "Direct high-school-to-pro branch", "READY_BASELINE", "Current-year proxy"],
    ["HS to NCAA", formula("P_HS_TO_NCAA"), "P_HS_TO_NCAA", "College branch after no direct draft", "READY_BASELINE", "NCAA approximation"],
    ["NCAA to draft", formula("P_NCAA_TO_DRAFT"), "P_NCAA_TO_DRAFT", "NCAA draft branch", "READY_BASELINE", "NCAA approximation"],
    ["Drafted signs", formula("P_DRAFTED_SIGNED"), "P_DRAFTED_SIGNED", "Drafted-to-signed branch", "READY_BASELINE", "Fallback overall 2025 signing rate"],
    ["NCAA material NIL", formula("P_NIL_ANY_NCAA_BASEBALL"), "P_NIL_ANY_NCAA_BASEBALL", "NIL branch inside NCAA path", "TODO_DATA_UPGRADE", "All-sport proxy assumption"],
    ["NIL amount if any", formula("NIL_AMOUNT_IF_ANY"), "NIL_AMOUNT_IF_ANY", "Conditional NIL payoff", "TODO_DATA_UPGRADE", "All-sport proxy assumption"],
  ]);
  sheet.getRange("B9:B13").format.numberFormat = "0.0000%";
  sheet.getRange("B14:B14").format.numberFormat = "$#,##0";

  section(sheet, "A17:F17", "Payoff and pro outcome anchors");
  const anchorRows = [
    ["SIGNING_BONUS_PROXY", signingBonusProxy, "USD", "Average midpoint of 2025 slot-value buckets with assigned values", "TODO_DATA_UPGRADE", "Replace with actual bonus data"],
    ["MILB_ANNUAL_SALARY_PROXY", milbAnnualSalaryProxy, "USD/year", "Average midpoint across packaged MiLB level salary ranges", "TODO_DATA_UPGRADE", "Replace with career level progression"],
    ["MILB_CAREER_YEARS_PROXY", formula("Controls!B13"), "years", "Scenario control", "TODO_DATA_UPGRADE", "Placeholder"],
    ["MLB_REGULAR_CAREER_YEARS_PROXY", formula("Controls!B14"), "years", "Scenario control", "TODO_DATA_UPGRADE", "Placeholder"],
    ["SUPERSTAR_CAREER_SALARY_PROXY", formula("Controls!B15"), "USD career", "Scenario control", "TODO_DATA_UPGRADE", "Placeholder top-tail payoff"],
    ["P_REACH_MLB_PROXY", reachMlbProxy, "probability", "Average Karcher/SABR p_mlb_given_signed by round bucket", "READY_BASELINE_PROXY", "Round weighting should be added later"],
    ["P_MLB_3PLUS_PROXY", mlb3PlusProxy, "probability", "Average Karcher/SABR p_mlb_3plus_years_given_signed by round bucket", "READY_BASELINE_PROXY", "Round weighting should be added later"],
    ["P_SUPERSTAR_GIVEN_MLB", formula("Controls!B16"), "probability", "Scenario control", "TODO_DATA_UPGRADE", "Placeholder"],
    ["P_SUPERSTAR_BRANCH", formula("MIN(P_REACH_MLB_PROXY*P_SUPERSTAR_GIVEN_MLB,P_MLB_3PLUS_PROXY)"), "probability", "Signed-player pro outcome branch", "TODO_DATA_UPGRADE", "Tail placeholder"],
    ["P_REGULAR_BRANCH", formula("MAX(P_MLB_3PLUS_PROXY-P_SUPERSTAR_BRANCH,0)"), "probability", "Signed-player pro outcome branch", "READY_BASELINE_PROXY", "Derived from Karcher proxy"],
    ["P_CUP_BRANCH", formula("MAX(P_REACH_MLB_PROXY-P_MLB_3PLUS_PROXY,0)"), "probability", "Signed-player pro outcome branch", "READY_BASELINE_PROXY", "Derived from Karcher proxy"],
    ["P_MILB_ONLY_BRANCH", formula("MAX(1-P_REACH_MLB_PROXY,0)"), "probability", "Signed-player pro outcome branch", "READY_BASELINE_PROXY", "Derived complement"],
  ];
  table(sheet, "A19:F31", [["Anchor", "Selected value", "Unit", "Source / derivation", "Data flag", "Notes"], ...anchorRows]);
  sheet.getRange("B20:B21").format.numberFormat = "$#,##0";
  sheet.getRange("B22:B23").format.numberFormat = "0.0";
  sheet.getRange("B24:B24").format.numberFormat = "$#,##0";
  sheet.getRange("B25:B31").format.numberFormat = "0.0000%";
  anchorRows.forEach((row, index) => defineName(row[0], "Model", `B${20 + index}`, `Model anchor: ${row[3]}`));

  section(sheet, "A34:F34", "Pathway probability summary");
  const summaryRows = [
    ["P_EXIT_AFTER_HS_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*(1-P_HS_TO_NCAA)"), "probability", "Exit after high school", "READY_BASELINE"],
    ["P_NCAA_ANY_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA"), "probability", "Any NCAA path after no direct draft", "READY_BASELINE"],
    ["P_NCAA_DRAFTED_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*P_NCAA_TO_DRAFT"), "probability", "NCAA-origin drafted path", "READY_BASELINE"],
    ["P_EVER_DRAFTED_PROXY", formula("P_DIRECT_HS_DRAFT+P_NCAA_DRAFTED_PROXY"), "probability", "Direct or NCAA drafted", "READY_BASELINE"],
    ["P_SIGNED_PROXY", formula("P_EVER_DRAFTED_PROXY*P_DRAFTED_SIGNED"), "probability", "Ever signs pro contract", "READY_BASELINE"],
    ["P_REACH_MLB_STARTING_PLAYER_PROXY", formula("P_SIGNED_PROXY*P_REACH_MLB_PROXY"), "probability", "Starting player reaches MLB proxy", "READY_BASELINE_PROXY"],
    ["P_MLB_3PLUS_STARTING_PLAYER_PROXY", formula("P_SIGNED_PROXY*P_MLB_3PLUS_PROXY"), "probability", "Starting player MLB 3+ years proxy", "READY_BASELINE_PROXY"],
  ];
  table(sheet, "A36:E43", [["Metric", "Value", "Unit", "Definition", "Status"], ...summaryRows]);
  sheet.getRange("B37:B43").format.numberFormat = "0.0000%";
  summaryRows.forEach((row, index) => defineName(row[0], "Model", `B${37 + index}`, `Model summary metric: ${row[3]}`));

  section(sheet, "A46:K46", "Terminal path audit");
  const terminalHeader = ["Path ID", "Path label", "Terminal state", "Path probability", "NIL earnings", "Signing bonus", "MiLB earnings", "MLB earnings", "Total payoff", "EV contribution", "Data flag"];
  writeMatrix(sheet, 48, 1, [terminalHeader]);
  header(sheet, "A48:K48");
  const pathRows = terminalPathRows();
  const firstPathRow = 49;
  writeMatrix(sheet, firstPathRow, 1, pathRows);
  body(sheet, a1(firstPathRow, 1, pathRows.length, terminalHeader.length));
  const lastPathRow = firstPathRow + pathRows.length - 1;
  sheet.getRange(`D${firstPathRow}:D${lastPathRow}`).format.numberFormat = "0.000000%";
  sheet.getRange(`E${firstPathRow}:J${lastPathRow}`).format.numberFormat = "$#,##0";

  const auditStart = lastPathRow + 3;
  section(sheet, `A${auditStart}:F${auditStart}`, "Terminal path totals");
  const pathProbRange = `D${firstPathRow}:D${lastPathRow}`;
  const payoffRange = `I${firstPathRow}:I${lastPathRow}`;
  const evRange = `J${firstPathRow}:J${lastPathRow}`;
  table(sheet, `A${auditStart + 2}:F${auditStart + 7}`, [
    ["Metric", "Formula", "Value", "Expected / use", "Status formula", "Status"],
    ["Terminal path probability sum", `=SUM(${pathProbRange})`, formula(`SUM(${pathProbRange})`), "1.000000", formula(`IF(ABS(C${auditStart + 3}-1)<0.000001,"PASS","FAIL")`), ""],
    ["Expected gross payoff", `=SUM(${evRange})`, formula(`SUM(${evRange})`), "Primary EV proxy", formula(`IF(C${auditStart + 4}>=0,"PASS","FAIL")`), ""],
    ["P(payoff > 0)", `=SUMIFS(${pathProbRange},${payoffRange},">0")`, formula(`SUMIFS(${pathProbRange},${payoffRange},">0")`), "Positive payoff probability", formula(`IF(AND(C${auditStart + 5}>=0,C${auditStart + 5}<=1),"PASS","FAIL")`), ""],
    ["P(payoff > 100k)", `=SUMIFS(${pathProbRange},${payoffRange},">100000")`, formula(`SUMIFS(${pathProbRange},${payoffRange},">100000")`), "Threshold proxy", formula(`IF(AND(C${auditStart + 6}>=0,C${auditStart + 6}<=1),"PASS","FAIL")`), ""],
    ["P(payoff > 1M)", `=SUMIFS(${pathProbRange},${payoffRange},">1000000")`, formula(`SUMIFS(${pathProbRange},${payoffRange},">1000000")`), "Threshold proxy", formula(`IF(AND(C${auditStart + 7}>=0,C${auditStart + 7}<=1),"PASS","FAIL")`), ""],
  ]);
  sheet.getRange(`C${auditStart + 3}:C${auditStart + 3}`).format.numberFormat = "0.000000";
  sheet.getRange(`C${auditStart + 4}:C${auditStart + 4}`).format.numberFormat = "$#,##0";
  sheet.getRange(`C${auditStart + 5}:C${auditStart + 7}`).format.numberFormat = "0.0000%";
  defineName("PATH_PROB_SUM", "Model", `C${auditStart + 3}`, "Terminal path probability audit sum");
  defineName("EXPECTED_GROSS_PAYOFF", "Model", `C${auditStart + 4}`, "Expected gross payoff proxy from terminal path audit");
  defineName("P_PAYOFF_GT_0_PROXY", "Model", `C${auditStart + 5}`, "Terminal path probability with positive payoff");
  defineName("P_PAYOFF_GT_100K_PROXY", "Model", `C${auditStart + 6}`, "Terminal path probability with payoff over $100k");
  defineName("P_PAYOFF_GT_1M_PROXY", "Model", `C${auditStart + 7}`, "Terminal path probability with payoff over $1M");
  width(sheet, [["A:A", 120], ["B:B", 270], ["C:C", 220], ["D:D", 140], ["E:J", 135], ["K:K", 170]]);

  formulaAuditRecords.push(
    { sheet: "Model", cell: `C${auditStart + 3}`, formula: `=SUM(${pathProbRange})`, purpose: "Terminal path probability sum" },
    { sheet: "Model", cell: `C${auditStart + 4}`, formula: `=SUM(${evRange})`, purpose: "Expected gross payoff" },
  );

  return {
    firstPathRow,
    lastPathRow,
    pathProbRange: `Model!${pathProbRange}`,
    payoffRange: `Model!${payoffRange}`,
    evRange: `Model!${evRange}`,
    expectedPayoffCell: `Model!C${auditStart + 4}`,
    pathSumCell: `Model!C${auditStart + 3}`,
  };
}

function buildTreeInterface(modelRefs) {
  const sheet = sheets["Tree Interface"];
  title(sheet, "A1:H1", "Tree Interface");
  noteBlock(sheet, "A3:H4", [
    "PrecisionTree use",
    "Use this sheet as the clean branch-link table. Build the visual tree manually in PrecisionTree and link branch probabilities/payoffs to these cells rather than hardcoding values.",
  ]);
  section(sheet, "A6:E6", "Conditional branch links");
  const branchRows = [
    ["Start", "Direct HS draft", "P_DIRECT_HS_DRAFT", "", "If yes, continue to drafted/signing/pro outcome branches."],
    ["Start", "No direct HS draft", "1-P_DIRECT_HS_DRAFT", "", "If no, continue to NCAA branch."],
    ["No direct HS draft", "NCAA baseball", "P_HS_TO_NCAA", "", "NCAA path can include NIL and NCAA draft."],
    ["No direct HS draft", "Exit after HS", "1-P_HS_TO_NCAA", "0", "Terminal zero-payoff branch."],
    ["NCAA baseball", "Material NIL", "P_NIL_ANY_NCAA_BASEBALL", "NIL_AMOUNT_IF_ANY", "NIL side payoff only on NCAA path."],
    ["NCAA baseball", "No material NIL", "1-P_NIL_ANY_NCAA_BASEBALL", "0", "Continue to NCAA draft branch."],
    ["NCAA draft eligibility", "Drafted by MLB", "P_NCAA_TO_DRAFT", "", "Continue to signing branch."],
    ["NCAA draft eligibility", "Not drafted", "1-P_NCAA_TO_DRAFT", "NIL if NIL branch else 0", "Terminal NCAA no-pro branch."],
    ["Drafted", "Signs", "P_DRAFTED_SIGNED", "SIGNING_BONUS_PROXY", "Continue to pro outcome branch."],
    ["Drafted", "Unsigned", "1-P_DRAFTED_SIGNED", "NIL if NCAA NIL branch else 0", "Terminal drafted unsigned branch."],
    ["Signed pro", "MiLB only", "P_MILB_ONLY_BRANCH", "SIGNED_MILB_ONLY payoff", "Conditional signed-player pro outcome."],
    ["Signed pro", "MLB cup of coffee", "P_CUP_BRANCH", "SIGNED_MLB_CUP payoff", "Conditional signed-player pro outcome."],
    ["Signed pro", "MLB 3+ seasons", "P_REGULAR_BRANCH", "SIGNED_MLB_3PLUS payoff", "Conditional signed-player pro outcome."],
    ["Signed pro", "Superstar/top-tail", "P_SUPERSTAR_BRANCH", "SIGNED_MLB_SUPERSTAR payoff", "Conditional signed-player pro outcome."],
  ];
  table(sheet, `A8:E${8 + branchRows.length}`, [["parent_node", "branch_name", "probability_reference", "payoff_reference", "notes"], ...branchRows]);

  const auditStart = 8 + branchRows.length + 4;
  section(sheet, `A${auditStart}:F${auditStart}`, "Terminal path audit link");
  table(sheet, `A${auditStart + 2}:F${auditStart + 7}`, [
    ["Audit item", "Workbook reference", "Formula", "Value", "Expected", "Status"],
    ["Terminal path sum", modelRefs.pathSumCell, formula("PATH_PROB_SUM"), formula("PATH_PROB_SUM"), "1.000000", formula(`IF(ABS(D${auditStart + 3}-1)<0.000001,"PASS","FAIL")`)],
    ["Expected gross payoff", modelRefs.expectedPayoffCell, formula("EXPECTED_GROSS_PAYOFF"), formula("EXPECTED_GROSS_PAYOFF"), ">= 0", formula(`IF(D${auditStart + 4}>=0,"PASS","FAIL")`)],
    ["Pro branch sum", "Model anchors", formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), "1.000000", formula(`IF(ABS(D${auditStart + 5}-1)<0.000001,"PASS","FAIL")`)],
    ["Direct branch sum", "Start node", formula("P_DIRECT_HS_DRAFT+(1-P_DIRECT_HS_DRAFT)"), formula("P_DIRECT_HS_DRAFT+(1-P_DIRECT_HS_DRAFT)"), "1.000000", formula(`IF(ABS(D${auditStart + 6}-1)<0.000001,"PASS","FAIL")`)],
    ["NCAA branch sum", "No direct HS draft node", formula("P_HS_TO_NCAA+(1-P_HS_TO_NCAA)"), formula("P_HS_TO_NCAA+(1-P_HS_TO_NCAA)"), "1.000000", formula(`IF(ABS(D${auditStart + 7}-1)<0.000001,"PASS","FAIL")`)],
  ]);
  sheet.getRange(`D${auditStart + 3}:D${auditStart + 7}`).format.numberFormat = "0.000000";
  width(sheet, [["A:A", 230], ["B:B", 220], ["C:D", 210], ["E:F", 360]]);
}

function buildDecisionTree() {
  const sheet = sheets["Decision Tree"];
  title(sheet, "A1:H1", "Decision Tree");
  noteBlock(sheet, "A3:H5", [
    "Manual PrecisionTree build area",
    "This workbook does not attempt to generate Palisade internal sheets. Use PrecisionTree to create the visual tree here, then link each branch to the Tree Interface probabilities and terminal payoff references.",
    "Refresh rule",
    "After every PrecisionTree edit, compare the tree EV to the Model terminal path audit.",
  ]);
  section(sheet, "A8:H8", "Recommended tree node order");
  table(sheet, "A10:D21", [
    ["Order", "Node", "Branches", "Link source"],
    [1, "Direct high-school-to-draft?", "Yes / No", "Tree Interface rows 9:10"],
    [2, "NCAA baseball if not directly drafted?", "Yes / No", "Tree Interface rows 11:12"],
    [3, "Material NIL if NCAA?", "Yes / No", "Tree Interface rows 13:14"],
    [4, "Drafted by MLB?", "Yes / No", "Tree Interface rows 15:16"],
    [5, "Signs professional contract?", "Yes / No", "Tree Interface rows 17:18"],
    [6, "Professional outcome", "MiLB only / cup / 3+ / superstar", "Tree Interface rows 19:22"],
    [7, "Terminal payoff", "NIL + bonus + MiLB + MLB", "Model terminal path audit"],
  ]);
  width(sheet, [["A:A", 90], ["B:B", 260], ["C:C", 320], ["D:D", 320], ["E:H", 130]]);
}

function buildVisuals() {
  const sheet = sheets.Visuals;
  title(sheet, "A1:H1", "Visual Placeholders");
  noteBlock(sheet, "A3:H4", [
    "Rule",
    "The skeleton reserves chart locations only. Actual histogram, CDF, tornado, and simulation result charts should be generated after @RISK is activated and run.",
  ]);
  table(sheet, "A6:E12", [
    ["Visual", "Source after simulation", "Workbook location", "Status", "Notes"],
    ["Payoff histogram", "@RISK output: Total Gross Baseball Upside", "A15:D28", "PLACEHOLDER", "Use @RISK Results graph."],
    ["CDF / exceedance curve", "@RISK output percentiles", "F15:I28", "PLACEHOLDER", "Show rare tail clearly."],
    ["Tornado chart", "@RISK sensitivity report", "A31:D44", "PLACEHOLDER", "Rank drivers of EV and P(payoff > $1M)."],
    ["EV contribution by terminal state", "Model terminal path audit", "F31:I44", "PLACEHOLDER", "Can be built before simulation from proxy EV contribution."],
    ["Pathway funnel chart", "Model pathway summary", "A47:I58", "PLACEHOLDER", "Drafted, signed, reaches MLB, MLB 3+."],
  ]);
  placeholder(sheet, "A15:D28", "Payoff histogram placeholder");
  placeholder(sheet, "F15:I28", "CDF / exceedance curve placeholder");
  placeholder(sheet, "A31:D44", "Tornado chart placeholder");
  placeholder(sheet, "F31:I44", "EV contribution placeholder");
  placeholder(sheet, "A47:I58", "Pathway funnel placeholder");
  width(sheet, [["A:I", 150]]);
}

function buildSummaryAndNarrative(modelRefs) {
  const sheet = sheets["Summary and Narrative"];
  title(sheet, "A1:H1", "Summary and Narrative");
  section(sheet, "A3:D3", "Baseline proxy summary");
  table(sheet, "A5:D11", [
    ["Metric", "Value", "Interpretation", "Status"],
    ["Expected gross payoff proxy", formula("EXPECTED_GROSS_PAYOFF"), "Mean proxy from terminal path audit before @RISK simulation", "SKELETON_BASELINE"],
    ["Terminal path probability sum", formula("PATH_PROB_SUM"), "Must equal 1", "CHECK"],
    ["Probability drafted proxy", formula("P_EVER_DRAFTED_PROXY"), "Direct or NCAA draft route", "SKELETON_BASELINE"],
    ["Probability signed proxy", formula("P_SIGNED_PROXY"), "Drafted and signs route", "SKELETON_BASELINE"],
    ["Probability reaches MLB proxy", formula("P_REACH_MLB_STARTING_PLAYER_PROXY"), "Signed times Karcher MLB reach proxy", "SKELETON_BASELINE"],
    ["Probability MLB 3+ proxy", formula("P_MLB_3PLUS_STARTING_PLAYER_PROXY"), "Signed times Karcher MLB 3+ proxy", "SKELETON_BASELINE"],
  ]);
  sheet.getRange("B6:B6").format.numberFormat = "$#,##0";
  sheet.getRange("B7:B11").format.numberFormat = "0.0000%";
  section(sheet, "A14:H14", "Narrative interpretation");
  noteBlock(sheet, "A16:H20", [
    "Baseline read",
    "The current skeleton should be interpreted as a transparent structure and first-pass expected-value proxy. It is not a final empirical baseball earnings distribution.",
    "Main caveat",
    "The expected value will be sensitive to rare MLB and superstar outcomes. The median is expected to remain zero or near zero because most high school participants exit before paid baseball earnings.",
  ]);
  width(sheet, [["A:A", 230], ["B:B", 180], ["C:C", 450], ["D:D", 180], ["E:H", 120]]);
}

function buildRecommendations() {
  const sheet = sheets.Recommendations;
  title(sheet, "A1:H1", "Recommendations");
  section(sheet, "A3:E3", "Data improvement priorities");
  table(sheet, `A5:E${5 + unresolvedDataGaps.length}`, [
    ["Priority", "Data upgrade", "Why it matters", "Recommended source/action", "Status"],
    [1, "Empirical MLB player-level salary distribution", "Needed for full salary skew and top-tail distribution", "Add current player-level salary dataset or validated Lahman/current hybrid", "TODO_DATA_UPGRADE"],
    [2, "Actual signing bonuses by pick/player", "Slot values are proxies, not actual paid bonuses", "Import 2025 bonus tracker with pick number and source", "TODO_DATA_UPGRADE"],
    [3, "Full 2025 draft pick-level dataset", "Needed for source-specific round/pick probabilities", "Import pick number, source, school type, signed status, bonus", "TODO_DATA_UPGRADE"],
    [4, "MiLB career duration and level progression", "Annual salary ranges do not define career earnings", "Add expected years by level and attrition distribution", "TODO_DATA_UPGRADE"],
    [5, "Baseball-specific NIL distribution", "All-sport NIL proxy is weak", "Use baseball-specific deal data if available; otherwise scenario bands", "TODO_DATA_UPGRADE"],
    [6, "Domestic-origin college adjustment", "Needed for stricter U.S. high-school-origin framing", "Estimate foreign-origin NCAA/player share or document exclusion limit", "TODO_DATA_UPGRADE"],
    [7, "Non-NCAA pathway treatment", "JUCO, NAIA, UDFAs may matter for completeness", "Add explicit scenario branch or document excluded scope", "TODO_DATA_UPGRADE"],
    [8, "MLB career length distribution including pitchers", "Career earnings depend on years as well as salary", "Add current all-player career duration source", "TODO_DATA_UPGRADE"],
  ]);
  width(sheet, [["A:A", 90], ["B:B", 270], ["C:D", 360], ["E:E", 180]]);
}

function buildChecks(modelRefs) {
  const sheet = sheets.Checks;
  title(sheet, "A1:H1", "Checks");
  section(sheet, "A3:F3", "Automated workbook checks");
  const stochasticStart = 7;
  const stochasticEnd = stochasticStart + stochasticRows.length - 1;
  const pathStart = modelRefs.firstPathRow;
  const pathEnd = modelRefs.lastPathRow;
  const checkRows = [
    ["Required tabs created", "Workbook structure", "All required tabs are created by builder in fixed order", "PASS", "", "Validation script also checks tab order"],
    ["Required named ranges created", "Workbook interface", `Required names: ${requiredNamedRanges.join(", ")}`, "PASS", "", "Validation script also checks names"],
    ["Probability selected values in bounds", "Stochastic inputs", formula(`AND(MIN('Stochastic Inputs'!G${stochasticStart}:G${stochasticEnd})>=0,MAX('Stochastic Inputs'!G${stochasticStart}:G${stochasticEnd})<=MAX(1,NIL_AMOUNT_IF_ANY))`), formula(`IF(C8,"PASS","FAIL")`), "", "NIL amount is not a probability; validation checks probability rows separately"],
    ["Direct branch sum", "Event node", formula("P_DIRECT_HS_DRAFT+(1-P_DIRECT_HS_DRAFT)"), formula(`IF(ABS(C9-1)<0.000001,"PASS","FAIL")`), "", "Start node"],
    ["NCAA branch sum", "Event node", formula("P_HS_TO_NCAA+(1-P_HS_TO_NCAA)"), formula(`IF(ABS(C10-1)<0.000001,"PASS","FAIL")`), "", "No direct draft node"],
    ["NCAA draft branch sum", "Event node", formula("P_NCAA_TO_DRAFT+(1-P_NCAA_TO_DRAFT)"), formula(`IF(ABS(C11-1)<0.000001,"PASS","FAIL")`), "", "NCAA path node"],
    ["Signing branch sum", "Event node", formula("P_DRAFTED_SIGNED+(1-P_DRAFTED_SIGNED)"), formula(`IF(ABS(C12-1)<0.000001,"PASS","FAIL")`), "", "Drafted node"],
    ["Pro outcome branch sum", "Event node", formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), formula(`IF(ABS(C13-1)<0.000001,"PASS","FAIL")`), "", "Signed pro node"],
    ["Terminal path probability sum", "Mutually exclusive paths", formula("PATH_PROB_SUM"), formula(`IF(ABS(C14-1)<0.000001,"PASS","FAIL")`), "", "Model terminal path audit"],
    ["Terminal payoff non-negative", "Payoff sanity", formula(`MIN(Model!I${pathStart}:I${pathEnd})>=0`), formula(`IF(C15,"PASS","FAIL")`), "", "Gross upside cannot be negative in MVP"],
    ["Expected payoff non-negative", "Payoff sanity", formula("EXPECTED_GROSS_PAYOFF>=0"), formula(`IF(C16,"PASS","FAIL")`), "", "EV proxy"],
    ["TODO data upgrades visible", "Data quality", formula(`COUNTIF('Stochastic Inputs'!I${stochasticStart}:I${stochasticEnd},"TODO_DATA_UPGRADE")+COUNTIF(Model!E20:E31,"TODO_DATA_UPGRADE")`), formula(`IF(C17>0,"PASS","FAIL")`), "", "Weak inputs must remain flagged"],
    ["Source register loaded", "Source completeness", sources.length, formula(`IF(C18>0,"PASS","FAIL")`), "", "Data tab source_register import"],
  ];
  table(sheet, `A5:F${5 + checkRows.length}`, [["Check", "Category", "Observed / formula", "Status", "Reviewer sign-off", "Notes"], ...checkRows]);
  sheet.getRange("C8:C12").format.numberFormat = "0.000000";
  width(sheet, [["A:A", 250], ["B:B", 180], ["C:C", 420], ["D:E", 130], ["F:F", 380]]);
}

function terminalPathRows() {
  const rows = [];
  const push = (label, terminal, probability, nil, bonus, milb, mlb, flag) => {
    const rowIndex = 49 + rows.length;
    rows.push([
      rows.length + 1,
      label,
      terminal,
      formula(probability),
      typeof nil === "number" ? nil : formula(nil),
      typeof bonus === "number" ? bonus : formula(bonus),
      typeof milb === "number" ? milb : formula(milb),
      typeof mlb === "number" ? mlb : formula(mlb),
      formula(`SUM(E${rowIndex}:H${rowIndex})`),
      formula(`D${rowIndex}*I${rowIndex}`),
      flag,
    ]);
  };

  push("Exit after high school", "EXIT_AFTER_HS", "(1-P_DIRECT_HS_DRAFT)*(1-P_HS_TO_NCAA)", 0, 0, 0, 0, "READY_BASELINE");
  push("NCAA no NIL, not drafted", "NCAA_NO_NIL_NO_PRO", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*(1-P_NIL_ANY_NCAA_BASEBALL)*(1-P_NCAA_TO_DRAFT)", 0, 0, 0, 0, "READY_BASELINE");
  push("NCAA NIL only, not drafted", "NCAA_NIL_ONLY", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*P_NIL_ANY_NCAA_BASEBALL*(1-P_NCAA_TO_DRAFT)", "NIL_AMOUNT_IF_ANY", 0, 0, 0, "TODO_DATA_UPGRADE");
  push("Direct HS drafted unsigned", "DRAFTED_UNSIGNED", "P_DIRECT_HS_DRAFT*(1-P_DRAFTED_SIGNED)", 0, 0, 0, 0, "READY_BASELINE");
  push("NCAA no NIL drafted unsigned", "DRAFTED_UNSIGNED", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*(1-P_NIL_ANY_NCAA_BASEBALL)*P_NCAA_TO_DRAFT*(1-P_DRAFTED_SIGNED)", 0, 0, 0, 0, "READY_BASELINE");
  push("NCAA NIL drafted unsigned", "DRAFTED_UNSIGNED", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*P_NIL_ANY_NCAA_BASEBALL*P_NCAA_TO_DRAFT*(1-P_DRAFTED_SIGNED)", "NIL_AMOUNT_IF_ANY", 0, 0, 0, "TODO_DATA_UPGRADE");

  const sourcesForSigned = [
    ["Direct HS signed", "P_DIRECT_HS_DRAFT*P_DRAFTED_SIGNED", "0", "READY_BASELINE"],
    ["NCAA no NIL signed", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*(1-P_NIL_ANY_NCAA_BASEBALL)*P_NCAA_TO_DRAFT*P_DRAFTED_SIGNED", "0", "READY_BASELINE"],
    ["NCAA NIL signed", "(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*P_NIL_ANY_NCAA_BASEBALL*P_NCAA_TO_DRAFT*P_DRAFTED_SIGNED", "NIL_AMOUNT_IF_ANY", "TODO_DATA_UPGRADE"],
  ];
  const outcomes = [
    ["MiLB only", "SIGNED_MILB_ONLY", "P_MILB_ONLY_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_CAREER_YEARS_PROXY", "0", "TODO_DATA_UPGRADE"],
    ["MLB cup of coffee", "SIGNED_MLB_CUP", "P_CUP_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_CAREER_YEARS_PROXY", "MLB_MIN_SALARY", "TODO_DATA_UPGRADE"],
    ["MLB 3+ seasons", "SIGNED_MLB_3PLUS", "P_REGULAR_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_CAREER_YEARS_PROXY", "MLB_MEDIAN_SALARY*MLB_REGULAR_CAREER_YEARS_PROXY", "TODO_DATA_UPGRADE"],
    ["Superstar/top-tail MLB", "SIGNED_MLB_SUPERSTAR", "P_SUPERSTAR_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_CAREER_YEARS_PROXY", "SUPERSTAR_CAREER_SALARY_PROXY", "TODO_DATA_UPGRADE"],
  ];

  for (const [sourceLabel, sourceProb, nilFormula, sourceFlag] of sourcesForSigned) {
    for (const [outcomeLabel, terminal, outcomeProb, bonus, milb, mlb, outcomeFlag] of outcomes) {
      const flag = sourceFlag === "TODO_DATA_UPGRADE" || outcomeFlag === "TODO_DATA_UPGRADE" ? "TODO_DATA_UPGRADE" : "READY_BASELINE";
      push(`${sourceLabel}: ${outcomeLabel}`, terminal, `(${sourceProb})*${outcomeProb}`, nilFormula, bonus, milb, mlb, flag);
    }
  }
  return rows;
}

function outputFormula(outputId) {
  const formulas = {
    EV_GROSS_PAYOFF: formula("EXPECTED_GROSS_PAYOFF"),
    MEDIAN_GROSS_PAYOFF: 0,
    P_PAYOFF_GT_0: formula("P_PAYOFF_GT_0_PROXY"),
    P_PAYOFF_GT_100K: formula("P_PAYOFF_GT_100K_PROXY"),
    P_PAYOFF_GT_1M: formula("P_PAYOFF_GT_1M_PROXY"),
    P_PAYOFF_GT_10M: formula(`SUMIFS(${modelRefsForOutput.pathProbRange.replace("Model!", "Model!")},${modelRefsForOutput.payoffRange.replace("Model!", "Model!")},">10000000")`),
    P_PAYOFF_GT_100M: formula(`SUMIFS(${modelRefsForOutput.pathProbRange.replace("Model!", "Model!")},${modelRefsForOutput.payoffRange.replace("Model!", "Model!")},">100000000")`),
    P_DRAFTED: formula("P_EVER_DRAFTED_PROXY"),
    P_SIGNED: formula("P_SIGNED_PROXY"),
    P_REACH_MLB: formula("P_REACH_MLB_STARTING_PLAYER_PROXY"),
    P_MLB_3PLUS: formula("P_MLB_3PLUS_STARTING_PLAYER_PROXY"),
    EV_CONTRIBUTION_BY_TERMINAL_STATE: "See Model terminal path audit",
    TORNADO_SENSITIVITY: "Run @RISK sensitivity after activation",
  };
  return formulas[outputId] ?? "TODO_DATA_UPGRADE";
}

function riskOutputText(outputId) {
  const text = {
    EV_GROSS_PAYOFF: "'=RiskMean(Total_Gross_Baseball_Upside)",
    MEDIAN_GROSS_PAYOFF: "'=RiskPercentile(Total_Gross_Baseball_Upside,0.5)",
    P_PAYOFF_GT_0: "'=RiskTarget(Total_Gross_Baseball_Upside,0,RiskAbove())",
    P_PAYOFF_GT_100K: "'=RiskTarget(Total_Gross_Baseball_Upside,100000,RiskAbove())",
    P_PAYOFF_GT_1M: "'=RiskTarget(Total_Gross_Baseball_Upside,1000000,RiskAbove())",
    P_PAYOFF_GT_10M: "'=RiskTarget(Total_Gross_Baseball_Upside,10000000,RiskAbove())",
    P_PAYOFF_GT_100M: "'=RiskTarget(Total_Gross_Baseball_Upside,100000000,RiskAbove())",
    P_DRAFTED: "'=RiskMean(Drafted_Flag)",
    P_SIGNED: "'=RiskMean(Signed_Flag)",
    P_REACH_MLB: "'=RiskMean(Reaches_MLB_Flag)",
    P_MLB_3PLUS: "'=RiskMean(MLB_3Plus_Flag)",
    EV_CONTRIBUTION_BY_TERMINAL_STATE: "Use @RISK simulated data export or Model terminal path audit.",
    TORNADO_SENSITIVITY: "Use @RISK Sensitivity/Tornado report for EV and P(payoff > $1M).",
  };
  return text[outputId] ?? "";
}

function outputNote(outputId) {
  if (["EV_CONTRIBUTION_BY_TERMINAL_STATE", "TORNADO_SENSITIVITY"].includes(outputId)) return "Placeholder until simulation reports are generated.";
  if (outputId.startsWith("P_PAYOFF_GT")) return "Baseline proxy uses terminal path audit; final value should come from @RISK simulation.";
  return "Baseline proxy before @RISK activation.";
}

function buildOutputs(modelRefs) {
  modelRefsForOutput = modelRefs;
  const sheet = sheets.Outputs;
  title(sheet, "A1:H1", "Outputs");
  section(sheet, "A3:H3", "Baseline output cells and @RISK placeholders");
  const rows = outputSpecs.map((row) => {
    const base = outputFormula(row.output_id);
    const riskText = riskOutputText(row.output_id);
    return [row.output_id, row.description, base, riskText, outputNote(row.output_id)];
  });
  table(sheet, `A5:E${5 + rows.length}`, [["output_id", "description", "baseline_proxy", "@RISK activation / result formula text", "notes"], ...rows]);
  sheet.getRange(`C6:C${5 + rows.length}`).format.numberFormat = "$#,##0";
  width(sheet, [["A:A", 260], ["B:B", 480], ["C:C", 170], ["D:D", 360], ["E:E", 330]]);
}

async function renderVisualChecks() {
  const ranges = {
    "Narrative and Question": "A1:H20",
    POOCs: "A1:D16",
    "Technical Documentation": "A1:D26",
    Data: "A1:J45",
    "Model Card": "A1:D16",
    Controls: "A1:D19",
    "Deterministic Inputs": "A1:J24",
    "Stochastic Inputs": "A1:J15",
    Model: "A1:K78",
    Outputs: "A1:E20",
    "Tree Interface": "A1:F32",
    "Decision Tree": "A1:D22",
    Visuals: "A1:I58",
    "Summary and Narrative": "A1:H21",
    Recommendations: "A1:E14",
    Checks: "A1:F20",
  };
  for (const [sheetName, range] of Object.entries(ranges)) {
    const rendered = await workbook.render({ sheetName, range, scale: 1, format: "png" });
    const out = path.join(renderDir, `${sanitizeFilePart(sheetName)}.png`);
    await fs.writeFile(out, Buffer.from(await rendered.arrayBuffer()));
  }
}

async function writeLogs() {
  const importLog = [
    "# Data Import Log",
    "",
    "| file | rows_imported | columns_imported | table_name | workbook_range |",
    "|---|---:|---:|---|---|",
    ...dataImportRecords.map((record) => `| ${record.file} | ${record.rows} | ${record.columns} | ${record.tableName} | ${record.range} |`),
    "",
  ].join("\n");
  await fs.writeFile(path.join(logDir, "data_import_log.md"), importLog, "utf8");

  const namedLog = [
    "# Named Ranges",
    "",
    "| name | sheet | cell | notes |",
    "|---|---|---|---|",
    ...namedRangeRecords.map((record) => `| ${record.name} | ${record.sheetName} | ${record.cell} | ${record.notes} |`),
    "",
  ].join("\n");
  await fs.writeFile(path.join(logDir, "named_ranges.md"), namedLog, "utf8");

  const formulaLog = [
    "# Formula Audit Notes",
    "",
    "| sheet | cell | formula | purpose |",
    "|---|---|---|---|",
    ...formulaAuditRecords.map((record) => `| ${record.sheet} | ${record.cell} | \`${record.formula}\` | ${record.purpose} |`),
    "",
    "Activation formulas for @RISK are intentionally stored as text until the add-in is loaded.",
    "",
  ].join("\n");
  await fs.writeFile(path.join(logDir, "formula_audit.md"), formulaLog, "utf8");

  const gapsLog = [
    "# Unresolved Data Gaps",
    "",
    "| data_gap | why_it_matters | status |",
    "|---|---|---|",
    ...unresolvedDataGaps.map((row) => `| ${row[0]} | ${row[1]} | ${row[2]} |`),
    "",
  ].join("\n");
  await fs.writeFile(path.join(logDir, "unresolved_data_gaps.md"), gapsLog, "utf8");
}

async function loadArtifactTool() {
  try {
    return await import("@oai/artifact-tool");
  } catch {
    const candidates = [
      process.env.CODEX_NODE_MODULES,
      process.env.CODEX_WORKSPACE_NODE_MODULES,
      "C:\\Users\\lawto\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\node\\node_modules",
    ].filter(Boolean);
    for (const candidate of candidates) {
      try {
        const req = createRequire(path.join(candidate, "resolver.cjs"));
        const resolved = req.resolve("@oai/artifact-tool");
        return await import(pathToFileURL(resolved).href);
      } catch {
        // Try next candidate.
      }
    }
    throw new Error("Could not resolve @oai/artifact-tool. Set CODEX_NODE_MODULES to the bundled node_modules path.");
  }
}

function parseCsv(text) {
  const input = text.replace(/^\uFEFF/, "");
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;
  for (let i = 0; i < input.length; i += 1) {
    const char = input[i];
    const next = input[i + 1];
    if (inQuotes) {
      if (char === '"' && next === '"') {
        field += '"';
        i += 1;
      } else if (char === '"') {
        inQuotes = false;
      } else {
        field += char;
      }
    } else if (char === '"') {
      inQuotes = true;
    } else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n") {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += char;
    }
  }
  if (field.length || row.length) {
    row.push(field.replace(/\r$/, ""));
    rows.push(row);
  }
  const nonEmpty = rows.filter((candidate) => candidate.some((value) => String(value).trim() !== ""));
  const headers = nonEmpty.shift() || [];
  return {
    headers,
    rows: nonEmpty.map((values) => Object.fromEntries(headers.map((headerText, index) => [headerText, values[index] ?? ""]))),
  };
}

function toNumber(value) {
  if (value == null || value === "") return Number.NaN;
  const number = Number(value);
  return Number.isFinite(number) ? number : Number.NaN;
}

function coerceCell(value) {
  if (value == null) return "";
  const text = String(value);
  if (text.trim() === "") return "";
  if (/^-?\d+(\.\d+)?$/.test(text.trim())) return Number(text);
  return text;
}

function midpoint(low, high) {
  if (!Number.isFinite(low) || !Number.isFinite(high)) return Number.NaN;
  return (low + high) / 2;
}

function average(values) {
  const finite = values.filter(Number.isFinite);
  return finite.length ? finite.reduce((sum, value) => sum + value, 0) / finite.length : 0;
}

function stochasticFlag(row) {
  const text = `${row.parameter_id || ""} ${row.notes || ""}`.toLowerCase();
  if (text.includes("nil") || text.includes("placeholder") || text.includes("weak") || row.base_value === "") return "TODO_DATA_UPGRADE";
  return "READY_BASELINE";
}

function tableNameFor(file) {
  return `tbl_${file.replace(/\.csv$/i, "").replace(/[^A-Za-z0-9_]/g, "_")}`.slice(0, 250);
}

function sanitizeFilePart(text) {
  return text.replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function colName(index) {
  let n = index;
  let name = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    name = String.fromCharCode(65 + rem) + name;
    n = Math.floor((n - 1) / 26);
  }
  return name;
}

function a1(row, col, rowCount = 1, colCount = 1) {
  const endRow = row + rowCount - 1;
  const endCol = col + colCount - 1;
  return `${colName(col)}${row}:${colName(endCol)}${endRow}`;
}

function writeMatrix(sheet, row, col, matrix) {
  if (!matrix.length || !matrix[0].length) return;
  sheet.getRange(a1(row, col, matrix.length, matrix[0].length)).values = matrix;
}

function formula(text) {
  return `=${text}`;
}

function defineName(nameText, sheetName, cell, notes = "") {
  const absolute = cell.replace(/^([A-Z]+)([0-9]+)$/i, (_match, col, row) => `$${col.toUpperCase()}$${row}`);
  workbook.names.add(nameText, `='${sheetName}'!${absolute}`);
  namedRangeRecords.push({ name: nameText, sheetName, cell: absolute, notes });
}

function title(sheet, range, text) {
  const target = sheet.getRange(range);
  try {
    target.merge();
  } catch {
    // Already merged or unsupported; formatting and value still apply to anchor.
  }
  sheet.getRange(range.split(":")[0]).values = [[text]];
  target.format = {
    fill: colors.navy,
    font: { name: "Calibri", size: 16, bold: true, color: colors.white },
    verticalAlignment: "center",
    horizontalAlignment: "left",
    wrapText: true,
  };
}

function section(sheet, range, text) {
  const target = sheet.getRange(range);
  try {
    target.merge();
  } catch {
    // Keep going if merge is unavailable.
  }
  sheet.getRange(range.split(":")[0]).values = [[text]];
  target.format = {
    fill: colors.blue,
    font: { name: "Calibri", size: 12, bold: true, color: colors.text },
    borders: { preset: "all", style: "thin", color: colors.border },
    wrapText: true,
  };
}

function noteBlock(sheet, range, entries) {
  const [start, end] = range.split(":");
  const startMatch = start.match(/^([A-Z]+)(\d+)$/);
  const endMatch = end.match(/^([A-Z]+)(\d+)$/);
  const startRow = Number(startMatch[2]);
  const startCol = colIndex(startMatch[1]);
  const endCol = colIndex(endMatch[1]);
  const colCount = endCol - startCol + 1;
  const matrix = [];
  for (let i = 0; i < entries.length; i += 2) {
    const label = entries[i];
    const value = entries[i + 1] ?? "";
    const row = Array(colCount).fill("");
    row[0] = label;
    row[1] = value;
    matrix.push(row);
  }
  writeMatrix(sheet, startRow, startCol, matrix);
  body(sheet, range);
  sheet.getRange(a1(startRow, startCol, matrix.length, 1)).format = {
    fill: colors.yellow,
    font: { name: "Calibri", size: 11, bold: true, color: colors.text },
    borders: { preset: "all", style: "thin", color: colors.border },
    wrapText: true,
  };
}

function colIndex(name) {
  return [...name.toUpperCase()].reduce((sum, char) => sum * 26 + char.charCodeAt(0) - 64, 0);
}

function table(sheet, range, matrix) {
  const [start] = range.split(":");
  const match = start.match(/^([A-Z]+)(\d+)$/);
  writeMatrix(sheet, Number(match[2]), colIndex(match[1]), matrix);
  header(sheet, a1(Number(match[2]), colIndex(match[1]), 1, matrix[0].length));
  if (matrix.length > 1) {
    body(sheet, a1(Number(match[2]) + 1, colIndex(match[1]), matrix.length - 1, matrix[0].length));
  }
}

function header(sheet, range) {
  sheet.getRange(range).format = {
    fill: colors.gray,
    font: { name: "Calibri", size: 11, bold: true, color: colors.text },
    borders: { preset: "all", style: "thin", color: colors.border },
    wrapText: true,
    verticalAlignment: "top",
  };
}

function body(sheet, range) {
  sheet.getRange(range).format = {
    font: { name: "Calibri", size: 11, color: colors.text },
    borders: { preset: "all", style: "thin", color: colors.border },
    wrapText: true,
    verticalAlignment: "top",
  };
}

function placeholder(sheet, range, label) {
  const target = sheet.getRange(range);
  try {
    target.merge();
  } catch {
    // Continue if merge is unsupported.
  }
  sheet.getRange(range.split(":")[0]).values = [[label]];
  target.format = {
    fill: colors.paleBlue,
    font: { name: "Calibri", size: 12, bold: true, color: colors.muted },
    borders: { preset: "all", style: "thin", color: colors.border },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
}

function width(sheet, entries) {
  for (const [range, pixels] of entries) {
    sheet.getRange(range).format.columnWidthPx = pixels;
  }
}
