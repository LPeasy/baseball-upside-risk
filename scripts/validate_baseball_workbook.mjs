import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, "..");
const workbookPath = path.resolve(process.argv[2] || path.join(projectRoot, "outputs", "workbooks", "pro_baseball_upside_model_skeleton.xlsx"));
const dataDir = path.join(projectRoot, "pro_baseball_upside_model_codex_package", "data");
const logDir = path.join(projectRoot, "outputs", "logs");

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
  "outputs_spec.csv",
  "source_register.csv",
  "terminal_states.csv",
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

const { FileBlob, SpreadsheetFile } = await loadArtifactTool();

const failures = [];
const warnings = [];

await assertExists(workbookPath, "Workbook output");
const blob = await FileBlob.load(workbookPath);
const workbook = await SpreadsheetFile.importXlsx(blob);

await checkSheets(workbook);
await checkNamedRanges(workbook);
await checkFormulaErrors(workbook);
await checkDataImportLog();
await checkWorkbookContent(workbook);
if (process.env.BASEBALL_RENDER_QA === "1") {
  await renderSmoke(workbook);
}

if (warnings.length) {
  console.log("WARNINGS");
  for (const warning of warnings) console.log(`- ${warning}`);
}

if (failures.length) {
  console.error("VALIDATION FAILED");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("VALIDATION PASSED");
console.log(workbookPath);

async function checkSheets(workbook) {
  const inspect = await workbook.inspect({ kind: "sheet", include: "id,name", maxChars: 12000 });
  const records = inspect.ndjson
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => JSON.parse(line))
    .filter((record) => record.kind === "sheet")
    .sort((a, b) => a.index - b.index);
  const actual = records.map((record) => record.name);
  const text = inspect.ndjson;
  for (const tab of requiredTabs) {
    if (!text.includes(tab)) failures.push(`Missing required tab: ${tab}`);
  }

  if (actual.length >= requiredTabs.length) {
    const mismatch = requiredTabs.find((tab, index) => actual[index] !== tab);
    if (mismatch) failures.push(`Required tabs are present but not in expected order. Found order: ${actual.slice(0, requiredTabs.length).join(" | ")}`);
  } else {
    warnings.push("Could not fully infer sheet order from workbook inspect output.");
  }
}

async function checkNamedRanges(workbook) {
  const inspect = await workbook.inspect({ kind: "definedName", include: "name,formula", maxChars: 20000 });
  const text = inspect.ndjson;
  for (const name of requiredNamedRanges) {
    if (!text.includes(name)) failures.push(`Missing required named range: ${name}`);
  }
}

async function checkFormulaErrors(workbook) {
  const errors = await workbook.inspect({
    kind: "match",
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
    options: { useRegex: true, maxResults: 300 },
    summary: "formula error scan",
  });
  const text = errors.ndjson.trim();
  if (text && !/0 matches|no matches|matched 0 entries/i.test(text)) {
    failures.push(`Formula error scan returned potential errors: ${text.slice(0, 1000)}`);
  }
}

async function checkDataImportLog() {
  const logPath = path.join(logDir, "data_import_log.md");
  await assertExists(logPath, "Data import log");
  const logText = await fs.readFile(logPath, "utf8");
  for (const file of csvFiles) {
    const rows = parseCsv(await fs.readFile(path.join(dataDir, file), "utf8")).rows.length;
    if (!logText.includes(`| ${file} | ${rows} |`)) failures.push(`Data import log missing expected row count for ${file}: ${rows}`);
  }
}

async function checkWorkbookContent(workbook) {
  const dataInspect = await workbook.inspect({ kind: "region", sheetId: "Data", range: "A1:J220", maxChars: 50000 });
  const dataText = dataInspect.ndjson;
  for (const file of csvFiles) {
    if (!dataText.includes(file)) failures.push(`Data tab does not visibly include imported filename: ${file}`);
  }

  const stochasticInspect = await workbook.inspect({ kind: "table", range: "Stochastic Inputs!A1:J20", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 10 });
  const stochasticText = stochasticInspect.ndjson;
  if (!stochasticText.includes("TODO_DATA_UPGRADE")) failures.push("Stochastic Inputs tab does not retain TODO_DATA_UPGRADE flags.");
  if (!stochasticText.includes("RiskPert")) failures.push("Stochastic Inputs tab does not retain @RISK RiskPert placeholder formulas.");

  const checksInspect = await workbook.inspect({ kind: "table", range: "Checks!A1:F22", include: "values,formulas", tableMaxRows: 22, tableMaxCols: 6 });
  const checksText = checksInspect.ndjson;
  for (const expected of ["Terminal path probability sum", "Terminal payoff non-negative", "TODO data upgrades visible"]) {
    if (!checksText.includes(expected)) failures.push(`Checks tab missing expected check: ${expected}`);
  }
}

async function renderSmoke(workbook) {
  const renderDir = path.join(logDir, "validation-renders");
  await fs.mkdir(renderDir, { recursive: true });
  const sheets = ["Narrative and Question", "Deterministic Inputs", "Stochastic Inputs", "Model", "Tree Interface", "Checks"];
  for (const sheetName of sheets) {
    const blob = await workbook.render({ sheetName, range: renderRange(sheetName), scale: 1, format: "png" });
    await fs.writeFile(path.join(renderDir, `${sheetName.replace(/[^A-Za-z0-9]+/g, "-")}.png`), Buffer.from(await blob.arrayBuffer()));
  }
}

function renderRange(sheetName) {
  if (sheetName === "Model") return "A1:K78";
  if (sheetName === "Tree Interface") return "A1:F32";
  if (sheetName === "Checks") return "A1:F22";
  return "A1:J24";
}

async function assertExists(target, label) {
  try {
    await fs.access(target);
  } catch {
    failures.push(`${label} is missing: ${target}`);
  }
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
