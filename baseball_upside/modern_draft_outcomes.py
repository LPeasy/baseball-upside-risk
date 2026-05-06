"""Modern draft-to-MLB validation using public draft JSON and Lahman appearances."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pandas as pd
import requests

from .career_lengths import LAHMAN_APPEARANCES_FILE, LAHMAN_PEOPLE_FILE, SABR_LAHMAN_URL, acquire_lahman_files
from .sources import MLB_DRAFT_JSON_URL

MODERN_DRAFT_YEARS = range(2012, 2019)
MODERN_DRAFT_JSON_DIR = Path("data/raw/source_artifacts/modern_draft_json_2012_2018")
MODERN_DRAFT_OUTCOMES_FILE = Path("data/raw/manual_extracts/modern_draft_lahman_mlb_outcomes_2012_2018.csv")
MODERN_DRAFT_VALIDITY_FILE = Path("data/raw/manual_extracts/modern_draft_lahman_outcome_validity_report.csv")

TERMINAL_STATES = ["SIGNED_MILB_ONLY", "SIGNED_MLB_CUP", "SIGNED_MLB_1_TO_3", "SIGNED_MLB_3PLUS", "SIGNED_MLB_SUPERSTAR"]


def _draft_url(year: int) -> str:
    return MLB_DRAFT_JSON_URL.replace("2025.json", f"{year}.json")


def _norm(value: object) -> str:
    text = str(value or "").replace("\xa0", " ")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", text)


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


def acquire_modern_draft_json(project_root: Path, allow_network: bool = True) -> bool:
    out_dir = project_root / MODERN_DRAFT_JSON_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    if all((out_dir / f"mlb_draft_{year}.json").exists() for year in MODERN_DRAFT_YEARS):
        return True
    if not allow_network:
        return False
    for year in MODERN_DRAFT_YEARS:
        response = requests.get(_draft_url(year), headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        response.raise_for_status()
        (out_dir / f"mlb_draft_{year}.json").write_text(response.text, encoding="utf-8")
    return True


def _load_draft_json(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    for year in MODERN_DRAFT_YEARS:
        path = project_root / MODERN_DRAFT_JSON_DIR / f"mlb_draft_{year}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data:
            rows.append(
                {
                    "draft_year": year,
                    "round": item.get("Round", ""),
                    "round_num": _round_num(item.get("Round", "")),
                    "round_bucket": _round_bucket(item.get("Round", "")),
                    "overall_pick": item.get("Pick", ""),
                    "player_name": item.get("Player Name", ""),
                    "draft_team": item.get("Drafted By", ""),
                    "position": item.get("POS", ""),
                    "drafted_from": item.get("Drafted From", ""),
                    "source_type": _source_type(item.get("Drafted From", "")),
                }
            )
    draft = pd.DataFrame(rows)
    draft["name_key"] = draft["player_name"].map(_norm)
    return draft


def _load_lahman_people(project_root: Path) -> pd.DataFrame:
    people = pd.read_csv(project_root / LAHMAN_PEOPLE_FILE, encoding="utf-8-sig")
    appearances = pd.read_csv(project_root / LAHMAN_APPEARANCES_FILE, usecols=["playerID", "yearID", "G_all"], encoding="utf-8-sig")
    player_year = appearances.groupby(["playerID", "yearID"], as_index=False).agg(games=("G_all", "sum"))
    career = (
        player_year.groupby("playerID")
        .agg(debut_year=("yearID", "min"), career_seasons_as_of_2025=("yearID", "nunique"), career_games_as_of_2025=("games", "sum"))
        .reset_index()
    )
    people = people.merge(career, on="playerID", how="left")
    people["name_key"] = (people["nameFirst"].fillna("") + " " + people["nameLast"].fillna("")).map(_norm)
    return people


def _terminal_state(seasons: object) -> str:
    seasons = int(seasons or 0)
    if seasons == 0:
        return "SIGNED_MILB_ONLY"
    if seasons == 1:
        return "SIGNED_MLB_CUP"
    if 2 <= seasons <= 3:
        return "SIGNED_MLB_1_TO_3"
    if 4 <= seasons <= 9:
        return "SIGNED_MLB_3PLUS"
    return "SIGNED_MLB_SUPERSTAR"


def build_modern_draft_outcomes(project_root: Path, allow_network: bool = True) -> pd.DataFrame:
    if not acquire_modern_draft_json(project_root, allow_network=allow_network):
        return pd.DataFrame()
    if not acquire_lahman_files(project_root, allow_network=allow_network):
        return pd.DataFrame()
    draft = _load_draft_json(project_root)
    people = _load_lahman_people(project_root)
    matches = []
    for _, row in draft.iterrows():
        candidates = people[people["name_key"] == row["name_key"]].copy()
        candidates = candidates[candidates["debut_year"].isna() | ((candidates["debut_year"] >= row["draft_year"]) & (candidates["debut_year"] <= row["draft_year"] + 13))]
        mlb_candidates = candidates[candidates["debut_year"].notna()]
        if len(mlb_candidates) == 1:
            match = mlb_candidates.iloc[0]
            status = "exact_name_single"
        elif len(mlb_candidates) > 1:
            match = mlb_candidates.sort_values("debut_year").iloc[0]
            status = "ambiguous_name_earliest_debut"
        else:
            match = pd.Series({"playerID": "", "debut_year": "", "career_seasons_as_of_2025": 0, "career_games_as_of_2025": 0})
            status = "no_lahman_mlb_match"
        seasons = int(match["career_seasons_as_of_2025"] or 0)
        matches.append(
            {
                "lahman_player_id": match["playerID"],
                "mlb_debut_year": match["debut_year"],
                "career_seasons_as_of_2025": seasons,
                "career_games_as_of_2025": int(match["career_games_as_of_2025"] or 0),
                "mlb_appearance_flag": seasons > 0,
                "mlb_3plus_seasons_flag": seasons >= 3,
                "terminal_state_as_of_2025": _terminal_state(seasons),
                "match_status": status,
                "model_validation_cohort": row["round_num"] is not None and row["round_num"] <= 20 and row["draft_year"] <= 2016,
            }
        )
    outcomes = pd.concat([draft.reset_index(drop=True), pd.DataFrame(matches)], axis=1)
    out_path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    outcomes.to_csv(out_path, index=False)
    write_validity_report(project_root, outcomes)
    return outcomes


def modern_validation_summary(project_root: Path, allow_network: bool = True) -> pd.DataFrame:
    path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    if path.exists():
        outcomes = pd.read_csv(path)
    else:
        outcomes = build_modern_draft_outcomes(project_root, allow_network=allow_network)
    if outcomes.empty:
        return pd.DataFrame()
    model = outcomes[outcomes["model_validation_cohort"]].copy()
    rows: list[dict] = []
    for source_type in ["all_drafted", "high_school", "college_or_other"]:
        source_subset = model if source_type == "all_drafted" else model[model["source_type"] == source_type]
        for round_bucket, group in source_subset.groupby("round_bucket"):
            if round_bucket in {"unknown", "21_plus"} or group.empty:
                continue
            counts = group["terminal_state_as_of_2025"].value_counts()
            drafted = len(group)
            rows.append(
                {
                    "cohort_start": int(group["draft_year"].min()),
                    "cohort_end": int(group["draft_year"].max()),
                    "observation_through_year": 2025,
                    "source_type": source_type,
                    "round_bucket": str(round_bucket),
                    "drafted_count": drafted,
                    "p_reached_mlb_all_drafted": group["mlb_appearance_flag"].mean(),
                    "p_mlb_3plus_seasons_all_drafted": group["mlb_3plus_seasons_flag"].mean(),
                    **{f"p_{state.lower()}": counts.get(state, 0) / drafted for state in TERMINAL_STATES},
                    "match_ambiguity_share": (group["match_status"] == "ambiguous_name_earliest_debut").mean(),
                    "limitation": "All-drafted validation, not conditional on signed players; production signed-player probabilities come from drafted_to_mlb_signed_modern_validation.csv after the signed-status gate passes.",
                }
            )
    return pd.DataFrame(rows)


def write_validity_report(project_root: Path, outcomes: pd.DataFrame) -> pd.DataFrame:
    model = outcomes[outcomes["model_validation_cohort"]].copy()
    by_round = model.groupby("round_bucket")["mlb_appearance_flag"].mean()
    first10 = by_round[[str(i) for i in range(1, 11) if str(i) in by_round.index]]
    rank_corr = pd.Series(range(len(first10), 0, -1), index=first10.index).corr(first10.rank()) if len(first10) >= 5 else float("nan")
    rows = [
        ("draft_rows_2012_2018", len(outcomes), "pass" if len(outcomes) >= 8000 else "review", "Public draft JSON row count across 2012-2018."),
        ("model_rows_rounds_1_20_2012_2016", len(model), "pass" if len(model) >= 3000 else "review", "Mature validation cohort restricted to rounds 1-20 and draft years 2012-2016."),
        ("ambiguous_name_match_share", (outcomes["match_status"] == "ambiguous_name_earliest_debut").mean(), "pass" if (outcomes["match_status"] == "ambiguous_name_earliest_debut").mean() <= 0.01 else "review", "Ambiguous Lahman name matches are rare and resolved to earliest post-draft debut."),
        ("round_1_reached_mlb_rate", by_round.get("1", 0), "pass" if by_round.get("1", 0) >= 0.50 else "review", "Round 1 should have a materially higher MLB appearance rate than later rounds."),
        ("first10_round_rank_correlation", rank_corr, "pass" if pd.notna(rank_corr) and rank_corr >= 0.70 else "review", "MLB appearance rate should generally decline across rounds 1-10, allowing sampling noise."),
        ("signed_status_blocker", 1, "blocked", "Draft JSON lacks historical signed/unsigned status, so this table remains all-drafted audit context; signed-player production probabilities come from the separate signed-status gate and signed-conditioned validation output."),
    ]
    report = pd.DataFrame(rows, columns=["validity_check", "value", "status", "note"])
    path = project_root / MODERN_DRAFT_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report
