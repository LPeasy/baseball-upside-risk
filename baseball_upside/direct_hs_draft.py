"""Direct high-school draft numerator acquisition and rate inputs."""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Iterable

import pandas as pd

from .sources import NCAA_URL, TBC_URL, meta

MLB_STATS_API_DRAFT_URL_TEMPLATE = "https://statsapi.mlb.com/api/v1/draft/{year}"
MLB_STATS_API_DRAFT_CACHE_DIR = Path("data/raw/source_artifacts/mlb_stats_api_draft")
MLB_STATS_API_DRAFT_SOURCE_FILE = Path("data/raw/manual_extracts/mlb_stats_api_draft_source_2021_2025.csv")
MLB_STATS_API_DRAFT_WINDOW_YEARS = tuple(range(2021, 2026))
DIRECT_HS_DRAFT_BASELINE_YEAR = 2025
DIRECT_HS_DRAFT_DENOMINATOR_GAP = "Acquire grade-level/senior baseball participant counts from NFHS or state associations."


def _cache_path(project_root: Path, year: int) -> Path:
    return project_root / MLB_STATS_API_DRAFT_CACHE_DIR / f"mlb_stats_api_draft_{year}.json"


def _source_url(year: int) -> str:
    return MLB_STATS_API_DRAFT_URL_TEMPLATE.format(year=year)


def _fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "baseball-upside-risk-model/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def acquire_mlb_stats_api_draft_window(
    project_root: Path,
    years: Iterable[int] = MLB_STATS_API_DRAFT_WINDOW_YEARS,
    force: bool = False,
    sleep_seconds: float = 0.25,
) -> pd.DataFrame:
    """Fetch and cache MLB Stats API draft JSON for the modern 20-round window."""

    years = tuple(int(year) for year in years)
    cache_dir = project_root / MLB_STATS_API_DRAFT_CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    for index, year in enumerate(years):
        path = _cache_path(project_root, year)
        if force or not path.exists():
            payload = _fetch_json(_source_url(year))
            path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
            if sleep_seconds and index < len(years) - 1:
                time.sleep(sleep_seconds)
    return normalize_mlb_stats_api_draft_source(project_root, years)


def normalize_mlb_stats_api_draft_source(
    project_root: Path,
    years: Iterable[int] = MLB_STATS_API_DRAFT_WINDOW_YEARS,
) -> pd.DataFrame:
    """Normalize cached MLB draft JSON into one source row per actual pick."""

    years = tuple(int(year) for year in years)
    rows: list[dict] = []
    for year in years:
        path = _cache_path(project_root, year)
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        for pick in _iter_draft_picks(payload):
            school = pick.get("school") or {}
            person = pick.get("person") or {}
            team = pick.get("team") or {}
            school_class = str(school.get("schoolClass") or "").strip()
            school_class_upper = school_class.upper()
            overall_pick = pick.get("pickNumber") or pick.get("displayPickNumber") or ""
            rows.append(
                {
                    "draft_year": year,
                    "round": pick.get("pickRound", ""),
                    "overall_pick": overall_pick,
                    "player_name": person.get("fullName") or pick.get("fullName") or "",
                    "draft_team": team.get("name", ""),
                    "school_name": school.get("name", ""),
                    "school_class": school_class,
                    "school_city": school.get("city", ""),
                    "school_state": school.get("state", ""),
                    "school_country": school.get("country", ""),
                    "source_type": _source_type_from_school_class(school_class),
                    "hs_class_flag": school_class_upper.startswith("HS"),
                    "hs_sr_flag": school_class_upper == "HS SR",
                    "hs_jr_flag": school_class_upper == "HS JR",
                    "mlbam_id": person.get("id", ""),
                    "bis_player_id": pick.get("bisPlayerId", ""),
                    "source_url": _source_url(year),
                    "source_file": str(path.relative_to(project_root)).replace("\\", "/"),
                }
            )
    columns = [
        "draft_year",
        "round",
        "overall_pick",
        "player_name",
        "draft_team",
        "school_name",
        "school_class",
        "school_city",
        "school_state",
        "school_country",
        "source_type",
        "hs_class_flag",
        "hs_sr_flag",
        "hs_jr_flag",
        "mlbam_id",
        "bis_player_id",
        "source_url",
        "source_file",
    ]
    out = pd.DataFrame(rows, columns=columns)
    output_path = project_root / MLB_STATS_API_DRAFT_SOURCE_FILE
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(output_path, index=False)
    return out


def _iter_draft_picks(payload: dict) -> Iterable[dict]:
    drafts = payload.get("drafts") or {}
    for round_row in drafts.get("rounds", []):
        for pick in round_row.get("picks", []):
            if pick.get("isPass"):
                continue
            yield pick


def _source_type_from_school_class(school_class: str) -> str:
    value = school_class.upper()
    if value.startswith("HS"):
        return "high_school"
    if value.startswith("JC"):
        return "junior_college"
    if value.startswith("4YR"):
        return "college"
    if value == "NS":
        return "not_specified"
    return "other_unknown" if value else "missing"


def direct_hs_draft_rate_inputs(project_root: Path, values: dict[str, float]) -> pd.DataFrame:
    """Build direct-HS draft-rate rows from cached MLB Stats API data when available."""

    source = load_mlb_stats_api_draft_source(project_root)
    if source.empty and any(_cache_path(project_root, year).exists() for year in MLB_STATS_API_DRAFT_WINDOW_YEARS):
        source = normalize_mlb_stats_api_draft_source(project_root)
    if source.empty:
        return _fallback_direct_hs_draft_rate(values)

    rows: list[dict] = []
    participant_total = float(values["HS_BASEBALL_PARTICIPANTS_2024_25"])
    denominator = participant_total / 4
    source_meta = meta(
        "MLB Stats API draft endpoint and NCAA/NFHS high school baseball participant denominator",
        f"{MLB_STATS_API_DRAFT_URL_TEMPLATE} | {NCAA_URL}",
        "2021-2025; denominator 2024-25",
        "Tier 3",
        "Medium-high",
        "derived_proxy",
        True,
        f"MLB Stats API supplies the numerator; NFHS supplies total high-school baseball participants. {DIRECT_HS_DRAFT_DENOMINATOR_GAP}",
    )
    for year, group in source.groupby("draft_year", sort=True):
        hs = group["hs_class_flag"].astype(bool)
        attrs = {
            "draft_year": int(year),
            "total_picks": int(len(group)),
            "hs_picks": int(hs.sum()),
            "hs_sr_picks": int(group["hs_sr_flag"].astype(bool).sum()),
            "hs_jr_picks": int(group["hs_jr_flag"].astype(bool).sum()),
            "hs_participants_total": participant_total,
            "cohort_denominator": denominator,
            "direct_hs_draft_rate": float(hs.sum()) / denominator,
            "baseline_year_flag": int(year) == DIRECT_HS_DRAFT_BASELINE_YEAR,
            "source_table": MLB_STATS_API_DRAFT_SOURCE_FILE.as_posix(),
        }
        rows.append({"record_id": f"direct_hs_draft_rate_{int(year)}", **attrs, **source_meta})
    return pd.DataFrame(rows)


def load_mlb_stats_api_draft_source(project_root: Path) -> pd.DataFrame:
    path = project_root / MLB_STATS_API_DRAFT_SOURCE_FILE
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _fallback_direct_hs_draft_rate(values: dict[str, float]) -> pd.DataFrame:
    participant_total = float(values["HS_BASEBALL_PARTICIPANTS_2024_25"])
    denominator = participant_total / 4
    hs_picks = int(values["TBC_HIGH_SCHOOL_PLAYERS_2025"])
    total = int(values["TBC_TOTAL_PICKS_2025"])
    attrs = {
        "draft_year": DIRECT_HS_DRAFT_BASELINE_YEAR,
        "total_picks": total,
        "hs_picks": hs_picks,
        "hs_sr_picks": "",
        "hs_jr_picks": "",
        "hs_participants_total": participant_total,
        "cohort_denominator": denominator,
        "direct_hs_draft_rate": hs_picks / denominator,
        "baseline_year_flag": True,
        "source_table": "",
    }
    source_meta = meta(
        "The Baseball Cube 2025 MLB Draft summary and NCAA/NFHS high school baseball participant denominator",
        f"{TBC_URL} | {NCAA_URL}",
        "2025; denominator 2024-25",
        "Tier 3",
        "Medium",
        "derived_proxy",
        True,
        f"MLB Stats API draft-window cache is missing; fallback uses Baseball Cube numerator. {DIRECT_HS_DRAFT_DENOMINATOR_GAP}",
    )
    return pd.DataFrame([{"record_id": "direct_hs_draft_rate_2025_fallback", **attrs, **source_meta}])
