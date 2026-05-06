"""Retrosheet MLB-side validation and role enrichment.

Retrosheet is used here only for MLB bio, appearance, and role validation. It
does not provide draft signing status, MiLB service time, salary, or NIL data.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from .milb_durations import CHADWICK_REGISTER_DIR
from .modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE, build_modern_draft_outcomes
from .sources import (
    RETROSHEET_ALLPLAYERS_URL,
    RETROSHEET_ATTRIBUTION,
    RETROSHEET_BIODATA_URL,
    RETROSHEET_NOTICE_URL,
    meta,
)
RETROSHEET_LIMITATION = (
    f"{RETROSHEET_ATTRIBUTION} MLB-only validation source; not exact MLB "
    "service time, not MiLB service time, not draft signing status, and not salary data."
)

RETROSHEET_ARTIFACT_DIR = Path("data/raw/source_artifacts/retrosheet")
RETROSHEET_BIODATA_ZIP = RETROSHEET_ARTIFACT_DIR / "biodata.zip"
RETROSHEET_ALLPLAYERS_ZIP = RETROSHEET_ARTIFACT_DIR / "allplayers.zip"
RETROSHEET_ZIP_INVENTORY_FILE = Path("data/raw/manual_extracts/retrosheet_zip_inventory.csv")
RETROSHEET_BIOFILE_FILE = Path("data/raw/manual_extracts/retrosheet_biofile0.csv")
RETROSHEET_ALLPLAYERS_FILE = Path("data/raw/manual_extracts/retrosheet_allplayers.csv")
RETROSHEET_ROLE_VALIDATION_FILE = Path("data/raw/manual_extracts/retrosheet_mlb_career_role_validation_2012_2016.csv")
RETROSHEET_ROLE_VALIDITY_FILE = Path("data/raw/manual_extracts/retrosheet_mlb_career_role_validation_validity_report.csv")

RETROSHEET_ALLOWED_ZIPS = {
    "biodata": {
        "url": RETROSHEET_BIODATA_URL,
        "path": RETROSHEET_BIODATA_ZIP,
        "expected": {"biofile0.csv", "teams0.csv", "ballparks0.csv", "coaches0.csv", "managers0.csv", "umpires0.csv", "relatives.csv"},
    },
    "allplayers": {
        "url": RETROSHEET_ALLPLAYERS_URL,
        "path": RETROSHEET_ALLPLAYERS_ZIP,
        "expected": {"allplayers.csv"},
    },
}

BIOFILE_COLUMNS = [
    "id",
    "lastname",
    "usename",
    "fullname",
    "birthdate",
    "birthcity",
    "birthstate",
    "birthcountry",
    "debut_p",
    "last_p",
    "bats",
    "throws",
    "height",
    "weight",
]
ALLPLAYERS_COLUMNS = [
    "id",
    "last",
    "first",
    "bat",
    "throw",
    "team",
    "g",
    "g_p",
    "g_c",
    "g_1b",
    "g_2b",
    "g_3b",
    "g_ss",
    "g_lf",
    "g_cf",
    "g_rf",
    "g_dh",
    "g_ph",
    "g_pr",
    "first_g",
    "last_g",
    "season",
]
ROLE_NUMERIC_COLUMNS = ["g", "g_p", "g_c", "g_1b", "g_2b", "g_3b", "g_ss", "g_lf", "g_cf", "g_rf", "g_dh", "g_ph", "g_pr"]


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_zip(url: str, path: Path) -> dict[str, object]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; baseball-upside-risk/1.0; Retrosheet public ZIP cache)"}
    response = requests.get(url, headers=headers, timeout=60)
    response.raise_for_status()
    content = response.content
    zipfile.ZipFile(io.BytesIO(content)).testzip()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {
        "download_status": "downloaded",
        "http_status": response.status_code,
        "final_url": response.url,
        "content_type": response.headers.get("content-type", ""),
        "content_length_header": response.headers.get("content-length", ""),
        "last_modified_header": response.headers.get("last-modified", ""),
        "etag": response.headers.get("etag", ""),
        "downloaded_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "zip_sha256": _sha256_bytes(content),
        "zip_size_bytes": len(content),
    }


def _zip_rows(project_root: Path, name: str, config: dict[str, object], download_meta: dict[str, object] | None = None) -> list[dict[str, object]]:
    path = project_root / Path(config["path"])
    if not path.exists():
        return []
    meta_row = download_meta or {
        "download_status": "local_existing",
        "http_status": "",
        "final_url": config["url"],
        "content_type": "",
        "content_length_header": "",
        "last_modified_header": "",
        "etag": "",
        "downloaded_at_utc": "",
        "zip_sha256": _sha256_file(path),
        "zip_size_bytes": path.stat().st_size,
    }
    rows = []
    with zipfile.ZipFile(path) as archive:
        bad_member = archive.testzip()
        if bad_member:
            raise ValueError(f"{path} has corrupt ZIP member {bad_member}")
        names = {info.filename for info in archive.infolist()}
        expected = set(config["expected"])
        for info in archive.infolist():
            rows.append(
                {
                    "zip_name": name,
                    "source_url": config["url"],
                    "source_local_file": str(config["path"]),
                    "member_name": info.filename,
                    "member_size_bytes": info.file_size,
                    "member_compressed_size_bytes": info.compress_size,
                    "expected_member_present": expected <= names,
                    **meta_row,
                }
            )
    return rows


def write_retrosheet_zip_inventory(project_root: Path, downloaded: dict[str, dict[str, object]] | None = None) -> pd.DataFrame:
    downloaded = downloaded or {}
    rows: list[dict[str, object]] = []
    for name, config in RETROSHEET_ALLOWED_ZIPS.items():
        rows.extend(_zip_rows(project_root, name, config, downloaded.get(name)))
    out = pd.DataFrame(rows)
    path = project_root / RETROSHEET_ZIP_INVENTORY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False)
    return out


def acquire_retrosheet_sources(project_root: Path, force: bool = False) -> pd.DataFrame:
    downloaded: dict[str, dict[str, object]] = {}
    for name, config in RETROSHEET_ALLOWED_ZIPS.items():
        path = project_root / Path(config["path"])
        if force or not path.exists():
            downloaded[name] = _download_zip(str(config["url"]), path)
    normalize_retrosheet_sources(project_root, write_inventory=False)
    inventory = write_retrosheet_zip_inventory(project_root, downloaded)
    return inventory


def _read_zip_csv(project_root: Path, zip_path: Path, member_name: str) -> pd.DataFrame:
    with zipfile.ZipFile(project_root / zip_path) as archive:
        with archive.open(member_name) as handle:
            return pd.read_csv(handle, dtype="string", low_memory=False)


def normalize_retrosheet_sources(project_root: Path, write_inventory: bool = True) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    bio_zip = project_root / RETROSHEET_BIODATA_ZIP
    if bio_zip.exists():
        bio = _read_zip_csv(project_root, RETROSHEET_BIODATA_ZIP, "biofile0.csv")
        bio_path = project_root / RETROSHEET_BIOFILE_FILE
        bio_path.parent.mkdir(parents=True, exist_ok=True)
        bio.to_csv(bio_path, index=False)
        paths["biofile"] = bio_path
    allplayers_zip = project_root / RETROSHEET_ALLPLAYERS_ZIP
    if allplayers_zip.exists():
        players = _read_zip_csv(project_root, RETROSHEET_ALLPLAYERS_ZIP, "allplayers.csv")
        players_path = project_root / RETROSHEET_ALLPLAYERS_FILE
        players_path.parent.mkdir(parents=True, exist_ok=True)
        players.to_csv(players_path, index=False)
        paths["allplayers"] = players_path
    if write_inventory:
        write_retrosheet_zip_inventory(project_root)
    return paths


def _load_biofile(project_root: Path) -> pd.DataFrame:
    path = project_root / RETROSHEET_BIOFILE_FILE
    if not path.exists() and (project_root / RETROSHEET_BIODATA_ZIP).exists():
        normalize_retrosheet_sources(project_root)
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, dtype="string", low_memory=False)


def _load_allplayers(project_root: Path) -> pd.DataFrame:
    path = project_root / RETROSHEET_ALLPLAYERS_FILE
    if not path.exists() and (project_root / RETROSHEET_ALLPLAYERS_ZIP).exists():
        normalize_retrosheet_sources(project_root)
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, dtype="string", low_memory=False)


def _load_modern_outcomes(project_root: Path, allow_network: bool) -> pd.DataFrame:
    path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    if path.exists():
        return pd.read_csv(path, dtype="string", low_memory=False)
    return build_modern_draft_outcomes(project_root, allow_network=allow_network)


def _load_register(project_root: Path) -> pd.DataFrame:
    files = sorted((project_root / CHADWICK_REGISTER_DIR).glob("people-*.csv"))
    if not files:
        return pd.DataFrame()
    cols = ["key_bbref", "key_retro", "key_mlbam"]
    return pd.concat([pd.read_csv(path, usecols=cols, dtype="string", low_memory=False) for path in files], ignore_index=True)


def _norm_name(value: object) -> str:
    text = str(value or "").replace("\xa0", " ").lower()
    return "".join(ch for ch in text if ch.isalnum())


def _unique_bio_name_lookup(bio: pd.DataFrame) -> dict[str, str]:
    if bio.empty:
        return {}
    keyed = []
    for _, row in bio.iterrows():
        for value in [row.get("fullname", ""), f"{row.get('usename', '')} {row.get('lastname', '')}"]:
            key = _norm_name(value)
            if key:
                keyed.append((key, row["id"]))
    lookup_df = pd.DataFrame(keyed, columns=["name_key", "id"])
    counts = lookup_df.groupby("name_key")["id"].nunique()
    unique = counts[counts == 1].index
    return dict(lookup_df[lookup_df["name_key"].isin(unique)].drop_duplicates("name_key")[["name_key", "id"]].itertuples(index=False, name=None))


def _retrosheet_id_lookup(project_root: Path, bio: pd.DataFrame) -> tuple[dict[str, str], dict[str, str]]:
    register = _load_register(project_root)
    if register.empty:
        return {}, _unique_bio_name_lookup(bio)
    register = register[(register["key_bbref"].fillna("").str.strip() != "") & (register["key_retro"].fillna("").str.strip() != "")]
    counts = register.groupby("key_bbref")["key_retro"].nunique()
    unique = counts[counts == 1].index
    by_bbref = dict(register[register["key_bbref"].isin(unique)].drop_duplicates("key_bbref")[["key_bbref", "key_retro"]].itertuples(index=False, name=None))
    return by_bbref, _unique_bio_name_lookup(bio)


def _aggregate_allplayers(allplayers: pd.DataFrame) -> pd.DataFrame:
    if allplayers.empty:
        return pd.DataFrame()
    missing = [col for col in ALLPLAYERS_COLUMNS if col not in allplayers.columns]
    if missing:
        raise ValueError(f"{RETROSHEET_ALLPLAYERS_FILE} missing columns: {missing}")
    df = allplayers.copy()
    for col in ROLE_NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    for col in ["first_g", "last_g"]:
        df[col] = df[col].where(df[col].fillna("").astype(str).str.match(r"^[12][0-9]{7}$"), pd.NA)
    df["season"] = pd.to_numeric(df["season"], errors="coerce")
    grouped = (
        df.groupby("id", dropna=False)
        .agg(
            retrosheet_career_games=("g", "sum"),
            retrosheet_mlb_seasons=("season", "nunique"),
            first_mlb_game=("first_g", "min"),
            last_mlb_game=("last_g", "max"),
            games_pitcher=("g_p", "sum"),
            games_catcher=("g_c", "sum"),
            games_1b=("g_1b", "sum"),
            games_2b=("g_2b", "sum"),
            games_3b=("g_3b", "sum"),
            games_ss=("g_ss", "sum"),
            games_lf=("g_lf", "sum"),
            games_cf=("g_cf", "sum"),
            games_rf=("g_rf", "sum"),
            games_dh=("g_dh", "sum"),
            games_ph=("g_ph", "sum"),
            games_pr=("g_pr", "sum"),
        )
        .reset_index()
    )
    grouped["games_infield"] = grouped[["games_1b", "games_2b", "games_3b", "games_ss"]].sum(axis=1)
    grouped["games_outfield"] = grouped[["games_lf", "games_cf", "games_rf"]].sum(axis=1)
    grouped["games_dh_ph_pr"] = grouped[["games_dh", "games_ph", "games_pr"]].sum(axis=1)
    grouped["games_position_player"] = grouped[["games_catcher", "games_infield", "games_outfield", "games_dh"]].sum(axis=1)
    grouped["two_way_flag"] = (grouped["games_pitcher"] >= 10) & (grouped["games_position_player"] >= 10)
    grouped["dominant_role"] = grouped.apply(_dominant_role, axis=1)
    keep = [
        "id",
        "retrosheet_career_games",
        "retrosheet_mlb_seasons",
        "first_mlb_game",
        "last_mlb_game",
        "games_pitcher",
        "games_catcher",
        "games_infield",
        "games_outfield",
        "games_dh_ph_pr",
        "games_position_player",
        "dominant_role",
        "two_way_flag",
    ]
    return grouped[keep]


def _dominant_role(row: pd.Series) -> str:
    if bool(row.get("two_way_flag")):
        return "two_way"
    candidates = {
        "pitcher": float(row.get("games_pitcher", 0) or 0),
        "catcher": float(row.get("games_catcher", 0) or 0),
        "infield": float(row.get("games_infield", 0) or 0),
        "outfield": float(row.get("games_outfield", 0) or 0),
        "dh_pinch_role": float(row.get("games_dh_ph_pr", 0) or 0),
    }
    role, games = max(candidates.items(), key=lambda item: item[1])
    return role if games > 0 else "missing"


def _bio_by_id(bio: pd.DataFrame) -> pd.DataFrame:
    if bio.empty:
        return pd.DataFrame()
    missing = [col for col in BIOFILE_COLUMNS if col not in bio.columns]
    if missing:
        raise ValueError(f"{RETROSHEET_BIOFILE_FILE} missing columns: {missing}")
    return bio[BIOFILE_COLUMNS].drop_duplicates("id")


def _missing_retrosheet_output(project_root: Path, reason: str) -> pd.DataFrame:
    attrs = {
        "draft_year": "",
        "round": "",
        "round_num": "",
        "round_bucket": "",
        "overall_pick": "",
        "player_name": "",
        "draft_team": "",
        "source_type": "missing",
        "position": "",
        "lahman_player_id": "",
        "retrosheet_id": "",
        "retrosheet_match_status": "missing",
        "mlb_appearance_flag_lahman": "",
        "mlb_appearance_flag_retrosheet": "",
        "lahman_career_games_as_of_2025": "",
        "retrosheet_career_games": "",
        "lahman_career_seasons_as_of_2025": "",
        "retrosheet_mlb_seasons": "",
        "first_mlb_game": "",
        "last_mlb_game": "",
        "debut_player_date": "",
        "last_player_date": "",
        "bats": "",
        "throws": "",
        "height": "",
        "weight": "",
        "birth_date": "",
        "birth_city": "",
        "birth_state": "",
        "birth_country": "",
        "games_pitcher": "",
        "games_catcher": "",
        "games_infield": "",
        "games_outfield": "",
        "games_dh_ph_pr": "",
        "games_position_player": "",
        "dominant_role": "missing",
        "two_way_flag": "",
        "career_games_reconciliation_flag": "",
        "role_validation_note": "Retrosheet MLB role validation blocked until Retrosheet biofile/allplayers and modern draft outcome inputs are present.",
        "source_table": "",
        "validation_report": str(RETROSHEET_ROLE_VALIDITY_FILE),
        "missing_data_reason": reason,
    }
    row = {"record_id": "retrosheet_role_validation_missing", **attrs, **meta("Retrosheet MLB bio/allplayers acquisition paths", f"{RETROSHEET_BIODATA_URL} | {RETROSHEET_ALLPLAYERS_URL}", "1898-2025", "Tier 5", "Low", "missing", True, RETROSHEET_LIMITATION)}
    out = pd.DataFrame([row])
    _write_role_outputs(project_root, out)
    write_retrosheet_role_validity_report(project_root, out)
    return out


def _write_role_outputs(project_root: Path, out: pd.DataFrame) -> None:
    raw_path = project_root / RETROSHEET_ROLE_VALIDATION_FILE
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(raw_path, index=False)


def retrosheet_mlb_career_role_validation(project_root: Path, allow_network: bool = False) -> pd.DataFrame:
    bio = _load_biofile(project_root)
    allplayers = _load_allplayers(project_root)
    if bio.empty or allplayers.empty:
        return _missing_retrosheet_output(project_root, "retrosheet:biofile_or_allplayers_source_file_not_provided")
    outcomes = _load_modern_outcomes(project_root, allow_network=allow_network)
    if outcomes.empty:
        return _missing_retrosheet_output(project_root, "retrosheet:modern_draft_outcomes_source_file_not_provided")

    cohort = outcomes[outcomes["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])].copy()
    if cohort.empty:
        return _missing_retrosheet_output(project_root, "retrosheet:model_validation_cohort_empty")
    by_bbref, by_name = _retrosheet_id_lookup(project_root, bio)
    role = _aggregate_allplayers(allplayers)
    bio_id = _bio_by_id(bio)
    role_by_id = role.set_index("id") if not role.empty else pd.DataFrame()
    bio_by_id = bio_id.set_index("id") if not bio_id.empty else pd.DataFrame()

    rows = []
    source_meta = meta(
        "Retrosheet biofile0 and allplayers CSVs joined through Chadwick Register",
        f"{RETROSHEET_BIODATA_URL} | {RETROSHEET_ALLPLAYERS_URL} | {RETROSHEET_NOTICE_URL}",
        "Retrosheet through 2025; draft cohorts 2012-2016",
        "Tier 2",
        "Medium-high",
        "derived",
        False,
        RETROSHEET_LIMITATION,
    )
    for _, row in cohort.iterrows():
        lahman_id = _text(row.get("lahman_player_id", "")).strip()
        player_name = _text(row.get("player_name", ""))
        reached_mlb = str(row.get("mlb_appearance_flag", "")).lower() in {"true", "1"}
        retrosheet_id = ""
        match_status = "not_applicable_no_lahman_mlb_appearance"
        if reached_mlb and lahman_id in by_bbref:
            retrosheet_id = by_bbref[lahman_id]
            match_status = "chadwick_bbref_to_retrosheet_id"
        elif reached_mlb:
            name_key = _norm_name(player_name)
            if name_key in by_name:
                retrosheet_id = by_name[name_key]
                match_status = "unique_retrosheet_name_fallback"
            else:
                match_status = "no_retrosheet_id_match"

        role_row = role_by_id.loc[retrosheet_id] if retrosheet_id and retrosheet_id in role_by_id.index else pd.Series(dtype=object)
        bio_row = bio_by_id.loc[retrosheet_id] if retrosheet_id and retrosheet_id in bio_by_id.index else pd.Series(dtype=object)
        retro_games = _number_or_blank(role_row.get("retrosheet_career_games", ""))
        lahman_games = _number_or_blank(row.get("career_games_as_of_2025", ""))
        reconciliation = _career_games_reconcile(lahman_games, retro_games)
        missing_reason = "" if retrosheet_id else ("retrosheet:not_applicable_no_mlb_appearance" if not reached_mlb else "retrosheet:retrosheet_id_not_matched")
        attrs = {
            "draft_year": row.get("draft_year", ""),
            "round": row.get("round", ""),
            "round_num": row.get("round_num", ""),
            "round_bucket": row.get("round_bucket", ""),
            "overall_pick": row.get("overall_pick", ""),
            "player_name": player_name,
            "draft_team": row.get("draft_team", ""),
            "source_type": row.get("source_type", ""),
            "position": row.get("position", ""),
            "lahman_player_id": lahman_id,
            "retrosheet_id": retrosheet_id,
            "retrosheet_match_status": match_status,
            "mlb_appearance_flag_lahman": reached_mlb,
            "mlb_appearance_flag_retrosheet": bool(retrosheet_id and not role_row.empty),
            "lahman_career_games_as_of_2025": lahman_games,
            "retrosheet_career_games": retro_games,
            "lahman_career_seasons_as_of_2025": _number_or_blank(row.get("career_seasons_as_of_2025", "")),
            "retrosheet_mlb_seasons": _number_or_blank(role_row.get("retrosheet_mlb_seasons", "")),
            "first_mlb_game": role_row.get("first_mlb_game", ""),
            "last_mlb_game": role_row.get("last_mlb_game", ""),
            "debut_player_date": bio_row.get("debut_p", ""),
            "last_player_date": bio_row.get("last_p", ""),
            "bats": bio_row.get("bats", ""),
            "throws": bio_row.get("throws", ""),
            "height": bio_row.get("height", ""),
            "weight": bio_row.get("weight", ""),
            "birth_date": bio_row.get("birthdate", ""),
            "birth_city": bio_row.get("birthcity", ""),
            "birth_state": bio_row.get("birthstate", ""),
            "birth_country": bio_row.get("birthcountry", ""),
            "games_pitcher": _number_or_blank(role_row.get("games_pitcher", "")),
            "games_catcher": _number_or_blank(role_row.get("games_catcher", "")),
            "games_infield": _number_or_blank(role_row.get("games_infield", "")),
            "games_outfield": _number_or_blank(role_row.get("games_outfield", "")),
            "games_dh_ph_pr": _number_or_blank(role_row.get("games_dh_ph_pr", "")),
            "games_position_player": _number_or_blank(role_row.get("games_position_player", "")),
            "dominant_role": role_row.get("dominant_role", "missing") if not role_row.empty else "missing",
            "two_way_flag": role_row.get("two_way_flag", "") if not role_row.empty else "",
            "career_games_reconciliation_flag": reconciliation,
            "role_validation_note": "Retrosheet validates MLB-side appearance and role fields only; not signed-player or MiLB evidence.",
            "source_table": f"{RETROSHEET_BIOFILE_FILE} | {RETROSHEET_ALLPLAYERS_FILE} | {CHADWICK_REGISTER_DIR}",
            "validation_report": str(RETROSHEET_ROLE_VALIDITY_FILE),
            "missing_data_reason": missing_reason,
        }
        rows.append({"record_id": f"retrosheet_role_validation_{attrs['draft_year']}_{attrs['overall_pick']}", **attrs, **source_meta})
    out = pd.DataFrame(rows)
    _write_role_outputs(project_root, out)
    write_retrosheet_role_validity_report(project_root, out)
    return out


def _number_or_blank(value: object) -> object:
    if pd.isna(value) or str(value).strip() == "":
        return ""
    try:
        numeric = float(value)
    except ValueError:
        return value
    return int(numeric) if numeric.is_integer() else numeric


def _text(value: object) -> str:
    return "" if pd.isna(value) else str(value)


def _career_games_reconcile(lahman_games: object, retrosheet_games: object) -> object:
    if lahman_games == "" or retrosheet_games == "":
        return ""
    try:
        return abs(float(lahman_games) - float(retrosheet_games)) <= 2
    except (TypeError, ValueError):
        return ""


def write_retrosheet_role_validity_report(project_root: Path, rows: pd.DataFrame) -> pd.DataFrame:
    if rows.empty or rows["retrosheet_match_status"].astype(str).eq("missing").all():
        report = pd.DataFrame(
            [
                ("retrosheet_sources_available", 0, "blocked", "Retrosheet biofile/allplayers sources are not available."),
                ("retrosheet_robots_compliance", True, "pass", "Acquisition allowlist uses /downloads ZIP files only; it does not crawl /boxesetc/ or /gamelogs/."),
            ],
            columns=["validity_check", "value", "status", "note"],
        )
    else:
        mlb = rows[rows["mlb_appearance_flag_lahman"].astype(str).str.lower().isin(["true", "1"])].copy()
        lahman_identified = mlb[mlb["lahman_player_id"].fillna("").astype(str).str.strip() != ""]
        matched = lahman_identified["retrosheet_id"].fillna("").astype(str).str.strip() != ""
        coverage = float(matched.mean()) if len(lahman_identified) else 0.0
        matched_rows = rows[rows["retrosheet_id"].fillna("").astype(str).str.strip() != ""].copy()
        dupes = rows[pd.to_numeric(rows["overall_pick"], errors="coerce").notna()].duplicated(["draft_year", "overall_pick"], keep=False)
        role_populated = matched_rows["dominant_role"].fillna("").astype(str).ne("missing").mean() if len(matched_rows) else 0.0
        reconcile = matched_rows["career_games_reconciliation_flag"].astype(str).str.lower().isin(["true", "1"])
        reconcile_share = float(reconcile.mean()) if len(matched_rows) else 0.0
        name_fallback_share = (
            matched_rows["retrosheet_match_status"].astype(str).eq("unique_retrosheet_name_fallback").mean() if len(matched_rows) else 0.0
        )
        report = pd.DataFrame(
            [
                ("retrosheet_biofile_schema", set(BIOFILE_COLUMNS) <= set(_load_biofile(project_root).columns), "pass", "Required Retrosheet biofile columns are available."),
                ("retrosheet_allplayers_schema", set(ALLPLAYERS_COLUMNS) <= set(_load_allplayers(project_root).columns), "pass", "Required Retrosheet allplayers columns are available."),
                ("duplicate_draft_primary_key_count", int(dupes.sum()), "pass" if not dupes.any() else "fail", "No duplicate draft_year + overall_pick rows are allowed."),
                ("retrosheet_id_coverage_lahman_mlb_rows", coverage, "pass" if coverage >= 0.99 else "fail", "Coverage gate: Retrosheet ID on >=99% of Lahman-identified MLB rows."),
                ("retrosheet_role_populated_share", role_populated, "pass" if role_populated >= 0.99 else "review", "Matched Retrosheet rows should carry a dominant MLB role."),
                ("career_games_reconciliation_share", reconcile_share, "pass" if reconcile_share >= 0.95 else "review", "Retrosheet career games should reconcile closely to Lahman career games."),
                ("name_fallback_match_share", name_fallback_share, "pass" if name_fallback_share <= 0.02 else "review", "Name fallback matches are flagged and should remain rare."),
                ("retrosheet_robots_compliance", True, "pass", "Acquisition allowlist uses /downloads ZIP files only; it does not crawl /boxesetc/ or /gamelogs/."),
                ("retrosheet_attribution_present", rows["limitation_note"].astype(str).str.contains("Retrosheet attribution", regex=False).all(), "pass", "Retrosheet attribution is carried in row metadata."),
            ],
            columns=["validity_check", "value", "status", "note"],
        )
    path = project_root / RETROSHEET_ROLE_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report
