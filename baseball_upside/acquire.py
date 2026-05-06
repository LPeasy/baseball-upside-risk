"""Build model-ready CSV inputs from local, source-tagged anchors."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

from .export_excel import write_workbook
from .sources import (
    AP_SALARY_URL,
    KARCHER_ROUNDS,
    LAHMAN_URL,
    MANUAL_ANCHORS,
    MANUAL_ANCHOR_COLUMNS,
    MILB_SALARIES,
    MLB_MILB_CBA_URL,
    MLB_DRAFT_JSON_URL,
    NCAA_URL,
    NCAA_NIL_ASSIST_URL,
    NIL_URL,
    OPENDORSE_NIL_AT_3_URL,
    PLAN_FILE,
    RAW_PACKAGE_DIR,
    SABR_URL,
    TBC_URL,
    anchor_values,
    ensure_manual_sources,
    ensure_manual_upgrade_templates,
    load_anchors,
    meta,
)
from .validate import validate_outputs
from .spotrac_pdf import PICKS_CSV, SPOTRAC_CANONICAL_URL, SPOTRAC_SOURCE_LOCAL_FILE, SPOTRAC_SOURCE_NAME, import_spotrac_pdf
from .career_lengths import CAREER_LENGTH_PLAYER_FILE, SABR_LAHMAN_URL, career_length_parameters
from .career_earnings import CAREER_EARNINGS_VALIDITY_FILE, SPOTRAC_CAREER_EARNINGS_FILE, SPOTRAC_CAREER_EARNINGS_URL, top_tail_summary
from .direct_hs_draft import (
    DIRECT_HS_DRAFT_BASELINE_YEAR,
    DIRECT_HS_DRAFT_DENOMINATOR_GAP,
    acquire_mlb_stats_api_draft_window,
    direct_hs_draft_rate_inputs,
)
from .mlb_salaries import AP_SALARY_ANCHORS, acquire_player_salary_extract, calibration_passes, summarize_salary_distribution
from .salary_escalation import acquire_salary_escalation_sources, salary_escalation_inputs
from .modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE, MODERN_DRAFT_VALIDITY_FILE, modern_validation_summary
from .milb_durations import CHADWICK_REGISTER_URL, MILB_DURATION_PLAYER_FILE, MILB_DURATION_VALIDITY_FILE, milb_duration_parameters
from .retrosheet import acquire_retrosheet_sources, retrosheet_mlb_career_role_validation
from .residual_research import (
    acquire_baseball_reference_draft_signing_status,
    acquire_mlb_stats_api_milb_progression,
    acquire_tbc_public_unknown_draft_signing_status,
    HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE,
    drafted_to_mlb_signed_modern_validation,
    draft_pick_bio_status_2025 as residual_draft_pick_bio_status_2025,
    historical_draft_signing_status,
    load_2025_bio_status_source_rows,
    milb_level_progression,
    nil_baseball_player_level_research_register,
    signing_probability_modern_by_source_round,
)


def _record(rows: list[dict], record_id: str, attrs: dict, m: dict) -> None:
    rows.append({"record_id": record_id, **attrs, **m})


def _raw_path(project_root: Path, relative: str) -> Path:
    return project_root / RAW_PACKAGE_DIR / relative


def _round_id(label: str) -> str:
    text = str(label).lower()
    match = re.search(r"\d+", text)
    if not match:
        return text.replace(" ", "_")
    first = int(match.group())
    if "11" in text and "15" in text:
        return "11_to_15"
    if "16" in text and "20" in text:
        return "16_to_20"
    return str(first)


MODEL_ROUND_BUCKETS = [str(i) for i in range(1, 11)] + ["11_to_15", "16_to_20"]
MODERN_SIGNED_PROBABILITY_BASIS = "modern_signed_2012_2016_public_signed_status_lahman"
MODERN_TERMINAL_PROBABILITY_COLUMNS = {
    "SIGNED_MILB_ONLY": "p_signed_milb_only",
    "SIGNED_MLB_CUP": "p_signed_mlb_cup",
    "SIGNED_MLB_1_TO_3": "p_signed_mlb_1_to_3",
    "SIGNED_MLB_3PLUS": "p_signed_mlb_3plus",
    "SIGNED_MLB_SUPERSTAR": "p_signed_mlb_superstar",
}


def _karcher_rounds(project_root: Path) -> list[tuple[str, int, int, float, float, float]]:
    path = _raw_path(project_root, "raw/manual_extracts/sabr_karcher_round_outcomes_1996_2011.csv")
    if not path.exists():
        return KARCHER_ROUNDS
    df = pd.read_csv(path)
    rows = []
    for _, row in df.iterrows():
        bucket = _round_id(row["round_bucket"])
        if bucket == "11_to_15":
            rmin, rmax = 11, 15
        elif bucket == "16_to_20":
            rmin, rmax = 16, 20
        else:
            rmin = rmax = int(bucket)
        rows.append((bucket, rmin, rmax, row["signing_pct"] / 100, row["reached_mlb_pct_of_signed"] / 100, row["mlb_3plus_pct_of_signed"] / 100))
    return rows


def _source_position_details(project_root: Path) -> pd.DataFrame:
    path = _raw_path(project_root, "raw/manual_extracts/sabr_karcher_round_source_position_details_rounds_1_to_5.csv")
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    df["round_bucket"] = df["round_bucket"].map(_round_id)
    lowered = df["category"].str.lower()
    df["source_type"] = lowered.map(lambda x: "high_school" if "high school" in x else "college" if "college" in x else "unknown")
    df["position_group"] = lowered.map(lambda x: "pitcher" if "pitcher" in x else "position_player" if "position player" in x else "all")
    return df


def _classify_draft_source(text: str) -> str:
    value = (text or "").lower()
    if any(token in value for token in ["high school", " hs", "prep", "academy"]):
        return "high_school"
    if value:
        return "unclassified_college_or_other"
    return "missing"


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _blank(value: object) -> bool:
    return pd.isna(value) or str(value).strip() == ""


def _key_int(value: object) -> int | None:
    if _blank(value):
        return None
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return None


def _load_manual_upgrade(project_root: Path, filename: str, value_cols: list[str]) -> pd.DataFrame:
    ensure_manual_upgrade_templates(project_root)
    path = project_root / "data" / "manual" / filename
    df = pd.read_csv(path, dtype="string").dropna(how="all")
    if df.empty:
        return df
    required = {"draft_year", "overall_pick", "player_name", "draft_team", "school_or_team", "source_name", "source_url_or_file", "source_year", "confidence_label", *value_cols}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path} missing required columns: {sorted(missing)}")
    for col in ["draft_year", "overall_pick", "player_name", "draft_team", "school_or_team"]:
        df[col] = df[col].fillna("").astype("string").str.strip()
    df["_draft_year_key"] = df["draft_year"].map(_key_int)
    df["_overall_pick_key"] = df["overall_pick"].map(_key_int)
    has_pick = df["_overall_pick_key"].notna()
    dup_primary = df.loc[has_pick].duplicated(["_draft_year_key", "_overall_pick_key"], keep=False)
    if dup_primary.any():
        keys = df.loc[has_pick & dup_primary, ["draft_year", "overall_pick"]].drop_duplicates().to_dict("records")
        raise ValueError(f"Duplicate primary manual keys in {path}: {keys}")
    df["_secondary_key"] = df.apply(lambda r: "|".join([_norm(r["player_name"]), _norm(r["draft_team"]), _norm(r["school_or_team"])]), axis=1)
    has_secondary = df["_secondary_key"].str.replace("|", "", regex=False) != ""
    dup_secondary = df.loc[~has_pick & has_secondary].duplicated(["draft_year", "_secondary_key"], keep=False)
    if dup_secondary.any():
        keys = df.loc[~has_pick & has_secondary & dup_secondary, ["draft_year", "player_name", "draft_team", "school_or_team"]].to_dict("records")
        raise ValueError(f"Duplicate secondary manual keys in {path}: {keys}")
    return df


def _apply_upgrade(base: pd.DataFrame, manual: pd.DataFrame, value_cols: list[str], source_col: str, confidence_col: str) -> pd.DataFrame:
    if manual.empty:
        return base
    base = base.copy()
    base["_secondary_key"] = base.apply(lambda r: "|".join([_norm(r["player_name"]), _norm(r["draft_team"]), _norm(r["school_or_team"])]), axis=1)
    base["_draft_year_key"] = base["draft_year"].map(_key_int)
    base["_overall_pick_key"] = base["overall_pick"].map(_key_int)
    for _, row in manual.iterrows():
        if not _blank(row["overall_pick"]):
            mask = (base["_draft_year_key"] == _key_int(row["draft_year"])) & (base["_overall_pick_key"] == _key_int(row["overall_pick"]))
        else:
            mask = (base["_draft_year_key"] == _key_int(row["draft_year"])) & (base["_secondary_key"] == row["_secondary_key"])
        if mask.sum() > 1 and not _blank(row.get("_secondary_key", "")):
            narrowed = mask & (base["_secondary_key"] == row["_secondary_key"])
            if narrowed.sum() == 1:
                mask = narrowed
        if mask.sum() > 1:
            raise ValueError(f"Manual row matched multiple draft picks: {row.to_dict()}")
        if mask.sum() == 0:
            continue
        idx = base.index[mask][0]
        for col in value_cols:
            value = row.get(col)
            if _blank(value):
                continue
            current = base.at[idx, col]
            if not _blank(current) and str(current) != str(value):
                raise ValueError(f"Conflicting value for pick {base.at[idx, 'overall_pick']} column {col}: existing={current} manual={value}")
            base.at[idx, col] = value
        base.at[idx, source_col] = row.get("source_name", "")
        base.at[idx, confidence_col] = row.get("confidence_label", "")
    return base.drop(columns=["_secondary_key", "_draft_year_key", "_overall_pick_key"])


def _apply_2025_bio_status_source_upgrade(base: pd.DataFrame, project_root: Path) -> pd.DataFrame:
    source = load_2025_bio_status_source_rows(project_root)
    if source.empty:
        return base
    source_cols = [
        "draft_year",
        "overall_pick",
        "birth_date",
        "hometown",
        "highest_level_reached",
        "mlb_appearance_flag",
        "bio_status_source",
        "confidence_label",
    ]
    source = source[[col for col in source_cols if col in source.columns]].copy()
    source["draft_year"] = source["draft_year"].map(_key_int)
    source["overall_pick"] = source["overall_pick"].map(_key_int)
    base = base.copy()
    base["_draft_year_key"] = base["draft_year"].map(_key_int)
    base["_overall_pick_key"] = base["overall_pick"].map(_key_int)
    merged = base.merge(source, left_on=["_draft_year_key", "_overall_pick_key"], right_on=["draft_year", "overall_pick"], how="left", suffixes=("", "_source_auto"))
    for col in ["birth_date", "hometown"]:
        source_col = f"{col}_source_auto"
        if source_col not in merged:
            continue
        blank = merged[col].isna() | (merged[col].astype(str).str.strip() == "")
        has_source = merged[source_col].notna() & (merged[source_col].astype(str).str.strip() != "")
        fill = blank & has_source
        merged.loc[fill, col] = merged.loc[fill, source_col]
        merged.loc[fill, "bio_source"] = merged.loc[fill, "bio_status_source"].fillna("")
        confidence_col = "confidence_label_source_auto" if "confidence_label_source_auto" in merged else "confidence_label"
        merged.loc[fill, "bio_confidence"] = merged.loc[fill, confidence_col].fillna("Medium")
    for col in ["highest_level_reached", "mlb_appearance_flag"]:
        source_col = f"{col}_source_auto"
        if source_col not in merged:
            continue
        blank = merged[col].isna() | (merged[col].astype(str).str.strip() == "")
        has_source = merged[source_col].notna() & (merged[source_col].astype(str).str.strip() != "")
        fill = blank & has_source
        merged.loc[fill, col] = merged.loc[fill, source_col]
        merged.loc[fill, "career_status_source"] = merged.loc[fill, "bio_status_source"].fillna("")
        confidence_col = "confidence_label_source_auto" if "confidence_label_source_auto" in merged else "confidence_label"
        merged.loc[fill, "career_status_confidence"] = merged.loc[fill, confidence_col].fillna("Medium")
    drop_cols = [
        col
        for col in merged.columns
        if col.endswith("_source_auto")
        or col in {"bio_status_source", "_draft_year_key", "_overall_pick_key", "draft_year_source_auto", "overall_pick_source_auto"}
    ]
    return merged.drop(columns=drop_cols, errors="ignore")


def _set_missing_reasons(df: pd.DataFrame) -> pd.DataFrame:
    reasons: list[str] = []
    upgrades: list[bool] = []
    for _, row in df.iterrows():
        row_reasons = set()
        needs_upgrade = False
        if _blank(row["signed_flag"]):
            row_reasons.add("signed_flag:source_file_not_provided_or_premium_locked")
            needs_upgrade = True
        if _blank(row["slot_value"]):
            row_reasons.add("slot_value:source_file_not_provided")
            needs_upgrade = True
        if _blank(row["signing_bonus"]):
            if str(row.get("signed_flag", "")).strip().lower() == "unsigned":
                row_reasons.add("signing_bonus:not_applicable_unsigned")
            else:
                row_reasons.add("signing_bonus:premium_locked_or_not_publicly_available")
                needs_upgrade = True
        if _blank(row["birth_date"]) or _blank(row["hometown"]):
            row_reasons.add("bio:source_file_not_provided")
            needs_upgrade = True
        if _blank(row["highest_level_reached"]) or _blank(row["mlb_appearance_flag"]):
            row_reasons.add("career_status:too_recent_for_outcome_tracking")
            needs_upgrade = True
        else:
            row_reasons.add("career_status:current_status_only_too_recent_for_terminal_outcome_tracking")
            needs_upgrade = True
        reasons.append(";".join(sorted(row_reasons)))
        upgrades.append(needs_upgrade)
    df["missing_data_reason"] = reasons
    df["needs_upgrade"] = upgrades
    return df


def _round_lookup(project_root: Path) -> tuple[dict[int, str], dict[str, str]]:
    path = _raw_path(project_root, "raw/external_downloads/mlb_draft_2025_github_raw.json")
    if not path.exists():
        return {}, {}
    raw = pd.DataFrame(json.loads(path.read_text(encoding="utf-8")))
    if raw.empty:
        return {}, {}
    raw["_pick_key"] = raw["Pick"].map(_key_int)
    counts = raw["_pick_key"].value_counts()
    unique = raw[raw["_pick_key"].map(counts).eq(1)]
    by_pick = dict(zip(unique["_pick_key"].astype(int), unique["Round"].astype(str)))
    by_player = dict(zip(raw["Player Name"].map(_norm), raw["Round"].astype(str)))
    return by_pick, by_player


def _spotrac_source_type(value: object) -> str:
    return {"HS": "high_school", "CO": "college", "JC": "junior_college"}.get(str(value), "other_unknown")


def _location_from_school(value: object) -> str:
    match = re.search(r"\(([^)]*)\)\s*$", str(value or ""))
    return match.group(1) if match else ""


def _spotrac_pick_rows(project_root: Path) -> list[dict]:
    path = project_root / PICKS_CSV
    if not path.exists():
        return []
    raw = pd.read_csv(path)
    by_pick, by_player = _round_lookup(project_root)
    m = meta(
        SPOTRAC_SOURCE_NAME,
        f"{SPOTRAC_SOURCE_LOCAL_FILE} | {SPOTRAC_CANONICAL_URL}",
        "2025",
        "Tier 2",
        "High",
        "empirical",
        False,
        "Parsed from repo-local PDF export of the public Spotrac draft tracker; signing, slot, and bonus values are applied through source-tagged manual upgrade files.",
    )
    rows: list[dict] = []
    upgrade_cols = {
        "signed_flag_source": "",
        "signed_flag_confidence": "",
        "slot_value_source": "",
        "slot_value_confidence": "",
        "signing_bonus_source": "",
        "signing_bonus_confidence": "",
        "bio_source": "",
        "bio_confidence": "",
        "career_status_source": "",
        "career_status_confidence": "",
        "missing_data_reason": "",
    }
    for _, item in raw.iterrows():
        pick = int(item["overall_pick"])
        player = item.get("player_name", "")
        school = item.get("pre_draft_team", "")
        position = item.get("position", "")
        attrs = {
            "draft_year": 2025,
            "round": by_pick.get(pick, by_player.get(_norm(player), "")),
            "overall_pick": pick,
            "player_name": player,
            "draft_team": item.get("team", ""),
            "source_type": _spotrac_source_type(item.get("source_type", "")),
            "school_or_team": school,
            "state_or_country": _location_from_school(school),
            "position": position,
            "pitcher_flag": str(position).upper() in {"P", "RHP", "LHP"},
            "signed_flag": "",
            "slot_value": "",
            "signing_bonus": "",
            "birth_date": "",
            "hometown": "",
            "highest_level_reached": "",
            "mlb_appearance_flag": "",
            **upgrade_cols,
        }
        _record(rows, f"draft_pick_2025_{pick}", attrs, m)
    return rows


def draft_pick_level_2025(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = _spotrac_pick_rows(project_root)
    path = _raw_path(project_root, "raw/external_downloads/mlb_draft_2025_github_raw.json")
    m = meta("CollegeBaseballStatsPackage public GitHub raw 2025 MLB Draft JSON", MLB_DRAFT_JSON_URL, "2025", "Tier 3", "Medium", "empirical", True, "Public mirror provides pick identity fields only; signed flag, bonuses, birth date, hometown, highest level, and MLB appearance remain blank.")
    upgrade_cols = {
        "signed_flag_source": "",
        "signed_flag_confidence": "",
        "slot_value_source": "",
        "slot_value_confidence": "",
        "signing_bonus_source": "",
        "signing_bonus_confidence": "",
        "bio_source": "",
        "bio_confidence": "",
        "career_status_source": "",
        "career_status_confidence": "",
        "missing_data_reason": "",
    }
    if rows:
        df = pd.DataFrame(rows)
    elif not path.exists():
        attrs = {"draft_year": 2025, "round": "", "overall_pick": "", "player_name": "", "draft_team": "", "source_type": "missing", "school_or_team": "", "state_or_country": "", "position": "", "pitcher_flag": "", "signed_flag": "", "slot_value": "", "signing_bonus": "", "birth_date": "", "hometown": "", "highest_level_reached": "", "mlb_appearance_flag": "", **upgrade_cols}
        attrs["missing_data_reason"] = "draft_json:source_file_not_provided"
        _record(rows, "draft_pick_2025_external_json_missing", attrs, {**m, "input_type": "missing", "quality_tier": "Tier 5", "limitation_note": "External JSON has not been downloaded; run the raw package download script if allowed."})
        df = pd.DataFrame(rows)
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data:
            drafted_from = item.get("Drafted From", "")
            location = ""
            school = drafted_from
            match = re.search(r"^(.*?)\s*\((.*?)\)\s*$", drafted_from)
            if match:
                school, location = match.group(1), match.group(2)
            position = item.get("POS", "")
            pick = item.get("Pick", "")
            attrs = {"draft_year": item.get("Year", 2025), "round": item.get("Round", ""), "overall_pick": pick, "player_name": item.get("Player Name", ""), "draft_team": item.get("Drafted By", ""), "source_type": _classify_draft_source(drafted_from), "school_or_team": school, "state_or_country": location, "position": position, "pitcher_flag": str(position).upper() in {"P", "RHP", "LHP"}, "signed_flag": "", "slot_value": "", "signing_bonus": "", "birth_date": "", "hometown": "", "highest_level_reached": "", "mlb_appearance_flag": "", **upgrade_cols}
            _record(rows, f"draft_pick_2025_{pick}", attrs, m)
        df = pd.DataFrame(rows)
    upgrades = [
        ("draft_pick_signing_status_2025.csv", ["signed_flag"], "signed_flag_source", "signed_flag_confidence"),
        ("draft_slot_values_2025.csv", ["slot_value"], "slot_value_source", "slot_value_confidence"),
        ("signing_bonuses_2025.csv", ["signing_bonus"], "signing_bonus_source", "signing_bonus_confidence"),
        ("draft_pick_player_bio_2025.csv", ["birth_date", "hometown"], "bio_source", "bio_confidence"),
        ("draft_pick_career_status_2025.csv", ["highest_level_reached", "mlb_appearance_flag"], "career_status_source", "career_status_confidence"),
    ]
    for filename, cols, source_col, confidence_col in upgrades:
        manual = _load_manual_upgrade(project_root, filename, cols)
        df = _apply_upgrade(df, manual, cols, source_col, confidence_col)
    df = _apply_2025_bio_status_source_upgrade(df, project_root)
    return _set_missing_reasons(df)


def _flag_true(value: object) -> bool:
    if pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def _selected_direct_hs_rate_row(values: dict[str, float], direct_hs_rates: pd.DataFrame | None) -> tuple[float, dict, str]:
    if direct_hs_rates is not None and not direct_hs_rates.empty:
        baseline = direct_hs_rates[direct_hs_rates["baseline_year_flag"].map(_flag_true)]
        if baseline.empty and "draft_year" in direct_hs_rates.columns:
            baseline = direct_hs_rates[pd.to_numeric(direct_hs_rates["draft_year"], errors="coerce") == DIRECT_HS_DRAFT_BASELINE_YEAR]
        if not baseline.empty:
            row = baseline.iloc[0]
            source_meta = {col: row[col] for col in ["source_name", "source_url_or_file", "source_year", "quality_tier", "confidence_label", "input_type", "needs_upgrade", "limitation_note"]}
            rate = float(row["direct_hs_draft_rate"])
            if "MLB Stats API" in str(source_meta["source_name"]):
                formula_text = "MLB_STATS_API_HS_DRAFTEES_2025 / (HS_BASEBALL_PARTICIPANTS_2024_25 / 4)"
            else:
                formula_text = "TBC_HIGH_SCHOOL_PLAYERS_2025 / (HS_BASEBALL_PARTICIPANTS_2024_25 / 4)"
            return rate, source_meta, formula_text

    rate = values["TBC_HIGH_SCHOOL_PLAYERS_2025"] / (values["HS_BASEBALL_PARTICIPANTS_2024_25"] / 4)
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
    return rate, source_meta, "TBC_HIGH_SCHOOL_PLAYERS_2025 / (HS_BASEBALL_PARTICIPANTS_2024_25 / 4)"


def transition_probabilities(values: dict[str, float], direct_hs_rates: pd.DataFrame | None = None) -> pd.DataFrame:
    rows: list[dict] = []
    hs_direct, m_direct, hs_direct_formula = _selected_direct_hs_rate_row(values, direct_hs_rates)
    hs_ncaa = values["HS_TO_NCAA_BASEBALL_RATE"]
    ncaa_draft = values["NCAA_TO_MAJOR_PRO_DRAFT_RATE"]
    signed = values["TBC_SIGNED_2025"] / values["TBC_TOTAL_PICKS_2025"]
    m_ncaa = meta("NCAA probability table", NCAA_URL, "2024-25", "Tier 1", "High", "empirical", False, "NCAA warns this is an approximation, not exact cohort tracking.")
    m_ncaa_draft = meta("NCAA probability table", NCAA_URL, "2025", "Tier 1", "High", "empirical", False, "NCAA warns this is an approximation, not exact cohort tracking.")
    m_tbc = meta("The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", "Tier 2", "Medium-high", "derived", False, "Overall signing rate; source/round rates should replace this when available.")
    for node, branches, source_meta in [
        ("direct_hs_draft", [("yes", "Directly drafted from high school", hs_direct), ("no", "Not directly drafted from high school", 1 - hs_direct)], m_direct),
        ("hs_to_ncaa_after_no_direct", [("yes", "Competes in NCAA baseball", hs_ncaa), ("no", "No NCAA baseball path", 1 - hs_ncaa)], m_ncaa),
        ("ncaa_to_draft", [("yes", "Drafted from NCAA path", ncaa_draft), ("no", "Not drafted from NCAA path", 1 - ncaa_draft)], m_ncaa_draft),
        ("drafted_to_signed", [("yes", "Signs professional contract", signed), ("no", "Does not sign professional contract", 1 - signed)], m_tbc),
    ]:
        for branch_id, label, probability in branches:
            row_meta = dict(source_meta)
            if branch_id == "no":
                row_meta["input_type"] = "complement"
            formula_text = hs_direct_formula if node == "direct_hs_draft" and branch_id == "yes" else ""
            _record(rows, f"{node}_{branch_id}", {"node_id": node, "branch_id": branch_id, "branch_label": label, "probability": probability, "value_formula": formula_text}, row_meta)
    return pd.DataFrame(rows)


def draft_source_distribution(values: dict[str, float]) -> pd.DataFrame:
    total = values["TBC_TOTAL_PICKS_2025"]
    counts = {
        "high_school": values["TBC_HIGH_SCHOOL_PLAYERS_2025"],
        "college": values["TBC_COLLEGE_PLAYERS_2025"],
        "other_unknown": total - values["TBC_HIGH_SCHOOL_PLAYERS_2025"] - values["TBC_COLLEGE_PLAYERS_2025"],
    }
    rows: list[dict] = []
    for source_type, count in counts.items():
        note = "Topline source mix from current draft summary."
        tier, confidence, input_type, needs = "Tier 2", "High", "empirical", False
        if source_type == "other_unknown":
            note = "Residual one-pick category from 615 total minus HS and college counts; classify from pick-level data when acquired."
            tier, confidence, input_type, needs = "Tier 3", "Medium", "derived_proxy", True
        _record(rows, f"draft_source_2025_{source_type}", {"draft_year": 2025, "source_type": source_type, "player_count": count, "probability": count / total}, meta("The Baseball Cube 2025 MLB Draft summary", TBC_URL, "2025", tier, confidence, input_type, needs, note))
    return pd.DataFrame(rows)


def signing_probability_sabr_karcher_prior(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    detail = _source_position_details(project_root)
    empirical_keys: set[tuple[str, str, str]] = set()
    for round_bucket, _, _, p_sign, _, _ in _karcher_rounds(project_root):
        for source_type, position_group in [("all_sources", "all")]:
            _record(
                rows,
                f"sign_{source_type}_{position_group}_{round_bucket}",
                {"source_type": source_type, "position_group": position_group, "round_bucket": round_bucket, "p_signed": p_sign, "p_unsigned": 1 - p_sign},
                meta("SABR/Karcher drafted-to-MLB study", SABR_URL, "1996-2011 cohorts", "Tier 2", "Medium-high", "empirical", False, "Historical signed-rate prior by draft round."),
            )
    if not detail.empty:
        grouped = detail.groupby(["round_bucket", "source_type", "position_group"], as_index=False)[["players_drafted", "players_signed"]].sum()
        source_grouped = detail.groupby(["round_bucket", "source_type"], as_index=False)[["players_drafted", "players_signed"]].sum()
        source_grouped["position_group"] = "all"
        grouped = pd.concat([grouped, source_grouped], ignore_index=True)
        for _, row in grouped.iterrows():
            p_sign = row["players_signed"] / row["players_drafted"]
            key = (row["source_type"], row["position_group"], row["round_bucket"])
            empirical_keys.add(key)
            _record(rows, f"sign_{row['source_type']}_{row['position_group']}_{row['round_bucket']}", {"source_type": row["source_type"], "position_group": row["position_group"], "round_bucket": row["round_bucket"], "p_signed": p_sign, "p_unsigned": 1 - p_sign}, meta("SABR/Karcher source-position detail table", SABR_URL, "1996-2011 cohorts", "Tier 2", "Medium-high", "empirical", False, "Rounds 1-5 source/position detail from extracted SABR table."))
    for round_bucket, _, _, p_sign, _, _ in _karcher_rounds(project_root):
        for source_type in ["high_school", "college"]:
            key = (source_type, "all", round_bucket)
            if key in empirical_keys:
                continue
            _record(rows, f"sign_{source_type}_all_{round_bucket}", {"source_type": source_type, "position_group": "all", "round_bucket": round_bucket, "p_signed": p_sign, "p_unsigned": 1 - p_sign}, meta("SABR/Karcher drafted-to-MLB study", SABR_URL, "1996-2011 cohorts", "Tier 4", "Medium", "assumption_proxy", True, "Source-specific signing data unavailable for this round; uses all-source historical round rate."))
    return pd.DataFrame(rows)


def signing_probability_by_source_round(project_root: Path) -> pd.DataFrame:
    modern = signing_probability_modern_by_source_round(project_root)
    for cohort_role in ["current_20_round_signing_rate", "primary_outcome"]:
        subset = modern[(modern["cohort_role"].astype(str) == cohort_role) & (modern["source_type"].astype(str) == "all_sources")].copy()
        available = set(subset["round_bucket"].astype(str))
        if set(MODEL_ROUND_BUCKETS) <= available:
            rows: list[dict] = []
            subset["round_bucket"] = subset["round_bucket"].astype(str)
            subset = subset.set_index("round_bucket").loc[MODEL_ROUND_BUCKETS].reset_index()
            for _, row in subset.iterrows():
                attrs = {
                    "source_type": "all_sources",
                    "position_group": "all",
                    "round_bucket": row["round_bucket"],
                    "p_signed": row["p_signed"],
                    "p_unsigned": row["p_unsigned"],
                    "drafted_count": row["drafted_count"],
                    "signed_count": row["signed_count"],
                    "unsigned_count": row["unsigned_count"],
                    "probability_basis": f"modern_public_signed_status_{cohort_role}",
                }
                _record(
                    rows,
                    f"sign_all_sources_all_{row['round_bucket']}",
                    attrs,
                    meta(
                        "Public 2012-2025 draft signing-status acquisition",
                        row.get("source_table", "data/raw/manual_extracts/historical_draft_signing_status_2012_2025.csv"),
                        f"{int(row['cohort_start'])}-{int(row['cohort_end'])}",
                        "Tier 3",
                        "Medium-high",
                        "derived",
                        False,
                        "Production all-source signing rates use modern public signed/unsigned status; SABR/Karcher rates are retained in signing_probability_sabr_karcher_prior.csv.",
                    ),
                )
            return pd.DataFrame(rows)
    prior = signing_probability_sabr_karcher_prior(project_root)
    return prior[(prior["source_type"] == "all_sources") & (prior["position_group"] == "all")].copy()


BONUS_BUCKETS = [
    ("pick_1_10", 1, 10, 2276700, 6676300, 11075900, "slot_proxy", True, "Uses available broad first-round/comp-A slot range because exact pick 1-10 table is not in local files."),
    ("pick_11_30", 11, 30, 2276700, 4500000, 9000000, "slot_proxy", True, "Slot proxy from broad first-round/comp-A range; replace with exact pick-level slot table."),
    ("round_2", 31, 75, 1093800, 1658700, 2223600, "slot_proxy", False, "Second-round/comp-B slot range from local seed package."),
    ("rounds_3_5", 76, 165, 407300, 742050, 1076800, "slot_proxy", False, "Aggregated first-10-round assigned slot ranges."),
    ("rounds_6_10", 166, 315, 187300, 295600, 403900, "slot_proxy", False, "Aggregated first-10-round assigned slot ranges."),
    ("rounds_11_20", 316, 615, 0, 150000, 1000000, "assumption", True, "No assigned slot values after round 10; actual bonuses are needed."),
]


def _bonus_bucket(pick: object) -> str:
    pick_int = _key_int(pick)
    if pick_int is None:
        return ""
    for bucket, pick_min, pick_max, *_ in BONUS_BUCKETS:
        if pick_min <= pick_int <= pick_max:
            return bucket
    return ""


def _actual_bonus_rows(project_root: Path) -> list[dict]:
    bonus_path = project_root / "data" / "manual" / "signing_bonuses_2025.csv"
    status_path = project_root / "data" / "manual" / "draft_pick_signing_status_2025.csv"
    slot_path = project_root / "data" / "manual" / "draft_slot_values_2025.csv"
    if not bonus_path.exists() or not status_path.exists():
        return []
    bonuses = pd.read_csv(bonus_path)
    statuses = pd.read_csv(status_path)
    slots = pd.read_csv(slot_path) if slot_path.exists() else pd.DataFrame()
    if bonuses.empty or statuses.empty or "signing_bonus" not in bonuses or "signed_flag" not in statuses:
        return []

    bonuses["overall_pick"] = bonuses["overall_pick"].map(_key_int)
    statuses["overall_pick"] = statuses["overall_pick"].map(_key_int)
    bonuses["signing_bonus"] = pd.to_numeric(bonuses["signing_bonus"], errors="coerce")
    bonuses["bonus_bucket"] = bonuses["overall_pick"].map(_bonus_bucket)
    statuses["bonus_bucket"] = statuses["overall_pick"].map(_bonus_bucket)
    if not slots.empty and "slot_value" in slots:
        slots["overall_pick"] = slots["overall_pick"].map(_key_int)
        slots["slot_value"] = pd.to_numeric(slots["slot_value"], errors="coerce")
        slots["bonus_bucket"] = slots["overall_pick"].map(_bonus_bucket)
    else:
        slots = pd.DataFrame(columns=["bonus_bucket", "slot_value"])

    source_row = bonuses.iloc[0]
    source_name = source_row.get("source_name", "Pick-level signing bonus manual file")
    source_url = source_row.get("source_url_or_file", str(bonus_path))
    source_year = source_row.get("source_year", "2025")
    confidence = source_row.get("confidence_label", "Medium-high")
    rows = []
    for bucket, pick_min, pick_max, *_ in BONUS_BUCKETS:
        values = bonuses.loc[bonuses["bonus_bucket"] == bucket, "signing_bonus"].dropna().astype(float)
        if len(values) < 3:
            continue
        status_bucket = statuses[statuses["bonus_bucket"] == bucket]
        signed_count = int(status_bucket["signed_flag"].astype(str).str.lower().eq("signed").sum())
        unsigned_count = int(status_bucket["signed_flag"].astype(str).str.lower().eq("unsigned").sum())
        total_count = int(len(status_bucket))
        slot_values = slots.loc[slots["bonus_bucket"] == bucket, "slot_value"].dropna().astype(float)
        joined = bonuses[bonuses["bonus_bucket"] == bucket].merge(slots[["overall_pick", "slot_value"]], on="overall_pick", how="left")
        ratio = (joined["signing_bonus"] / joined["slot_value"]).replace([float("inf"), -float("inf")], pd.NA).dropna()
        rows.append(
            {
                "bucket": bucket,
                "pick_min": pick_min,
                "pick_max": pick_max,
                "low": values.quantile(0.10),
                "mode": values.median(),
                "high": values.quantile(0.90),
                "observed_min": values.min(),
                "observed_max": values.max(),
                "mean": values.mean(),
                "p95": values.quantile(0.95),
                "p99": values.quantile(0.99),
                "actual_bonus_count": int(len(values)),
                "signed_count": signed_count,
                "unsigned_count": unsigned_count,
                "total_pick_count": total_count,
                "bonus_coverage_share": len(values) / signed_count if signed_count else 0,
                "slot_value_count": int(len(slot_values)),
                "slot_value_min": slot_values.min() if len(slot_values) else "",
                "slot_value_max": slot_values.max() if len(slot_values) else "",
                "median_bonus_to_slot_ratio": ratio.median() if len(ratio) else "",
                "source_name": source_name,
                "source_url": source_url,
                "source_year": source_year,
                "confidence": confidence,
            }
        )
    return rows


def signing_bonus_distribution(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    actual = {row["bucket"]: row for row in _actual_bonus_rows(project_root)}
    for bucket, pick_min, pick_max, low, mode_, high, basis, needs, note in BONUS_BUCKETS:
        if bucket in actual:
            row = actual[bucket]
            attrs = {
                "bonus_bucket": bucket,
                "pick_min": pick_min,
                "pick_max": pick_max,
                "distribution_type": "empirical_p10_median_p90",
                "low": row["low"],
                "mode": row["mode"],
                "high": row["high"],
                "currency": "USD",
                "reference_year": "2025",
                "bonus_basis": "actual_bonus",
                "observed_min": row["observed_min"],
                "observed_max": row["observed_max"],
                "mean": row["mean"],
                "p95": row["p95"],
                "p99": row["p99"],
                "actual_bonus_count": row["actual_bonus_count"],
                "signed_count": row["signed_count"],
                "unsigned_count": row["unsigned_count"],
                "total_pick_count": row["total_pick_count"],
                "bonus_coverage_share": row["bonus_coverage_share"],
                "slot_value_count": row["slot_value_count"],
                "slot_value_min": row["slot_value_min"],
                "slot_value_max": row["slot_value_max"],
                "median_bonus_to_slot_ratio": row["median_bonus_to_slot_ratio"],
            }
            _record(rows, f"bonus_{bucket}", attrs, meta(row["source_name"], row["source_url"], row["source_year"], "Tier 2", row["confidence"], "empirical", False, "Actual signed-player bonuses parsed from the repo-local Spotrac draft tracker PDF; distribution uses p10/median/p90 by pick bucket."))
            continue
        _record(rows, f"bonus_{bucket}", {"bonus_bucket": bucket, "pick_min": pick_min, "pick_max": pick_max, "distribution_type": "triangular", "low": low, "mode": mode_, "high": high, "currency": "USD", "reference_year": "2025", "bonus_basis": basis}, meta("MLB draft slot values / local seed assumptions", "pro_baseball_upside_model_codex_package/data/draft_slot_value_ranges_2025.csv", "2025", "Tier 3" if basis == "slot_proxy" else "Tier 4", "Medium" if basis == "slot_proxy" else "Low-medium", basis, needs, note))
    return pd.DataFrame(rows)


def drafted_to_mlb_probability_sabr_karcher_prior(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    def add_terminal_rows(source_type: str, position_group: str, round_bucket: str, p_mlb: float, p_3plus: float, source_name: str, note: str) -> None:
        p_superstar = p_3plus * 0.05
        remainder = max(p_mlb - p_3plus, 0)
        probs = {
            "SIGNED_MILB_ONLY": (1 - p_mlb, "Karcher complement of MLB appearance probability", "derived"),
            "SIGNED_MLB_CUP": (remainder * 0.60, "Assumed split of MLB appearances under three seasons", "assumption_proxy"),
            "SIGNED_MLB_1_TO_3": (remainder * 0.40, "Assumed split of MLB appearances under three seasons", "assumption_proxy"),
            "SIGNED_MLB_3PLUS": (p_3plus - p_superstar, "Karcher 3-plus seasons less explicit superstar tail", "derived_proxy"),
            "SIGNED_MLB_SUPERSTAR": (p_superstar, "Scenario tail set to 5 percent of Karcher 3-plus-season outcomes", "assumption"),
        }
        for state, (probability, basis, input_type) in probs.items():
            needs = input_type in {"assumption", "assumption_proxy", "derived_proxy"}
            _record(rows, f"mlb_outcome_{source_type}_{position_group}_{round_bucket}_{state.lower()}", {"source_type": source_type, "position_group": position_group, "round_bucket": round_bucket, "terminal_state": state, "probability": probability, "probability_basis": basis}, meta(source_name, SABR_URL, "1996-2011 cohorts", "Tier 2" if input_type == "derived" else "Tier 4", "Medium" if needs else "Medium-high", input_type, needs, note))
    for round_bucket, _, _, _, p_mlb, p_3plus in _karcher_rounds(project_root):
        add_terminal_rows("all_sources", "all", round_bucket, p_mlb, p_3plus, "SABR/Karcher drafted-to-MLB study plus documented scenario split", "Historical empirical prior; current 20-round draft and terminal-state split need modern validation.")
    detail = _source_position_details(project_root)
    if not detail.empty:
        for _, row in detail.iterrows():
            p_mlb = row["reached_mlb"] / row["players_signed"]
            p_3plus = row["mlb_3plus_years"] / row["players_signed"]
            add_terminal_rows(row["source_type"], row["position_group"], row["round_bucket"], p_mlb, p_3plus, "SABR/Karcher source-position detail table plus documented scenario split", "Rounds 1-5 source/position empirical detail; terminal-state split still uses documented assumptions.")
    return pd.DataFrame(rows)


def _historical_signed_status_gate_passed(project_root: Path) -> bool:
    path = project_root / HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE
    if not path.exists():
        return False
    validity = pd.read_csv(path)
    required = {
        "signed_status_coverage_share",
        "model_cohort_signed_status_coverage_share",
        "duplicate_primary_key_count",
        "source_conflict_count",
        "signed_conditioned_branch_sums_valid",
    }
    rows = validity[validity["validity_check"].isin(required)]
    if set(rows["validity_check"]) != required:
        return False
    return rows["status"].astype(str).str.lower().eq("pass").all()


def _modern_signed_outcome_rows(project_root: Path) -> pd.DataFrame:
    modern = drafted_to_mlb_signed_modern_validation(project_root)
    if modern.empty or not _historical_signed_status_gate_passed(project_root):
        return pd.DataFrame()
    modern = modern[(modern["source_type"].astype(str) == "all_signed") & (modern["round_bucket"].astype(str).isin(MODEL_ROUND_BUCKETS))].copy()
    if set(modern["round_bucket"].astype(str)) != set(MODEL_ROUND_BUCKETS):
        return pd.DataFrame()
    modern["round_bucket"] = modern["round_bucket"].astype(str)
    return modern.set_index("round_bucket").loc[MODEL_ROUND_BUCKETS].reset_index()


def drafted_to_mlb_probability(project_root: Path) -> pd.DataFrame:
    modern = _modern_signed_outcome_rows(project_root)
    if modern.empty:
        prior = drafted_to_mlb_probability_sabr_karcher_prior(project_root)
        return prior[(prior["source_type"] == "all_sources") & (prior["position_group"] == "all")].copy()
    rows: list[dict] = []
    for _, row in modern.iterrows():
        for state, col in MODERN_TERMINAL_PROBABILITY_COLUMNS.items():
            attrs = {
                "source_type": "all_sources",
                "position_group": "all",
                "round_bucket": row["round_bucket"],
                "terminal_state": state,
                "probability": row[col],
                "probability_basis": MODERN_SIGNED_PROBABILITY_BASIS,
                "signed_count": row["signed_count"],
                "p_reached_mlb_signed": row["p_reached_mlb_signed"],
                "p_mlb_3plus_seasons_signed": row["p_mlb_3plus_seasons_signed"],
                "source_table": row.get("source_table", ""),
                "validation_report": row.get("validation_report", ""),
            }
            _record(
                rows,
                f"mlb_outcome_all_sources_all_{row['round_bucket']}_{state.lower()}",
                attrs,
                meta(
                    "Public draft signing-status table joined to SABR/Lahman modern outcomes",
                    row.get("source_url_or_file", row.get("source_table", "")),
                    row.get("source_year", "2012-2016 signed draft cohorts; Lahman through 2025"),
                    "Tier 3",
                    "Medium-high",
                    "derived",
                    False,
                    "Production signed-player terminal probabilities use modern 2012-2016 signed cohorts. SABR/Karcher priors are retained separately for sensitivity.",
                ),
            )
    return pd.DataFrame(rows)


def drafted_to_mlb_probability_modern_vs_karcher(project_root: Path) -> pd.DataFrame:
    modern = _modern_signed_outcome_rows(project_root)
    prior = drafted_to_mlb_probability_sabr_karcher_prior(project_root)
    prior = prior[(prior["source_type"] == "all_sources") & (prior["position_group"] == "all")].copy()
    rows: list[dict] = []
    if modern.empty or prior.empty:
        _record(
            rows,
            "modern_vs_karcher_missing",
            {
                "round_bucket": "",
                "signed_count": 0,
                "karcher_mlb_pct": "",
                "modern_mlb_pct": "",
                "delta_mlb_pct": "",
                "karcher_3plus_pct": "",
                "modern_3plus_pct": "",
                "delta_3plus_pct": "",
                "source_table": "",
                "validation_report": "",
                "limitation": "Comparison unavailable until the modern signed-status gate passes.",
            },
            meta("Modern signed-cohort vs SABR/Karcher comparison", "local model-ready outputs", "2012-2016 vs 1996-2011", "Tier 5", "Low", "missing", True, "Modern signed validation or SABR/Karcher prior output is missing."),
        )
        return pd.DataFrame(rows)
    pivot = prior.pivot_table(index="round_bucket", columns="terminal_state", values="probability", aggfunc="first")
    for _, row in modern.iterrows():
        bucket = row["round_bucket"]
        if bucket not in pivot.index:
            continue
        karcher_mlb = 1 - float(pivot.loc[bucket, "SIGNED_MILB_ONLY"])
        karcher_3plus = float(pivot.loc[bucket, "SIGNED_MLB_3PLUS"]) + float(pivot.loc[bucket, "SIGNED_MLB_SUPERSTAR"])
        modern_mlb = float(row["p_reached_mlb_signed"])
        modern_3plus = float(row["p_mlb_3plus_seasons_signed"])
        attrs = {
            "round_bucket": bucket,
            "signed_count": row["signed_count"],
            "karcher_mlb_pct": karcher_mlb * 100,
            "modern_mlb_pct": modern_mlb * 100,
            "delta_mlb_pct": (modern_mlb - karcher_mlb) * 100,
            "karcher_3plus_pct": karcher_3plus * 100,
            "modern_3plus_pct": modern_3plus * 100,
            "delta_3plus_pct": (modern_3plus - karcher_3plus) * 100,
            "source_table": row.get("source_table", ""),
            "validation_report": row.get("validation_report", ""),
            "limitation": "Comparison is all-source signed players by round bucket; SABR/Karcher remains an audit prior, not the production branch source.",
        }
        _record(
            rows,
            f"modern_vs_karcher_{_round_id(bucket)}",
            attrs,
            meta(
                "Modern signed-cohort validation compared with SABR/Karcher prior",
                f"{row.get('source_table', '')} | {SABR_URL}",
                "2012-2016 signed cohorts vs 1996-2011 SABR/Karcher cohorts",
                "Tier 3",
                "Medium",
                "derived",
                False,
                "Percent-point comparison of production modern signed evidence against the retained SABR/Karcher prior.",
            ),
        )
    return pd.DataFrame(rows)


def drafted_to_mlb_modern_validation(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    summary = modern_validation_summary(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    m = meta(
        "CollegeBaseballStatsPackage public draft JSON matched to SABR/Lahman MLB appearances",
        f"{MLB_DRAFT_JSON_URL.replace('2025.json', '{year}.json')} | {SABR_LAHMAN_URL}",
        "2012-2018 draft cohorts; Lahman through 2025",
        "Tier 3",
        "Medium",
        "derived_proxy",
        True,
        "Modern all-drafted validation. The public draft JSON does not include historical signed/unsigned status; production signed-player probabilities come from the separate signed-conditioned validation output after its gate passes.",
    )
    if summary.empty:
        _record(
            rows,
            "modern_draft_outcome_validation_missing",
            {
                "cohort_start": "",
                "cohort_end": "",
                "observation_through_year": "",
                "source_type": "missing",
                "round_bucket": "",
                "drafted_count": 0,
                "p_reached_mlb_all_drafted": 0,
                "p_mlb_3plus_seasons_all_drafted": 0,
                "p_signed_milb_only": 0,
                "p_signed_mlb_cup": 0,
                "p_signed_mlb_1_to_3": 0,
                "p_signed_mlb_3plus": 0,
                "p_signed_mlb_superstar": 0,
                "match_ambiguity_share": 0,
                "source_table": "",
                "validation_report": "",
                "limitation": "Modern draft JSON or Lahman files unavailable; run the root build with network access to acquire validation data.",
            },
            {**m, "input_type": "missing", "quality_tier": "Tier 5", "confidence_label": "Low", "needs_upgrade": True},
        )
        return pd.DataFrame(rows)
    for _, row in summary.iterrows():
        attrs = row.to_dict()
        attrs["source_table"] = str(MODERN_DRAFT_OUTCOMES_FILE)
        attrs["validation_report"] = str(MODERN_DRAFT_VALIDITY_FILE)
        _record(rows, f"modern_draft_outcome_{row['source_type']}_{row['round_bucket']}", attrs, m)
    return pd.DataFrame(rows)


def milb_payoff_inputs(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    path = _raw_path(project_root, "raw/manual_extracts/milb_cba_first_contract_salary_ranges_2023.csv")
    salaries = MILB_SALARIES
    if path.exists():
        raw = pd.read_csv(path)
        salaries = [(r["level"], r["annual_salary_low_usd"], (r["annual_salary_low_usd"] + r["annual_salary_high_usd"]) / 2, r["annual_salary_high_usd"]) for _, r in raw.iterrows()]
    for level, low, mode_, high in salaries:
        _record(rows, f"milb_salary_{level.lower().replace('-', '_')}", {"input_kind": "annual_salary_by_level", "terminal_state": "", "level": level, "distribution_type": "triangular", "low": low, "mode": mode_, "high": high, "unit": "USD/year", "currency": "USD", "reference_year": "2023 CBA"}, meta("MLB minor league CBA salary ranges", MLB_MILB_CBA_URL, "2023", "Tier 1", "Medium-high", "empirical", False, "First-contract salary ranges by level; actual player duration by level remains separate."))
    params, _ = milb_duration_parameters(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    if not params.empty:
        source_meta = meta("Chadwick Register professional playing spans matched to modern draft outcomes", CHADWICK_REGISTER_URL, "Register through 2026; draft cohorts 2012-2016", "Tier 3", "Medium", "derived_proxy", False, "Empirical professional calendar-span proxy. This upgrades MiLB duration, but it is not level-by-level MiLB progression or exact payroll service time.")
        for _, row in params.iterrows():
            attrs = {
                "input_kind": "duration_by_terminal_state",
                "terminal_state": row["terminal_state"],
                "level": "all_levels_pro_span_proxy",
                "distribution_type": row["distribution_type"],
                "low": row["low"],
                "mode": row["mode"],
                "high": row["high"],
                "unit": row["unit"],
                "currency": "",
                "reference_year": "2012-2016 draft cohorts observed through 2026",
                "player_count": row["player_count"],
                "mean": row["mean"],
                "median": row["median"],
                "p90": row["p90"],
                "observed_min": row["observed_min"],
                "observed_max": row["observed_max"],
                "cohort_start": row["cohort_start"],
                "cohort_end": row["cohort_end"],
                "match_coverage_share": row["match_coverage_share"],
                "right_censored_share": row["right_censored_share"],
                "source_table": str(MILB_DURATION_PLAYER_FILE),
                "validation_report": str(MILB_DURATION_VALIDITY_FILE),
                "derivation_note": row["derivation_note"],
            }
            _record(rows, f"milb_duration_{row['terminal_state'].lower()}", attrs, source_meta)
    else:
        durations = {
            "SIGNED_MILB_ONLY": (1, 3, 6),
            "SIGNED_MLB_CUP": (1, 3, 5),
            "SIGNED_MLB_1_TO_3": (1, 2, 4),
            "SIGNED_MLB_3PLUS": (1, 3, 5),
            "SIGNED_MLB_SUPERSTAR": (0.5, 2, 4),
        }
        for state, (low, mode_, high) in durations.items():
            _record(rows, f"milb_duration_{state.lower()}", {"input_kind": "duration_by_terminal_state", "terminal_state": state, "level": "all_levels_scenario", "distribution_type": "triangular", "low": low, "mode": mode_, "high": high, "unit": "years", "currency": "", "reference_year": ""}, meta("Model plan MiLB duration scenario", PLAN_FILE, "2026", "Tier 4", "Low-medium", "assumption", True, "MiLB career duration by terminal state is not yet empirical."))
    return pd.DataFrame(rows)


def mlb_salary_distribution_inputs(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    path = _raw_path(project_root, "raw/manual_extracts/mlb_salary_anchors_ap_2026.csv")
    mean_salary = AP_SALARY_ANCHORS["mean"]
    median_salary = AP_SALARY_ANCHORS["median"]
    min_salary = AP_SALARY_ANCHORS["min"]
    top50 = AP_SALARY_ANCHORS["top_50_salary_share"]
    if path.exists():
        raw = pd.read_csv(path)
        vals = dict(zip(raw["metric"], raw["value"]))
        mean_salary = vals.get("opening_day_average_salary", mean_salary)
        median_salary = vals.get("median_salary", 1.4) * 1000000
        top50 = vals.get("top_50_salary_share", "")

    def attrs(metric: str, dist: str, value: object = "", mean: object = "", median: object = "", min_: object = "", max_: object = "", p90: object = "", p95: object = "", p99: object = "", threshold: object = "", count: object = "", share: object = "", total: object = "", anchor: object = "", tolerance: object = "", passed: object = "") -> dict:
        return {"metric": metric, "distribution_type": dist, "value": value, "mean": mean, "median": median, "min": min_, "max": max_, "p90": p90, "p95": p95, "p99": p99, "threshold_usd": threshold, "player_count": count, "share": share, "total_salary_usd": total, "calibration_anchor_value": anchor, "calibration_tolerance_pct": tolerance, "calibration_passed": passed, "currency": "USD", "reference_year": "2026"}

    acquired = acquire_player_salary_extract(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    if acquired:
        _, salary_df = acquired
        summary = summarize_salary_distribution(salary_df)
        first = salary_df.iloc[0]
        source_meta = meta(first["source_name"], first["source_url_or_file"], str(first["source_year"]), first["quality_tier"], first["confidence_label"], first["input_type"], False, first["limitation_note"])
        checks = calibration_passes(summary)
        all_checks = all(checks.values())
        _record(rows, "mlb_salary_current_player_level_salary_table", attrs("current_player_level_salary_table", "empirical_player_level_table", value=summary["player_count"], count=summary["player_count"], passed=all_checks), source_meta)
        _record(rows, "mlb_salary_annual_salary_distribution_player_level", attrs("annual_salary_distribution_player_level", "empirical_distribution", mean=summary["mean"], median=summary["median"], min_=summary["min"], max_=summary["max"], p90=summary["p90"], p95=summary["p95"], p99=summary["p99"], count=summary["player_count"], total=summary["total_salary_usd"], anchor=mean_salary, tolerance=0.10, passed=checks["mean"] and checks["median"]), source_meta)
        _record(rows, "mlb_salary_top_50_salary_share_player_level", attrs("top_50_salary_share_player_level", "empirical_threshold_share", value=summary["top_50_salary_share"], count=50, share=summary["top_50_salary_share"] / 100, total=summary["total_salary_usd"], anchor=top50, passed=True), source_meta)
        for label, threshold in [("1m", 1000000), ("10m", 10000000), ("20m", 20000000), ("30m", 30000000)]:
            metric = f"players_earning_{label}_plus_player_level"
            key = f"players_earning_{label}_plus"
            _record(rows, f"mlb_salary_{metric}", attrs(metric, "empirical_threshold_count", value=summary[key], threshold=threshold, count=summary[key], share=summary[f"{key}_share"], anchor=AP_SALARY_ANCHORS[key], tolerance=0.15 if label == "10m" else 0.20 if label == "30m" else "", passed=checks.get(key, True)), source_meta)

    anchor_dist = "calibration_anchor" if acquired else "calibrated_empirical_proxy"
    anchors = [
        ("annual_salary_distribution_proxy", anchor_dist, "", mean_salary, median_salary, min_salary, "", "", "", "AP summary anchor for current MLB annual salary mean, median, and minimum."),
        ("top_50_salary_share", "calibration_anchor", top50, "", "", "", "", "", "", "AP top-50 salary concentration anchor."),
        ("players_earning_1m_plus", "calibration_anchor", AP_SALARY_ANCHORS["players_earning_1m_plus"], "", "", "", 1000000, AP_SALARY_ANCHORS["players_earning_1m_plus"], "", "AP threshold count anchor."),
        ("players_earning_10m_plus", "calibration_anchor", AP_SALARY_ANCHORS["players_earning_10m_plus"], "", "", "", 10000000, AP_SALARY_ANCHORS["players_earning_10m_plus"], "", "AP threshold count anchor."),
        ("players_earning_20m_plus", "calibration_anchor", AP_SALARY_ANCHORS["players_earning_20m_plus"], "", "", "", 20000000, AP_SALARY_ANCHORS["players_earning_20m_plus"], "", "AP threshold count anchor."),
        ("players_earning_30m_plus", "calibration_anchor", AP_SALARY_ANCHORS["players_earning_30m_plus"], "", "", "", 30000000, AP_SALARY_ANCHORS["players_earning_30m_plus"], "", "AP threshold count anchor."),
    ]
    for metric, dist, value, mean, median, min_, threshold, count, share, note in anchors:
        _record(rows, f"mlb_salary_{metric}", attrs(metric, dist, value=value, mean=mean, median=median, min_=min_, threshold=threshold, count=count, share=share), meta("AP/Washington Post 2026 MLB salary anchors", AP_SALARY_URL, "2026", "Tier 2", "High", "proxy", False, note))
    if not acquired:
        note = "Current player-level salary table not acquired; AP summary anchors remain a proxy until a valid public player-level extract is added."
        _record(rows, "mlb_salary_current_player_level_salary_table", attrs("current_player_level_salary_table", "missing_player_level_dataset"), meta("Lahman salary table schema note", LAHMAN_URL, "2026", "Tier 5", "Low", "missing", True, note))
    return pd.DataFrame(rows)


def career_length_distribution(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    params, _ = career_length_parameters(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    _record(rows, "career_length_signed_milb_only", {"terminal_state": "SIGNED_MILB_ONLY", "distribution_type": "fixed", "low": 0, "mode": 0, "high": 0, "unit": "MLB seasons", "player_count": "", "mean": "", "median": "", "p90": "", "observed_min": 0, "observed_max": 0, "cohort_start": "", "cohort_end": "", "censoring_share": "", "source_table": "", "derivation_note": "No MLB career length for MiLB-only terminal state."}, meta("Terminal-state definition", PLAN_FILE, "2026", "Tier 1", "High", "derived", False, "MiLB-only state has zero MLB seasons by definition."))
    if not params.empty:
        source_meta = meta("SABR Lahman Baseball Database 1871-2025 Appearances table", SABR_LAHMAN_URL, "2025 release", "Tier 2", "Medium-high", "derived", False, "Derived from modern mature MLB debut cohorts, 1985-2005, using player appearance seasons. Cup-of-coffee uses game-equivalent seasons from career games / 162.")
        for _, row in params.iterrows():
            attrs = {col: row[col] for col in params.columns}
            _record(rows, f"career_length_{row['terminal_state'].lower()}", attrs, source_meta)
    else:
        values = {
            "SIGNED_MLB_CUP": (0.1, 0.5, 1),
            "SIGNED_MLB_1_TO_3": (1, 2, 3),
            "SIGNED_MLB_3PLUS": (3, 6, 8),
            "SIGNED_MLB_SUPERSTAR": (10, 15, 20),
        }
        for state, (low, mode_, high) in values.items():
            _record(rows, f"career_length_{state.lower()}", {"terminal_state": state, "distribution_type": "triangular", "low": low, "mode": mode_, "high": high, "unit": "MLB season equivalents", "player_count": "", "mean": "", "median": "", "p90": "", "observed_min": "", "observed_max": "", "cohort_start": "", "cohort_end": "", "censoring_share": "", "source_table": "", "derivation_note": "Fallback scenario used because Lahman career-length source files are not present."}, meta("Model plan career-length scenario", PLAN_FILE, "2026", "Tier 4", "Low-medium", "assumption", True, "Career length needs empirical upgrade; run the acquisition build in the project root to fetch SABR/Lahman appearances data."))
    return pd.DataFrame(rows)


def superstar_tail_inputs(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    _record(rows, "superstar_career_earnings_threshold", {"metric": "career_earnings_threshold", "distribution_type": "fixed", "low": 100000000, "mode": 100000000, "high": 100000000, "currency": "USD", "reference_year": "2026", "player_count": "", "mean": "", "median": "", "p90": "", "p95": "", "p99": "", "observed_min": "", "observed_max": "", "count_100m_plus": "", "count_250m_plus": "", "count_500m_plus": "", "source_table": "", "validation_report": "", "derivation_note": "Explicit superstar threshold scenario from requirements."}, meta("Data Acquisition Plan - Pro Baseball Upside Model", PLAN_FILE, "2026", "Tier 4", "Low-medium", "assumption", False, "Threshold is an explicit model definition, not an empirical cutoff."))
    summary, _ = top_tail_summary(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    if summary:
        attrs = {
            "metric": "superstar_career_earnings_distribution",
            "distribution_type": "empirical_top100_p10_median_p90",
            "low": summary["low"],
            "mode": summary["mode"],
            "high": summary["high"],
            "currency": "USD",
            "reference_year": "2026",
            "player_count": summary["player_count"],
            "mean": summary["mean"],
            "median": summary["median"],
            "p90": summary["p90"],
            "p95": summary["p95"],
            "p99": summary["p99"],
            "observed_min": summary["observed_min"],
            "observed_max": summary["observed_max"],
            "count_100m_plus": summary["count_100m_plus"],
            "count_250m_plus": summary["count_250m_plus"],
            "count_500m_plus": summary["count_500m_plus"],
            "source_table": str(SPOTRAC_CAREER_EARNINGS_FILE),
            "validation_report": str(CAREER_EARNINGS_VALIDITY_FILE),
            "derivation_note": "P10/median/P90 from public Spotrac top-100 MLB career earnings ranking; values are nominal and top-100 only.",
        }
        _record(rows, "superstar_career_earnings_distribution", attrs, meta("Spotrac MLB career earnings ranking", SPOTRAC_CAREER_EARNINGS_URL, "2026", "Tier 2", "Medium-high", "derived", False, "Top-100 career earnings tail. This improves the superstar payoff but does not identify every player between $100M and the top-100 floor."))
    else:
        _record(rows, "superstar_career_earnings_distribution", {"metric": "superstar_career_earnings_distribution", "distribution_type": "triangular", "low": 100000000, "mode": 250000000, "high": 600000000, "currency": "USD", "reference_year": "2026", "player_count": "", "mean": "", "median": "", "p90": "", "p95": "", "p99": "", "observed_min": "", "observed_max": "", "count_100m_plus": "", "count_250m_plus": "", "count_500m_plus": "", "source_table": "", "validation_report": "", "derivation_note": "Fallback scenario used because top-tail career earnings extract is unavailable."}, meta("Model plan superstar-tail scenario with AP salary anchors", PLAN_FILE, "2026", "Tier 4", "Low-medium", "assumption", True, "Scenario top-tail payoff distribution; replace with public career earnings data when acquired."))
    return pd.DataFrame(rows)


def nil_scenario_inputs() -> pd.DataFrame:
    return nil_scenario_inputs_from_anchors(Path.cwd())


def _nil_anchor_values(project_root: Path) -> dict[str, float]:
    path = project_root / "data" / "manual" / "nil_baseball_specific_anchors.csv"
    if not path.exists():
        return {}
    raw = pd.read_csv(path)
    values = {}
    for _, row in raw.iterrows():
        try:
            values[row["anchor_id"]] = float(row["value"])
        except (TypeError, ValueError):
            continue
    return values


def nil_scenario_inputs_from_anchors(project_root: Path) -> pd.DataFrame:
    rows: list[dict] = []
    anchors = _nil_anchor_values(project_root)
    central_p = anchors.get("DERIVED_NIL_BASEBALL_EST_EARNING_PROBABILITY_NCAA_PARTICIPANT", 0.05)
    median_deal = anchors.get("NCAA_NIL_BASEBALL_MEDIAN_DISCLOSURE_VALUE_2025_JAN_JUL", 500)
    avg_deal = anchors.get("NCAA_NIL_BASEBALL_AVG_DISCLOSURE_VALUE_2025_JAN_JUL", 3000)
    median_earnings = anchors.get("NCAA_NIL_BASEBALL_MEDIAN_TOTAL_ATHLETE_EARNINGS_2025_JAN_JUL", 500)
    avg_earnings = anchors.get("NCAA_NIL_BASEBALL_AVG_TOTAL_ATHLETE_EARNINGS_2025_JAN_JUL", 3000)
    top25_earnings = anchors.get("OPENDORSE_NIL_AT_3_BASEBALL_TOP25_EXPECTED_ANNUAL_EARNINGS", 25000)
    scenarios = [
        ("off", False, 0, 0, 0, 0, 0, 0, 0),
        ("low", True, max(0.01, central_p / 3), median_deal, median_earnings, avg_deal, 1, 1, 2),
        ("central", True, central_p, median_earnings, avg_earnings, top25_earnings, 1, 2, 4),
        ("high", True, min(0.20, central_p * 2), avg_deal, top25_earnings, max(100000, top25_earnings * 2), 1, 3, 4),
    ]
    for scenario, enabled, p_nil, a_low, a_mode, a_high, y_low, y_mode, y_high in scenarios:
        source = "NCAA NIL Assist baseball-filtered dashboard; Opendorse NIL at 3 top-end baseball anchor" if scenario != "off" and anchors else "College Sports Commission / NIL Go aggregate NIL proxy"
        url = f"{NCAA_NIL_ASSIST_URL} | {OPENDORSE_NIL_AT_3_URL}" if scenario != "off" and anchors else NIL_URL
        note = "Baseball-specific public aggregate proxy. NCAA dashboard was filtered to Baseball for Jan. 1-Jul. 31, 2025; p_nil_deal is derived from aggregate deal value divided by average total athlete earnings and NCAA participant count. NIL remains optional and sensitivity-tested."
        if scenario == "off":
            note = "NIL disabled scenario for core baseball-only pathway."
        elif not anchors:
            note = "All-sport Division I proxy; not baseball-specific. NIL is optional and sensitivity-tested."
        _record(rows, f"nil_{scenario}", {"scenario": scenario, "enabled": enabled, "p_nil_deal": p_nil, "amount_low": a_low, "amount_mode": a_mode, "amount_high": a_high, "years_low": y_low, "years_mode": y_mode, "years_high": y_high, "currency": "USD", "reference_year": "2025"}, meta(source, url, "2025", "Tier 3" if scenario != "off" else "Tier 3", "Medium" if scenario != "off" and anchors else "Low-medium", "assumption_proxy" if scenario != "off" else "proxy", scenario != "off", note))
    return pd.DataFrame(rows)


def static_register(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: list[dict] = []
    for name, df in datasets.items():
        needs = int(df["needs_upgrade"].astype(bool).sum()) if "needs_upgrade" in df else 0
        _record(rows, f"quality_{name.removesuffix('.csv')}", {"dataset_name": name, "record_count": len(df), "status": "ready_with_limitations" if needs else "ready"}, meta("Data Acquisition Plan - Pro Baseball Upside Model", PLAN_FILE, "2026", "Tier 3" if needs else "Tier 2", "Medium", "derived", needs > 0, f"{needs} rows need empirical upgrade."))
    return pd.DataFrame(rows)


def model_card_inputs() -> pd.DataFrame:
    rows: list[dict] = []
    items = [
        ("scope", "target_population", "Target population is players on U.S. high school baseball teams, not U.S. citizens or U.S.-born players.", "Use U.S. high-school team participant denominator."),
        ("warning", "cohort_mismatch", "The model mixes annual participation counts, draft-year counts, and career payoff outcomes.", "Disclose as cohort-style approximation."),
        ("warning", "nil", "NIL data use baseball-specific aggregate proxies, not player-level baseball contracts.", "Keep NIL optional with off, low, central, and high cases."),
        ("upgrade", "signing_bonus", "Signing bonus distribution uses actual Spotrac signed-player bonuses by pick bucket when the repo-local PDF parse is available.", "Use empirical p10/median/p90 rows and validate against signed/unsigned counts."),
        ("upgrade", "milb_duration", "MiLB duration uses Chadwick Register professional playing spans matched to modern draft cohorts when available.", "Use empirical p10/median/p90 rows; disclose that the proxy is calendar-year based and not level-by-level MiLB service time."),
        ("upgrade", "milb_level_progression", "MiLB level progression now uses the acquired MLB Stats API cache for game-weighted level-season proxy rows.", "Use only as a level-season proxy after validation; keep Chadwick calendar-year duration active until model impact is reviewed."),
        ("upgrade", "mlb_salary", "MLB salary distribution uses the AP player-level salary extract when available and keeps AP summary anchors as calibration rows.", "Validate mean, median, threshold counts, and top-50 concentration against AP anchors."),
        ("upgrade", "salary_escalation", "Future MLB salary escalation now has a lean input built from CBA/CBT growth anchors, AP current salary growth, and Lahman historical salary/payroll context.", "Use as a nominal annual escalation sensitivity for future MLB payoff amounts; do not treat revenue context as a core model driver."),
        ("upgrade", "career_length", "MLB career length uses SABR/Lahman appearance-season data from mature modern debut cohorts when available.", "Use empirical p10/median/p90 rows; disclose that appearance seasons are not exact service time."),
        ("validation", "retrosheet_role_validation", "Retrosheet biofile/allplayers data can validate MLB-side career games and role splits for mature modern draft cohorts.", "Use as validation/enrichment for pitcher, catcher, infield, outfield, DH/pinch role, and two-way evidence; do not treat it as draft signing, MiLB, service-time, salary, or NIL evidence."),
        ("upgrade", "superstar_tail", "Superstar payoff uses Spotrac top-100 MLB career earnings when available, with Baseball-Reference as a cross-check.", "Use empirical top-tail p10/median/p90 rows; disclose that the table is top-100 only."),
        ("validation", "modern_draft_outcomes", "Modern 2012-2018 draft identity records are matched to SABR/Lahman MLB appearances for all-drafted outcome validation.", "Use as audit/sensitivity context; production signed-player outcomes come from the signed-conditioned modern validation table after the signed-status gate passes."),
        ("validation", "historical_signed_status_gate", "Historical/current 2012-2025 signed/unsigned status now has a public-first acquisition table, modern signing-rate table, and signed-conditioned validation table.", "Use modern signed-cohort all-source outcomes and 2021-2025 signing rates as production inputs after coverage and branch-sum gates pass; retain SABR/Karcher as prior/sensitivity output."),
        ("validation", "nil_actuals_gate", "Player-level NIL actuals are allowed only from licensed, FOIA-released, or explicitly public de-identified records.", "Keep public aggregate NIL as optional sensitivity proxy unless a valid actual-contract source is acquired."),
        ("validation", "draft_2025_bio_status_gate", "2025 draftee bio/current-status fields can be enriched from TBC or MLB Stats API sources.", "Treat every 2025 career-status field as current status only; keep too_recent_for_outcome_tracking for terminal outcomes."),
        ("blocker", "historical_bonus_data", "The 2025 signing-bonus distribution is populated from Spotrac, but historical multi-year bonus distributions are not acquired.", "Use 2025 actual-bonus rows for the current model and disclose that year-to-year draft bonus variation is not modeled."),
        ("stop_go", "minimum_submission", "Proceed only when every branch has a numeric probability and weak inputs are flagged.", "Validation enforces branch sums and metadata."),
    ]
    for section, item_id, statement, treatment in items:
        _record(rows, f"model_card_{item_id}", {"card_section": section, "item_id": item_id, "statement": statement, "model_treatment": treatment}, meta("Data Acquisition Plan - Pro Baseball Upside Model", PLAN_FILE, "2026", "Tier 3", "Medium", "derived", False, "Model-card text derived from requirements document."))
    return pd.DataFrame(rows)


def build_all(project_root: Path | None = None, output_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    project_root = project_root or Path.cwd()
    ensure_manual_sources(project_root)
    ensure_manual_upgrade_templates(project_root)
    anchors = load_anchors(project_root)
    values = anchor_values(anchors)
    output_dir = output_dir or project_root / "outputs" / "model_ready"
    output_dir.mkdir(parents=True, exist_ok=True)
    draft_2025 = draft_pick_level_2025(project_root)
    historical_signing = historical_draft_signing_status(project_root, allow_network=project_root.resolve() == Path.cwd().resolve())
    direct_hs_rates = direct_hs_draft_rate_inputs(project_root, values)
    datasets = {
        "draft_pick_level_2025.csv": draft_2025,
        "transition_probabilities.csv": transition_probabilities(values, direct_hs_rates),
        "direct_hs_draft_rate_inputs.csv": direct_hs_rates,
        "draft_source_distribution.csv": draft_source_distribution(values),
        "signing_probability_by_source_round.csv": signing_probability_by_source_round(project_root),
        "signing_probability_sabr_karcher_prior.csv": signing_probability_sabr_karcher_prior(project_root),
        "signing_bonus_distribution.csv": signing_bonus_distribution(project_root),
        "drafted_to_mlb_probability.csv": drafted_to_mlb_probability(project_root),
        "drafted_to_mlb_probability_sabr_karcher_prior.csv": drafted_to_mlb_probability_sabr_karcher_prior(project_root),
        "drafted_to_mlb_probability_modern_vs_karcher.csv": drafted_to_mlb_probability_modern_vs_karcher(project_root),
        "drafted_to_mlb_modern_validation.csv": drafted_to_mlb_modern_validation(project_root),
        "historical_draft_signing_status_2012_2025.csv": historical_signing,
        "signing_probability_modern_by_source_round.csv": signing_probability_modern_by_source_round(project_root, historical_signing),
        "drafted_to_mlb_signed_modern_validation.csv": drafted_to_mlb_signed_modern_validation(project_root, historical_signing),
        "retrosheet_mlb_career_role_validation_2012_2016.csv": retrosheet_mlb_career_role_validation(project_root, allow_network=False),
        "milb_payoff_inputs.csv": milb_payoff_inputs(project_root),
        "milb_level_progression_2012_2016.csv": milb_level_progression(project_root, allow_network=project_root.resolve() == Path.cwd().resolve()),
        "mlb_salary_distribution_inputs.csv": mlb_salary_distribution_inputs(project_root),
        "salary_escalation_inputs.csv": salary_escalation_inputs(project_root),
        "career_length_distribution.csv": career_length_distribution(project_root),
        "superstar_tail_inputs.csv": superstar_tail_inputs(project_root),
        "nil_scenario_inputs.csv": nil_scenario_inputs_from_anchors(project_root),
        "nil_baseball_player_level_research_register.csv": nil_baseball_player_level_research_register(project_root),
        "draft_pick_bio_status_2025.csv": residual_draft_pick_bio_status_2025(project_root, draft_2025),
    }
    datasets["data_quality_register.csv"] = static_register(datasets)
    datasets["model_card_inputs.csv"] = model_card_inputs()
    for filename, df in datasets.items():
        df.to_csv(output_dir / filename, index=False)
    write_workbook(datasets, output_dir / "model_ready_inputs.xlsx")
    validate_outputs(output_dir, project_root)
    return datasets


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-all", action="store_true", help="Build and validate all model-ready outputs.")
    parser.add_argument("--validate", action="store_true", help="Validate existing outputs without rebuilding.")
    parser.add_argument("--import-spotrac-pdf", type=Path, help="Copy a Spotrac draft PDF into the repo and parse manual upgrade CSVs.")
    parser.add_argument("--acquire-draft-signing-status", action="store_true", help="Acquire public 2012-2025 draft signed-status cache.")
    parser.add_argument("--source", choices=["all", "bref"], default="all", help="Public source path for draft signed-status acquisition.")
    parser.add_argument("--start-year", type=int, default=2012, help="First draft year for signed-status acquisition.")
    parser.add_argument("--end-year", type=int, default=2025, help="Last draft year for signed-status acquisition.")
    parser.add_argument("--max-pages", type=int, help="Optional page cap for paced acquisition smoke runs.")
    parser.add_argument("--force", action="store_true", help="Ignore cached source artifacts and refetch.")
    parser.add_argument("--acquire-bref-draft-signing", action="store_true", help="Alias for --acquire-draft-signing-status --source bref.")
    parser.add_argument("--bref-max-round", type=int, help="Optional override maximum draft round for every requested BRef year.")
    parser.add_argument("--bref-sleep-seconds", type=float, default=8.0, help="Delay between Baseball-Reference requests.")
    parser.add_argument("--bref-jitter-seconds", type=float, default=2.0, help="Additional random delay between Baseball-Reference requests.")
    parser.add_argument("--acquire-mlb-stats-api-milb", action="store_true", help="Opt-in MLB Stats API MiLB level progression cache for matched MLBAM IDs.")
    parser.add_argument("--acquire-mlb-stats-api-draft-window", action="store_true", help="Opt-in MLB Stats API draft cache for the modern direct-HS numerator window.")
    parser.add_argument("--mlb-stats-api-draft-start-year", type=int, default=2021, help="First year for MLB Stats API draft-window acquisition.")
    parser.add_argument("--mlb-stats-api-draft-end-year", type=int, default=2025, help="Last year for MLB Stats API draft-window acquisition.")
    parser.add_argument("--acquire-tbc-public-draft-signing-gaps", action="store_true", help="Fetch public TBC draft-round pages for BRef rows with unknown signed status.")
    parser.add_argument("--mlb-stats-api-max-players", type=int, help="Optional player cap for MLB Stats API acquisition smoke runs.")
    parser.add_argument("--mlb-stats-api-start-index", type=int, default=0, help="Zero-based player index for resumable MLB Stats API MiLB acquisition chunks.")
    parser.add_argument("--mlb-stats-api-sleep-seconds", type=float, default=0.25, help="Delay between MLB Stats API requests.")
    parser.add_argument("--mlb-stats-api-retries", type=int, default=3, help="Retry count for MLB Stats API MiLB requests.")
    parser.add_argument("--mlb-stats-api-timeout-seconds", type=float, default=30, help="Timeout for MLB Stats API MiLB requests.")
    parser.add_argument("--mlb-stats-api-backoff-seconds", type=float, default=1.0, help="Initial exponential backoff delay for MLB Stats API MiLB retries.")
    parser.add_argument("--mlb-stats-api-workers", type=int, default=1, help="Conservative parallel worker count for MLB Stats API MiLB acquisition.")
    parser.add_argument("--acquire-retrosheet", action="store_true", help="Opt-in Retrosheet ZIP acquisition for MLB bio/role validation.")
    parser.add_argument("--acquire-salary-escalation", action="store_true", help="Opt-in acquisition for historical salary/payroll and CBA salary escalation inputs.")
    args = parser.parse_args()
    if args.import_spotrac_pdf:
        paths = import_spotrac_pdf(args.import_spotrac_pdf, Path.cwd())
        for label, path in paths.items():
            print(f"{label}: {path}")
    elif args.acquire_bref_draft_signing or args.acquire_draft_signing_status:
        years = range(args.start_year, args.end_year + 1)
        df = acquire_baseball_reference_draft_signing_status(
            Path.cwd(),
            years=years,
            max_round=args.bref_max_round,
            sleep_seconds=args.bref_sleep_seconds,
            jitter_seconds=args.bref_jitter_seconds,
            force=args.force,
            max_pages=args.max_pages,
        )
        print(f"Cached {len(df)} Baseball-Reference draft signing rows")
    elif args.acquire_mlb_stats_api_milb:
        df = acquire_mlb_stats_api_milb_progression(
            Path.cwd(),
            max_players=args.mlb_stats_api_max_players,
            sleep_seconds=args.mlb_stats_api_sleep_seconds,
            start_index=args.mlb_stats_api_start_index,
            force=args.force,
            retries=args.mlb_stats_api_retries,
            timeout_seconds=args.mlb_stats_api_timeout_seconds,
            backoff_seconds=args.mlb_stats_api_backoff_seconds,
            workers=args.mlb_stats_api_workers,
        )
        print(f"Cached {len(df)} MLB Stats API MiLB progression rows")
    elif args.acquire_mlb_stats_api_draft_window:
        years = range(args.mlb_stats_api_draft_start_year, args.mlb_stats_api_draft_end_year + 1)
        df = acquire_mlb_stats_api_draft_window(Path.cwd(), years=years, force=args.force, sleep_seconds=args.mlb_stats_api_sleep_seconds)
        print(f"Cached {len(df)} MLB Stats API draft rows")
    elif args.acquire_tbc_public_draft_signing_gaps:
        df = acquire_tbc_public_unknown_draft_signing_status(Path.cwd(), force=args.force)
        print(f"Cached {len(df)} TBC public draft signing gap rows")
    elif args.acquire_retrosheet:
        inventory = acquire_retrosheet_sources(Path.cwd(), force=args.force)
        role = retrosheet_mlb_career_role_validation(Path.cwd(), allow_network=False)
        print(f"Cached Retrosheet ZIP inventory rows: {len(inventory)}")
        print(f"Built Retrosheet MLB role validation rows: {len(role)}")
    elif args.acquire_salary_escalation:
        outputs = acquire_salary_escalation_sources(Path.cwd(), force=args.force)
        print(f"Cached Lahman salary rows: {len(outputs['salaries'])}")
        print(f"Built team payroll rows: {len(outputs['payroll'])}")
        print(f"Built salary distribution rows: {len(outputs['distribution'])}")
    elif args.build_all:
        build_all()
        print("Built and validated outputs/model_ready")
    elif args.validate:
        validate_outputs(Path("outputs/model_ready"), Path.cwd())
        print("Validated outputs/model_ready")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
