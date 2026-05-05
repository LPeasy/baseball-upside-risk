"""Acquire and summarize current MLB player-level salary data."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

AP_THESCORE_URL = "https://www.thescore.com/news/3518598"
AP_NOLA_URL = "https://www.nola.com/ap/sports/agate/2026-major-league-baseball-salaries/article_26a58127-6ee8-591e-8ee8-69b389a1cff6.html"
AP_PLAYER_SALARY_THESCORE_CSV = Path("data/raw/manual_extracts/ap_2026_mlb_player_salaries_thescore.csv")
AP_PLAYER_SALARY_NOLA_CSV = Path("data/raw/manual_extracts/ap_2026_mlb_player_salaries_nola.csv")
SALARY_SOURCE_REPORT = Path("outputs/logs/mlb_salary_source_access_report.csv")

AP_SALARY_ANCHORS = {
    "player_count": 942,
    "mean": 5335966,
    "median": 1400000,
    "min": 780000,
    "players_earning_1m_plus": 519,
    "players_earning_10m_plus": 168,
    "players_earning_20m_plus": 74,
    "players_earning_30m_plus": 19,
    "top_50_salary_share": 30.0,
}

TEAM_NAMES = {
    "ATHLETICS",
    "BALTIMORE ORIOLES",
    "BOSTON RED SOX",
    "CHICAGO WHITE SOX",
    "CLEVELAND GUARDIANS",
    "DETROIT TIGERS",
    "HOUSTON ASTROS",
    "KANSAS CITY ROYALS",
    "LOS ANGELES ANGELS",
    "MINNESOTA TWINS",
    "NEW YORK YANKEES",
    "SEATTLE MARINERS",
    "TAMPA BAY RAYS",
    "TEXAS RANGERS",
    "TORONTO BLUE JAYS",
    "ARIZONA DIAMONDBACKS",
    "ATLANTA BRAVES",
    "CHICAGO CUBS",
    "CINCINNATI REDS",
    "COLORADO ROCKIES",
    "LOS ANGELES DODGERS",
    "MIAMI MARLINS",
    "MILWAUKEE BREWERS",
    "NEW YORK METS",
    "PHILADELPHIA PHILLIES",
    "PITTSBURGH PIRATES",
    "ST. LOUIS CARDINALS",
    "SAN DIEGO PADRES",
    "SAN FRANCISCO GIANTS",
    "WASHINGTON NATIONALS",
}

PLAYER_SALARY_COLUMNS = [
    "salary_year",
    "team",
    "player_name",
    "injured_list_flag",
    "salary_usd",
    "salary_text_raw",
    "source_name",
    "source_url_or_file",
    "source_year",
    "quality_tier",
    "confidence_label",
    "input_type",
    "needs_upgrade",
    "limitation_note",
]

_SALARY_ONLY = re.compile(r"^\$?\d{1,3}(?:,\d{3})*(?:\.\d+)?$")
_INLINE_SALARY = re.compile(r"^(?P<name>.+?)\s+(?P<salary>\$?\d{1,3}(?:,\d{3})*(?:\.\d+)?)$")


@dataclass(frozen=True)
class SalarySource:
    source_name: str
    url: str
    output_file: Path


SOURCES = [
    SalarySource("AP 2026 MLB player salary list via theScore", AP_THESCORE_URL, AP_PLAYER_SALARY_THESCORE_CSV),
    SalarySource("AP 2026 MLB player salary list via NOLA.com agate mirror", AP_NOLA_URL, AP_PLAYER_SALARY_NOLA_CSV),
]


def _salary_to_int(value: object) -> int:
    text = str(value).replace("$", "").replace(",", "").strip()
    return int(float(text))


def _team_header(line: str) -> str | None:
    text = line.strip()
    if text in TEAM_NAMES:
        return text
    if text.endswith(" Salary") and text.removesuffix(" Salary") in TEAM_NAMES:
        return text.removesuffix(" Salary")
    return None


def parse_ap_salary_text(text: str, source_name: str, source_url: str) -> pd.DataFrame:
    """Parse AP agate salary text into one row per player salary record."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows: list[dict] = []
    team: str | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        header = _team_header(line)
        if header:
            team = header
            i += 1
            continue
        if team is None or line == "Salary" or _SALARY_ONLY.match(line):
            i += 1
            continue

        salary_text = ""
        raw_name = line
        inline = _INLINE_SALARY.match(line)
        if inline:
            raw_name = inline.group("name").strip()
            salary_text = inline.group("salary")
        elif i + 1 < len(lines) and _SALARY_ONLY.match(lines[i + 1]):
            salary_text = lines[i + 1]
            i += 1

        if salary_text:
            injured = raw_name.lower().startswith("il-")
            player_name = raw_name[3:].strip() if injured else raw_name
            rows.append(
                {
                    "salary_year": 2026,
                    "team": team,
                    "player_name": player_name,
                    "injured_list_flag": injured,
                    "salary_usd": _salary_to_int(salary_text),
                    "salary_text_raw": f"{raw_name} | {salary_text}",
                    "source_name": source_name,
                    "source_url_or_file": source_url,
                    "source_year": "2026",
                    "quality_tier": "Tier 2",
                    "confidence_label": "High",
                    "input_type": "empirical",
                    "needs_upgrade": False,
                    "limitation_note": "AP player-level opening-day roster / injured-list salary list; salaries include prorated shares of signing bonuses and other guaranteed income where AP included them.",
                }
            )
        i += 1
    return pd.DataFrame(rows, columns=PLAYER_SALARY_COLUMNS)


def parse_ap_salary_html(html: str, source_name: str, source_url: str) -> pd.DataFrame:
    text = BeautifulSoup(html, "html.parser").get_text("\n")
    return parse_ap_salary_text(text, source_name, source_url)


def validate_player_salary_extract(df: pd.DataFrame, path: Path | None = None) -> None:
    missing = [col for col in PLAYER_SALARY_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"MLB player salary extract missing columns: {missing}")
    if path and ("\\Downloads\\" in str(path) or "/Downloads/" in str(path)):
        raise ValueError("MLB player salary extract path must be repo-local, not Downloads")
    text = df.astype(str).to_csv(index=False)
    if "\\Downloads\\" in text or "/Downloads/" in text:
        raise ValueError("MLB player salary extract metadata contains a Downloads path")
    salaries = pd.to_numeric(df["salary_usd"], errors="coerce")
    if salaries.isna().any() or (salaries < 0).any():
        raise ValueError("MLB player salary extract has nonnumeric or negative salary_usd")
    if len(df) < 900:
        raise ValueError(f"MLB player salary extract has {len(df)} rows; expected at least 900 AP player records")


def find_player_salary_extract(project_root: Path) -> tuple[Path, pd.DataFrame] | None:
    for relative in [AP_PLAYER_SALARY_THESCORE_CSV, AP_PLAYER_SALARY_NOLA_CSV]:
        path = project_root / relative
        if path.exists():
            df = pd.read_csv(path, dtype={"source_year": "string"})
            validate_player_salary_extract(df, path)
            return path, df
    return None


def acquire_player_salary_extract(project_root: Path, allow_network: bool = True) -> tuple[Path, pd.DataFrame] | None:
    existing = find_player_salary_extract(project_root)
    if existing:
        return existing
    if not allow_network:
        return None

    import requests

    attempts: list[dict] = []
    for source in SOURCES:
        try:
            response = requests.get(source.url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            status = response.status_code
            df = parse_ap_salary_html(response.text, source.source_name, source.url) if status == 200 else pd.DataFrame(columns=PLAYER_SALARY_COLUMNS)
            attempts.append({"source_name": source.source_name, "source_url": source.url, "status": status, "parsed_rows": len(df), "used": len(df) >= 900})
            if len(df) >= 900:
                path = project_root / source.output_file
                path.parent.mkdir(parents=True, exist_ok=True)
                df.to_csv(path, index=False)
                _write_source_report(project_root, attempts)
                validate_player_salary_extract(df, path)
                return path, df
        except Exception as exc:  # pragma: no cover - network failures vary.
            attempts.append({"source_name": source.source_name, "source_url": source.url, "status": "error", "parsed_rows": 0, "used": False, "error": str(exc)})
    _write_source_report(project_root, attempts)
    return None


def _write_source_report(project_root: Path, attempts: list[dict]) -> None:
    path = project_root / SALARY_SOURCE_REPORT
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(attempts).to_csv(path, index=False)


def summarize_salary_distribution(df: pd.DataFrame) -> dict[str, float]:
    salaries = pd.to_numeric(df["salary_usd"], errors="raise")
    total = float(salaries.sum())
    ordered = salaries.sort_values(ascending=False)
    summary: dict[str, float] = {
        "player_count": int(len(salaries)),
        "mean": float(salaries.mean()),
        "median": float(salaries.median()),
        "min": float(salaries.min()),
        "max": float(salaries.max()),
        "p90": float(salaries.quantile(0.90)),
        "p95": float(salaries.quantile(0.95)),
        "p99": float(salaries.quantile(0.99)),
        "total_salary_usd": total,
        "top_50_salary_share": float(ordered.head(50).sum() / total * 100),
    }
    for threshold in [1_000_000, 10_000_000, 20_000_000, 30_000_000]:
        count = int((salaries >= threshold).sum())
        label = f"players_earning_{int(threshold / 1_000_000)}m_plus"
        summary[label] = count
        summary[f"{label}_share"] = count / len(salaries)
    return summary


def calibration_passes(summary: dict[str, float]) -> dict[str, bool]:
    return {
        "mean": abs(summary["mean"] - AP_SALARY_ANCHORS["mean"]) <= AP_SALARY_ANCHORS["mean"] * 0.10,
        "median": abs(summary["median"] - AP_SALARY_ANCHORS["median"]) <= AP_SALARY_ANCHORS["median"] * 0.10,
        "players_earning_10m_plus": abs(summary["players_earning_10m_plus"] - AP_SALARY_ANCHORS["players_earning_10m_plus"]) <= AP_SALARY_ANCHORS["players_earning_10m_plus"] * 0.15,
        "players_earning_30m_plus": abs(summary["players_earning_30m_plus"] - AP_SALARY_ANCHORS["players_earning_30m_plus"]) <= AP_SALARY_ANCHORS["players_earning_30m_plus"] * 0.20,
    }
