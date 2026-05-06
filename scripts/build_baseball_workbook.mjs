import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, "..");
const packageDir = path.join(projectRoot, "pro_baseball_upside_model_codex_package");
const seedDataDir = path.join(packageDir, "data");
const outputDir = path.join(projectRoot, "outputs");
const modelReadyDir = path.join(outputDir, "model_ready");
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

const seedCsvFiles = [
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

const modelReadyCsvFiles = [
  "transition_probabilities.csv",
  "direct_hs_draft_rate_inputs.csv",
  "draft_pick_level_2025.csv",
  "draft_source_distribution.csv",
  "signing_probability_by_source_round.csv",
  "signing_probability_sabr_karcher_prior.csv",
  "signing_bonus_distribution.csv",
  "drafted_to_mlb_probability.csv",
  "drafted_to_mlb_probability_sabr_karcher_prior.csv",
  "drafted_to_mlb_probability_modern_vs_karcher.csv",
  "drafted_to_mlb_modern_validation.csv",
  "historical_draft_signing_status_2012_2025.csv",
  "signing_probability_modern_by_source_round.csv",
  "drafted_to_mlb_signed_modern_validation.csv",
  "retrosheet_mlb_career_role_validation_2012_2016.csv",
  "milb_payoff_inputs.csv",
  "milb_level_progression_2012_2016.csv",
  "mlb_salary_distribution_inputs.csv",
  "salary_escalation_inputs.csv",
  "career_length_distribution.csv",
  "superstar_tail_inputs.csv",
  "nil_scenario_inputs.csv",
  "nil_baseball_player_level_research_register.csv",
  "draft_pick_bio_status_2025.csv",
  "data_quality_register.csv",
  "model_card_inputs.csv",
];

const embeddedModelReadyCsvFiles = new Set([
  "transition_probabilities.csv",
  "direct_hs_draft_rate_inputs.csv",
  "signing_bonus_distribution.csv",
  "drafted_to_mlb_probability.csv",
  "milb_payoff_inputs.csv",
  "mlb_salary_distribution_inputs.csv",
  "salary_escalation_inputs.csv",
  "career_length_distribution.csv",
  "superstar_tail_inputs.csv",
  "nil_scenario_inputs.csv",
  "data_quality_register.csv",
  "model_card_inputs.csv",
]);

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
  "P_MLB_1_TO_3_BRANCH",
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

const seedImportEntries = await loadCsvEntries(seedCsvFiles, seedDataDir, "seed");
const modelReadyImportEntries = await loadCsvEntries(modelReadyCsvFiles, modelReadyDir, "model_ready");
const importEntries = [...seedImportEntries, ...modelReadyImportEntries];

const csvData = Object.fromEntries(seedImportEntries.map((entry) => [entry.file, entry.parsed]));
const modelReadyData = Object.fromEntries(modelReadyImportEntries.map((entry) => [entry.file, entry.parsed]));

const seedInputs = csvData["seed_inputs.csv"].rows;
const seedStochasticRows = csvData["transition_probabilities_seed.csv"].rows;
const terminalStates = csvData["terminal_states.csv"].rows;
const outputSpecs = csvData["outputs_spec.csv"].rows;
const sources = csvData["source_register.csv"].rows;

const deterministicRows = seedInputs.filter((row) =>
  ["published_current", "derived_current"].includes(String(row.evidence_tier || "").trim()),
);

const modelReadyAnchors = buildModelReadyAnchors();
const stochasticRows = buildWorkbookStochasticRows();
const signingBonusProxy = modelReadyAnchors.signingBonusProxy;
const milbAnnualSalaryProxy = modelReadyAnchors.milbAnnualSalaryProxy;
const reachMlbProxy = modelReadyAnchors.reachMlbProxy;
const mlb3PlusProxy = modelReadyAnchors.mlb3PlusProxy;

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
  ["Direct high-school draft denominator", "MLB Stats API supplies the 2021-2025 draft numerator, but the denominator still uses total NFHS participants divided by four. Acquire grade-level/senior baseball participant counts from NFHS or state associations.", "TODO_DATA_UPGRADE"],
  ["Exact MiLB service time", "MLB Stats API level-season progression is now acquired, but it is still a game-weighted level-season proxy rather than exact payroll service days.", "TODO_DATA_UPGRADE"],
  ["Pitcher / position-player splits", "Retrosheet role validation is imported for review, but production probabilities and career-length assumptions remain all-player.", "TODO_DATA_UPGRADE"],
  ["Player-level baseball NIL actuals", "NIL remains a sensitivity-only input because public player-level baseball amounts are incomplete.", "TODO_DATA_UPGRADE"],
  ["2025 draftee bio/current status enrichment", "Imported 2025 bio/status should not be used as mature outcome evidence.", "TODO_DATA_UPGRADE"],
  ["College baseball domestic-origin filter", "Needed to isolate U.S. high-school-origin players more carefully.", "TODO_DATA_UPGRADE"],
  ["Non-NCAA pathway treatment", "JUCO, NAIA, undrafted free agents, and other paths need either data or scenario treatment.", "TODO_DATA_UPGRADE"],
  ["Complete MLB career earnings below top 100", "Superstar tail is anchored to Spotrac top-100 career earnings; lower-tail career earnings still use current salary and career-length proxies.", "TODO_DATA_UPGRADE"],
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
    ["Direct high-school-to-pro pathway", "Scholarship value and foreign/independent league pathways", "@RISK stochastic inputs for uncertainty and payoff skew", "Direct high school draft rate uses MLB Stats API numerator and NFHS senior-cohort approximation"],
    ["Draft signing bonus", "International amateur free-agent pathway", "Gross baseball earnings, not welfare or net lifetime utility", "NIL evidence is weak and all-sport"],
    ["Minor league and MLB salary", "Non-NCAA path in baseline except scenario notes", "Expected value plus distributional outputs", "Exact MiLB service time and pitcher/position splits remain upgrade-gated"],
    ["Superstar/top-tail MLB payoff", "", "Rare-event tail outcomes should remain visible", "Top-100 tail is imported; lower-tail career earnings remain incomplete"],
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
    ["Pathway", "Direct high-school-to-draft pathway", "Modeled before NCAA to avoid double counting", "Uses MLB Stats API numerator with NFHS denominator proxy"],
    ["Pathway", "Drafted but unsigned", "Terminal state with no signing bonus", "NIL may apply only on NCAA path"],
    ["Pathway", "Signed pro / MiLB only", "Pro terminal outcome", "Uses MiLB salary proxy pending career-duration data"],
    ["Pathway", "Signed pro / reaches MLB briefly", "Pro terminal outcome", "Uses MLB minimum salary and cup career-length proxy"],
    ["Pathway", "Signed pro / MLB 1-3 seasons", "Pro terminal outcome", "Uses MLB median salary and 1-3 career-length proxy"],
    ["Pathway", "Signed pro / MLB 3+ seasons", "Pro terminal outcome", "Uses MLB median salary and 3+ career-length proxy"],
    ["Pathway", "Superstar/top-tail MLB", "Top-tail terminal outcome", "Uses Spotrac top-100 career earnings tail"],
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
    ["Direct draft", "Named range P_DIRECT_HS_DRAFT", "2025 MLB Stats API HS picks / estimated NFHS senior cohort; stochastic support from 2021-2025 rates", "Keep source value separate from selected input"],
    ["NCAA path", "Named range P_HS_TO_NCAA", "NCAA 8.8% approximation", "Do not treat as longitudinal certainty"],
    ["NCAA draft", "Named range P_NCAA_TO_DRAFT", "NCAA 4.9% draft-eligible approximation", "Bound within [0,1]"],
    ["Draft signing", "Named range P_DRAFTED_SIGNED", "Modern public signed-status acquisition", "Round/source detail remains imported as source table"],
    ["NIL", "Scenario input", "Core model uses nil_off; sensitivity rows stay imported", "Do not promote weak NIL actuals into baseline"],
    ["MLB salary", "Payoff anchors", "AP 2026 player-level distribution inputs", "Career earnings below top 100 remain upgrade-gated"],
    ["PrecisionTree", "Tree Interface", "Conditional branch table plus terminal path audit", "Do not hardcode branch values in visual tree"],
    ["@RISK", "Stochastic Inputs and Outputs", "Activation formulas are visible as text", "Workbook opens cleanly without add-in"],
    ["Model-ready imports", "Data tab and data_import_log.md", "outputs/model_ready/*.csv tables import separately from seed/support tables", "Only validated anchors are promoted into core model logic"],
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
  title(sheet, "A1:J1", "Imported Seed and Model-Ready Data");

  section(sheet, "A3:H3", "Import manifest");
  const manifestHeaders = ["source_group", "file", "rows", "columns", "workbook_storage", "workbook_range", "source_path", "promotion_rule"];
  const manifestRows = importEntries.map((entry) => [
    entry.sourceGroup,
    entry.file,
    entry.parsed.rows.length,
    entry.parsed.headers.length,
    shouldEmbedDataTable(entry) ? "embedded_support_table" : "external_source_table",
    shouldEmbedDataTable(entry) ? "See data_import_log.md" : "External only",
    relativePath(entry.fullPath),
    entry.sourceGroup === "model_ready"
      ? shouldEmbedDataTable(entry)
        ? "Embedded because it directly supports promoted workbook anchors."
        : "Kept outside workbook; row count and path are validated, but source rows remain in outputs/model_ready/."
      : "Legacy seed/support table embedded for workbook portability.",
  ]);
  table(sheet, `A5:H${5 + manifestRows.length}`, [manifestHeaders, ...manifestRows]);
  sheet.getRange(`C6:D${5 + manifestRows.length}`).format.numberFormat = "#,##0";

  let row = 5 + manifestRows.length + 4;
  section(sheet, a1(row, 1, 1, 8), "Embedded support tables");
  row += 2;
  for (const entry of importEntries) {
    if (!shouldEmbedDataTable(entry)) {
      dataImportRecords.push({
        sourceGroup: entry.sourceGroup,
        file: entry.file,
        rows: entry.parsed.rows.length,
        columns: entry.parsed.headers.length,
        tableName: "external_source_table",
        range: "External only",
        sourcePath: relativePath(entry.fullPath),
      });
      continue;
    }
    const parsed = entry.parsed;
    const headers = parsed.headers;
    const rows = parsed.rows;
    const cols = Math.max(headers.length, 1);
    const titleRange = a1(row, 1, 1, Math.min(Math.max(cols, 5), 10));
    section(sheet, titleRange, `${entry.sourceGroup}/${entry.file} (${rows.length} rows)`);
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
    const tableName = tableNameForImport(entry);
    try {
      const tableObj = sheet.tables.add(tableRange, true, tableName);
      tableObj.style = "TableStyleMedium2";
    } catch (error) {
      console.warn(`WARN table add failed for ${entry.sourceGroup}/${entry.file}: ${error.message}`);
    }
    dataImportRecords.push({
      sourceGroup: entry.sourceGroup,
      file: entry.file,
      rows: rows.length,
      columns: headers.length,
      tableName,
      range: `Data!${tableRange}`,
      sourcePath: relativePath(entry.fullPath),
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
    ["Baseline data readiness", "HS denominator, NCAA rate, NCAA draft rate, modern signing, signed-cohort MLB outcomes, AP salaries, actual bonuses, MiLB duration proxy", "Defensible v1 baseline", "Not final empirical model"],
    ["Data upgrades", "exact MiLB service time, pitcher/position splits, NIL actuals, 2025 enrichment, domestic filter, non-NCAA paths", "Explicit TODO flags", "Do not treat limited data as final"],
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
    ["NIL toggle", false, "NIL_OFF_BASELINE", "Core pathway uses nil_off; NIL scenario rows remain imported for sensitivity."],
    ["Non-NCAA college path", false, "TODO_DATA_UPGRADE", "Scenario extension only until data are added."],
    ["MLB salary model", "AP player-level distribution", "READY_BASELINE", "Model imports current AP salary distribution inputs."],
    ["Superstar definition", "Spotrac top-100 career earnings", "READY_WITH_LIMITATIONS", "Superstar tail is empirical for the top 100, not full lower-tail career earnings."],
    ["MiLB duration basis", "Chadwick pro-span proxy", "READY_WITH_LIMITATIONS", "Duration by terminal state is imported; exact MiLB service time remains upgrade-gated."],
    ["MiLB level progression source", "MLB Stats API cache acquired", "READY_WITH_LIMITATIONS", "Use only as game-weighted level-season proxy; Chadwick duration remains active until model impact is reviewed."],
    ["Pitcher / position splits", "Review only", "TODO_DATA_UPGRADE", "Retrosheet validation rows are imported but not used in production anchors."],
    ["2025 bio/status", "Enrichment only", "TODO_DATA_UPGRADE", "Do not use 2025 status as mature outcome evidence."],
    ["@RISK activation", "Manual", "READY_BASELINE", "Activation formulas are visible as text so workbook opens cleanly without @RISK."],
    ["PrecisionTree activation", "Manual", "READY_BASELINE", "Use Tree Interface branch links; do not copy Palisade hidden sheets."],
  ]);
  sheet.getRange("B5:B5").format.numberFormat = "0";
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
    ["Direct HS draft", formula("P_DIRECT_HS_DRAFT"), "P_DIRECT_HS_DRAFT", "Direct high-school-to-pro branch", "TODO_DATA_UPGRADE", "2025 MLB Stats API numerator / NFHS senior-cohort proxy; keep denominator upgrade explicit."],
    ["HS to NCAA", formula("P_HS_TO_NCAA"), "P_HS_TO_NCAA", "College branch after no direct draft", "READY_BASELINE", "NCAA participation approximation from model-ready transitions."],
    ["NCAA to draft", formula("P_NCAA_TO_DRAFT"), "P_NCAA_TO_DRAFT", "NCAA draft branch", "READY_BASELINE", "NCAA draft-eligible approximation from model-ready transitions."],
    ["Drafted signs", formula("P_DRAFTED_SIGNED"), "P_DRAFTED_SIGNED", "Drafted-to-signed branch", "READY_BASELINE", "Modern public signed-status acquisition."],
    ["NCAA material NIL", formula("P_NIL_ANY_NCAA_BASEBALL"), "P_NIL_ANY_NCAA_BASEBALL", "NIL branch inside NCAA path", "NIL_OFF_BASELINE", "nil_off scenario selected; sensitivities remain imported."],
    ["NIL amount if any", formula("NIL_AMOUNT_IF_ANY"), "NIL_AMOUNT_IF_ANY", "Conditional NIL payoff", "NIL_OFF_BASELINE", "nil_off scenario selected; do not promote weak NIL actuals."],
  ]);
  sheet.getRange("B9:B13").format.numberFormat = "0.0000%";
  sheet.getRange("B14:B14").format.numberFormat = "$#,##0";

  section(sheet, "A17:F17", "Payoff and pro outcome anchors");
  const anchorRows = [
    ["SIGNING_BONUS_PROXY", signingBonusProxy, "USD", "Weighted mean of actual signed-player bonuses", "READY_BASELINE", "Source: outputs/model_ready/signing_bonus_distribution.csv"],
    ["MILB_ANNUAL_SALARY_PROXY", milbAnnualSalaryProxy, "USD/year", "Average of model-ready annual salary modes by level", "READY_WITH_LIMITATIONS", "Level progression remains upgrade-gated."],
    ["MILB_YEARS_SIGNED_MILB_ONLY", modelReadyAnchors.milbDuration.SIGNED_MILB_ONLY, "years", "Chadwick pro-span duration mode by terminal state", "READY_WITH_LIMITATIONS", "Proxy duration, not exact service time."],
    ["MILB_YEARS_SIGNED_MLB_CUP", modelReadyAnchors.milbDuration.SIGNED_MLB_CUP, "years", "Chadwick pro-span duration mode by terminal state", "READY_WITH_LIMITATIONS", "Proxy duration, not exact service time."],
    ["MILB_YEARS_SIGNED_MLB_1_TO_3", modelReadyAnchors.milbDuration.SIGNED_MLB_1_TO_3, "years", "Chadwick pro-span duration mode by terminal state", "READY_WITH_LIMITATIONS", "Proxy duration, not exact service time."],
    ["MILB_YEARS_SIGNED_MLB_3PLUS", modelReadyAnchors.milbDuration.SIGNED_MLB_3PLUS, "years", "Chadwick pro-span duration mode by terminal state", "READY_WITH_LIMITATIONS", "Proxy duration, not exact service time."],
    ["MILB_YEARS_SIGNED_MLB_SUPERSTAR", modelReadyAnchors.milbDuration.SIGNED_MLB_SUPERSTAR, "years", "Chadwick pro-span duration mode by terminal state", "READY_WITH_LIMITATIONS", "Proxy duration, not exact service time."],
    ["MLB_CAREER_YEARS_CUP", modelReadyAnchors.careerLength.SIGNED_MLB_CUP, "years", "Modern signed-cohort career-length mode", "READY_BASELINE", "Game-equivalent season proxy for cup outcomes."],
    ["MLB_CAREER_YEARS_1_TO_3", modelReadyAnchors.careerLength.SIGNED_MLB_1_TO_3, "years", "Modern signed-cohort career-length mode", "READY_BASELINE", "Used for explicit MLB 1-3 terminal state."],
    ["MLB_CAREER_YEARS_3PLUS", modelReadyAnchors.careerLength.SIGNED_MLB_3PLUS, "years", "Modern signed-cohort career-length mode", "READY_BASELINE", "All-player, not pitcher/position split."],
    ["MLB_CAREER_YEARS_SUPERSTAR", modelReadyAnchors.careerLength.SIGNED_MLB_SUPERSTAR, "years", "Modern signed-cohort career-length mode", "READY_BASELINE", "Used as context; superstar payoff uses career earnings tail."],
    ["MLB_SALARY_ESCALATION_MODE", modelReadyAnchors.salaryEscalationMode, "annual rate", "Current salary escalation sensitivity mode", "READY_BASELINE", "Imported for scenario use and salary escalation documentation."],
    ["SUPERSTAR_CAREER_SALARY_PROXY", modelReadyAnchors.superstarCareerEarnings, "USD career", "Spotrac top-100 career earnings mode", "READY_WITH_LIMITATIONS", "Top-tail only; not full career-earnings curve."],
    ["P_REACH_MLB_PROXY", reachMlbProxy, "probability", "Weighted modern signed-cohort MLB reach probability", "READY_BASELINE", "Aggregated across all_sources/all round buckets."],
    ["P_MLB_3PLUS_PROXY", mlb3PlusProxy, "probability", "Weighted modern signed-cohort MLB 3+ or superstar probability", "READY_BASELINE", "Aggregated across all_sources/all round buckets."],
    ["P_MILB_ONLY_BRANCH", modelReadyAnchors.proOutcome.SIGNED_MILB_ONLY, "probability", "Signed-player pro outcome branch", "READY_BASELINE", "Weighted modern signed-cohort terminal probability."],
    ["P_CUP_BRANCH", modelReadyAnchors.proOutcome.SIGNED_MLB_CUP, "probability", "Signed-player pro outcome branch", "READY_BASELINE", "Weighted modern signed-cohort terminal probability."],
    ["P_MLB_1_TO_3_BRANCH", modelReadyAnchors.proOutcome.SIGNED_MLB_1_TO_3, "probability", "Signed-player pro outcome branch", "READY_BASELINE", "Weighted modern signed-cohort terminal probability."],
    ["P_REGULAR_BRANCH", modelReadyAnchors.proOutcome.SIGNED_MLB_3PLUS, "probability", "Signed-player pro outcome branch", "READY_BASELINE", "Weighted modern signed-cohort terminal probability."],
    ["P_SUPERSTAR_BRANCH", modelReadyAnchors.proOutcome.SIGNED_MLB_SUPERSTAR, "probability", "Signed-player pro outcome branch", "READY_BASELINE", "Weighted modern signed-cohort terminal probability."],
  ];
  const anchorHeaderRow = 19;
  const anchorDataStart = anchorHeaderRow + 1;
  const anchorDataEnd = anchorHeaderRow + anchorRows.length;
  table(sheet, `A${anchorHeaderRow}:F${anchorDataEnd}`, [["Anchor", "Selected value", "Unit", "Source / derivation", "Data flag", "Notes"], ...anchorRows]);
  sheet.getRange(`B${anchorDataStart}:B${anchorDataStart + 1}`).format.numberFormat = "$#,##0";
  sheet.getRange(`B${anchorDataStart + 2}:B${anchorDataStart + 10}`).format.numberFormat = "0.000";
  sheet.getRange(`B${anchorDataStart + 11}:B${anchorDataStart + 11}`).format.numberFormat = "0.0000%";
  sheet.getRange(`B${anchorDataStart + 12}:B${anchorDataStart + 12}`).format.numberFormat = "$#,##0";
  sheet.getRange(`B${anchorDataStart + 13}:B${anchorDataEnd}`).format.numberFormat = "0.0000%";
  anchorRows.forEach((row, index) => defineName(row[0], "Model", `B${anchorDataStart + index}`, `Model anchor: ${row[3]}`));

  const summaryStart = anchorDataEnd + 4;
  section(sheet, `A${summaryStart}:F${summaryStart}`, "Pathway probability summary");
  const summaryRows = [
    ["P_EXIT_AFTER_HS_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*(1-P_HS_TO_NCAA)"), "probability", "Exit after high school", "READY_BASELINE"],
    ["P_NCAA_ANY_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA"), "probability", "Any NCAA path after no direct draft", "READY_BASELINE"],
    ["P_NCAA_DRAFTED_PROXY", formula("(1-P_DIRECT_HS_DRAFT)*P_HS_TO_NCAA*P_NCAA_TO_DRAFT"), "probability", "NCAA-origin drafted path", "READY_BASELINE"],
    ["P_EVER_DRAFTED_PROXY", formula("P_DIRECT_HS_DRAFT+P_NCAA_DRAFTED_PROXY"), "probability", "Direct or NCAA drafted", "READY_BASELINE"],
    ["P_SIGNED_PROXY", formula("P_EVER_DRAFTED_PROXY*P_DRAFTED_SIGNED"), "probability", "Ever signs pro contract", "READY_BASELINE"],
    ["P_REACH_MLB_STARTING_PLAYER_PROXY", formula("P_SIGNED_PROXY*P_REACH_MLB_PROXY"), "probability", "Starting player reaches MLB proxy", "READY_BASELINE_PROXY"],
    ["P_MLB_3PLUS_STARTING_PLAYER_PROXY", formula("P_SIGNED_PROXY*P_MLB_3PLUS_PROXY"), "probability", "Starting player MLB 3+ years proxy", "READY_BASELINE_PROXY"],
  ];
  const summaryHeaderRow = summaryStart + 2;
  const summaryDataStart = summaryHeaderRow + 1;
  const summaryDataEnd = summaryHeaderRow + summaryRows.length;
  table(sheet, `A${summaryHeaderRow}:E${summaryDataEnd}`, [["Metric", "Value", "Unit", "Definition", "Status"], ...summaryRows]);
  sheet.getRange(`B${summaryDataStart}:B${summaryDataEnd}`).format.numberFormat = "0.0000%";
  summaryRows.forEach((row, index) => defineName(row[0], "Model", `B${summaryDataStart + index}`, `Model summary metric: ${row[3]}`));

  const terminalSectionRow = summaryDataEnd + 3;
  section(sheet, `A${terminalSectionRow}:K${terminalSectionRow}`, "Terminal path audit");
  const terminalHeader = ["Path ID", "Path label", "Terminal state", "Path probability", "NIL earnings", "Signing bonus", "MiLB earnings", "MLB earnings", "Total payoff", "EV contribution", "Data flag"];
  const terminalHeaderRow = terminalSectionRow + 2;
  writeMatrix(sheet, terminalHeaderRow, 1, [terminalHeader]);
  header(sheet, `A${terminalHeaderRow}:K${terminalHeaderRow}`);
  const firstPathRow = terminalHeaderRow + 1;
  const pathRows = terminalPathRows(firstPathRow);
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
    anchorFlagRange: `Model!E${anchorDataStart}:E${anchorDataEnd}`,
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
    ["Signed pro", "MLB 1-3 seasons", "P_MLB_1_TO_3_BRANCH", "SIGNED_MLB_1_TO_3 payoff", "Conditional signed-player pro outcome."],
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
    ["Pro branch sum", "Model anchors", formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_MLB_1_TO_3_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_MLB_1_TO_3_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), "1.000000", formula(`IF(ABS(D${auditStart + 5}-1)<0.000001,"PASS","FAIL")`)],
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
    [6, "Professional outcome", "MiLB only / cup / 1-3 / 3+ / superstar", "Tree Interface rows 19:23"],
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
    ["Probability reaches MLB proxy", formula("P_REACH_MLB_STARTING_PLAYER_PROXY"), "Signed times modern signed-cohort MLB reach probability", "SKELETON_BASELINE"],
    ["Probability MLB 3+ proxy", formula("P_MLB_3PLUS_STARTING_PLAYER_PROXY"), "Signed times modern signed-cohort MLB 3+ or superstar probability", "SKELETON_BASELINE"],
  ]);
  sheet.getRange("B6:B6").format.numberFormat = "$#,##0";
  sheet.getRange("B7:B11").format.numberFormat = "0.0000%";
  section(sheet, "A14:H14", "Narrative interpretation");
  noteBlock(sheet, "A16:H20", [
    "Baseline read",
    "The current skeleton is now wired to model-ready baseline inputs for modern signing, signed-cohort MLB outcomes, AP salary distribution, actual signing bonuses, salary escalation, career length, superstar tail, and Chadwick MiLB duration proxy.",
    "Main caveat",
    "The expected value remains sensitive to rare MLB and superstar outcomes. NIL is off in the core pathway and remains sensitivity-only until licensed, FOIA, or explicitly public player-level baseball amounts are acquired.",
  ]);
  width(sheet, [["A:A", 230], ["B:B", 180], ["C:C", 450], ["D:D", 180], ["E:H", 120]]);
}

function buildRecommendations() {
  const sheet = sheets.Recommendations;
  title(sheet, "A1:H1", "Recommendations");
  section(sheet, "A3:E3", "Data improvement priorities");
  table(sheet, `A5:E${5 + unresolvedDataGaps.length}`, [
    ["Priority", "Data upgrade", "Why it matters", "Recommended source/action", "Status"],
    [1, "MiLB level progression review", "New MLB Stats API level-season rows can improve payoff timing after model-impact review", "Use acquired cache as level-season proxy only; do not claim exact service time", "READY_WITH_LIMITATIONS"],
    [2, "Pitcher / position-player splits", "Production probabilities and career length may differ materially by role", "Use Retrosheet role validation to create reviewed split tables before changing production anchors", "TODO_DATA_UPGRADE"],
    [3, "Direct high-school denominator refinement", "Current numerator is now source-specific, but denominator still uses total NFHS participants divided by four", "Acquire grade-level/senior baseball participant counts from NFHS or state associations", "TODO_DATA_UPGRADE"],
    [4, "2025 draftee bio/status enrichment", "Improves documentation and source audit, but not mature outcomes", "Import as enrichment only; do not use current 2025 status as outcome evidence", "TODO_DATA_UPGRADE"],
    [5, "Player-level baseball NIL actuals", "Could affect NCAA payoff branch if reliable amounts exist", "Defer unless licensed, FOIA, or explicitly public baseball player-level amounts are acquired", "TODO_DATA_UPGRADE"],
    [6, "Domestic-origin college adjustment", "Needed for stricter U.S. high-school-origin framing", "Estimate foreign-origin NCAA/player share or document exclusion limit", "TODO_DATA_UPGRADE"],
    [7, "Non-NCAA pathway treatment", "JUCO, NAIA, UDFAs may matter for completeness", "Defer to a later scenario branch unless deliverable requires pathway completeness", "TODO_DATA_UPGRADE"],
    [8, "Complete MLB career earnings below top 100", "Would improve full salary/payoff distribution below superstar tail", "Extend career earnings distribution beyond Spotrac top-100 when a defensible source exists", "TODO_DATA_UPGRADE"],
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
    ["Pro outcome branch sum", "Event node", formula("P_MILB_ONLY_BRANCH+P_CUP_BRANCH+P_MLB_1_TO_3_BRANCH+P_REGULAR_BRANCH+P_SUPERSTAR_BRANCH"), formula(`IF(ABS(C13-1)<0.000001,"PASS","FAIL")`), "", "Signed pro node"],
    ["Terminal path probability sum", "Mutually exclusive paths", formula("PATH_PROB_SUM"), formula(`IF(ABS(C14-1)<0.000001,"PASS","FAIL")`), "", "Model terminal path audit"],
    ["Terminal payoff non-negative", "Payoff sanity", formula(`MIN(Model!I${pathStart}:I${pathEnd})>=0`), formula(`IF(C15,"PASS","FAIL")`), "", "Gross upside cannot be negative in MVP"],
    ["Expected payoff non-negative", "Payoff sanity", formula("EXPECTED_GROSS_PAYOFF>=0"), formula(`IF(C16,"PASS","FAIL")`), "", "EV proxy"],
    ["TODO data upgrades visible", "Data quality", formula(`COUNTIF('Stochastic Inputs'!I${stochasticStart}:I${stochasticEnd},"TODO_DATA_UPGRADE")+COUNTIF(${modelRefs.anchorFlagRange},"TODO_DATA_UPGRADE")+COUNTIF(${modelRefs.anchorFlagRange},"READY_WITH_LIMITATIONS")`), formula(`IF(C17>0,"PASS","FAIL")`), "", "Weak or limited inputs must remain flagged"],
    ["Source register loaded", "Source completeness", sources.length, formula(`IF(C18>0,"PASS","FAIL")`), "", "Data tab source_register import"],
  ];
  table(sheet, `A5:F${5 + checkRows.length}`, [["Check", "Category", "Observed / formula", "Status", "Reviewer sign-off", "Notes"], ...checkRows]);
  sheet.getRange("C8:C12").format.numberFormat = "0.000000";
  width(sheet, [["A:A", 250], ["B:B", 180], ["C:C", 420], ["D:E", 130], ["F:F", 380]]);
}

function terminalPathRows(firstPathRow = 49) {
  const rows = [];
  const push = (label, terminal, probability, nil, bonus, milb, mlb, flag) => {
    const rowIndex = firstPathRow + rows.length;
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
    ["MiLB only", "SIGNED_MILB_ONLY", "P_MILB_ONLY_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_YEARS_SIGNED_MILB_ONLY", "0", "READY_WITH_LIMITATIONS"],
    ["MLB cup of coffee", "SIGNED_MLB_CUP", "P_CUP_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_YEARS_SIGNED_MLB_CUP", "MLB_MIN_SALARY*MLB_CAREER_YEARS_CUP", "READY_WITH_LIMITATIONS"],
    ["MLB 1-3 seasons", "SIGNED_MLB_1_TO_3", "P_MLB_1_TO_3_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_YEARS_SIGNED_MLB_1_TO_3", "MLB_MEDIAN_SALARY*MLB_CAREER_YEARS_1_TO_3", "READY_BASELINE"],
    ["MLB 3+ seasons", "SIGNED_MLB_3PLUS", "P_REGULAR_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_YEARS_SIGNED_MLB_3PLUS", "MLB_MEDIAN_SALARY*MLB_CAREER_YEARS_3PLUS", "READY_BASELINE"],
    ["Superstar/top-tail MLB", "SIGNED_MLB_SUPERSTAR", "P_SUPERSTAR_BRANCH", "SIGNING_BONUS_PROXY", "MILB_ANNUAL_SALARY_PROXY*MILB_YEARS_SIGNED_MLB_SUPERSTAR", "SUPERSTAR_CAREER_SALARY_PROXY", "READY_WITH_LIMITATIONS"],
  ];

  for (const [sourceLabel, sourceProb, nilFormula, sourceFlag] of sourcesForSigned) {
    for (const [outcomeLabel, terminal, outcomeProb, bonus, milb, mlb, outcomeFlag] of outcomes) {
      const flag =
        sourceFlag === "TODO_DATA_UPGRADE" || outcomeFlag === "TODO_DATA_UPGRADE"
          ? "TODO_DATA_UPGRADE"
          : sourceFlag === "READY_WITH_LIMITATIONS" || outcomeFlag === "READY_WITH_LIMITATIONS"
            ? "READY_WITH_LIMITATIONS"
            : "READY_BASELINE";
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
    Data: "A1:J70",
    "Model Card": "A1:D16",
    Controls: "A1:D19",
    "Deterministic Inputs": "A1:J24",
    "Stochastic Inputs": "A1:J15",
    Model: "A1:K105",
    Outputs: "A1:E20",
    "Tree Interface": "A1:F36",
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
    "| source_group | file | rows_imported | columns_imported | table_name | workbook_range | source_path |",
    "|---|---|---:|---:|---|---|---|",
    ...dataImportRecords.map((record) => `| ${record.sourceGroup} | ${record.file} | ${record.rows} | ${record.columns} | ${record.tableName} | ${record.range} | ${record.sourcePath} |`),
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

async function loadCsvEntries(files, baseDir, sourceGroup) {
  const entries = [];
  for (const file of files) {
    const fullPath = path.join(baseDir, file);
    const text = await fs.readFile(fullPath, "utf8");
    entries.push({
      sourceGroup,
      file,
      fullPath,
      parsed: parseCsv(text),
    });
  }
  return entries;
}

function modelRows(file) {
  return modelReadyData[file]?.rows ?? [];
}

function seedStochasticRow(parameterId) {
  return seedStochasticRows.find((row) => row.parameter_id === parameterId) ?? {};
}

function directHsDraftSupport() {
  const rates = modelRows("direct_hs_draft_rate_inputs.csv")
    .map((row) => toNumber(row.direct_hs_draft_rate))
    .filter(Number.isFinite)
    .sort((a, b) => a - b);
  if (rates.length < 2) return null;
  return {
    low: rates[0],
    mode: medianSorted(rates),
    high: rates[rates.length - 1],
    note: "2021-2025 MLB Stats API numerator window; selected value remains 2025 baseline.",
  };
}

function medianSorted(values) {
  const midpoint = Math.floor(values.length / 2);
  if (values.length % 2) return values[midpoint];
  return (values[midpoint - 1] + values[midpoint]) / 2;
}

function buildWorkbookStochasticRows() {
  const transitionMap = {
    P_DIRECT_HS_DRAFT: ["direct_hs_draft", "yes", "Annual direct high-school draft probability from model-ready transitions."],
    P_HS_TO_NCAA: ["hs_to_ncaa_after_no_direct", "yes", "NCAA baseball transition from model-ready transitions."],
    P_NCAA_TO_DRAFT: ["ncaa_to_draft", "yes", "NCAA draft transition from model-ready transitions."],
    P_DRAFTED_SIGNED: ["drafted_to_signed", "yes", "Modern signed-status rate from model-ready transitions."],
  };
  const rows = Object.entries(transitionMap).map(([parameterId, [nodeId, branchId, modelNote]]) => {
    const seedRow = seedStochasticRow(parameterId);
    const selected = transitionProbability(nodeId, branchId);
    const directSupport = parameterId === "P_DIRECT_HS_DRAFT" ? directHsDraftSupport() : null;
    const low = directSupport?.low ?? (Number.isFinite(toNumber(seedRow.low)) ? toNumber(seedRow.low) : selected);
    const high = directSupport?.high ?? (Number.isFinite(toNumber(seedRow.high)) ? toNumber(seedRow.high) : selected);
    const mode = directSupport?.mode ?? selected;
    const notes = `${modelNote} ${directSupport?.note ?? ""} ${seedRow.notes ?? ""}`.trim();
    return {
      parameter_id: parameterId,
      description: seedRow.description ?? parameterId,
      base_value: String(selected),
      low: String(low),
      mode: String(mode),
      high: String(high),
      suggested_atrisk_formula: `RiskPert(${formatRiskNumber(low)},${formatRiskNumber(mode)},${formatRiskNumber(high)})`,
      notes,
      data_quality_flag: parameterId === "P_DIRECT_HS_DRAFT" ? "TODO_DATA_UPGRADE" : "READY_BASELINE",
    };
  });

  const nil = nilSelectedScenario();
  rows.push(
    {
      parameter_id: "P_NIL_ANY_NCAA_BASEBALL",
      description: "NCAA baseball player earns material NIL",
      base_value: String(numberOrZero(nil.p_nil_deal)),
      low: "0",
      mode: String(numberOrZero(nil.p_nil_deal)),
      high: "0",
      suggested_atrisk_formula: "RiskPert(0,0,0)",
      notes: "nil_off selected for core model. Low/central/high NIL sensitivities remain imported in outputs/model_ready/nil_scenario_inputs.csv.",
      data_quality_flag: "NIL_OFF_BASELINE",
    },
    {
      parameter_id: "NIL_AMOUNT_IF_ANY",
      description: "Gross NIL amount conditional on material NIL event",
      base_value: String(numberOrZero(nil.amount_mode)),
      low: "0",
      mode: String(numberOrZero(nil.amount_mode)),
      high: "0",
      suggested_atrisk_formula: "RiskPert(0,0,0)",
      notes: "nil_off selected for core model. Player-level baseball NIL actuals remain upgrade-gated.",
      data_quality_flag: "NIL_OFF_BASELINE",
    },
  );
  return rows;
}

function buildModelReadyAnchors() {
  const proOutcome = aggregateProOutcomeProbabilities();
  const reachMlbProxy =
    numberOrZero(proOutcome.SIGNED_MLB_CUP) +
    numberOrZero(proOutcome.SIGNED_MLB_1_TO_3) +
    numberOrZero(proOutcome.SIGNED_MLB_3PLUS) +
    numberOrZero(proOutcome.SIGNED_MLB_SUPERSTAR);
  const mlb3PlusProxy = numberOrZero(proOutcome.SIGNED_MLB_3PLUS) + numberOrZero(proOutcome.SIGNED_MLB_SUPERSTAR);
  return {
    signingBonusProxy: weightedMean(modelRows("signing_bonus_distribution.csv"), "mean", "actual_bonus_count"),
    milbAnnualSalaryProxy: average(
      modelRows("milb_payoff_inputs.csv")
        .filter((row) => row.input_kind === "annual_salary_by_level")
        .map((row) => toNumber(row.mode))
        .filter(Number.isFinite),
    ),
    milbDuration: {
      SIGNED_MILB_ONLY: stateMode("milb_payoff_inputs.csv", "terminal_state", "SIGNED_MILB_ONLY", (row) => row.input_kind === "duration_by_terminal_state"),
      SIGNED_MLB_CUP: stateMode("milb_payoff_inputs.csv", "terminal_state", "SIGNED_MLB_CUP", (row) => row.input_kind === "duration_by_terminal_state"),
      SIGNED_MLB_1_TO_3: stateMode("milb_payoff_inputs.csv", "terminal_state", "SIGNED_MLB_1_TO_3", (row) => row.input_kind === "duration_by_terminal_state"),
      SIGNED_MLB_3PLUS: stateMode("milb_payoff_inputs.csv", "terminal_state", "SIGNED_MLB_3PLUS", (row) => row.input_kind === "duration_by_terminal_state"),
      SIGNED_MLB_SUPERSTAR: stateMode("milb_payoff_inputs.csv", "terminal_state", "SIGNED_MLB_SUPERSTAR", (row) => row.input_kind === "duration_by_terminal_state"),
    },
    careerLength: {
      SIGNED_MLB_CUP: stateMode("career_length_distribution.csv", "terminal_state", "SIGNED_MLB_CUP"),
      SIGNED_MLB_1_TO_3: stateMode("career_length_distribution.csv", "terminal_state", "SIGNED_MLB_1_TO_3"),
      SIGNED_MLB_3PLUS: stateMode("career_length_distribution.csv", "terminal_state", "SIGNED_MLB_3PLUS"),
      SIGNED_MLB_SUPERSTAR: stateMode("career_length_distribution.csv", "terminal_state", "SIGNED_MLB_SUPERSTAR"),
    },
    salaryEscalationMode: numberOrZero(modelRows("salary_escalation_inputs.csv")[0]?.mode),
    superstarCareerEarnings: numberOrZero(
      modelRows("superstar_tail_inputs.csv").find((row) => row.metric === "superstar_career_earnings_distribution")?.mode,
    ),
    proOutcome,
    reachMlbProxy,
    mlb3PlusProxy,
  };
}

function transitionProbability(nodeId, branchId) {
  const row = modelRows("transition_probabilities.csv").find((candidate) => candidate.node_id === nodeId && candidate.branch_id === branchId);
  const value = toNumber(row?.probability);
  if (!Number.isFinite(value)) throw new Error(`Missing model-ready transition probability for ${nodeId}/${branchId}`);
  return value;
}

function nilSelectedScenario() {
  return modelRows("nil_scenario_inputs.csv").find((row) => row.record_id === "nil_off" || row.scenario === "off") ?? {};
}

function aggregateProOutcomeProbabilities() {
  const rows = modelRows("drafted_to_mlb_probability.csv").filter(
    (row) => row.source_type === "all_sources" && row.position_group === "all",
  );
  const states = ["SIGNED_MILB_ONLY", "SIGNED_MLB_CUP", "SIGNED_MLB_1_TO_3", "SIGNED_MLB_3PLUS", "SIGNED_MLB_SUPERSTAR"];
  const denominatorByBucket = new Map();
  for (const row of rows) {
    const count = toNumber(row.signed_count);
    if (Number.isFinite(count) && !denominatorByBucket.has(row.round_bucket)) {
      denominatorByBucket.set(row.round_bucket, count);
    }
  }
  const denominator = [...denominatorByBucket.values()].reduce((sum, value) => sum + value, 0);
  if (!denominator) throw new Error("Cannot aggregate drafted_to_mlb_probability.csv because signed_count denominator is zero.");

  const result = {};
  for (const state of states) {
    const numerator = rows
      .filter((row) => row.terminal_state === state)
      .reduce((sum, row) => sum + numberOrZero(row.probability) * numberOrZero(row.signed_count), 0);
    result[state] = numerator / denominator;
  }
  return result;
}

function stateMode(file, field, value, predicate = () => true) {
  const row = modelRows(file).find((candidate) => candidate[field] === value && predicate(candidate));
  return numberOrZero(row?.mode);
}

function weightedMean(rows, valueField, weightField) {
  let numerator = 0;
  let denominator = 0;
  for (const row of rows) {
    const value = toNumber(row[valueField]);
    const weight = toNumber(row[weightField]);
    if (Number.isFinite(value) && Number.isFinite(weight) && weight > 0) {
      numerator += value * weight;
      denominator += weight;
    }
  }
  return denominator ? numerator / denominator : 0;
}

function numberOrZero(value) {
  const number = toNumber(value);
  return Number.isFinite(number) ? number : 0;
}

function formatRiskNumber(value) {
  return Number(value).toPrecision(8).replace(/\.?0+$/u, "");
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
  if (row.data_quality_flag) return row.data_quality_flag;
  const text = `${row.parameter_id || ""} ${row.notes || ""}`.toLowerCase();
  if (text.includes("nil") || text.includes("placeholder") || text.includes("weak") || row.base_value === "") return "TODO_DATA_UPGRADE";
  return "READY_BASELINE";
}

function tableNameFor(file) {
  return `tbl_${file.replace(/\.csv$/i, "").replace(/[^A-Za-z0-9_]/g, "_")}`.slice(0, 250);
}

function tableNameForImport(entry) {
  return tableNameFor(`${entry.sourceGroup}_${entry.file}`);
}

function shouldEmbedDataTable(entry) {
  return entry.sourceGroup === "seed" || embeddedModelReadyCsvFiles.has(entry.file);
}

function relativePath(fullPath) {
  return path.relative(projectRoot, fullPath).replace(/\\/g, "/");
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
