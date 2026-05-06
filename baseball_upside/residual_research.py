"""Residual-risk research outputs and acquisition helpers.

The functions in this module make the remaining model-risk upgrades explicit:
licensed extracts are first-class inputs, public fallback scrapes are cached, and
model-ready outputs stay clearly labeled until acceptance gates are met.
"""

from __future__ import annotations

import io
import random
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Iterable

import pandas as pd
import requests

from .modern_draft_outcomes import (
    MODERN_DRAFT_JSON_DIR,
    MODERN_DRAFT_OUTCOMES_FILE,
    MODERN_DRAFT_YEARS,
    build_modern_draft_outcomes,
)
from .sources import NCAA_NIL_ASSIST_URL, OPENDORSE_NIL_AT_3_URL, TBC_URL, meta

TBC_DRAFT_REGISTER_URL = "https://www.thebaseballcube.com/content/store/baseball-draft-register-historical/"
TBC_MILB_STATS_HISTORY_URL = "https://www.thebaseballcube.com/content/store/minor-league-baseball-statistics-historical/"
BREF_DRAFT_URL_TEMPLATE = "https://www.baseball-reference.com/draft/index.fcgi?year_ID={year}&draft_round={round}&draft_type=junreg&query_type=year_round"
TBC_DRAFT_ROUND_URL_TEMPLATE = "https://www.thebaseballcube.com/content/draft_round/{year}~{round}~June-Reg/"
PERFECT_GAME_SIGNINGS_URL_TEMPLATE = "https://www.perfectgame.org/Draft/Signings.aspx?y={year}"
MLB_STATS_API_SPORTS_URL = "https://statsapi.mlb.com/api/v1/sports"
MLB_STATS_API_PLAYER_STATS_URL = "https://statsapi.mlb.com/api/v1/people/{mlbam_id}/stats"
ON3_NIL_DEALS_URL = "https://www.on3.com/nil/deals/"
NCAA_NIL_ASSIST_OVERVIEW_URL = "https://ncaaorg.s3.amazonaws.com/ncaa/NIL/NILAssist_GeneralOverview.pdf"

SIGNING_STATUS_START_YEAR = 2012
SIGNING_STATUS_END_YEAR = 2025
SIGNING_STATUS_YEARS = range(SIGNING_STATUS_START_YEAR, SIGNING_STATUS_END_YEAR + 1)
COVID_DRAFT_YEAR = 2020

HISTORICAL_DRAFT_SIGNING_STATUS_FILE = Path("data/raw/manual_extracts/historical_draft_signing_status_2012_2025.csv")
HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE = Path("data/raw/manual_extracts/historical_draft_signing_status_2012_2025_validity_report.csv")
DRAFTED_TO_MLB_SIGNED_MODERN_VALIDATION_FILE = Path("data/raw/manual_extracts/drafted_to_mlb_signed_modern_validation.csv")
SIGNING_PROBABILITY_MODERN_FILE = Path("data/raw/manual_extracts/signing_probability_modern_by_source_round.csv")
BREF_DRAFT_SIGNING_DIR = Path("data/raw/source_artifacts/baseball_reference_draft_2012_2025")
BREF_DRAFT_SIGNING_COMBINED_FILE = BREF_DRAFT_SIGNING_DIR / "baseball_reference_draft_2012_2025.csv"
LEGACY_BREF_DRAFT_SIGNING_DIR = Path("data/raw/source_artifacts/baseball_reference_draft_2012_2018")
LEGACY_BREF_DRAFT_SIGNING_COMBINED_FILE = LEGACY_BREF_DRAFT_SIGNING_DIR / "baseball_reference_draft_2012_2018.csv"
TBC_PUBLIC_DRAFT_ROUND_DIR = Path("data/raw/source_artifacts/tbc_public_draft_round_2012_2025")
TBC_PUBLIC_DRAFT_SIGNING_FILE = TBC_PUBLIC_DRAFT_ROUND_DIR / "tbc_public_draft_signing_status_2012_2025.csv"

MILB_LEVEL_PROGRESSION_FILE = Path("data/raw/manual_extracts/milb_level_progression_2012_2016.csv")
MILB_LEVEL_PROGRESSION_VALIDITY_FILE = Path("data/raw/manual_extracts/milb_level_progression_validity_report.csv")
MLB_STATS_API_MILB_CACHE_FILE = Path("data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016.csv")
MLB_STATS_API_MILB_STATUS_FILE = Path("data/raw/source_artifacts/mlb_stats_api_milb_progression_2012_2016_status.csv")

NIL_RESEARCH_REGISTER_FILE = Path("data/raw/manual_extracts/nil_baseball_player_level_research_register.csv")
DRAFT_PICK_BIO_STATUS_FILE = Path("data/raw/manual_extracts/draft_pick_bio_status_2025.csv")

MODEL_COHORT_START = 2012
MODEL_COHORT_END = 2016
MODEL_COHORT_MAX_ROUND = 20
MINOR_SPORT_LEVELS = {
    11: "Triple-A",
    12: "Double-A",
    13: "High-A",
    14: "Single-A",
    16: "Rookie",
}
KNOWN_MILB_LEVELS = {"Rookie", "Single-A", "High-A", "Double-A", "Triple-A", "Unknown"}
SIGNED_TERMINAL_STATES = ["SIGNED_MILB_ONLY", "SIGNED_MLB_CUP", "SIGNED_MLB_1_TO_3", "SIGNED_MLB_3PLUS", "SIGNED_MLB_SUPERSTAR"]
MLB_STATS_API_MILB_CACHE_COLUMNS = [
    "player_index",
    "draft_year",
    "overall_pick",
    "player_name",
    "mlbam_id",
    "season",
    "sport_id",
    "sport_abbreviation",
    "level",
    "team",
    "league",
    "stat_group",
    "games",
    "source_url",
]
MLB_STATS_API_MILB_STATUS_COLUMNS = [
    "player_index",
    "draft_year",
    "overall_pick",
    "player_name",
    "mlbam_id",
    "status",
    "request_count",
    "row_count",
    "error_count",
    "error_note",
]

TBC_DRAFT_REGISTER_FILES = [
    Path("data/raw/manual_extracts/tbc_amateur_draft_register_2012_2025.csv"),
    Path("data/raw/source_artifacts/tbc_amateur_draft_register_2012_2025.csv"),
    Path("data/raw/manual_extracts/tbc_amateur_draft_register_2012_2018.csv"),
    Path("data/raw/source_artifacts/tbc_amateur_draft_register_2012_2018.csv"),
    Path("data/raw/source_artifacts/baseballcube_amateur_draft_register_2012_2018.csv"),
    Path("data/raw/source_artifacts/tbc_amateur_baseball_draft_register.csv"),
]
PERFECT_GAME_SIGNING_FILES = [
    Path("data/raw/manual_extracts/perfect_game_draft_signings_2012_2025.csv"),
    Path("data/raw/source_artifacts/perfect_game_draft_signings_2012_2025.csv"),
    Path("data/raw/manual_extracts/perfect_game_draft_signings_2012_2018.csv"),
    Path("data/raw/source_artifacts/perfect_game_draft_signings_2012_2018.csv"),
]
TBC_PUBLIC_DRAFT_SIGNING_FILES = [
    TBC_PUBLIC_DRAFT_SIGNING_FILE,
    Path("data/raw/source_artifacts/tbc_public_draft_signing_status_2012_2025.csv"),
]
TBC_MILB_STATS_FILES = [
    Path("data/raw/manual_extracts/tbc_minor_league_stats_history_2012_2016.csv"),
    Path("data/raw/source_artifacts/tbc_minor_league_stats_history_2012_2016.csv"),
    Path("data/raw/source_artifacts/baseballcube_minor_league_stats_history.csv"),
]
TBC_DRAFT_REGISTER_2025_FILES = [
    Path("data/raw/manual_extracts/tbc_draft_register_2025.csv"),
    Path("data/raw/manual_extracts/tbc_amateur_draft_register_2025.csv"),
    Path("data/raw/source_artifacts/tbc_draft_register_2025.csv"),
    Path("data/raw/source_artifacts/baseballcube_2025_draft_register.csv"),
]
MLB_STATS_API_PEOPLE_2025_FILES = [
    Path("data/raw/manual_extracts/mlb_stats_api_people_2025.csv"),
    Path("data/raw/source_artifacts/mlb_stats_api_people_2025.csv"),
]
NIL_LICENSED_EXPORT_FILES = [
    Path("data/raw/manual_extracts/baseball_nil_player_level_contracts.csv"),
    Path("data/raw/source_artifacts/baseball_nil_player_level_contracts.csv"),
]


def _record(rows: list[dict], record_id: str, attrs: dict, source_meta: dict) -> None:
    rows.append({"record_id": record_id, **attrs, **source_meta})


def _norm(value: object) -> str:
    text = str(value or "").replace("\xa0", " ")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", text)


def _clean_name(value: object) -> str:
    text = str(value or "").replace("\xa0", " ").strip()
    return re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()


def _blank(value: object) -> bool:
    return pd.isna(value) or str(value).strip() == ""


def _status_present(value: object) -> bool:
    if pd.isna(value):
        return False
    return str(value).strip().lower() not in {"", "nan", "<na>", "none"}


def _key_int(value: object) -> int | None:
    if _blank(value):
        return None
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return None


def _round_num(value: object) -> int | None:
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else None


def _round_bucket(value: object) -> str:
    num = _round_num(value)
    if num is None:
        return "unknown"
    if num <= 10:
        return str(num)
    if 11 <= num <= 15:
        return "11_to_15"
    if 16 <= num <= 20:
        return "16_to_20"
    return "21_plus"


def _source_type(value: object) -> str:
    text = str(value or "").lower()
    if re.search(r"high school|\bhs\b|prep|academy", text):
        return "high_school"
    if text.strip():
        return "college_or_other"
    return "other_unknown"


def _money(value: object) -> object:
    if _blank(value):
        return ""
    text = str(value).replace("$", "").replace(",", "").strip()
    if text in {"-", "--"}:
        return ""
    try:
        return int(float(text))
    except ValueError:
        return ""


def _signed_flag(value: object, blank_means_unsigned: bool = False) -> str:
    if _blank(value):
        return "Unsigned" if blank_means_unsigned else ""
    text = str(value).strip().lower()
    if text in {"y", "yes", "signed", "true", "1", "s"}:
        return "Signed"
    if text in {"n", "no", "unsigned", "false", "0", "u"}:
        return "Unsigned"
    return ""


def _first_value(row: pd.Series, names: Iterable[str]) -> object:
    lowered = {str(col).strip().lower(): col for col in row.index}
    normed = {_norm(col): col for col in row.index}
    for name in names:
        col = lowered.get(name.lower())
        if col is None:
            col = normed.get(_norm(name))
        if col is not None and not _blank(row[col]):
            return row[col]
    return ""


def _first_column(df: pd.DataFrame, names: Iterable[str]) -> str | None:
    lowered = {str(col).strip().lower(): col for col in df.columns}
    normed = {_norm(col): col for col in df.columns}
    for name in names:
        col = lowered.get(name.lower())
        if col is None:
            col = normed.get(_norm(name))
        if col is not None:
            return col
    return None


def _read_first_existing(project_root: Path, paths: list[Path]) -> tuple[Path | None, pd.DataFrame]:
    for rel in paths:
        path = project_root / rel
        if path.exists():
            return path, pd.read_csv(path, dtype="string")
    return None, pd.DataFrame()


def _cohort_flag(row: pd.Series) -> bool:
    year = _key_int(row.get("draft_year"))
    round_num = _key_int(row.get("round_num"))
    return year is not None and MODEL_COHORT_START <= year <= MODEL_COHORT_END and round_num is not None and round_num <= MODEL_COHORT_MAX_ROUND


def draft_rounds_for_year(year: int, max_round: int | None = None) -> range:
    if max_round is not None:
        return range(1, max_round + 1)
    if 2012 <= year <= 2019:
        return range(1, 41)
    if year == COVID_DRAFT_YEAR:
        return range(1, 6)
    if 2021 <= year <= SIGNING_STATUS_END_YEAR:
        return range(1, 21)
    return range(1, 41)


def _cohort_role_from_values(year_value: object, round_value: object) -> str:
    year = _key_int(year_value)
    round_num = _key_int(round_value)
    if year is None:
        return "missing"
    if year < SIGNING_STATUS_START_YEAR or year > SIGNING_STATUS_END_YEAR:
        return "outside_scope"
    if MODEL_COHORT_START <= year <= MODEL_COHORT_END and round_num is not None and round_num <= MODEL_COHORT_MAX_ROUND:
        return "primary_outcome"
    if 2017 <= year <= 2019 and round_num is not None and round_num <= MODEL_COHORT_MAX_ROUND:
        return "validation_sensitivity"
    if year == COVID_DRAFT_YEAR:
        return "covid_five_round_isolated"
    if 2021 <= year <= SIGNING_STATUS_END_YEAR and round_num is not None and round_num <= MODEL_COHORT_MAX_ROUND:
        return "current_20_round_signing_rate"
    return "historical_signing_rate_only"


def _cohort_role(row: pd.Series) -> str:
    return _cohort_role_from_values(row.get("draft_year"), row.get("round_num"))


def _load_modern_draft_rows(project_root: Path, allow_network: bool = False) -> pd.DataFrame:
    path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    if path.exists():
        draft = pd.read_csv(path, dtype="string")
    else:
        if not allow_network and not all((project_root / MODERN_DRAFT_JSON_DIR / f"mlb_draft_{year}.json").exists() for year in MODERN_DRAFT_YEARS):
            return pd.DataFrame()
        draft = build_modern_draft_outcomes(project_root, allow_network=allow_network)
    if draft.empty:
        return draft
    if "round_num" not in draft:
        draft["round_num"] = draft["round"].map(_round_num)
    if "round_bucket" not in draft:
        draft["round_bucket"] = draft["round"].map(_round_bucket)
    if "source_type" not in draft:
        drafted_from = draft["drafted_from"] if "drafted_from" in draft else ""
        draft["source_type"] = drafted_from.map(_source_type) if hasattr(drafted_from, "map") else "other_unknown"
    draft["draft_year"] = draft["draft_year"].map(_key_int)
    draft["overall_pick"] = draft["overall_pick"].map(_key_int)
    draft["round_num"] = draft["round_num"].map(_key_int)
    draft["name_key"] = draft["player_name"].map(_norm)
    draft["model_validation_cohort"] = draft.apply(_cohort_flag, axis=1)
    return draft


def _normalize_tbc_draft_register(project_root: Path) -> pd.DataFrame:
    path, raw = _read_first_existing(project_root, TBC_DRAFT_REGISTER_FILES)
    if raw.empty or path is None:
        return pd.DataFrame()
    rows = []
    for _, row in raw.iterrows():
        year = _key_int(_first_value(row, ["draft_year", "year", "draft year", "yr"]))
        pick = _key_int(_first_value(row, ["overall_pick", "overall pick", "pick", "ovpck", "selectionnumber"]))
        if year not in set(SIGNING_STATUS_YEARS) or pick is None:
            continue
        signed = _signed_flag(_first_value(row, ["signed_flag", "signed-flag", "signed", "mlbsigned"]))
        rows.append(
            {
                "draft_year": year,
                "round": _first_value(row, ["round", "rnd"]),
                "round_num": _round_num(_first_value(row, ["round", "rnd"])),
                "round_bucket": _round_bucket(_first_value(row, ["round", "rnd"])),
                "overall_pick": pick,
                "player_name": _clean_name(_first_value(row, ["player_name", "name", "player", "full_name"])),
                "draft_team": _first_value(row, ["draft_team", "team", "tm", "mlb-team"]),
                "position": _first_value(row, ["position", "pos"]),
                "school_or_team": _first_value(row, ["drafted_from", "drafted out of", "source", "school", "school_or_team"]),
                "source_type": _source_type(_first_value(row, ["drafted_from", "drafted out of", "source", "school", "school_or_team"])),
                "signed_flag": signed,
                "signing_bonus": _money(_first_value(row, ["bonus", "signing_bonus", "signing bonus"])),
                "tbc_player_id": _first_value(row, ["tbc-player-id", "tbc_player_id", "playerid", "tbc id"]),
                "mlbam_id": _first_value(row, ["mlbamid", "mlbam_id", "key_mlbam"]),
                "acquisition_path": "preferred_licensed_tbc_draft_register",
                "_source_priority": 1,
                "_source_name": "The Baseball Cube Amateur Baseball Draft Register",
                "_source_url": f"{path} | {TBC_DRAFT_REGISTER_URL}",
                "_source_year": "2012-2025",
                "_quality_tier": "Tier 2",
                "_confidence_label": "High",
                "_input_type": "empirical",
                "_limitation_note": "Licensed draft-register extract normalized by draft_year + overall_pick.",
            }
        )
    return pd.DataFrame(rows)


def _normalize_bref_draft_register(project_root: Path) -> pd.DataFrame:
    files = []
    for combined in [project_root / BREF_DRAFT_SIGNING_COMBINED_FILE, project_root / LEGACY_BREF_DRAFT_SIGNING_COMBINED_FILE]:
        if combined.exists() and combined not in files:
            files.append(combined)
    for source_dir in [project_root / BREF_DRAFT_SIGNING_DIR, project_root / LEGACY_BREF_DRAFT_SIGNING_DIR]:
        if source_dir.exists():
            files.extend(sorted(path for path in source_dir.glob("baseball_reference_draft_*_round_*.csv") if path not in files))
    if not files:
        return pd.DataFrame()
    frames = [pd.read_csv(path, dtype="string") for path in files]
    raw = pd.concat(frames, ignore_index=True)
    rows = []
    for _, row in raw.iterrows():
        year = _key_int(_first_value(row, ["draft_year", "Year"]))
        pick = _key_int(_first_value(row, ["overall_pick", "OvPck"]))
        if year not in set(SIGNING_STATUS_YEARS) or pick is None:
            continue
        signed_col = _first_value(row, ["signed_flag", "Signed"])
        rows.append(
            {
                "draft_year": year,
                "round": _first_value(row, ["round", "Rnd"]),
                "round_num": _round_num(_first_value(row, ["round", "Rnd"])),
                "round_bucket": _round_bucket(_first_value(row, ["round", "Rnd"])),
                "overall_pick": pick,
                "player_name": _clean_name(_first_value(row, ["player_name", "Name"])),
                "draft_team": _first_value(row, ["draft_team", "Tm"]),
                "position": _first_value(row, ["position", "Pos"]),
                "school_or_team": _first_value(row, ["school_or_team", "Drafted Out of"]),
                "source_type": _source_type(_first_value(row, ["school_or_team", "Drafted Out of"])),
                "signed_flag": _signed_flag(signed_col, blank_means_unsigned=True),
                "signing_bonus": _money(_first_value(row, ["signing_bonus", "Bonus"])),
                "tbc_player_id": "",
                "mlbam_id": "",
                "acquisition_path": "fallback_baseball_reference_draft_search",
                "_source_priority": 2,
                "_source_name": "Baseball-Reference draft search",
                "_source_url": f"{BREF_DRAFT_URL_TEMPLATE} cached under {BREF_DRAFT_SIGNING_DIR}",
                "_source_year": "2012-2025",
                "_quality_tier": "Tier 3",
                "_confidence_label": "Medium-high",
                "_input_type": "empirical",
                "_limitation_note": "Public draft-search table exposes signed flag and bonus; pages must be cached with strict rate limiting.",
            }
        )
    return pd.DataFrame(rows)


def _normalize_tbc_public_draft_signings(project_root: Path) -> pd.DataFrame:
    path, raw = _read_first_existing(project_root, TBC_PUBLIC_DRAFT_SIGNING_FILES)
    if raw.empty or path is None:
        return pd.DataFrame()
    rows = []
    for _, row in raw.iterrows():
        year = _key_int(_first_value(row, ["draft_year", "year"]))
        pick = _key_int(_first_value(row, ["overall_pick", "ovl", "overall"]))
        if year not in set(SIGNING_STATUS_YEARS) or pick is None:
            continue
        round_value = _first_value(row, ["round", "rnd"])
        school = _first_value(row, ["school_or_team", "school"])
        source_text = _first_value(row, ["source_type", "source"])
        signed = _signed_flag(_first_value(row, ["signed_flag", "signed"]))
        rows.append(
            {
                "draft_year": year,
                "round": round_value,
                "round_num": _round_num(round_value),
                "round_bucket": _round_bucket(round_value),
                "overall_pick": pick,
                "player_name": _clean_name(_first_value(row, ["player_name", "player", "name"])),
                "draft_team": _first_value(row, ["draft_team", "draft team", "team"]),
                "position": _first_value(row, ["position", "d-pos", "pos"]),
                "school_or_team": school,
                "source_type": _source_type(school or source_text),
                "signed_flag": signed,
                "signing_bonus": _money(_first_value(row, ["signing_bonus", "bonus"])),
                "tbc_player_id": _first_value(row, ["tbc_player_id", "tbc-player-id", "playerid"]),
                "mlbam_id": _first_value(row, ["mlbam_id", "mlbamid", "key_mlbam"]),
                "acquisition_path": "fallback_tbc_public_draft_round_page",
                "_source_priority": 3,
                "_source_name": "The Baseball Cube public draft round page",
                "_source_url": _first_value(row, ["source_url", "source_url_or_file"]) or f"{path} | {TBC_DRAFT_ROUND_URL_TEMPLATE}",
                "_source_year": "2012-2025",
                "_quality_tier": "Tier 3",
                "_confidence_label": "Medium-high",
                "_input_type": "empirical",
                "_limitation_note": "Public TBC draft-round page used as a targeted fallback for BRef unknown signing-status rows.",
            }
        )
    return pd.DataFrame(rows)


def _normalize_perfect_game_signings(project_root: Path) -> pd.DataFrame:
    path, raw = _read_first_existing(project_root, PERFECT_GAME_SIGNING_FILES)
    if raw.empty or path is None:
        return pd.DataFrame()
    rows = []
    for _, row in raw.iterrows():
        year = _key_int(_first_value(row, ["draft_year", "year", "y"]))
        pick = _key_int(_first_value(row, ["overall_pick", "selectionnumber", "overall pick", "pick"]))
        if year not in set(SIGNING_STATUS_YEARS) or pick is None:
            continue
        rows.append(
            {
                "draft_year": year,
                "round": _first_value(row, ["round", "rnd"]),
                "round_num": _round_num(_first_value(row, ["round", "rnd"])),
                "round_bucket": _round_bucket(_first_value(row, ["round", "rnd"])),
                "overall_pick": pick,
                "player_name": _clean_name(_first_value(row, ["player_name", "name"])),
                "draft_team": _first_value(row, ["draft_team", "team", "mlbteam"]),
                "position": _first_value(row, ["position", "pos"]),
                "school_or_team": _first_value(row, ["school_or_team", "highschool", "college", "school"]),
                "source_type": _source_type(_first_value(row, ["school_or_team", "highschool", "college", "school"])),
                "signed_flag": _signed_flag(_first_value(row, ["signed_flag", "mlbsigned", "signed"])),
                "signing_bonus": _money(_first_value(row, ["bonus", "signing_bonus"])),
                "tbc_player_id": "",
                "mlbam_id": "",
                "acquisition_path": "fallback_perfect_game_signings",
                "_source_priority": 3,
                "_source_name": "Perfect Game draft signings",
                "_source_url": f"{path} | {PERFECT_GAME_SIGNINGS_URL_TEMPLATE}",
                "_source_year": "2012-2025",
                "_quality_tier": "Tier 3",
                "_confidence_label": "Medium",
                "_input_type": "empirical",
                "_limitation_note": "Public signing pages normalized after browser/ASP.NET extraction where needed.",
            }
        )
    return pd.DataFrame(rows)


def _historical_signing_sources(project_root: Path) -> pd.DataFrame:
    frames = [
        _normalize_tbc_draft_register(project_root),
        _normalize_bref_draft_register(project_root),
        _normalize_tbc_public_draft_signings(project_root),
        _normalize_perfect_game_signings(project_root),
    ]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame()
    source = pd.concat(frames, ignore_index=True)
    if source.empty:
        return source
    source["source_conflict_flag"] = False
    source["source_conflict_note"] = ""
    for key, group in source.groupby(["draft_year", "overall_pick"], dropna=False):
        signed_values = sorted(set(group["signed_flag"].dropna().astype(str).str.strip()) - {""})
        bonus_values = sorted(set(group["signing_bonus"].dropna().astype(str).str.strip()) - {""})
        conflict_parts = []
        if len(signed_values) > 1:
            conflict_parts.append(f"signed_flag={signed_values}")
        if len(bonus_values) > 1:
            conflict_parts.append(f"signing_bonus={bonus_values}")
        if conflict_parts:
            mask = (source["draft_year"] == key[0]) & (source["overall_pick"] == key[1])
            source.loc[mask, "source_conflict_flag"] = True
            source.loc[mask, "source_conflict_note"] = "; ".join(conflict_parts)
    source["_source_priority"] = pd.to_numeric(source["_source_priority"], errors="coerce").fillna(99)
    source["_status_missing"] = ~source["signed_flag"].map(_status_present)
    source = source.sort_values(["draft_year", "overall_pick", "_status_missing", "_source_priority"])
    return source.drop_duplicates(["draft_year", "overall_pick"], keep="first")


def write_historical_signing_validity_report(project_root: Path, rows: pd.DataFrame) -> pd.DataFrame:
    if rows.empty:
        report = pd.DataFrame(
            [("source_rows", 0, "blocked", "No public draft rows or historical signing-status source rows are available.")],
            columns=["validity_check", "value", "status", "note"],
        )
    else:
        coverage = rows["signed_flag"].map(_status_present)
        model = rows[rows["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])]
        model_coverage = model["signed_flag"].map(_status_present) if not model.empty else pd.Series(dtype=bool)
        dupes = rows.duplicated(["draft_year", "overall_pick"], keep=False)
        full_coverage_share = float(coverage.mean()) if len(rows) else 0.0
        model_coverage_share = float(model_coverage.mean()) if len(model_coverage) else 0.0
        conflict_count = int(rows["source_conflict_flag"].astype(str).str.lower().isin(["true", "1"]).sum()) if "source_conflict_flag" in rows else 0
        terminal_cols = ["terminal_state_as_of_2025"]
        branch_check = "not_applicable"
        if coverage.any() and all(col in rows.columns for col in terminal_cols):
            signed = rows[coverage & rows["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])]
            signed = signed[signed["terminal_state_as_of_2025"].astype(str).str.strip() != ""]
            sums = signed.groupby(["source_type", "round_bucket"])["terminal_state_as_of_2025"].value_counts(normalize=True).groupby(level=[0, 1]).sum()
            branch_check = bool((sums - 1.0).abs().le(1e-9).all()) if not sums.empty else "not_applicable"
        report = pd.DataFrame(
            [
                ("draft_rows_2012_2025", len(rows), "pass" if len(rows) >= 6000 else "review", "Public draft rows represented in the signing-status research output."),
                ("signed_status_coverage_share", full_coverage_share, "pass" if full_coverage_share >= 0.99 else "blocked", "Acceptance gate: >=99% signed-status coverage for all 2012-2025 draft rows."),
                ("model_cohort_signed_status_coverage_share", model_coverage_share, "pass" if model_coverage_share >= 1.0 else "blocked", "Acceptance gate: 100% coverage for 2012-2016 rounds 1-20."),
                ("duplicate_primary_key_count", int(dupes.sum()), "pass" if not dupes.any() else "fail", "Duplicate draft_year + overall_pick rows are not allowed."),
                ("source_conflict_count", conflict_count, "review" if conflict_count else "pass", "Conflicts between public/paid/manual sources are reported on the output rows and not silently overwritten."),
                ("signed_conditioned_branch_sums_valid", branch_check, "pass" if branch_check is True else "blocked", "Signed-player outcome replacement is allowed only after branch probabilities sum to 1.000."),
            ],
            columns=["validity_check", "value", "status", "note"],
        )
    path = project_root / HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report


def historical_draft_signing_status(project_root: Path, allow_network: bool = False) -> pd.DataFrame:
    draft = _load_modern_draft_rows(project_root, allow_network=allow_network)
    source = _historical_signing_sources(project_root)
    rows: list[dict] = []
    if draft.empty and source.empty:
        m = meta("Historical signed-status acquisition paths", TBC_DRAFT_REGISTER_URL, "2012-2025", "Tier 5", "Low", "missing", True, "No historical draft rows or signing-status extract is available.")
        _record(
            rows,
            "historical_draft_signing_status_missing",
            {
                "draft_year": "",
                "round": "",
                "round_num": "",
                "round_bucket": "",
                "overall_pick": "",
                "player_name": "",
                "draft_team": "",
                "source_type": "missing",
                "school_or_team": "",
                "position": "",
                "signed_flag": "",
                "signing_bonus": "",
                "bonus_currency": "",
                "tbc_player_id": "",
                "mlbam_id": "",
                "mlb_appearance_flag": "",
                "mlb_3plus_seasons_flag": "",
                "terminal_state_as_of_2025": "",
                "model_validation_cohort": "",
                "cohort_role": "missing",
                "signing_status_coverage_flag": False,
                "source_conflict_flag": False,
                "source_conflict_note": "",
                "acquisition_path": "missing",
                "source_table": "",
                "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
                "missing_data_reason": "historical_signed_status:source_file_not_provided",
            },
            m,
        )
        out = pd.DataFrame(rows)
        out_path = project_root / HISTORICAL_DRAFT_SIGNING_STATUS_FILE
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(out_path, index=False)
        write_historical_signing_validity_report(project_root, out)
        return out

    keep_cols = [
        "draft_year",
        "round",
        "round_num",
        "round_bucket",
        "overall_pick",
        "player_name",
        "draft_team",
        "source_type",
        "drafted_from",
            "position",
            "mlb_appearance_flag",
            "mlb_3plus_seasons_flag",
            "terminal_state_as_of_2025",
            "model_validation_cohort",
    ]
    draft_base = draft[[col for col in keep_cols if col in draft.columns]].copy() if not draft.empty else pd.DataFrame()
    if not draft_base.empty and "drafted_from" not in draft_base:
        draft_base["drafted_from"] = ""
    if source.empty:
        base = draft_base.copy()
    else:
        base = source.copy()
        if not draft_base.empty:
            outcome_cols = [
                "draft_year",
                "overall_pick",
                "drafted_from",
                "mlb_appearance_flag",
                "mlb_3plus_seasons_flag",
                "terminal_state_as_of_2025",
                "model_validation_cohort",
            ]
            merge_cols = [col for col in outcome_cols if col in draft_base.columns]
            base = base.merge(draft_base[merge_cols], on=["draft_year", "overall_pick"], how="left", suffixes=("", "_draft"))
            if "drafted_from" in base:
                school_blank = base["school_or_team"].isna() | (base["school_or_team"].astype(str).str.strip() == "")
                base.loc[school_blank, "school_or_team"] = base.loc[school_blank, "drafted_from"].fillna("")
            source_keys = set(zip(base["draft_year"], base["overall_pick"]))
            draft_only = draft_base[~draft_base.apply(lambda row: (row["draft_year"], row["overall_pick"]) in source_keys, axis=1)].copy()
            if not draft_only.empty:
                base = pd.concat([base, draft_only], ignore_index=True, sort=False)
    if not base.empty:
        if "model_validation_cohort" not in base:
            base["model_validation_cohort"] = base.apply(_cohort_flag, axis=1)
        else:
            base["model_validation_cohort"] = base["model_validation_cohort"].astype("object")
            blank_model = base["model_validation_cohort"].isna() | (base["model_validation_cohort"].astype(str).str.strip() == "")
            base.loc[blank_model, "model_validation_cohort"] = base.loc[blank_model].apply(_cohort_flag, axis=1)
        base["cohort_role"] = base.apply(_cohort_role, axis=1)
    if not base.empty and {"draft_year", "overall_pick"} <= set(base.columns):
        base = base.sort_values(["draft_year", "overall_pick", "round_num"], na_position="last").drop_duplicates(["draft_year", "overall_pick"], keep="first")
    for _, row in base.iterrows():
        signed_flag = row.get("signed_flag", "")
        has_status = not _blank(signed_flag)
        source_name = row.get("_source_name", "Historical signed-status acquisition paths")
        source_url = row.get("_source_url", TBC_DRAFT_REGISTER_URL)
        source_year = row.get("_source_year", "2012-2025")
        quality_tier = row.get("_quality_tier", "Tier 5")
        confidence = row.get("_confidence_label", "Low")
        input_type = row.get("_input_type", "missing")
        limitation = row.get("_limitation_note", "Historical signed/unsigned status has not been acquired for this pick.")
        if not has_status:
            source_name = "Historical signed-status acquisition paths"
            source_url = f"{TBC_DRAFT_REGISTER_URL} | {BREF_DRAFT_URL_TEMPLATE} | {PERFECT_GAME_SIGNINGS_URL_TEMPLATE}"
            source_year = "2012-2025"
            quality_tier = "Tier 5"
            confidence = "Low"
            input_type = "missing"
            limitation = "Missing historical signed/unsigned status; modern outcomes remain all-drafted validation only."
        attrs = {
            "draft_year": row.get("draft_year", ""),
            "round": row.get("round", ""),
            "round_num": row.get("round_num", ""),
            "round_bucket": row.get("round_bucket", ""),
            "overall_pick": row.get("overall_pick", ""),
            "player_name": row.get("player_name", ""),
            "draft_team": row.get("draft_team", ""),
            "source_type": row.get("source_type", ""),
            "school_or_team": row.get("drafted_from", row.get("school_or_team", "")),
            "position": row.get("position", ""),
            "signed_flag": signed_flag,
            "signing_bonus": row.get("signing_bonus", ""),
            "bonus_currency": "USD" if not _blank(row.get("signing_bonus", "")) else "",
            "tbc_player_id": row.get("tbc_player_id", ""),
            "mlbam_id": row.get("mlbam_id", ""),
            "mlb_appearance_flag": row.get("mlb_appearance_flag", ""),
            "mlb_3plus_seasons_flag": row.get("mlb_3plus_seasons_flag", ""),
            "terminal_state_as_of_2025": row.get("terminal_state_as_of_2025", ""),
            "model_validation_cohort": row.get("model_validation_cohort", False),
            "cohort_role": row.get("cohort_role", _cohort_role(row)),
            "signing_status_coverage_flag": has_status,
            "source_conflict_flag": row.get("source_conflict_flag", False),
            "source_conflict_note": row.get("source_conflict_note", ""),
            "acquisition_path": row.get("acquisition_path", "missing"),
            "source_table": row.get("_source_url", ""),
            "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
            "missing_data_reason": "" if has_status else "historical_signed_status:source_file_not_provided",
        }
        record_year = _key_int(attrs["draft_year"]) or "missing"
        record_pick = _key_int(attrs["overall_pick"]) or len(rows)
        _record(rows, f"historical_signing_{record_year}_{record_pick}", attrs, meta(source_name, source_url, str(source_year), quality_tier, confidence, input_type, not has_status, limitation))
    out = pd.DataFrame(rows)
    out_path = project_root / HISTORICAL_DRAFT_SIGNING_STATUS_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    write_historical_signing_validity_report(project_root, out)
    return out


def signing_probability_modern_by_source_round(project_root: Path, signing_status: pd.DataFrame | None = None) -> pd.DataFrame:
    if signing_status is None:
        signing_status = historical_draft_signing_status(project_root, allow_network=False)
    rows: list[dict] = []
    m = meta(
        "Public draft signing-status table",
        str(HISTORICAL_DRAFT_SIGNING_STATUS_FILE),
        "2012-2025",
        "Tier 3",
        "Medium-high",
        "derived",
        False,
        "Modern public signed/unsigned rates derived from source-tagged pick-level signing-status rows.",
    )
    if signing_status.empty or signing_status["signed_flag"].astype(str).str.strip().eq("").all():
        _record(
            rows,
            "modern_signing_probability_missing",
            {
                "cohort_role": "missing",
                "cohort_start": "",
                "cohort_end": "",
                "source_type": "missing",
                "round_bucket": "",
                "drafted_count": 0,
                "signed_count": 0,
                "unsigned_count": 0,
                "p_signed": 0,
                "p_unsigned": 0,
                "coverage_share": 0,
                "source_table": "",
                "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
                "limitation": "Signed/unsigned source rows are unavailable; keep SABR/Karcher signing priors.",
            },
            {**m, "quality_tier": "Tier 5", "confidence_label": "Low", "input_type": "missing", "needs_upgrade": True},
        )
    else:
        status = signing_status.copy()
        status["draft_year"] = status["draft_year"].map(_key_int)
        status["signed_flag_norm"] = status["signed_flag"].astype(str).str.strip().str.lower()
        status = status[status["draft_year"].notna()].copy()
        status["covered"] = status["signed_flag_norm"].isin(["signed", "unsigned"])
        if "cohort_role" not in status:
            status["cohort_role"] = status.apply(_cohort_role, axis=1)
        groups = [status]
        all_sources = status.copy()
        all_sources["source_type"] = "all_sources"
        groups.append(all_sources)
        grouped_input = pd.concat(groups, ignore_index=True)
        for (cohort_role, source_type, round_bucket), group in grouped_input.groupby(["cohort_role", "source_type", "round_bucket"], dropna=False):
            if str(round_bucket) in {"", "nan", "unknown"}:
                continue
            covered = group[group["covered"]]
            drafted = int(len(group))
            signed = int(covered["signed_flag_norm"].eq("signed").sum())
            unsigned = int(covered["signed_flag_norm"].eq("unsigned").sum())
            denom = signed + unsigned
            if denom == 0:
                continue
            attrs = {
                "cohort_role": cohort_role,
                "cohort_start": int(group["draft_year"].min()),
                "cohort_end": int(group["draft_year"].max()),
                "source_type": source_type,
                "round_bucket": str(round_bucket),
                "drafted_count": drafted,
                "signed_count": signed,
                "unsigned_count": unsigned,
                "p_signed": signed / denom,
                "p_unsigned": unsigned / denom,
                "coverage_share": denom / drafted if drafted else 0,
                "source_table": str(HISTORICAL_DRAFT_SIGNING_STATUS_FILE),
                "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
                "limitation": "Signing-rate calibration only for recent/current cohorts; mature payoff replacement uses primary_outcome signed rows after validation passes.",
            }
            record_id = f"modern_signing_probability_{_norm(cohort_role)}_{_norm(source_type)}_{_norm(round_bucket)}"
            _record(rows, record_id, attrs, m)
    out = pd.DataFrame(rows)
    out_path = project_root / SIGNING_PROBABILITY_MODERN_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out


def drafted_to_mlb_signed_modern_validation(project_root: Path, signing_status: pd.DataFrame | None = None) -> pd.DataFrame:
    if signing_status is None:
        signing_status = historical_draft_signing_status(project_root, allow_network=False)
    rows: list[dict] = []
    m = meta(
        "Public draft signing-status table joined to SABR/Lahman modern outcomes",
        f"{HISTORICAL_DRAFT_SIGNING_STATUS_FILE} | {MODERN_DRAFT_OUTCOMES_FILE}",
        "2012-2016 signed draft cohorts; Lahman through 2025",
        "Tier 3",
        "Medium",
        "derived",
        False,
        "Signed-conditioned modern validation for mature 2012-2016 rounds 1-20; feeds production all-source outcome rows after coverage and branch-sum gates pass, while SABR/Karcher remains prior/sensitivity context.",
    )
    if signing_status.empty:
        model = pd.DataFrame()
    else:
        status = signing_status.copy()
        status["is_model_cohort"] = status["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])
        status["is_signed"] = status["signed_flag"].astype(str).str.lower().eq("signed")
        status["has_terminal"] = status["terminal_state_as_of_2025"].astype(str).str.strip() != ""
        model = status[status["is_model_cohort"] & status["is_signed"] & status["has_terminal"]].copy()
    if model.empty:
        _record(
            rows,
            "signed_modern_draft_outcome_validation_missing",
            {
                "cohort_start": "",
                "cohort_end": "",
                "observation_through_year": "",
                "source_type": "missing",
                "round_bucket": "",
                "signed_count": 0,
                "p_reached_mlb_signed": 0,
                "p_mlb_3plus_seasons_signed": 0,
                "p_signed_milb_only": 0,
                "p_signed_mlb_cup": 0,
                "p_signed_mlb_1_to_3": 0,
                "p_signed_mlb_3plus": 0,
                "p_signed_mlb_superstar": 0,
                "source_table": "",
                "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
                "limitation": "Signed-conditioned validation blocked because signed-status coverage or modern outcomes are unavailable.",
            },
            {**m, "quality_tier": "Tier 5", "confidence_label": "Low", "input_type": "missing", "needs_upgrade": True},
        )
    else:
        groups = [model]
        all_signed = model.copy()
        all_signed["source_type"] = "all_signed"
        groups.append(all_signed)
        grouped_input = pd.concat(groups, ignore_index=True)
        for (source_type, round_bucket), group in grouped_input.groupby(["source_type", "round_bucket"], dropna=False):
            if str(round_bucket) in {"", "nan", "unknown", "21_plus"}:
                continue
            signed_count = int(len(group))
            if signed_count == 0:
                continue
            counts = group["terminal_state_as_of_2025"].value_counts()
            if "mlb_appearance_flag" in group:
                reached = group["mlb_appearance_flag"].astype(str).str.lower().isin(["true", "1"]).mean()
            else:
                reached = 1 - counts.get("SIGNED_MILB_ONLY", 0) / signed_count
            if "mlb_3plus_seasons_flag" in group:
                three_plus = group["mlb_3plus_seasons_flag"].astype(str).str.lower().isin(["true", "1"]).mean()
            else:
                three_plus = (counts.get("SIGNED_MLB_3PLUS", 0) + counts.get("SIGNED_MLB_SUPERSTAR", 0)) / signed_count
            attrs = {
                "cohort_start": int(pd.to_numeric(group["draft_year"], errors="coerce").min()),
                "cohort_end": int(pd.to_numeric(group["draft_year"], errors="coerce").max()),
                "observation_through_year": 2025,
                "source_type": source_type,
                "round_bucket": str(round_bucket),
                "signed_count": signed_count,
                "p_reached_mlb_signed": reached,
                "p_mlb_3plus_seasons_signed": three_plus,
                **{f"p_{state.lower()}": counts.get(state, 0) / signed_count for state in SIGNED_TERMINAL_STATES},
                "source_table": str(HISTORICAL_DRAFT_SIGNING_STATUS_FILE),
                "validation_report": str(HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE),
                "limitation": "Signed-conditioned modern validation is mature for 2012-2016 rounds 1-20; 2017+ remains validation/sensitivity or signing-rate calibration only.",
            }
            record_id = f"signed_modern_draft_outcome_{_norm(source_type)}_{_norm(round_bucket)}"
            _record(rows, record_id, attrs, m)
    out = pd.DataFrame(rows)
    out_path = project_root / DRAFTED_TO_MLB_SIGNED_MODERN_VALIDATION_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out


def acquire_baseball_reference_draft_signing_status(
    project_root: Path,
    years: Iterable[int] = SIGNING_STATUS_YEARS,
    max_round: int | None = None,
    sleep_seconds: float = 8.0,
    jitter_seconds: float = 2.0,
    force: bool = False,
    max_pages: int | None = None,
) -> pd.DataFrame:
    """Fetch public Baseball-Reference draft pages into a cached combined CSV.

    This is intentionally opt-in because Baseball-Reference rate limits requests.
    It uses cache/resume, raw HTML preservation, and adaptive backoff on rate-limit
    responses. Failed pages are checkpointed for later public fallbacks.
    """

    out_dir = project_root / BREF_DRAFT_SIGNING_DIR
    html_dir = out_dir / "html"
    out_dir.mkdir(parents=True, exist_ok=True)
    html_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    statuses = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; baseball-upside-risk/1.0; public research cache)"}
    pages_seen = 0
    stop_reason = ""

    def checkpoint() -> None:
        if frames:
            pd.concat(frames, ignore_index=True).to_csv(project_root / BREF_DRAFT_SIGNING_COMBINED_FILE, index=False)
        if statuses:
            pd.DataFrame(statuses).to_csv(out_dir / "baseball_reference_draft_acquisition_status.csv", index=False)

    for year in years:
        for round_num in draft_rounds_for_year(int(year), max_round=max_round):
            if max_pages is not None and pages_seen >= max_pages:
                stop_reason = f"max_pages={max_pages}"
                break
            url = BREF_DRAFT_URL_TEMPLATE.format(year=year, round=round_num)
            out_path = out_dir / f"baseball_reference_draft_{year}_round_{round_num}.csv"
            html_path = html_dir / f"baseball_reference_draft_{year}_round_{round_num}.html"
            if out_path.exists() and not force:
                frame = pd.read_csv(out_path, dtype="string")
                frames.append(frame)
                statuses.append({"draft_year": year, "draft_round": round_num, "status": "cached_csv", "row_count": len(frame), "source_url": url, "cache_file": str(out_path)})
                checkpoint()
                continue
            html = ""
            if html_path.exists() and not force:
                html = html_path.read_text(encoding="utf-8")
                statuses.append({"draft_year": year, "draft_round": round_num, "status": "cached_html", "row_count": "", "source_url": url, "cache_file": str(html_path)})
                checkpoint()
            else:
                response = None
                for attempt in range(4):
                    response = requests.get(url, headers=headers, timeout=30)
                    if response.status_code not in {403, 429, 500, 502, 503, 504}:
                        break
                    delay = sleep_seconds * (2 ** attempt) + random.uniform(0, max(jitter_seconds, 0.0))
                    statuses.append({"draft_year": year, "draft_round": round_num, "status": f"http_{response.status_code}_backoff", "row_count": "", "source_url": url, "cache_file": str(html_path)})
                    checkpoint()
                    time.sleep(delay)
                if response is None or response.status_code in {403, 429, 500, 502, 503, 504}:
                    code = response.status_code if response is not None else "no_response"
                    statuses.append({"draft_year": year, "draft_round": round_num, "status": f"blocked_http_{code}", "row_count": 0, "source_url": url, "cache_file": str(html_path)})
                    checkpoint()
                    stop_reason = f"blocked_http_{code}"
                    break
                response.raise_for_status()
                html = response.text
                html_path.write_text(html, encoding="utf-8")
                pages_seen += 1
            try:
                tables = pd.read_html(io.StringIO(html), attrs={"id": "draft_stats"})
            except ValueError:
                tables = pd.read_html(io.StringIO(html))
            if not tables:
                statuses.append({"draft_year": year, "draft_round": round_num, "status": "no_tables", "row_count": 0, "source_url": url, "cache_file": str(html_path)})
                checkpoint()
                continue
            table = tables[0].copy()
            if isinstance(table.columns, pd.MultiIndex):
                table.columns = [
                    "_".join(str(part) for part in col if str(part) and not str(part).startswith("Unnamed")).strip("_")
                    for col in table.columns
                ]
            table["source_url"] = url
            table["draft_year"] = year
            table["draft_round_requested"] = round_num
            table.to_csv(out_path, index=False)
            frames.append(table)
            statuses.append({"draft_year": year, "draft_round": round_num, "status": "fetched", "row_count": len(table), "source_url": url, "cache_file": str(out_path)})
            checkpoint()
            print(f"BRef draft signing cache: {year} round {round_num} rows={len(table)}", flush=True)
            time.sleep(sleep_seconds + random.uniform(0, max(jitter_seconds, 0.0)))
        if stop_reason:
            break
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not combined.empty:
        combined.to_csv(project_root / BREF_DRAFT_SIGNING_COMBINED_FILE, index=False)
    status = pd.DataFrame(statuses)
    if not status.empty:
        status.to_csv(out_dir / "baseball_reference_draft_acquisition_status.csv", index=False)
    return combined


def _parse_tbc_public_draft_table(html: str) -> pd.DataFrame:
    tables = pd.read_html(io.StringIO(html))
    if not tables:
        return pd.DataFrame()
    table = tables[0].copy()
    if table.empty:
        return table
    if not {"year", "rnd", "ovl"} <= {_norm(col) for col in table.columns}:
        header = [str(value).strip() for value in table.iloc[0].tolist()]
        table = table.iloc[1:].copy()
        table.columns = header
    table = table[table.apply(lambda row: _key_int(_first_value(row, ["year"])) is not None and _key_int(_first_value(row, ["ovl", "overall_pick"])) is not None, axis=1)]
    return table


def acquire_tbc_public_unknown_draft_signing_status(project_root: Path, sleep_seconds: float = 1.0, force: bool = False) -> pd.DataFrame:
    """Fetch public TBC draft-round pages for BRef rows whose Signed value is unknown."""

    bref = _normalize_bref_draft_register(project_root)
    if bref.empty:
        return pd.DataFrame()
    unresolved = bref[bref["signed_flag"].astype(str).str.strip() == ""].drop_duplicates(["draft_year", "overall_pick"]).copy()
    if unresolved.empty:
        return pd.DataFrame()
    out_dir = project_root / TBC_PUBLIC_DRAFT_ROUND_DIR
    html_dir = out_dir / "html"
    parsed_dir = out_dir / "parsed_rounds"
    html_dir.mkdir(parents=True, exist_ok=True)
    parsed_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; baseball-upside-risk/1.0; public research cache)"}
    for (year, round_num), group in unresolved.groupby(["draft_year", "round_num"]):
        url = TBC_DRAFT_ROUND_URL_TEMPLATE.format(year=int(year), round=int(round_num))
        html_path = html_dir / f"tbc_draft_round_{int(year)}_{int(round_num)}.html"
        parsed_path = parsed_dir / f"tbc_draft_round_{int(year)}_{int(round_num)}.csv"
        if html_path.exists() and not force:
            html = html_path.read_text(encoding="utf-8")
        else:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            html = response.text
            html_path.write_text(html, encoding="utf-8")
            time.sleep(sleep_seconds)
        table = _parse_tbc_public_draft_table(html)
        if table.empty:
            continue
        table["source_url"] = url
        table.to_csv(parsed_path, index=False)
        wanted = set(group["overall_pick"].map(int))
        for _, row in table.iterrows():
            pick = _key_int(_first_value(row, ["overall_pick", "ovl", "overall"]))
            if pick not in wanted:
                continue
            rows.append(
                {
                    "draft_year": _key_int(_first_value(row, ["draft_year", "year"])),
                    "round": _first_value(row, ["round", "rnd"]),
                    "overall_pick": pick,
                    "player_name": _clean_name(_first_value(row, ["player_name", "player"])),
                    "draft_team": _first_value(row, ["draft_team", "draft team"]),
                    "position": _first_value(row, ["position", "d-pos", "pos"]),
                    "signed_flag": _signed_flag(_first_value(row, ["signed_flag", "signed"])),
                    "source_type": _first_value(row, ["source_type", "source"]),
                    "school_or_team": _first_value(row, ["school_or_team", "school"]),
                    "signing_bonus": _money(_first_value(row, ["signing_bonus", "bonus"])),
                    "source_url": url,
                }
            )
    out = pd.DataFrame(rows)
    if not out.empty:
        out.to_csv(project_root / TBC_PUBLIC_DRAFT_SIGNING_FILE, index=False)
    return out


def _level(value: object, sport_id: object = "") -> str:
    sport = _key_int(sport_id)
    if sport in MINOR_SPORT_LEVELS:
        return MINOR_SPORT_LEVELS[sport]
    text = str(value or "").strip().lower()
    aliases = {
        "aaa": "Triple-A",
        "triple-a": "Triple-A",
        "triple a": "Triple-A",
        "aa": "Double-A",
        "double-a": "Double-A",
        "double a": "Double-A",
        "a+": "High-A",
        "high-a": "High-A",
        "high a": "High-A",
        "advanced a": "High-A",
        "a": "Single-A",
        "single-a": "Single-A",
        "single a": "Single-A",
        "class a": "Single-A",
        "rookie": "Rookie",
        "rk": "Rookie",
        "complex": "Rookie",
        "dsl": "Rookie",
    }
    return aliases.get(text, "Unknown")


def _normalize_tbc_milb_stats(project_root: Path) -> pd.DataFrame:
    path, raw = _read_first_existing(project_root, TBC_MILB_STATS_FILES)
    if raw.empty or path is None:
        return pd.DataFrame()
    draft = _load_modern_draft_rows(project_root, allow_network=False)
    id_lookup = historical_draft_signing_status(project_root, allow_network=False)
    if not id_lookup.empty:
        id_lookup = id_lookup[["draft_year", "overall_pick", "player_name", "tbc_player_id", "mlbam_id"]].copy()
    rows = []
    for _, row in raw.iterrows():
        season = _key_int(_first_value(row, ["season", "year"]))
        if season is None:
            continue
        level = _level(_first_value(row, ["level", "class", "classification"]))
        games = _key_int(_first_value(row, ["games", "g", "batting_g", "pitching_g", "games_played"]))
        if games is None:
            games = 0
        attrs = {
            "season": season,
            "level": level,
            "team": _first_value(row, ["team", "team_name"]),
            "league": _first_value(row, ["league", "lg"]),
            "mlb_org": _first_value(row, ["mlb-org", "mlb_org", "org"]),
            "games": games,
            "tbc_player_id": _first_value(row, ["tbc-player-id", "tbc_player_id", "playerid"]),
            "mlbam_id": _first_value(row, ["mlbamid", "mlbam_id", "key_mlbam"]),
            "player_name": _clean_name(_first_value(row, ["player_name", "name", "player"])),
            "source_table": str(path),
            "acquisition_path": "preferred_licensed_tbc_milb_stats_history",
            "match_status": "unmatched",
        }
        rows.append(attrs)
    stats = pd.DataFrame(rows)
    return _attach_draft_keys_to_level_stats(stats, draft, id_lookup)


def _normalize_mlb_stats_api_cache(project_root: Path) -> pd.DataFrame:
    path = project_root / MLB_STATS_API_MILB_CACHE_FILE
    if not path.exists():
        return pd.DataFrame()
    raw = pd.read_csv(path, dtype="string")
    draft = _load_modern_draft_rows(project_root, allow_network=False)
    rows = []
    for _, row in raw.iterrows():
        rows.append(
            {
                "season": _key_int(_first_value(row, ["season"])),
                "level": _level(_first_value(row, ["level", "sport_abbreviation"]), _first_value(row, ["sport_id"])),
                "team": _first_value(row, ["team", "team_name"]),
                "league": _first_value(row, ["league", "league_name"]),
                "mlb_org": _first_value(row, ["mlb_org"]),
                "games": _key_int(_first_value(row, ["games", "games_played"])) or 0,
                "draft_year": _key_int(_first_value(row, ["draft_year"])),
                "overall_pick": _key_int(_first_value(row, ["overall_pick"])),
                "tbc_player_id": "",
                "mlbam_id": _first_value(row, ["mlbam_id", "key_mlbam"]),
                "player_name": _clean_name(_first_value(row, ["player_name"])),
                "source_table": str(path),
                "acquisition_path": "fallback_mlb_stats_api",
                "match_status": "mlbam_id_from_chadwick_match",
            }
        )
    stats = pd.DataFrame(rows)
    return _attach_draft_keys_to_level_stats(stats, draft, pd.DataFrame())


def _attach_draft_keys_to_level_stats(stats: pd.DataFrame, draft: pd.DataFrame, id_lookup: pd.DataFrame) -> pd.DataFrame:
    if stats.empty:
        return stats
    stats = stats.copy()
    if "draft_year" not in stats:
        stats["draft_year"] = ""
    else:
        stats["draft_year"] = stats["draft_year"].fillna("")
    if "overall_pick" not in stats:
        stats["overall_pick"] = ""
    else:
        stats["overall_pick"] = stats["overall_pick"].fillna("")
    if not id_lookup.empty:
        for id_col in ["tbc_player_id", "mlbam_id"]:
            keyed = id_lookup[id_lookup[id_col].astype(str).str.strip() != ""] if id_col in id_lookup else pd.DataFrame()
            if keyed.empty:
                continue
            stats = stats.merge(keyed[["draft_year", "overall_pick", id_col]].rename(columns={"draft_year": f"{id_col}_draft_year", "overall_pick": f"{id_col}_overall_pick"}), on=id_col, how="left")
            missing = stats["draft_year"].astype(str).str.strip() == ""
            matched = missing & stats[f"{id_col}_draft_year"].notna()
            stats.loc[missing, "draft_year"] = stats.loc[missing, f"{id_col}_draft_year"].fillna("")
            stats.loc[missing, "overall_pick"] = stats.loc[missing, f"{id_col}_overall_pick"].fillna("")
            stats = stats.drop(columns=[f"{id_col}_draft_year", f"{id_col}_overall_pick"])
            stats.loc[matched, "match_status"] = f"{id_col}_match"
    if not draft.empty:
        draft_names = draft[["draft_year", "overall_pick", "player_name", "name_key"]].copy()
        unique_names = draft_names[~draft_names.duplicated("name_key", keep=False)]
        stats["name_key"] = stats["player_name"].map(_norm)
        stats = stats.merge(unique_names[["draft_year", "overall_pick", "name_key"]].rename(columns={"draft_year": "name_draft_year", "overall_pick": "name_overall_pick"}), on="name_key", how="left")
        missing = stats["draft_year"].astype(str).str.strip() == ""
        stats.loc[missing, "draft_year"] = stats.loc[missing, "name_draft_year"].fillna("")
        stats.loc[missing, "overall_pick"] = stats.loc[missing, "name_overall_pick"].fillna("")
        stats.loc[missing & stats["name_draft_year"].notna(), "match_status"] = "unique_name_match"
        stats = stats.drop(columns=["name_key", "name_draft_year", "name_overall_pick"])
    stats["draft_year"] = pd.to_numeric(stats["draft_year"].map(_key_int), errors="coerce")
    stats["overall_pick"] = pd.to_numeric(stats["overall_pick"].map(_key_int), errors="coerce")
    stats = stats[stats["draft_year"].between(MODEL_COHORT_START, MODEL_COHORT_END, inclusive="both") & stats["overall_pick"].notna()].copy()
    return stats


def _milb_level_sources(project_root: Path) -> pd.DataFrame:
    frames = [_normalize_tbc_milb_stats(project_root), _normalize_mlb_stats_api_cache(project_root)]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame()
    stats = pd.concat(frames, ignore_index=True)
    stats["games"] = pd.to_numeric(stats["games"], errors="coerce").fillna(0)
    stats = stats[stats["games"] >= 0].copy()
    group_cols = ["draft_year", "overall_pick", "player_name", "season", "level", "source_table", "acquisition_path", "match_status"]
    grouped = stats.groupby(group_cols, as_index=False).agg(games=("games", "sum"), teams=("team", lambda s: ";".join(sorted(set(str(x) for x in s if not _blank(x))))), leagues=("league", lambda s: ";".join(sorted(set(str(x) for x in s if not _blank(x))))))
    totals = grouped.groupby(["draft_year", "overall_pick", "season"])["games"].transform("sum")
    grouped["game_weighted_level_fraction"] = grouped["games"] / totals.where(totals != 0, 1)
    grouped["duration_basis"] = "game_weighted_level_season_proxy"
    return grouped


def write_milb_level_progression_validity_report(project_root: Path, rows: pd.DataFrame) -> pd.DataFrame:
    missing_only = rows.empty or ("acquisition_path" in rows and rows["acquisition_path"].astype(str).eq("missing").all())
    if missing_only:
        report = pd.DataFrame(
            [("level_progression_rows", 0, "blocked", "No level-by-level MiLB source extract has been acquired.")],
            columns=["validity_check", "value", "status", "note"],
        )
    else:
        known = rows["level"].isin(KNOWN_MILB_LEVELS)
        sums = rows.groupby(["draft_year", "overall_pick", "season"])["game_weighted_level_fraction"].sum()
        report = pd.DataFrame(
            [
                ("level_progression_rows", len(rows), "pass" if len(rows) else "blocked", "Player-season-level rows in the normalized progression table."),
                ("known_level_share", float(known.mean()) if len(rows) else 0.0, "pass" if known.all() else "review", "Levels must map to known MiLB categories."),
                ("player_year_fraction_max", float(sums.max()) if not sums.empty else 0.0, "pass" if sums.le(1.000001).all() else "fail", "Game-weighted fractions should sum to <=1 by player-season."),
                ("model_rule_exact_service_days_claimed", False, "pass", "Output is labeled as a level-season proxy, not exact payroll service days."),
            ],
            columns=["validity_check", "value", "status", "note"],
        )
    path = project_root / MILB_LEVEL_PROGRESSION_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report


def milb_level_progression(project_root: Path, allow_network: bool = False) -> pd.DataFrame:
    source = _milb_level_sources(project_root)
    rows: list[dict] = []
    if source.empty:
        _record(
            rows,
            "milb_level_progression_missing",
            {
                "draft_year": "",
                "overall_pick": "",
                "player_name": "",
                "season": "",
                "level": "missing",
                "games": "",
                "game_weighted_level_fraction": "",
                "teams": "",
                "leagues": "",
                "duration_basis": "missing",
                "acquisition_path": "missing",
                "match_status": "missing",
                "source_table": "",
                "validation_report": str(MILB_LEVEL_PROGRESSION_VALIDITY_FILE),
                "missing_data_reason": "milb_level_progression:source_file_not_provided",
            },
            meta("MiLB level progression acquisition paths", f"{TBC_MILB_STATS_HISTORY_URL} | {MLB_STATS_API_SPORTS_URL}", "2012-2016 draft cohorts", "Tier 5", "Low", "missing", True, "No licensed TBC MiLB Stats History extract or MLB Stats API cache is available."),
        )
        out = pd.DataFrame(rows)
        out_path = project_root / MILB_LEVEL_PROGRESSION_FILE
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(out_path, index=False)
        write_milb_level_progression_validity_report(project_root, out)
        return out
    for _, row in source.iterrows():
        is_tbc = row["acquisition_path"] == "preferred_licensed_tbc_milb_stats_history"
        source_name = "The Baseball Cube Minor League Stats History" if is_tbc else "MLB Stats API minor league year-by-year stats"
        source_url = f"{row['source_table']} | {TBC_MILB_STATS_HISTORY_URL if is_tbc else MLB_STATS_API_SPORTS_URL}"
        note = "Game-weighted player-season level proxy from affiliated MiLB stats; not exact payroll service days."
        draft_year = int(float(row["draft_year"]))
        overall_pick = int(float(row["overall_pick"]))
        season = int(float(row["season"]))
        attrs = {
            "draft_year": draft_year,
            "overall_pick": overall_pick,
            "player_name": row["player_name"],
            "season": season,
            "level": row["level"],
            "games": row["games"],
            "game_weighted_level_fraction": row["game_weighted_level_fraction"],
            "teams": row["teams"],
            "leagues": row["leagues"],
            "duration_basis": row["duration_basis"],
            "acquisition_path": row["acquisition_path"],
            "match_status": row["match_status"],
            "source_table": row["source_table"],
            "validation_report": str(MILB_LEVEL_PROGRESSION_VALIDITY_FILE),
            "missing_data_reason": "",
        }
        _record(rows, f"milb_level_{draft_year}_{overall_pick}_{season}_{_norm(row['level'])}", attrs, meta(source_name, source_url, "2012-2016 draft cohorts observed through source extract", "Tier 2" if is_tbc else "Tier 3", "Medium-high" if is_tbc else "Medium", "derived", False, note))
    out = pd.DataFrame(rows)
    out_path = project_root / MILB_LEVEL_PROGRESSION_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    write_milb_level_progression_validity_report(project_root, out)
    return out


def nil_baseball_player_level_research_register(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    licensed_path, licensed = _read_first_existing(project_root, NIL_LICENSED_EXPORT_FILES)
    if licensed_path is not None and not licensed.empty:
        amount_col = _first_column(licensed, ["amount", "amount_usd", "deal_amount", "value_usd"])
        amount_count = int(pd.to_numeric(licensed[amount_col], errors="coerce").notna().sum()) if amount_col else 0
        _record(
            rows,
            "nil_licensed_actuals_local_export",
            {
                "nil_data_mode": "licensed_actuals",
                "provider": "Local licensed or data-use NIL export",
                "acquisition_path": "preferred_licensed_or_data_use_agreement",
                "sport_scope": "baseball",
                "player_level": "anonymous_player_or_athlete_id",
                "amount_level": "actual_contract_amounts" if amount_count else "deal_records_without_amounts",
                "contract_terms_available": amount_count > 0,
                "actual_amount_allowed": amount_count > 0,
                "allowed_model_use": "core_or_sensitivity_actuals" if amount_count > 0 else "incidence_only",
                "status": "acquired",
                "record_count": len(licensed),
                "amount_count": amount_count,
                "date_range_start": _first_value(licensed.iloc[0], ["date_range_start", "start_date"]) if not licensed.empty else "",
                "date_range_end": _first_value(licensed.iloc[0], ["date_range_end", "end_date"]) if not licensed.empty else "",
                "source_table": str(licensed_path),
                "compliance_note": "Use only de-identified records; do not attempt to de-anonymize NIL contracts.",
            },
            meta("Licensed baseball NIL player-level export", str(licensed_path), "source file", "Tier 2", "Medium-high", "empirical", False, "Actual NIL amounts are permitted only from licensed, FOIA-released, or explicitly public records."),
        )
    planned = [
        ("nil_opendorse_data_use_agreement", "licensed_actuals", "Opendorse", "preferred_licensed_or_data_use_agreement", "not_acquired", OPENDORSE_NIL_AT_3_URL, "Request de-identified baseball deal-level records: anonymous athlete ID, sport, position, date, amount, duration, and deal type."),
        ("nil_teamworks_ncaa_nil_assist_data_use_agreement", "licensed_actuals", "Teamworks / NCAA NIL Assist", "preferred_licensed_or_data_use_agreement", "not_acquired", NCAA_NIL_ASSIST_URL, "Request de-identified baseball deal-level export or direct unique-athlete denominator."),
        ("nil_nil_go_college_sports_commission_data_use_agreement", "licensed_actuals", "NIL Go / College Sports Commission", "preferred_licensed_or_data_use_agreement", "not_acquired", "https://nilgo.com/", "Request de-identified cleared baseball deal-level records if accessible through a permitted research agreement."),
        ("nil_on3_deal_tracker_incidence", "proxy", "On3 NIL Deal Tracker", "fallback_public_deal_incidence", "incidence_only_available", ON3_NIL_DEALS_URL, "Public tracker can support deal incidence research; financial terms are generally private and must not be treated as actual contract amounts."),
        ("nil_ncaa_nil_assist_baseball_aggregates", "proxy", "NCAA NIL Assist baseball dashboard", "fallback_public_aggregate_anchor", "aggregate_available", NCAA_NIL_ASSIST_URL, "Aggregate baseball disclosures anchor proxy NIL scenarios but are not player-level contracts."),
        ("nil_public_records_requests", "foia_redacted", "Public university NIL disclosure records", "fallback_public_records_request", "not_filed", "state public-records portals", "Request redacted or de-identified baseball NIL disclosure summaries; use sport-level counts and amounts if individual values are withheld."),
    ]
    for record_id, mode, provider, path_label, status, url, note in planned:
        _record(
            rows,
            record_id,
            {
                "nil_data_mode": mode,
                "provider": provider,
                "acquisition_path": path_label,
                "sport_scope": "baseball" if mode != "proxy" else "baseball_or_filterable_to_baseball",
                "player_level": "de_identified_requested" if mode == "licensed_actuals" else "not_player_level",
                "amount_level": "deidentified_deal_amounts_requested" if mode == "licensed_actuals" else "aggregate_or_incidence_only",
                "contract_terms_available": False,
                "actual_amount_allowed": False,
                "allowed_model_use": "actuals_after_license_only" if mode == "licensed_actuals" else "sensitivity_proxy_only",
                "status": status,
                "record_count": 0,
                "amount_count": 0,
                "date_range_start": "",
                "date_range_end": "",
                "source_table": "",
                "compliance_note": note,
            },
            meta(provider, url, "2025-2026", "Tier 4" if mode == "licensed_actuals" else "Tier 3", "Low-medium" if mode == "licensed_actuals" else "Medium", "missing" if status in {"not_acquired", "not_filed"} else "proxy", True, note),
        )
    out = pd.DataFrame(rows)
    out_path = project_root / NIL_RESEARCH_REGISTER_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out


def load_2025_bio_status_source_rows(project_root: Path) -> pd.DataFrame:
    frames = []
    for paths, source_name, source_url, path_label in [
        (TBC_DRAFT_REGISTER_2025_FILES, "The Baseball Cube Amateur Baseball Draft Register", TBC_URL, "preferred_tbc_draft_register"),
        (MLB_STATS_API_PEOPLE_2025_FILES, "MLB Stats API people records", "https://statsapi.mlb.com/api/v1/people", "fallback_mlb_stats_api_people"),
    ]:
        path, raw = _read_first_existing(project_root, paths)
        if raw.empty or path is None:
            continue
        rows = []
        for _, row in raw.iterrows():
            pick = _key_int(_first_value(row, ["overall_pick", "overall pick", "pick", "ovpck", "selectionnumber"]))
            year = _key_int(_first_value(row, ["draft_year", "year"])) or 2025
            if year != 2025 or pick is None:
                continue
            rows.append(
                {
                    "draft_year": year,
                    "overall_pick": pick,
                    "player_name": _clean_name(_first_value(row, ["player_name", "name", "player", "full_name"])),
                    "birth_date": _first_value(row, ["birth_date", "birth date", "born", "birthdate"]),
                    "hometown": _first_value(row, ["hometown", "birth_place", "birth place", "born_place", "place"]),
                    "height": _first_value(row, ["height", "ht"]),
                    "weight": _first_value(row, ["weight", "wt"]),
                    "bats": _first_value(row, ["bats", "bat"]),
                    "throws": _first_value(row, ["throws", "throw"]),
                    "highest_level_reached": _first_value(row, ["highest_level_reached", "high_level", "highest level", "level"]),
                    "mlb_appearance_flag": _first_value(row, ["mlb_appearance_flag", "mlb flag", "mlb"]),
                    "current_status_as_of": _first_value(row, ["status_as_of", "as_of", "extraction_date"]),
                    "tbc_player_id": _first_value(row, ["tbc-player-id", "tbc_player_id", "playerid"]),
                    "mlbam_id": _first_value(row, ["mlbamid", "mlbam_id", "key_mlbam"]),
                    "bio_status_source": source_name,
                    "bio_status_source_url": f"{path} | {source_url}",
                    "acquisition_path": path_label,
                    "confidence_label": "Medium-high" if path_label.startswith("preferred") else "Medium",
                }
            )
        if rows:
            frames.append(pd.DataFrame(rows))
    if not frames:
        return pd.DataFrame()
    combined = pd.concat(frames, ignore_index=True)
    combined["_source_priority"] = combined["acquisition_path"].map(lambda value: 1 if str(value).startswith("preferred") else 2)
    combined = combined.sort_values(["draft_year", "overall_pick", "_source_priority"])
    return combined.drop_duplicates(["draft_year", "overall_pick"], keep="first").drop(columns=["_source_priority"])


def draft_pick_bio_status_2025(project_root: Path, base_pick_df: pd.DataFrame | None = None) -> pd.DataFrame:
    source = load_2025_bio_status_source_rows(project_root)
    rows: list[dict] = []
    if base_pick_df is None:
        base_pick_df = pd.DataFrame()
    if base_pick_df.empty and source.empty:
        _record(
            rows,
            "draft_pick_bio_status_2025_missing",
            {
                "draft_year": 2025,
                "overall_pick": "",
                "player_name": "",
                "birth_date": "",
                "hometown": "",
                "height": "",
                "weight": "",
                "bats": "",
                "throws": "",
                "highest_level_reached": "",
                "mlb_appearance_flag": "",
                "current_status_as_of": "",
                "too_recent_for_outcome_tracking": True,
                "tbc_player_id": "",
                "mlbam_id": "",
                "acquisition_path": "missing",
                "source_table": "",
                "missing_data_reason": "draft_pick_bio_status_2025:source_file_not_provided",
            },
            meta("2025 draftee bio/status acquisition paths", f"{TBC_URL} | {MLB_STATS_API_SPORTS_URL}", "2025", "Tier 5", "Low", "missing", True, "No TBC draft register, public TBC scrape, MLB Stats API people cache, or manual bio/status source is available."),
        )
        out = pd.DataFrame(rows)
        (project_root / DRAFT_PICK_BIO_STATUS_FILE).parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(project_root / DRAFT_PICK_BIO_STATUS_FILE, index=False)
        return out
    if not base_pick_df.empty:
        base = base_pick_df.copy()
        base["draft_year"] = base["draft_year"].map(_key_int)
        base["overall_pick"] = base["overall_pick"].map(_key_int)
    else:
        base = source.copy()
    if not source.empty:
        base = base.merge(source.drop(columns=["player_name"], errors="ignore"), on=["draft_year", "overall_pick"], how="left", suffixes=("", "_source"))
        for col in ["birth_date", "hometown", "height", "weight", "bats", "throws", "highest_level_reached", "mlb_appearance_flag", "current_status_as_of", "tbc_player_id", "mlbam_id"]:
            source_col = f"{col}_source"
            if source_col not in base:
                continue
            blank = base[col].isna() | (base[col].astype(str).str.strip() == "") if col in base else pd.Series(True, index=base.index)
            if col not in base:
                base[col] = ""
            base.loc[blank, col] = base.loc[blank, source_col].fillna("")
    for _, row in base.iterrows():
        source_name = row.get("bio_status_source", row.get("bio_source", "2025 draftee bio/status acquisition paths"))
        source_url = row.get("bio_status_source_url", row.get("source_url_or_file", TBC_URL))
        has_any = any(not _blank(row.get(col, "")) for col in ["birth_date", "hometown", "highest_level_reached", "mlb_appearance_flag", "height", "weight", "bats", "throws"])
        attrs = {
            "draft_year": row.get("draft_year", 2025),
            "overall_pick": row.get("overall_pick", ""),
            "player_name": row.get("player_name", ""),
            "birth_date": row.get("birth_date", ""),
            "hometown": row.get("hometown", ""),
            "height": row.get("height", ""),
            "weight": row.get("weight", ""),
            "bats": row.get("bats", ""),
            "throws": row.get("throws", ""),
            "highest_level_reached": row.get("highest_level_reached", ""),
            "mlb_appearance_flag": row.get("mlb_appearance_flag", ""),
            "current_status_as_of": row.get("current_status_as_of", ""),
            "too_recent_for_outcome_tracking": True,
            "tbc_player_id": row.get("tbc_player_id", ""),
            "mlbam_id": row.get("mlbam_id", ""),
            "acquisition_path": row.get("acquisition_path", "missing" if not has_any else "manual_or_prior_source"),
            "source_table": source_url if has_any else "",
            "missing_data_reason": "" if has_any else "draft_pick_bio_status_2025:source_file_not_provided",
        }
        m = meta(
            source_name if has_any else "2025 draftee bio/status acquisition paths",
            source_url if has_any else f"{TBC_URL} | {MLB_STATS_API_SPORTS_URL}",
            "2025",
            "Tier 3" if has_any else "Tier 5",
            row.get("confidence_label", "Medium") if has_any else "Low",
            "empirical" if has_any else "missing",
            True,
            "2025 bio/current status is useful for identity enrichment only; too recent for mature terminal-outcome modeling.",
        )
        _record(rows, f"draft_pick_bio_status_2025_{_key_int(attrs['overall_pick']) or len(rows)}", attrs, m)
    out = pd.DataFrame(rows)
    out_path = project_root / DRAFT_PICK_BIO_STATUS_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    return out


def _mlb_stats_api_milb_cohort(project_root: Path) -> pd.DataFrame:
    draft = _load_modern_draft_rows(project_root, allow_network=False)
    from .milb_durations import CHADWICK_REGISTER_DIR

    register_files = sorted((project_root / CHADWICK_REGISTER_DIR).glob("people-*.csv"))
    if draft.empty or not register_files:
        return pd.DataFrame()
    cols = ["key_mlbam", "key_bbref", "name_first", "name_last", "pro_played_first", "pro_played_last"]
    register = pd.concat([pd.read_csv(path, usecols=cols, dtype="string", low_memory=False) for path in register_files], ignore_index=True)
    register["name_key"] = (register["name_first"].fillna("") + " " + register["name_last"].fillna("")).map(_norm)
    draft["name_key"] = draft["player_name"].map(_norm)
    cohort = draft[draft["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])].copy()
    register["key_mlbam"] = register["key_mlbam"].fillna("").astype(str).str.strip()
    valid_register_mlbam = ~register["key_mlbam"].str.lower().isin(["", "<na>", "nan", "none"])
    by_name = register[valid_register_mlbam].drop_duplicates("name_key", keep=False)
    cohort = cohort.merge(by_name[["name_key", "key_mlbam"]], on="name_key", how="left")
    cohort["key_mlbam"] = cohort["key_mlbam"].fillna("").astype(str).str.strip()
    cohort = cohort[~cohort["key_mlbam"].str.lower().isin(["", "<na>", "nan", "none"])]
    cohort = cohort.sort_values(["draft_year", "overall_pick", "player_name"]).reset_index(drop=True)
    cohort["player_index"] = range(len(cohort))
    return cohort


def _read_milb_api_cache(project_root: Path) -> pd.DataFrame:
    path = project_root / MLB_STATS_API_MILB_CACHE_FILE
    if not path.exists():
        return pd.DataFrame(columns=MLB_STATS_API_MILB_CACHE_COLUMNS)
    return pd.read_csv(path, dtype="string")


def _read_milb_api_status(project_root: Path) -> pd.DataFrame:
    path = project_root / MLB_STATS_API_MILB_STATUS_FILE
    if not path.exists():
        return pd.DataFrame(columns=MLB_STATS_API_MILB_STATUS_COLUMNS)
    return pd.read_csv(path, dtype="string")


def _write_milb_api_checkpoints(project_root: Path, rows: pd.DataFrame, statuses: pd.DataFrame) -> None:
    cache_path = project_root / MLB_STATS_API_MILB_CACHE_FILE
    status_path = project_root / MLB_STATS_API_MILB_STATUS_FILE
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    rows = rows.reindex(columns=MLB_STATS_API_MILB_CACHE_COLUMNS)
    statuses = statuses.reindex(columns=MLB_STATS_API_MILB_STATUS_COLUMNS)
    cache_tmp = cache_path.with_suffix(f"{cache_path.suffix}.tmp")
    status_tmp = status_path.with_suffix(f"{status_path.suffix}.tmp")
    rows.to_csv(cache_tmp, index=False)
    statuses.to_csv(status_tmp, index=False)
    cache_tmp.replace(cache_path)
    status_tmp.replace(status_path)


def _get_mlb_stats_api_json(
    url: str,
    params: dict,
    headers: dict,
    retries: int,
    timeout_seconds: float,
    backoff_seconds: float,
) -> requests.Response:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=timeout_seconds)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(backoff_seconds * (2**attempt))
    assert last_error is not None
    raise last_error


def _fetch_mlb_stats_api_milb_player(
    player: pd.Series,
    headers: dict,
    sleep_seconds: float,
    retries: int,
    timeout_seconds: float,
    backoff_seconds: float,
) -> tuple[pd.DataFrame, dict]:
    mlbam_id = str(player["key_mlbam"]).strip()
    player_rows = []
    errors = []
    request_count = 0
    for sport_id, level in MINOR_SPORT_LEVELS.items():
        params = {"stats": "yearByYear", "group": "hitting,pitching", "sportId": sport_id}
        try:
            response = _get_mlb_stats_api_json(
                MLB_STATS_API_PLAYER_STATS_URL.format(mlbam_id=mlbam_id),
                params=params,
                headers=headers,
                retries=max(int(retries), 0),
                timeout_seconds=timeout_seconds,
                backoff_seconds=backoff_seconds,
            )
        except requests.RequestException as exc:
            errors.append(f"{sport_id}/hitting,pitching: {type(exc).__name__}: {str(exc)[:160]}")
            continue
        request_count += 1
        for stat_block in response.json().get("stats", []):
            stat_group = stat_block.get("group", {}).get("displayName", "")
            for split in stat_block.get("splits", []):
                stat = split.get("stat", {})
                games = stat.get("gamesPlayed") or stat.get("gamesPitched") or stat.get("games") or 0
                player_rows.append(
                    {
                        "player_index": player["player_index"],
                        "draft_year": player["draft_year"],
                        "overall_pick": player["overall_pick"],
                        "player_name": player["player_name"],
                        "mlbam_id": mlbam_id,
                        "season": split.get("season", ""),
                        "sport_id": sport_id,
                        "sport_abbreviation": split.get("sport", {}).get("abbreviation", ""),
                        "level": level,
                        "team": split.get("team", {}).get("name", ""),
                        "league": split.get("league", {}).get("name", ""),
                        "stat_group": stat_group,
                        "games": games,
                        "source_url": response.url,
                    }
                )
        time.sleep(sleep_seconds)
    if errors and player_rows:
        status = "partial"
    elif errors:
        status = "failed"
    else:
        status = "completed"
    status_row = {
        "player_index": player["player_index"],
        "draft_year": player["draft_year"],
        "overall_pick": player["overall_pick"],
        "player_name": player["player_name"],
        "mlbam_id": mlbam_id,
        "status": status,
        "request_count": request_count,
        "row_count": len(player_rows),
        "error_count": len(errors),
        "error_note": " | ".join(errors),
    }
    return pd.DataFrame(player_rows), status_row


def acquire_mlb_stats_api_milb_progression(
    project_root: Path,
    max_players: int | None = None,
    sleep_seconds: float = 0.25,
    start_index: int = 0,
    force: bool = False,
    retries: int = 3,
    timeout_seconds: float = 30,
    backoff_seconds: float = 1.0,
    workers: int = 1,
) -> pd.DataFrame:
    """Fetch MLB Stats API minor-league year-by-year rows for matched MLBAM IDs.

    This is opt-in because full-cohort player-level API acquisition is slow.
    The cache and status files are checkpointed after every player.
    """

    cohort = _mlb_stats_api_milb_cohort(project_root)
    if cohort.empty:
        return pd.DataFrame(columns=MLB_STATS_API_MILB_CACHE_COLUMNS)
    start_index = max(int(start_index or 0), 0)
    selected = cohort[cohort["player_index"] >= start_index].copy()
    if max_players is not None:
        selected = selected.head(max_players)
    cached = _read_milb_api_cache(project_root)
    statuses = _read_milb_api_status(project_root)
    valid_mlbam_ids = set(cohort["key_mlbam"].astype(str))
    if not cached.empty and "mlbam_id" in cached:
        cached = cached[cached["mlbam_id"].astype(str).isin(valid_mlbam_ids)].copy()
    if not statuses.empty and "mlbam_id" in statuses:
        statuses = statuses[statuses["mlbam_id"].astype(str).isin(valid_mlbam_ids)].copy()
    if not cached.empty:
        status_ids = set(statuses["mlbam_id"].astype(str)) if "mlbam_id" in statuses else set()
        cached_counts = cached.groupby("mlbam_id", dropna=False).size().to_dict()
        missing_status_rows = []
        for _, player in cohort.iterrows():
            mlbam_id = str(player["key_mlbam"])
            if mlbam_id in cached_counts and mlbam_id not in status_ids:
                missing_status_rows.append(
                    {
                        "player_index": player["player_index"],
                        "draft_year": player["draft_year"],
                        "overall_pick": player["overall_pick"],
                        "player_name": player["player_name"],
                        "mlbam_id": mlbam_id,
                        "status": "completed",
                        "request_count": 0,
                        "row_count": cached_counts[mlbam_id],
                        "error_count": 0,
                        "error_note": "status_reconstructed_from_existing_cache",
                    }
                )
        if missing_status_rows:
            statuses = pd.concat([statuses, pd.DataFrame(missing_status_rows)], ignore_index=True)
            _write_milb_api_checkpoints(project_root, cached, statuses)
    completed_ids = set()
    if not force and not statuses.empty:
        completed_ids = set(statuses.loc[statuses["status"].astype(str).isin(["completed", "partial"]), "mlbam_id"].astype(str))
    if not force and not cached.empty and "mlbam_id" in cached:
        completed_ids |= set(cached["mlbam_id"].astype(str).str.strip())
    headers = {"User-Agent": "Mozilla/5.0 (compatible; baseball-upside-risk/1.0; public research cache)"}
    players = [player for _, player in selected.iterrows() if str(player["key_mlbam"]).strip() not in completed_ids]

    def checkpoint(player_rows: pd.DataFrame, status_row: dict) -> None:
        nonlocal cached, statuses
        mlbam_id = str(status_row["mlbam_id"])
        cached = cached[cached.get("mlbam_id", pd.Series(dtype="string")).astype(str) != mlbam_id] if not cached.empty else cached
        statuses = statuses[statuses.get("mlbam_id", pd.Series(dtype="string")).astype(str) != mlbam_id] if not statuses.empty else statuses
        if not player_rows.empty:
            cached = pd.concat([cached, player_rows], ignore_index=True)
        statuses = pd.concat([statuses, pd.DataFrame([status_row])], ignore_index=True)
        _write_milb_api_checkpoints(project_root, cached, statuses)

    worker_count = max(int(workers or 1), 1)
    if worker_count == 1:
        for player in players:
            checkpoint(
                *_fetch_mlb_stats_api_milb_player(player, headers, sleep_seconds, retries, timeout_seconds, backoff_seconds)
            )
    else:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [
                executor.submit(_fetch_mlb_stats_api_milb_player, player, headers, sleep_seconds, retries, timeout_seconds, backoff_seconds)
                for player in players
            ]
            for future in as_completed(futures):
                checkpoint(*future.result())

    if not cached.empty or not statuses.empty:
        _write_milb_api_checkpoints(project_root, cached, statuses)
    return cached.reindex(columns=MLB_STATS_API_MILB_CACHE_COLUMNS)
