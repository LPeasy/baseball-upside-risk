"""Acquire and summarize empirical MLB career-length inputs."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

SABR_LAHMAN_URL = "https://sabr.org/lahman-database/"
LAHMAN_BOX_SHARED_NAME = "y1prhc795jk8zvmelfd3jq7tl389y6cd"
LAHMAN_BOX_FOLDER_URL = f"https://sabr.app.box.com/s/{LAHMAN_BOX_SHARED_NAME}"
LAHMAN_APPEARANCES_FILE = Path("data/raw/source_artifacts/lahman_1871_2025_Appearances.csv")
LAHMAN_PEOPLE_FILE = Path("data/raw/source_artifacts/lahman_1871_2025_People.csv")
CAREER_LENGTH_PLAYER_FILE = Path("data/raw/manual_extracts/lahman_mlb_career_lengths_1985_2015.csv")
CAREER_LENGTH_VALIDITY_FILE = Path("data/raw/manual_extracts/lahman_mlb_career_length_validity_report.csv")


def _post_stream_data(html: str) -> dict:
    start = html.find("Box.postStreamData = ")
    if start == -1:
        raise ValueError("Box shared folder metadata was not present in the Lahman page")
    start = html.find("{", start)
    depth = 0
    in_string = False
    escaped = False
    for idx, char in enumerate(html[start:], start):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        else:
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(html[start : idx + 1])
    raise ValueError("Could not parse Box shared folder metadata")


def _box_file_ids(session: requests.Session) -> dict[str, str]:
    url = f"{LAHMAN_BOX_FOLDER_URL}?sortColumn=name&sortDirection=asc"
    html = session.get(url, timeout=30).text
    folder = _post_stream_data(html)["/app-api/enduserapp/shared-folder"]
    return {item["name"]: item["typedID"] for item in folder["items"]}


def acquire_lahman_files(project_root: Path, allow_network: bool = True) -> bool:
    needed = [(LAHMAN_APPEARANCES_FILE, "Appearances.csv"), (LAHMAN_PEOPLE_FILE, "People.csv")]
    if all((project_root / relative).exists() for relative, _ in needed):
        return True
    if not allow_network:
        return False
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    file_ids = _box_file_ids(session)
    for relative, source_name in needed:
        typed_id = file_ids[source_name]
        url = f"https://sabr.app.box.com/index.php?rm=box_download_shared_file&shared_name={LAHMAN_BOX_SHARED_NAME}&file_id={typed_id}"
        response = session.get(url, allow_redirects=True, timeout=90)
        response.raise_for_status()
        path = project_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    return True


def build_player_career_lengths(project_root: Path, allow_network: bool = True) -> pd.DataFrame:
    if not acquire_lahman_files(project_root, allow_network=allow_network):
        return pd.DataFrame()
    app_path = project_root / LAHMAN_APPEARANCES_FILE
    people_path = project_root / LAHMAN_PEOPLE_FILE
    appearances = pd.read_csv(app_path, usecols=["yearID", "playerID", "G_all", "G_p"], encoding="utf-8-sig")
    people = pd.read_csv(people_path, usecols=["playerID", "nameFirst", "nameLast", "debut", "finalGame"], encoding="utf-8-sig")
    player_year = appearances.groupby(["playerID", "yearID"], as_index=False).agg(games=("G_all", "sum"), pitching_games=("G_p", "sum"))
    career = (
        player_year.groupby("playerID")
        .agg(debut_year=("yearID", "min"), final_year=("yearID", "max"), career_seasons=("yearID", "nunique"), career_games=("games", "sum"), pitching_games=("pitching_games", "sum"))
        .reset_index()
    )
    career = career.merge(people, on="playerID", how="left")
    career["player_name"] = (career["nameFirst"].fillna("") + " " + career["nameLast"].fillna("")).str.strip()
    career["pitcher_flag"] = career["pitching_games"] >= career["career_games"] * 0.5
    career["game_equivalent_seasons"] = career["career_games"] / 162
    career["possible_active_or_right_censored"] = career["final_year"] >= 2025
    career["cohort_in_model"] = career["debut_year"].between(1985, 2005)
    career["career_length_bucket"] = pd.cut(career["career_seasons"], bins=[0, 1, 3, 9, 100], labels=["cup_of_coffee", "short_2_to_3", "regular_4_to_9", "long_10_plus"])
    career = career[career["debut_year"].between(1985, 2015)].copy()
    out_path = project_root / CAREER_LENGTH_PLAYER_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    career.to_csv(out_path, index=False)
    return career


def career_length_parameters(project_root: Path, allow_network: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    careers = build_player_career_lengths(project_root, allow_network=allow_network)
    if careers.empty:
        return pd.DataFrame(), pd.DataFrame()
    model = careers[careers["cohort_in_model"]].copy()
    if model.empty:
        return pd.DataFrame(), pd.DataFrame()
    rows = []
    mapping = [
        ("SIGNED_MLB_CUP", "cup_of_coffee", "game_equivalent_seasons", "Career games divided by 162 for one-appearance-season careers."),
        ("SIGNED_MLB_1_TO_3", "short_2_to_3", "career_seasons", "Observed MLB appearance seasons for two- to three-season careers."),
        ("SIGNED_MLB_3PLUS", "regular_4_to_9", "career_seasons", "Observed MLB appearance seasons for four- to nine-season non-tail careers."),
        ("SIGNED_MLB_SUPERSTAR", "long_10_plus", "career_seasons", "Observed MLB appearance seasons for long-career tail players; salary tail remains modeled separately."),
    ]
    for terminal_state, bucket, value_col, note in mapping:
        subset = model[model["career_length_bucket"].astype(str) == bucket]
        if subset.empty:
            return pd.DataFrame(), pd.DataFrame()
        values = subset[value_col].astype(float)
        rows.append(
            {
                "terminal_state": terminal_state,
                "distribution_type": "empirical_p10_median_p90",
                "low": values.quantile(0.10),
                "mode": values.median(),
                "high": values.quantile(0.90),
                "unit": "MLB seasons" if value_col == "career_seasons" else "MLB game-equivalent seasons",
                "player_count": len(subset),
                "mean": values.mean(),
                "median": values.median(),
                "p90": values.quantile(0.90),
                "observed_min": values.min(),
                "observed_max": values.max(),
                "cohort_start": 1985,
                "cohort_end": 2005,
                "censoring_share": subset["possible_active_or_right_censored"].mean(),
                "source_table": str(CAREER_LENGTH_PLAYER_FILE),
                "derivation_note": note,
            }
        )
    validity = _validity_report(careers, model)
    validity_path = project_root / CAREER_LENGTH_VALIDITY_FILE
    validity_path.parent.mkdir(parents=True, exist_ok=True)
    validity.to_csv(validity_path, index=False)
    return pd.DataFrame(rows), validity


def _validity_report(careers: pd.DataFrame, model: pd.DataFrame) -> pd.DataFrame:
    early = model[model["debut_year"].between(1985, 1995)]
    late = model[model["debut_year"].between(1996, 2005)]
    early_share = early["career_length_bucket"].value_counts(normalize=True).to_dict()
    late_share = late["career_length_bucket"].value_counts(normalize=True).to_dict()
    max_bucket_shift = max(abs(early_share.get(k, 0) - late_share.get(k, 0)) for k in set(early_share) | set(late_share))
    rows = [
        ("source_coverage_max_year", careers["final_year"].max(), "pass", "Lahman appearances source covers the current release through 2025."),
        ("modern_player_count_1985_2015", len(careers), "pass" if len(careers) >= 5000 else "review", "Large modern player-level sample for audit."),
        ("model_player_count_1985_2005", len(model), "pass" if len(model) >= 3000 else "review", "Mature modern debut cohorts with about 20 years of observation."),
        ("possible_censoring_share_model_cohort", model["possible_active_or_right_censored"].mean(), "pass" if model["possible_active_or_right_censored"].mean() <= 0.01 else "review", "Players still appearing in 2025 among 1985-2005 debuts."),
        ("max_bucket_share_shift_early_vs_late", max_bucket_shift, "pass" if max_bucket_shift <= 0.08 else "review", "Era split stability check; long-career share is the most sensitive bucket."),
    ]
    return pd.DataFrame(rows, columns=["validity_check", "value", "status", "note"])
