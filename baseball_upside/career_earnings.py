"""Acquire and summarize MLB career-earnings top-tail data."""

from __future__ import annotations

import re
import unicodedata
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests

SPOTRAC_CAREER_EARNINGS_URL = "https://www.spotrac.com/mlb/rankings/earnings-career"
BREF_CAREER_SALARY_URL = "https://www.baseball-reference.com/leaders/leaders_salaries.shtml"
SPOTRAC_CAREER_EARNINGS_FILE = Path("data/raw/manual_extracts/spotrac_mlb_career_earnings_top100.csv")
BREF_CAREER_SALARY_FILE = Path("data/raw/manual_extracts/baseball_reference_mlb_career_salary_top100.csv")
CAREER_EARNINGS_VALIDITY_FILE = Path("data/raw/manual_extracts/mlb_career_earnings_top_tail_validity_report.csv")

METADATA = ["source_name", "source_url_or_file", "source_year", "quality_tier", "confidence_label", "input_type", "needs_upgrade", "limitation_note"]


def _money_to_float(series: pd.Series) -> pd.Series:
    return series.astype(str).str.replace(r"[$,]", "", regex=True).astype(float)


def _norm_name(value: object) -> str:
    text = str(value or "").replace("\xa0", " ")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", text)


def parse_spotrac_career_earnings(html: bytes | str) -> pd.DataFrame:
    tables = pd.read_html(BytesIO(html) if isinstance(html, bytes) else html)
    table = tables[0]
    df = pd.DataFrame(
        {
            "rank": table["Rank"].astype(int),
            "player_name": table["Player"].astype(str),
            "position": table["Pos"].astype(str),
            "draft": table["Draft"].astype(str),
            "years_of_experience": pd.to_numeric(table["YOE"], errors="coerce"),
            "teams_text": table["Teams"].astype(str),
            "career_earnings_usd": _money_to_float(table["Earnings"]),
        }
    )
    df["source_name"] = "Spotrac MLB career earnings ranking"
    df["source_url_or_file"] = SPOTRAC_CAREER_EARNINGS_URL
    df["source_year"] = "2026"
    df["quality_tier"] = "Tier 2"
    df["confidence_label"] = "Medium-high"
    df["input_type"] = "empirical"
    df["needs_upgrade"] = False
    df["limitation_note"] = "Public top-100 career earnings ranking; not inflation-adjusted and not a complete distribution below the top 100."
    return df


def parse_bref_career_salary(html: bytes | str) -> pd.DataFrame:
    tables = pd.read_html(BytesIO(html) if isinstance(html, bytes) else html)
    table = tables[0]
    df = pd.DataFrame(
        {
            "rank": table["Rank"].astype(int),
            "player_name": table["Player"].astype(str).str.replace("\xa0", " ", regex=False),
            "career_salary_usd": _money_to_float(table["Career Salary"]),
        }
    )
    df["source_name"] = "Baseball-Reference career salary leaders"
    df["source_url_or_file"] = BREF_CAREER_SALARY_URL
    df["source_year"] = "2026"
    df["quality_tier"] = "Tier 2"
    df["confidence_label"] = "Medium"
    df["input_type"] = "empirical"
    df["needs_upgrade"] = False
    df["limitation_note"] = "Public top-100 career salary leader table used only as a cross-check because salary definitions differ from Spotrac career earnings."
    return df


def validate_top100(df: pd.DataFrame, value_col: str, source_label: str) -> None:
    required = {"rank", "player_name", value_col, *METADATA}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{source_label} career earnings extract missing columns: {sorted(missing)}")
    if len(df) != 100:
        raise ValueError(f"{source_label} career earnings extract expected 100 rows, got {len(df)}")
    if set(df["rank"].astype(int)) != set(range(1, 101)):
        raise ValueError(f"{source_label} career earnings ranks must be unique 1-100")
    values = pd.to_numeric(df[value_col], errors="coerce")
    if values.isna().any() or (values <= 0).any():
        raise ValueError(f"{source_label} career earnings values must be positive")
    if not values.is_monotonic_decreasing:
        raise ValueError(f"{source_label} career earnings values must be sorted descending")
    text = df.astype(str).to_csv(index=False)
    if "\\Downloads\\" in text or "/Downloads/" in text:
        raise ValueError(f"{source_label} career earnings extract contains a Downloads path")


def acquire_career_earnings(project_root: Path, allow_network: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    spotrac_path = project_root / SPOTRAC_CAREER_EARNINGS_FILE
    bref_path = project_root / BREF_CAREER_SALARY_FILE
    if spotrac_path.exists() and bref_path.exists():
        spotrac = pd.read_csv(spotrac_path)
        bref = pd.read_csv(bref_path)
        validate_top100(spotrac, "career_earnings_usd", "Spotrac")
        validate_top100(bref, "career_salary_usd", "Baseball-Reference")
        return spotrac, bref
    if not allow_network:
        return pd.DataFrame(), pd.DataFrame()

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    spotrac = parse_spotrac_career_earnings(session.get(SPOTRAC_CAREER_EARNINGS_URL, timeout=30).content)
    bref = parse_bref_career_salary(session.get(BREF_CAREER_SALARY_URL, timeout=30).content)
    validate_top100(spotrac, "career_earnings_usd", "Spotrac")
    validate_top100(bref, "career_salary_usd", "Baseball-Reference")
    spotrac_path.parent.mkdir(parents=True, exist_ok=True)
    spotrac.to_csv(spotrac_path, index=False)
    bref.to_csv(bref_path, index=False)
    write_validity_report(project_root, spotrac, bref)
    return spotrac, bref


def write_validity_report(project_root: Path, spotrac: pd.DataFrame, bref: pd.DataFrame) -> pd.DataFrame:
    spot = spotrac.assign(name_key=spotrac["player_name"].map(_norm_name), spotrac_value=spotrac["career_earnings_usd"])
    bref2 = bref.assign(name_key=bref["player_name"].map(_norm_name), bref_value=bref["career_salary_usd"])
    common = spot.merge(bref2, on="name_key", how="inner")
    abs_pct_diff = (common["spotrac_value"] - common["bref_value"]).abs() / common["bref_value"]
    rank_corr = common["spotrac_value"].rank().corr(common["bref_value"].rank())
    rows = [
        ("spotrac_top100_row_count", len(spotrac), "pass" if len(spotrac) == 100 else "fail", "Primary source should parse exactly 100 ranked players."),
        ("spotrac_min_top100_earnings", spotrac["career_earnings_usd"].min(), "pass" if spotrac["career_earnings_usd"].min() >= 100_000_000 else "review", "Top-100 floor should remain above the model's $100M superstar threshold."),
        ("bref_crosscheck_common_players", len(common), "pass" if len(common) >= 85 else "review", "Name overlap between Spotrac and Baseball-Reference top-100 lists."),
        ("bref_crosscheck_rank_correlation", rank_corr, "pass" if rank_corr >= 0.85 else "review", "Rank-order agreement; exact values differ because source definitions differ."),
        ("bref_crosscheck_median_abs_pct_diff", abs_pct_diff.median(), "pass" if abs_pct_diff.median() <= 0.10 else "review", "Median absolute percent difference for common players."),
        ("bref_crosscheck_top25_overlap", len(set(spot.head(25)["name_key"]) & set(bref2.head(25)["name_key"])), "pass", "Top-25 overlap is informational because source definitions differ."),
    ]
    report = pd.DataFrame(rows, columns=["validity_check", "value", "status", "note"])
    path = project_root / CAREER_EARNINGS_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report


def top_tail_summary(project_root: Path, allow_network: bool = True) -> tuple[dict[str, float], pd.DataFrame]:
    spotrac, bref = acquire_career_earnings(project_root, allow_network=allow_network)
    if spotrac.empty:
        return {}, pd.DataFrame()
    if not (project_root / CAREER_EARNINGS_VALIDITY_FILE).exists() and not bref.empty:
        write_validity_report(project_root, spotrac, bref)
    values = spotrac["career_earnings_usd"].astype(float)
    summary = {
        "player_count": len(values),
        "low": values.quantile(0.10),
        "mode": values.median(),
        "high": values.quantile(0.90),
        "mean": values.mean(),
        "median": values.median(),
        "p90": values.quantile(0.90),
        "p95": values.quantile(0.95),
        "p99": values.quantile(0.99),
        "observed_min": values.min(),
        "observed_max": values.max(),
        "count_100m_plus": int((values >= 100_000_000).sum()),
        "count_250m_plus": int((values >= 250_000_000).sum()),
        "count_500m_plus": int((values >= 500_000_000).sum()),
    }
    return summary, spotrac
