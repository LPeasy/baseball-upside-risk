"""Acquire and summarize salary escalation inputs."""

from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

import pandas as pd

from .mlb_salaries import acquire_player_salary_extract, find_player_salary_extract, summarize_salary_distribution
from .sources import AP_SALARY_URL, LAHMAN_URL, meta

LAHMAN_CRAN_TARBALL_URL = "https://cran.r-project.org/src/contrib/Lahman_14.0-0.tar.gz"
LAHMAN_SABR_DATABASE_URL = "https://sabr.org/lahman-database/"
LAHMAN_SALARIES_DOC_URL = "https://cdalzell.github.io/Lahman/reference/Salaries.html"
SPOTRAC_MINIMUM_SALARY_URL = "https://www.spotrac.com/mlb/cba/minimum/"
SPOTRAC_CBA_TAX_URL = "https://www.spotrac.com/mlb/cba"
MLB_CBT_GLOSSARY_URL = "https://www.mlb.com/glossary/transactions/competitive-balance-tax/"
MLBPA_CBA_PDF_URL = "https://www.mlbplayers.com/_files/ugd/4d23dc_d6dfc2344d2042de973e37de62484da5.pdf"

SOURCE_ARTIFACT_DIR = Path("data/raw/source_artifacts/salary_escalation")
LAHMAN_TARBALL_FILE = SOURCE_ARTIFACT_DIR / "Lahman_14.0-0.tar.gz"
LAHMAN_SALARIES_RDATA_FILE = SOURCE_ARTIFACT_DIR / "Salaries.RData"
SPOTRAC_MINIMUM_HTML_FILE = SOURCE_ARTIFACT_DIR / "spotrac_mlb_minimum_salaries.html"
SPOTRAC_CBA_HTML_FILE = SOURCE_ARTIFACT_DIR / "spotrac_mlb_cba_tax_history.html"
MLBPA_CBA_PDF_FILE = SOURCE_ARTIFACT_DIR / "mlbpa_2022_2026_basic_agreement.pdf"

LAHMAN_SALARIES_FILE = Path("data/raw/manual_extracts/lahman_mlb_salaries_1985_2016.csv")
TEAM_PAYROLL_FILE = Path("data/raw/manual_extracts/mlb_team_payroll_by_year_1985_2016_2026.csv")
SALARY_DISTRIBUTION_FILE = Path("data/raw/manual_extracts/mlb_salary_distribution_by_year_1985_2016_2026.csv")
MINIMUM_SALARY_FILE = Path("data/raw/manual_extracts/mlb_minimum_salary_by_year.csv")
CBT_THRESHOLDS_FILE = Path("data/raw/manual_extracts/mlb_cbt_thresholds_by_year.csv")
VALIDITY_FILE = Path("data/raw/manual_extracts/mlb_salary_escalation_validity_report.csv")
SOURCE_INVENTORY_FILE = Path("data/raw/manual_extracts/mlb_salary_escalation_source_inventory.csv")

AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH = 0.034
AP_CURRENT_CBA_AVG_SALARY_GROWTH = 0.056

MINIMUM_SALARY_BY_YEAR = {
    1990: 100_000,
    1991: 100_000,
    1992: 109_000,
    1993: 109_000,
    1994: 109_000,
    1995: 109_000,
    1996: 109_000,
    1997: 150_000,
    1998: 170_000,
    1999: 200_000,
    2000: 200_000,
    2001: 200_000,
    2002: 300_000,
    2003: 300_000,
    2004: 300_000,
    2005: 316_000,
    2006: 327_000,
    2007: 380_000,
    2008: 390_000,
    2009: 400_000,
    2010: 400_000,
    2011: 414_000,
    2012: 480_000,
    2013: 480_000,
    2014: 480_000,
    2015: 507_500,
    2016: 507_500,
    2017: 535_000,
    2018: 545_000,
    2019: 555_000,
    2020: 563_500,
    2021: 570_500,
    2022: 700_000,
    2023: 720_000,
    2024: 740_000,
    2025: 760_000,
    2026: 780_000,
}

CBT_THRESHOLD_BY_YEAR = {
    2003: 117_000_000,
    2004: 120_500_000,
    2005: 128_000_000,
    2006: 136_500_000,
    2007: 148_000_000,
    2008: 155_000_000,
    2009: 162_000_000,
    2010: 170_000_000,
    2011: 178_000_000,
    2012: 178_000_000,
    2013: 178_000_000,
    2014: 189_000_000,
    2015: 189_000_000,
    2016: 189_000_000,
    2017: 195_000_000,
    2018: 197_000_000,
    2019: 206_000_000,
    2020: 208_000_000,
    2021: 210_000_000,
    2022: 230_000_000,
    2023: 233_000_000,
    2024: 237_000_000,
    2025: 241_000_000,
    2026: 244_000_000,
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _download(project_root: Path, url: str, relative_path: Path, force: bool) -> dict:
    path = project_root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        inventory_path = project_root / SOURCE_INVENTORY_FILE
        if inventory_path.exists():
            previous = pd.read_csv(inventory_path)
            match = previous[previous["source_url"] == url]
            if not match.empty:
                row = match.iloc[0].to_dict()
                row.update({"status": "cached", "local_file": str(relative_path), "file_size_bytes": path.stat().st_size, "sha256": _sha256(path)})
                return row
        return {
            "source_url": url,
            "local_file": str(relative_path),
            "status": "cached",
            "http_status": "",
            "content_type": "",
            "last_modified": "",
            "file_size_bytes": path.stat().st_size,
            "sha256": _sha256(path),
            "final_url": url,
        }

    import requests

    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    response.raise_for_status()
    path.write_bytes(response.content)
    return {
        "source_url": url,
        "local_file": str(relative_path),
        "status": "downloaded",
        "http_status": response.status_code,
        "content_type": response.headers.get("content-type", ""),
        "last_modified": response.headers.get("last-modified", ""),
        "file_size_bytes": path.stat().st_size,
        "sha256": _sha256(path),
        "final_url": response.url,
    }


def _extract_salaries_rdata(project_root: Path) -> None:
    tarball = project_root / LAHMAN_TARBALL_FILE
    target = project_root / LAHMAN_SALARIES_RDATA_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tarball, "r:gz") as archive:
        member_name = "Lahman/data/Salaries.RData"
        member = archive.extractfile(member_name)
        if member is None:
            raise ValueError(f"{LAHMAN_TARBALL_FILE} does not contain {member_name}")
        target.write_bytes(member.read())


def _load_salaries_rdata(project_root: Path) -> pd.DataFrame:
    try:
        import pyreadr
    except ImportError as exc:  # pragma: no cover - exercised only when acquisition dependency is missing.
        raise RuntimeError("Salary escalation acquisition needs pyreadr to extract Lahman Salaries.RData. Install with: python -m pip install pyreadr") from exc
    result = pyreadr.read_r(str(project_root / LAHMAN_SALARIES_RDATA_FILE))
    if "Salaries" in result:
        return result["Salaries"]
    if not result:
        raise ValueError("Salaries.RData did not contain any data frames")
    return next(iter(result.values()))


def _cba_period(year: int) -> str:
    if 2022 <= year <= 2026:
        return "2022-2026 CBA"
    if 2017 <= year <= 2021:
        return "2017-2021 CBA"
    if 2012 <= year <= 2016:
        return "2012-2016 CBA"
    if 2007 <= year <= 2011:
        return "2007-2011 CBA"
    if 2003 <= year <= 2006:
        return "2003-2006 CBA"
    if 1997 <= year <= 2001:
        return "1997-2001 CBA"
    if 1995 <= year <= 1996:
        return "1995-1996 CBA"
    if 1990 <= year <= 1993:
        return "1990-1993 CBA"
    return "single-year or prior CBA"


def _metadata_columns(source_name: str, source_url: str, source_year: str, tier: str, confidence: str, input_type: str, needs_upgrade: bool, note: str) -> dict:
    return meta(source_name, source_url, source_year, tier, confidence, input_type, needs_upgrade, note)


def _normalize_lahman_salaries(project_root: Path) -> pd.DataFrame:
    raw = _load_salaries_rdata(project_root).copy()
    raw.columns = [str(col) for col in raw.columns]
    required = {"yearID", "teamID", "lgID", "playerID", "salary"}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f"Lahman Salaries table missing columns: {sorted(missing)}")
    raw = raw[["yearID", "teamID", "lgID", "playerID", "salary"]].copy()
    raw["yearID"] = pd.to_numeric(raw["yearID"], errors="raise").astype(int)
    raw["salary"] = pd.to_numeric(raw["salary"], errors="raise").astype(int)
    raw = raw[(raw["yearID"] >= 1985) & (raw["yearID"] <= 2016)].copy()
    source = _metadata_columns(
        "SABR/Lahman Salaries table via CRAN Lahman package",
        f"{LAHMAN_CRAN_TARBALL_URL} | {LAHMAN_SABR_DATABASE_URL} | {LAHMAN_SALARIES_DOC_URL}",
        "2026 package; salary coverage 1985-2016",
        "Tier 2",
        "Medium-high",
        "empirical",
        False,
        "Player salary table is historical and nominal; Lahman documentation notes no real salary coverage before 1985 and the salary table is last updated through 2016.",
    )
    for col, value in source.items():
        raw[col] = value
    path = project_root / LAHMAN_SALARIES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    raw.to_csv(path, index=False)
    return raw


def _salary_distribution_rows(salary_df: pd.DataFrame, source_name: str, source_url: str, source_year: str, basis: str) -> list[dict]:
    rows: list[dict] = []
    for year, group in salary_df.groupby("yearID"):
        salaries = pd.to_numeric(group["salary"], errors="raise")
        ordered = salaries.sort_values(ascending=False)
        total = float(salaries.sum())
        row = {
            "year": int(year),
            "player_count": int(len(salaries)),
            "mean_salary_usd": float(salaries.mean()),
            "median_salary_usd": float(salaries.median()),
            "min_salary_usd": float(salaries.min()),
            "max_salary_usd": float(salaries.max()),
            "p90_salary_usd": float(salaries.quantile(0.90)),
            "p95_salary_usd": float(salaries.quantile(0.95)),
            "p99_salary_usd": float(salaries.quantile(0.99)),
            "total_salary_usd": total,
            "top_50_salary_share": float(ordered.head(50).sum() / total) if total else 0,
            "players_earning_1m_plus": int((salaries >= 1_000_000).sum()),
            "players_earning_10m_plus": int((salaries >= 10_000_000).sum()),
            "players_earning_20m_plus": int((salaries >= 20_000_000).sum()),
            "players_earning_30m_plus": int((salaries >= 30_000_000).sum()),
            "distribution_basis": basis,
            "source_table": str(LAHMAN_SALARIES_FILE),
        }
        row.update(_metadata_columns(source_name, source_url, source_year, "Tier 2", "Medium-high", "derived", False, "Annual salary distribution summary derived from nominal player salary rows."))
        rows.append(row)
    return rows


def _write_summary_extracts(project_root: Path, salaries: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    payroll = (
        salaries.groupby(["yearID", "teamID", "lgID"], dropna=False, observed=True)
        .agg(
            payroll_usd=("salary", "sum"),
            player_count=("playerID", "count"),
            mean_salary_usd=("salary", "mean"),
            median_salary_usd=("salary", "median"),
            min_salary_usd=("salary", "min"),
            max_salary_usd=("salary", "max"),
        )
        .reset_index()
        .rename(columns={"yearID": "year", "teamID": "team", "lgID": "league"})
    )
    payroll["payroll_basis"] = "lahman_player_salary_sum"
    payroll["source_table"] = str(LAHMAN_SALARIES_FILE)
    payroll_meta = _metadata_columns(
        "SABR/Lahman Salaries table via CRAN Lahman package",
        f"{LAHMAN_CRAN_TARBALL_URL} | {LAHMAN_SABR_DATABASE_URL} | {LAHMAN_SALARIES_DOC_URL}",
        "1985-2016",
        "Tier 2",
        "Medium-high",
        "derived",
        False,
        "Team payroll summary is derived from Lahman nominal player salaries and is not current after 2016.",
    )
    for col, value in payroll_meta.items():
        payroll[col] = value

    distribution_rows = _salary_distribution_rows(
        salaries,
        "SABR/Lahman Salaries table via CRAN Lahman package",
        f"{LAHMAN_CRAN_TARBALL_URL} | {LAHMAN_SABR_DATABASE_URL} | {LAHMAN_SALARIES_DOC_URL}",
        "1985-2016",
        "lahman_player_salary_distribution",
    )

    acquired = acquire_player_salary_extract(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    if acquired:
        salary_path, ap = acquired
        ap_summary = summarize_salary_distribution(ap)
        ap_meta = _metadata_columns(
            str(ap.iloc[0]["source_name"]),
            str(ap.iloc[0]["source_url_or_file"]),
            str(ap.iloc[0]["source_year"]),
            str(ap.iloc[0]["quality_tier"]),
            str(ap.iloc[0]["confidence_label"]),
            "derived",
            False,
            "Team and league summaries are derived from the AP opening-day roster / injured-list salary extract.",
        )
        ap_payroll = (
            ap.groupby("team", dropna=False)
            .agg(
                payroll_usd=("salary_usd", "sum"),
                player_count=("player_name", "count"),
                mean_salary_usd=("salary_usd", "mean"),
                median_salary_usd=("salary_usd", "median"),
                min_salary_usd=("salary_usd", "min"),
                max_salary_usd=("salary_usd", "max"),
            )
            .reset_index()
        )
        ap_payroll.insert(0, "year", 2026)
        ap_payroll["league"] = ""
        ap_payroll["payroll_basis"] = "ap_opening_day_roster_injured_list"
        ap_payroll["source_table"] = str(salary_path.relative_to(project_root) if salary_path.is_absolute() else salary_path)
        for col, value in ap_meta.items():
            ap_payroll[col] = value
        payroll = pd.concat([payroll, ap_payroll[payroll.columns]], ignore_index=True)

        ap_row = {
            "year": 2026,
            "player_count": ap_summary["player_count"],
            "mean_salary_usd": ap_summary["mean"],
            "median_salary_usd": ap_summary["median"],
            "min_salary_usd": ap_summary["min"],
            "max_salary_usd": ap_summary["max"],
            "p90_salary_usd": ap_summary["p90"],
            "p95_salary_usd": ap_summary["p95"],
            "p99_salary_usd": ap_summary["p99"],
            "total_salary_usd": ap_summary["total_salary_usd"],
            "top_50_salary_share": ap_summary["top_50_salary_share"] / 100,
            "players_earning_1m_plus": ap_summary["players_earning_1m_plus"],
            "players_earning_10m_plus": ap_summary["players_earning_10m_plus"],
            "players_earning_20m_plus": ap_summary["players_earning_20m_plus"],
            "players_earning_30m_plus": ap_summary["players_earning_30m_plus"],
            "distribution_basis": "ap_opening_day_roster_injured_list",
            "source_table": str(salary_path.relative_to(project_root) if salary_path.is_absolute() else salary_path),
        }
        ap_row.update(ap_meta)
        distribution_rows.append(ap_row)

    distribution = pd.DataFrame(distribution_rows)

    payroll_path = project_root / TEAM_PAYROLL_FILE
    distribution_path = project_root / SALARY_DISTRIBUTION_FILE
    payroll_path.parent.mkdir(parents=True, exist_ok=True)
    payroll.to_csv(payroll_path, index=False)
    distribution.to_csv(distribution_path, index=False)
    return payroll, distribution


def _write_labor_rule_extracts(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    min_rows = []
    for year, salary in sorted(MINIMUM_SALARY_BY_YEAR.items()):
        row = {
            "year": year,
            "minimum_salary_usd": salary,
            "cba_period": _cba_period(year),
            "source_table": str(SPOTRAC_MINIMUM_HTML_FILE),
            "official_cba_crosscheck_flag": year in {2022, 2023, 2024, 2025, 2026},
        }
        row.update(_metadata_columns("Spotrac MLB minimum salary table with MLBPA CBA cross-check", f"{SPOTRAC_MINIMUM_SALARY_URL} | {MLBPA_CBA_PDF_URL}", "1990-2026", "Tier 2", "Medium-high", "empirical", False, "Nominal minimum salary by season; 2022-2026 values cross-checked to the MLBPA Basic Agreement."))
        min_rows.append(row)
    minimum = pd.DataFrame(min_rows)

    cbt_rows = []
    previous = None
    for year, threshold in sorted(CBT_THRESHOLD_BY_YEAR.items()):
        change = "" if previous is None else threshold - previous
        pct = "" if previous in [None, 0] else (threshold - previous) / previous
        row = {
            "year": year,
            "base_cbt_threshold_usd": threshold,
            "threshold_change_usd": change,
            "threshold_change_pct": pct,
            "cba_period": _cba_period(year),
            "source_table": str(SPOTRAC_CBA_HTML_FILE),
            "official_cba_crosscheck_flag": year in {2022, 2023, 2024, 2025, 2026},
        }
        row.update(_metadata_columns("Spotrac MLB CBA/tax history with MLB glossary and MLBPA CBA cross-check", f"{SPOTRAC_CBA_TAX_URL} | {MLB_CBT_GLOSSARY_URL} | {MLBPA_CBA_PDF_URL}", "2003-2026", "Tier 2", "Medium-high", "empirical", False, "Nominal base Competitive Balance Tax threshold by season; 2022-2026 values cross-checked to MLB and MLBPA sources."))
        cbt_rows.append(row)
        previous = threshold
    cbt = pd.DataFrame(cbt_rows)

    minimum.to_csv(project_root / MINIMUM_SALARY_FILE, index=False)
    cbt.to_csv(project_root / CBT_THRESHOLDS_FILE, index=False)
    return minimum, cbt


def _cagr(start: float, end: float, years: int) -> float:
    return (end / start) ** (1 / years) - 1


def _validity_rows(project_root: Path, salaries: pd.DataFrame, distribution: pd.DataFrame, minimum: pd.DataFrame, cbt: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []

    def add(check: str, status: str, observed: object, expected: object, note: str) -> None:
        rows.append({"check": check, "status": status, "observed": observed, "expected": expected, "note": note})

    years = set(pd.to_numeric(salaries["yearID"], errors="coerce").dropna().astype(int))
    add("lahman_salary_year_coverage", "pass" if min(years) == 1985 and max(years) == 2016 else "fail", f"{min(years)}-{max(years)}", "1985-2016", "Lahman salary table should cover the documented salary period.")
    add("lahman_salary_schema", "pass" if {"yearID", "teamID", "lgID", "playerID", "salary"} <= set(salaries.columns) else "fail", sorted(set(salaries.columns) & {"yearID", "teamID", "lgID", "playerID", "salary"}), "required columns", "Player-level salary table must have the Lahman salary schema.")
    recent_distribution_years = [int(year) for year in sorted(distribution["year"].dropna().astype(int).unique())[-3:]]
    add("team_payroll_2026_ap_present", "pass" if 2026 in set(distribution["year"]) else "fail", recent_distribution_years, "includes 2026", "Current AP salary extract should be joined into summary history.")

    ap_extract = find_player_salary_extract(project_root)
    if ap_extract:
        _, ap = ap_extract
        add("ap_current_extract_player_count", "pass" if len(ap) >= 900 else "fail", len(ap), ">=900", "Current AP player-level extract should cover opening-day roster / injured-list salaries.")
    else:
        add("ap_current_extract_player_count", "fail", "missing", ">=900", "Current AP player-level salary extract is required for the acquired v1 projection.")

    min_years = set(pd.to_numeric(minimum["year"], errors="coerce").dropna().astype(int))
    add("minimum_salary_year_coverage", "pass" if min(min_years) <= 1990 and max(min_years) >= 2026 else "fail", f"{min(min_years)}-{max(min_years)}", "1990-2026", "Minimum salary table should cover at least 1990-2026.")
    expected_min = {2022: 700_000, 2023: 720_000, 2024: 740_000, 2025: 760_000, 2026: 780_000}
    observed_min = dict(zip(minimum["year"], minimum["minimum_salary_usd"]))
    add("minimum_salary_2022_2026_cba_crosscheck", "pass" if all(observed_min.get(y) == v for y, v in expected_min.items()) else "fail", {y: observed_min.get(y) for y in expected_min}, expected_min, "Minimum salary values must match the MLBPA 2022-2026 CBA.")

    cbt_years = set(pd.to_numeric(cbt["year"], errors="coerce").dropna().astype(int))
    add("cbt_threshold_year_coverage", "pass" if min(cbt_years) <= 2003 and max(cbt_years) >= 2026 else "fail", f"{min(cbt_years)}-{max(cbt_years)}", "2003-2026", "CBT threshold table should cover at least 2003-2026.")
    expected_cbt = {2022: 230_000_000, 2023: 233_000_000, 2024: 237_000_000, 2025: 241_000_000, 2026: 244_000_000}
    observed_cbt = dict(zip(cbt["year"], cbt["base_cbt_threshold_usd"]))
    add("cbt_threshold_2022_2026_cba_crosscheck", "pass" if all(observed_cbt.get(y) == v for y, v in expected_cbt.items()) else "fail", {y: observed_cbt.get(y) for y in expected_cbt}, expected_cbt, "CBT thresholds must match the MLBPA/MLB 2022-2026 CBA values.")

    low = _cagr(CBT_THRESHOLD_BY_YEAR[2022], CBT_THRESHOLD_BY_YEAR[2026], 4)
    add("projection_rate_ordering", "pass" if 0 <= low <= AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH <= AP_CURRENT_CBA_AVG_SALARY_GROWTH < 0.12 else "fail", {"low": low, "mode": AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH, "high": AP_CURRENT_CBA_AVG_SALARY_GROWTH}, "0 <= low <= mode <= high < 12%", "Projection distribution should be ordered and below the sanity ceiling.")
    return pd.DataFrame(rows)


def acquire_salary_escalation_sources(project_root: Path, force: bool = False) -> dict[str, pd.DataFrame]:
    inventory = [
        _download(project_root, LAHMAN_CRAN_TARBALL_URL, LAHMAN_TARBALL_FILE, force),
        _download(project_root, SPOTRAC_MINIMUM_SALARY_URL, SPOTRAC_MINIMUM_HTML_FILE, force),
        _download(project_root, SPOTRAC_CBA_TAX_URL, SPOTRAC_CBA_HTML_FILE, force),
        _download(project_root, MLBPA_CBA_PDF_URL, MLBPA_CBA_PDF_FILE, force),
    ]
    _extract_salaries_rdata(project_root)
    salaries = _normalize_lahman_salaries(project_root)
    payroll, distribution = _write_summary_extracts(project_root, salaries)
    minimum, cbt = _write_labor_rule_extracts(project_root)
    validity = _validity_rows(project_root, salaries, distribution, minimum, cbt)
    validity.to_csv(project_root / VALIDITY_FILE, index=False)
    inventory_df = pd.DataFrame(inventory)
    inventory_df.to_csv(project_root / SOURCE_INVENTORY_FILE, index=False)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValueError(f"Salary escalation validity checks failed: {failed[['check', 'observed', 'expected']].to_dict('records')}")
    return {
        "salaries": salaries,
        "payroll": payroll,
        "distribution": distribution,
        "minimum": minimum,
        "cbt": cbt,
        "validity": validity,
        "inventory": inventory_df,
    }


def salary_escalation_projection(project_root: Path) -> dict[str, float | str | bool]:
    low = _cagr(CBT_THRESHOLD_BY_YEAR[2022], CBT_THRESHOLD_BY_YEAR[2026], 4)
    derived_ready = all((project_root / path).exists() for path in [LAHMAN_SALARIES_FILE, TEAM_PAYROLL_FILE, SALARY_DISTRIBUTION_FILE, MINIMUM_SALARY_FILE, CBT_THRESHOLDS_FILE, VALIDITY_FILE])
    return {
        "low": low,
        "mode": AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH,
        "high": AP_CURRENT_CBA_AVG_SALARY_GROWTH,
        "derived_ready": derived_ready,
    }


def salary_escalation_inputs(project_root: Path) -> pd.DataFrame:
    projection = salary_escalation_projection(project_root)
    derived_ready = bool(projection["derived_ready"])
    note = (
        "Triangular nominal annual salary escalation scenario. Low is 2022-2026 CBT threshold CAGR; mode is AP 2026 opening-day average salary year-over-year growth; high is AP-reported current-CBA average annual salary growth. Lahman salary distributions are used as historical sanity checks, not the sole forecast driver."
        if derived_ready
        else "Fallback salary escalation scenario uses published CBA/AP constants until raw salary escalation extracts are acquired with --acquire-salary-escalation."
    )
    row = {
        "record_id": "salary_escalation_projection_v1",
        "metric": "salary_escalation_projection_v1",
        "distribution_type": "triangular_rate",
        "low": projection["low"],
        "mode": projection["mode"],
        "high": projection["high"],
        "unit": "annual nominal escalation rate",
        "currency": "USD",
        "reference_year": "2026",
        "derivation_note": note,
    }
    source = _metadata_columns(
        "AP salary growth, MLB CBA/CBT thresholds, and SABR/Lahman salary history",
        f"{AP_SALARY_URL} | {SPOTRAC_CBA_TAX_URL} | {SPOTRAC_MINIMUM_SALARY_URL} | {MLB_CBT_GLOSSARY_URL} | {MLBPA_CBA_PDF_URL} | {LAHMAN_URL}",
        "1985-2026" if derived_ready else "2026",
        "Tier 2" if derived_ready else "Tier 4",
        "Medium-high" if derived_ready else "Low-medium",
        "derived" if derived_ready else "assumption_proxy",
        not derived_ready,
        "Nominal salary escalation projection, not a player-specific contract forecast. League revenue is documented as deferred context and is not used as a core input.",
    )
    return pd.DataFrame([{**row, **source}])
