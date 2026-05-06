"""Validation for model-ready output tables."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .schemas import (
    EXPECTED_OUTPUTS,
    INPUT_TYPES,
    OUTPUT_SCHEMAS,
    PROBABILITY_COLUMNS,
    QUALITY_TIERS,
    REQUIRED_METADATA,
    TERMINAL_STATES,
    required_columns,
)
from .sources import anchor_values, load_anchors
from .sources import MANUAL_UPGRADE_TEMPLATES, ensure_manual_upgrade_templates
from .career_lengths import CAREER_LENGTH_PLAYER_FILE, CAREER_LENGTH_VALIDITY_FILE
from .career_earnings import BREF_CAREER_SALARY_FILE, CAREER_EARNINGS_VALIDITY_FILE, SPOTRAC_CAREER_EARNINGS_FILE, validate_top100
from .direct_hs_draft import DIRECT_HS_DRAFT_BASELINE_YEAR, DIRECT_HS_DRAFT_DENOMINATOR_GAP, MLB_STATS_API_DRAFT_SOURCE_FILE
from .mlb_salaries import AP_SALARY_ANCHORS, find_player_salary_extract, validate_player_salary_extract
from .salary_escalation import (
    CBT_THRESHOLD_BY_YEAR,
    CBT_THRESHOLDS_FILE,
    LAHMAN_SALARIES_FILE,
    MINIMUM_SALARY_BY_YEAR,
    MINIMUM_SALARY_FILE,
    SALARY_DISTRIBUTION_FILE,
    TEAM_PAYROLL_FILE,
    VALIDITY_FILE as SALARY_ESCALATION_VALIDITY_FILE,
)
from .modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE, MODERN_DRAFT_VALIDITY_FILE
from .milb_durations import MILB_DURATION_PLAYER_FILE, MILB_DURATION_VALIDITY_FILE
from .retrosheet import (
    RETROSHEET_ALLPLAYERS_FILE,
    RETROSHEET_BIOFILE_FILE,
    RETROSHEET_ROLE_VALIDATION_FILE,
    RETROSHEET_ROLE_VALIDITY_FILE,
    RETROSHEET_ZIP_INVENTORY_FILE,
)
from .residual_research import (
    DRAFT_PICK_BIO_STATUS_FILE,
    HISTORICAL_DRAFT_SIGNING_STATUS_FILE,
    HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE,
    KNOWN_MILB_LEVELS,
    MILB_LEVEL_PROGRESSION_FILE,
    MILB_LEVEL_PROGRESSION_VALIDITY_FILE,
    NIL_RESEARCH_REGISTER_FILE,
)


class ValidationError(ValueError):
    pass


MODEL_ROUND_BUCKETS = {str(i) for i in range(1, 11)} | {"11_to_15", "16_to_20"}
MODERN_SIGNED_PROBABILITY_BASIS = "modern_signed_2012_2016_public_signed_status_lahman"


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"source_year": "string", "reference_year": "string"})


def _key_int(value: object) -> int | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return None


def _truthy(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def validate_manual_sources(project_root: Path) -> None:
    anchors = load_anchors(project_root)
    missing = [c for c in ["anchor_id", "value", *REQUIRED_METADATA] if c not in anchors.columns]
    if missing:
        raise ValidationError(f"manual source anchors missing columns: {missing}")
    _validate_metadata(anchors, "data/manual/source_anchors.csv")
    values = anchor_values(anchors)
    expected = {
        "HS_BASEBALL_PARTICIPANTS_2024_25": 472598,
        "NCAA_BASEBALL_PARTICIPANTS_2024_25": 41580,
        "HS_TO_NCAA_BASEBALL_RATE": 0.088,
        "NCAA_DRAFT_ELIGIBLE_BASEBALL_2025": 9240,
        "MLB_DRAFT_PICKS_2025": 615,
        "NCAA_DRAFTEES_2025": 452,
        "NCAA_TO_MAJOR_PRO_DRAFT_RATE": 0.049,
        "TBC_TOTAL_PICKS_2025": 615,
        "TBC_HIGH_SCHOOL_PLAYERS_2025": 123,
        "TBC_COLLEGE_PLAYERS_2025": 491,
        "TBC_SIGNED_2025": 576,
        "TBC_UNSIGNED_2025": 39,
    }
    for key, expected_value in expected.items():
        if abs(values[key] - expected_value) > 1e-9:
            raise ValidationError(f"anchor {key} expected {expected_value}, got {values[key]}")
    validate_manual_upgrade_templates(project_root)


def validate_manual_upgrade_templates(project_root: Path) -> None:
    ensure_manual_upgrade_templates(project_root)
    for filename, columns in MANUAL_UPGRADE_TEMPLATES.items():
        path = project_root / "data" / "manual" / filename
        df = pd.read_csv(path, dtype="string").dropna(how="all")
        missing = [c for c in columns if c not in df.columns]
        if missing:
            raise ValidationError(f"{path} missing manual template columns: {missing}")
        if df.empty:
            continue
        for col in ["draft_year", "overall_pick", "player_name", "draft_team", "school_or_team"]:
            df[col] = df[col].fillna("").astype("string").str.strip()
        df["_draft_year_key"] = df["draft_year"].map(_key_int)
        df["_overall_pick_key"] = df["overall_pick"].map(_key_int)
        has_pick = df["_overall_pick_key"].notna()
        dup_primary = df.loc[has_pick].duplicated(["_draft_year_key", "_overall_pick_key"], keep=False)
        if dup_primary.any():
            keys = df.loc[has_pick & dup_primary, ["draft_year", "overall_pick"]].drop_duplicates().to_dict("records")
            raise ValidationError(f"Duplicate primary keys in {path}: {keys}")
        secondary = df.apply(lambda r: "|".join([str(r["player_name"]).lower(), str(r["draft_team"]).lower(), str(r["school_or_team"]).lower()]), axis=1)
        has_secondary = secondary.str.replace("|", "", regex=False).str.strip() != ""
        dup_secondary = df.loc[~has_pick & has_secondary].assign(_secondary=secondary[~has_pick & has_secondary]).duplicated(["draft_year", "_secondary"], keep=False)
        if dup_secondary.any():
            raise ValidationError(f"Duplicate secondary reconciliation keys in {path}")
        for col in ["source_name", "source_url_or_file", "source_year", "confidence_label"]:
            if df[col].isna().any() or (df[col].astype(str).str.strip() == "").any():
                raise ValidationError(f"{path} has manual rows without {col}")


def _validate_metadata(df: pd.DataFrame, filename: str) -> None:
    missing = [c for c in REQUIRED_METADATA if c not in df.columns]
    if missing:
        raise ValidationError(f"{filename} missing metadata columns: {missing}")
    for col in ["source_name", "source_url_or_file", "source_year", "quality_tier", "confidence_label", "input_type"]:
        if df[col].isna().any() or (df[col].astype(str).str.len() == 0).any():
            raise ValidationError(f"{filename} has empty {col}")
    bad_tiers = set(df["quality_tier"]) - QUALITY_TIERS
    if bad_tiers:
        raise ValidationError(f"{filename} has invalid quality_tier values: {bad_tiers}")
    bad_types = set(df["input_type"]) - INPUT_TYPES
    if bad_types:
        raise ValidationError(f"{filename} has invalid input_type values: {bad_types}")


def _validate_probabilities(df: pd.DataFrame, filename: str) -> None:
    for col in PROBABILITY_COLUMNS.get(filename, []):
        bad = df[col].isna() | (df[col] < -1e-12) | (df[col] > 1 + 1e-12)
        if bad.any():
            raise ValidationError(f"{filename} has invalid probabilities in {col}")


def _validate_money(df: pd.DataFrame, filename: str) -> None:
    if "currency" not in df.columns:
        return
    money_rows = df["currency"].fillna("") == "USD"
    if money_rows.any() and "reference_year" in df.columns:
        if df.loc[money_rows, "reference_year"].isna().any():
            raise ValidationError(f"{filename} has USD rows without reference_year")
    for col in ["value", "low", "mode", "high", "mean", "median", "min", "max", "p90", "p95", "p99", "observed_min", "observed_max", "threshold_usd", "amount_low", "amount_mode", "amount_high", "total_salary_usd"]:
        if col in df.columns:
            numeric = pd.to_numeric(df.loc[money_rows, col], errors="coerce").dropna()
            if (numeric < 0).any():
                raise ValidationError(f"{filename} has negative monetary values in {col}")


def _validate_draft_pick_blanks(df: pd.DataFrame) -> None:
    important = {
        "signed_flag": ("signed_flag_source", "signed_flag_confidence", "signed_flag:"),
        "slot_value": ("slot_value_source", "slot_value_confidence", "slot_value:"),
        "signing_bonus": ("signing_bonus_source", "signing_bonus_confidence", "signing_bonus:"),
        "birth_date": ("bio_source", "bio_confidence", "bio:"),
        "hometown": ("bio_source", "bio_confidence", "bio:"),
        "highest_level_reached": ("career_status_source", "career_status_confidence", "career_status:"),
        "mlb_appearance_flag": ("career_status_source", "career_status_confidence", "career_status:"),
    }
    for field, (source_col, confidence_col, reason_prefix) in important.items():
        blank = df[field].isna() | (df[field].astype(str).str.strip() == "")
        reason_text = df["missing_data_reason"].astype(str)
        has_reason = reason_text.str.contains(reason_prefix, regex=False)
        not_applicable = reason_text.str.contains(f"{reason_prefix}not_applicable", regex=False)
        needs_upgrade = df["needs_upgrade"].astype(str).str.lower().isin(["true", "1"])
        undocumented = blank & (~has_reason | (~not_applicable & ~needs_upgrade))
        if undocumented.any():
            picks = df.loc[undocumented, "overall_pick"].head(5).tolist()
            raise ValidationError(f"draft_pick_level_2025.csv has undocumented blanks in {field}; example picks: {picks}")
        populated = ~blank
        missing_source = populated & ((df[source_col].isna() | (df[source_col].astype(str).str.strip() == "")) | (df[confidence_col].isna() | (df[confidence_col].astype(str).str.strip() == "")))
        if missing_source.any():
            picks = df.loc[missing_source, "overall_pick"].head(5).tolist()
            raise ValidationError(f"draft_pick_level_2025.csv has {field} values without {source_col}/{confidence_col}; example picks: {picks}")
    signed = df["signed_flag"].dropna().astype(str).str.strip()
    signed = signed[signed != ""]
    allowed = {"true", "false", "yes", "no", "signed", "unsigned", "1", "0"}
    bad = signed[~signed.str.lower().isin(allowed)]
    if not bad.empty:
        raise ValidationError("signed_flag must contain pick-level statuses only, not aggregate rates")


def _validate_no_download_paths(datasets: dict[str, pd.DataFrame]) -> None:
    for filename, df in datasets.items():
        text = df.astype(str).to_csv(index=False)
        if "\\Downloads\\" in text or "/Downloads/" in text:
            raise ValidationError(f"{filename} contains a Downloads path; use repo-local source artifacts instead")


def _within(value: float, anchor: float, pct: float) -> bool:
    return abs(value - anchor) <= anchor * pct


def _validate_mlb_salary_distribution(df: pd.DataFrame, project_root: Path) -> None:
    extract = find_player_salary_extract(project_root)
    if extract:
        _, raw = extract
        validate_player_salary_extract(raw)
    player = df[df["metric"] == "annual_salary_distribution_player_level"]
    if player.empty:
        return
    row = player.iloc[0]
    if float(row["player_count"]) < 900:
        raise ValidationError("mlb_salary_distribution_inputs.csv player-level row has fewer than 900 players")
    if not _within(float(row["mean"]), AP_SALARY_ANCHORS["mean"], 0.10):
        raise ValidationError("MLB player-level mean salary is outside AP anchor tolerance")
    if not _within(float(row["median"]), AP_SALARY_ANCHORS["median"], 0.10):
        raise ValidationError("MLB player-level median salary is outside AP anchor tolerance")
    checks = [
        ("players_earning_10m_plus_player_level", "players_earning_10m_plus", 0.15),
        ("players_earning_30m_plus_player_level", "players_earning_30m_plus", 0.20),
    ]
    for metric, anchor_key, tolerance in checks:
        metric_rows = df[df["metric"] == metric]
        if metric_rows.empty:
            raise ValidationError(f"mlb_salary_distribution_inputs.csv missing {metric}")
        count = float(metric_rows.iloc[0]["player_count"])
        if not _within(count, AP_SALARY_ANCHORS[anchor_key], tolerance):
            raise ValidationError(f"{metric} count is outside AP anchor tolerance")


def _validate_salary_escalation_inputs(df: pd.DataFrame, project_root: Path) -> None:
    if "metric" not in df.columns:
        return
    for col in ["low", "mode", "high"]:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if numeric.isna().any() or (numeric < 0).any() or (numeric >= 0.12).any():
            raise ValidationError(f"salary_escalation_inputs.csv has invalid {col}; rates must be in [0, 12%)")
    ordered = pd.to_numeric(df["low"], errors="coerce") <= pd.to_numeric(df["mode"], errors="coerce")
    ordered &= pd.to_numeric(df["mode"], errors="coerce") <= pd.to_numeric(df["high"], errors="coerce")
    if not ordered.all():
        raise ValidationError("salary_escalation_inputs.csv has low/mode/high ordering violation")
    revenue_rows = df["metric"].astype(str).str.contains("revenue", case=False, na=False)
    core_types = df["input_type"].astype(str).isin(["empirical", "derived", "derived_proxy"])
    if (revenue_rows & core_types).any():
        raise ValidationError("salary_escalation_inputs.csv must not use revenue rows as core model inputs")

    projection = df[df["metric"] == "salary_escalation_projection_v1"]
    if projection.empty:
        raise ValidationError("salary_escalation_inputs.csv missing salary_escalation_projection_v1")
    if projection.iloc[0]["input_type"] != "derived":
        return

    for rel in [LAHMAN_SALARIES_FILE, TEAM_PAYROLL_FILE, SALARY_DISTRIBUTION_FILE, MINIMUM_SALARY_FILE, CBT_THRESHOLDS_FILE, SALARY_ESCALATION_VALIDITY_FILE]:
        if not (project_root / rel).exists():
            raise ValidationError(f"salary_escalation_inputs.csv derived row is present but {rel} is missing")

    salaries = pd.read_csv(project_root / LAHMAN_SALARIES_FILE)
    salary_years = pd.to_numeric(salaries["yearID"], errors="coerce").dropna().astype(int)
    if salary_years.min() != 1985 or salary_years.max() != 2016:
        raise ValidationError("Lahman salary extract must cover 1985-2016")

    extract = find_player_salary_extract(project_root)
    if not extract:
        raise ValidationError("salary_escalation_inputs.csv derived row requires current AP player-level salary extract")
    _, raw = extract
    validate_player_salary_extract(raw)
    if len(raw) < 900:
        raise ValidationError("Current AP salary extract has fewer than 900 rows")

    minimum = pd.read_csv(project_root / MINIMUM_SALARY_FILE)
    min_years = pd.to_numeric(minimum["year"], errors="coerce").dropna().astype(int)
    if min_years.min() > 1990 or min_years.max() < 2026:
        raise ValidationError("minimum salary extract must cover at least 1990-2026")
    observed_min = dict(zip(pd.to_numeric(minimum["year"], errors="coerce").astype(int), pd.to_numeric(minimum["minimum_salary_usd"], errors="coerce").astype(int)))
    for year in [2022, 2023, 2024, 2025, 2026]:
        if observed_min.get(year) != MINIMUM_SALARY_BY_YEAR[year]:
            raise ValidationError(f"minimum salary {year} does not match CBA anchor")

    cbt = pd.read_csv(project_root / CBT_THRESHOLDS_FILE)
    cbt_years = pd.to_numeric(cbt["year"], errors="coerce").dropna().astype(int)
    if cbt_years.min() > 2003 or cbt_years.max() < 2026:
        raise ValidationError("CBT threshold extract must cover at least 2003-2026")
    observed_cbt = dict(zip(pd.to_numeric(cbt["year"], errors="coerce").astype(int), pd.to_numeric(cbt["base_cbt_threshold_usd"], errors="coerce").astype(int)))
    for year in [2022, 2023, 2024, 2025, 2026]:
        if observed_cbt.get(year) != CBT_THRESHOLD_BY_YEAR[year]:
            raise ValidationError(f"CBT threshold {year} does not match CBA anchor")

    validity = pd.read_csv(project_root / SALARY_ESCALATION_VALIDITY_FILE)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("salary escalation validity report contains failed checks")


def _validate_signing_bonus_distribution(df: pd.DataFrame, project_root: Path) -> None:
    for col in ["low", "mode", "high"]:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if numeric.isna().any() or (numeric < 0).any():
            raise ValidationError(f"signing_bonus_distribution.csv has invalid {col}")
    ordered = (pd.to_numeric(df["low"], errors="coerce") <= pd.to_numeric(df["mode"], errors="coerce")) & (pd.to_numeric(df["mode"], errors="coerce") <= pd.to_numeric(df["high"], errors="coerce"))
    if not ordered.all():
        raise ValidationError("signing_bonus_distribution.csv has low/mode/high ordering violation")
    actual = df[df["bonus_basis"] == "actual_bonus"]
    if actual.empty:
        return
    for col in ["actual_bonus_count", "signed_count", "bonus_coverage_share"]:
        if col not in actual.columns:
            raise ValidationError(f"signing_bonus_distribution.csv actual-bonus rows missing {col}")
    if (pd.to_numeric(actual["actual_bonus_count"], errors="coerce") < 3).any():
        raise ValidationError("signing_bonus_distribution.csv has underpowered actual-bonus bucket")
    coverage = pd.to_numeric(actual["bonus_coverage_share"], errors="coerce")
    if coverage.isna().any() or (coverage < 0.95).any() or (coverage > 1.05).any():
        raise ValidationError("signing_bonus_distribution.csv actual bonuses do not reconcile to signed counts")

    status_path = project_root / "data" / "manual" / "draft_pick_signing_status_2025.csv"
    bonus_path = project_root / "data" / "manual" / "signing_bonuses_2025.csv"
    if status_path.exists() and bonus_path.exists():
        statuses = pd.read_csv(status_path)
        bonuses = pd.read_csv(bonus_path)
        if len(statuses) >= 600:
            signed = statuses["signed_flag"].astype(str).str.lower().eq("signed").sum()
            unsigned = statuses["signed_flag"].astype(str).str.lower().eq("unsigned").sum()
            actual_count = pd.to_numeric(actual["actual_bonus_count"], errors="coerce").sum()
            if len(statuses) != 615 or signed != 576 or unsigned != 39:
                raise ValidationError("Spotrac signing-status file no longer reconciles to 615 picks / 576 signed / 39 unsigned")
            if int(actual_count) != int(signed) or len(bonuses) != int(signed):
                raise ValidationError("Spotrac signing-bonus rows do not reconcile to signed-player count")


def _validate_milb_payoff_inputs(df: pd.DataFrame, project_root: Path) -> None:
    duration = df[df["input_kind"] == "duration_by_terminal_state"]
    if duration.empty:
        raise ValidationError("milb_payoff_inputs.csv missing duration rows")
    for col in ["low", "mode", "high"]:
        numeric = pd.to_numeric(duration[col], errors="coerce")
        if numeric.isna().any() or (numeric < 0).any():
            raise ValidationError(f"milb_payoff_inputs.csv has invalid duration {col}")
    ordered = (pd.to_numeric(duration["low"], errors="coerce") <= pd.to_numeric(duration["mode"], errors="coerce")) & (pd.to_numeric(duration["mode"], errors="coerce") <= pd.to_numeric(duration["high"], errors="coerce"))
    if not ordered.all():
        raise ValidationError("milb_payoff_inputs.csv has duration low/mode/high ordering violation")
    empirical = duration[duration["source_name"].astype(str).str.contains("Chadwick Register", case=False, na=False)]
    if empirical.empty:
        return
    for col in ["player_count", "match_coverage_share", "right_censored_share"]:
        if col not in empirical.columns:
            raise ValidationError(f"milb_payoff_inputs.csv Chadwick rows missing {col}")
    if (pd.to_numeric(empirical["player_count"], errors="coerce") < 30).any():
        raise ValidationError("Chadwick MiLB duration rows have insufficient player_count")
    if pd.to_numeric(empirical["match_coverage_share"], errors="coerce").max() < 0.80:
        raise ValidationError("Chadwick MiLB duration match coverage is too low")
    player_file = project_root / MILB_DURATION_PLAYER_FILE
    validity_file = project_root / MILB_DURATION_VALIDITY_FILE
    if not player_file.exists() or not validity_file.exists():
        raise ValidationError("Chadwick MiLB duration output is present but raw extract or validity report is missing")
    validity = pd.read_csv(validity_file)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("MiLB duration validity report contains failed checks")


def _validate_career_lengths(df: pd.DataFrame, project_root: Path) -> None:
    if "terminal_state" not in df:
        return
    missing_states = TERMINAL_STATES - set(df["terminal_state"])
    if missing_states:
        raise ValidationError(f"career_length_distribution.csv missing terminal states: {missing_states}")
    for col in ["low", "mode", "high"]:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if numeric.isna().any() or (numeric < 0).any():
            raise ValidationError(f"career_length_distribution.csv has invalid {col}")
    ordered = (pd.to_numeric(df["low"], errors="coerce") <= pd.to_numeric(df["mode"], errors="coerce")) & (pd.to_numeric(df["mode"], errors="coerce") <= pd.to_numeric(df["high"], errors="coerce"))
    if not ordered.all():
        raise ValidationError("career_length_distribution.csv has low/mode/high ordering violation")
    empirical = df[df["source_name"].astype(str).str.contains("Lahman", case=False, na=False)]
    if not empirical.empty:
        if (pd.to_numeric(empirical["player_count"], errors="coerce") < 100).any():
            raise ValidationError("Lahman career-length rows have insufficient player_count")
        player_file = project_root / CAREER_LENGTH_PLAYER_FILE
        validity_file = project_root / CAREER_LENGTH_VALIDITY_FILE
        if not player_file.exists() or not validity_file.exists():
            raise ValidationError("Lahman career-length output is present but raw extract or validity report is missing")
        validity = pd.read_csv(validity_file)
        failed = validity[~validity["status"].isin(["pass", "review"])]
        if not failed.empty:
            raise ValidationError("career length validity report contains failed checks")


def _validate_superstar_tail(df: pd.DataFrame, project_root: Path) -> None:
    if "metric" not in df.columns:
        return
    dist = df[df["metric"] == "superstar_career_earnings_distribution"]
    if dist.empty:
        raise ValidationError("superstar_tail_inputs.csv missing superstar_career_earnings_distribution")
    row = dist.iloc[0]
    if not (float(row["low"]) <= float(row["mode"]) <= float(row["high"])):
        raise ValidationError("superstar tail low/mode/high ordering violation")
    if row["distribution_type"] == "empirical_top100_p10_median_p90":
        spotrac = project_root / SPOTRAC_CAREER_EARNINGS_FILE
        bref = project_root / BREF_CAREER_SALARY_FILE
        validity_file = project_root / CAREER_EARNINGS_VALIDITY_FILE
        if not spotrac.exists() or not bref.exists() or not validity_file.exists():
            raise ValidationError("superstar tail empirical row present but raw extracts or validity report are missing")
        validate_top100(pd.read_csv(spotrac), "career_earnings_usd", "Spotrac")
        validate_top100(pd.read_csv(bref), "career_salary_usd", "Baseball-Reference")
        validity = pd.read_csv(validity_file)
        failed = validity[validity["status"] == "fail"]
        if not failed.empty:
            raise ValidationError("career earnings top-tail validity report contains failed checks")
        if float(row["player_count"]) != 100:
            raise ValidationError("superstar tail empirical row should use 100 Spotrac top-tail players")
        if float(row["observed_min"]) < 100_000_000:
            raise ValidationError("superstar tail empirical top-100 floor fell below the $100M threshold")


def _validate_modern_draft_validation(df: pd.DataFrame, project_root: Path) -> None:
    if df.empty or set(df["source_type"]) == {"missing"}:
        return
    terminal_cols = ["p_signed_milb_only", "p_signed_mlb_cup", "p_signed_mlb_1_to_3", "p_signed_mlb_3plus", "p_signed_mlb_superstar"]
    sums = df[terminal_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1)
    if (sums - 1.0).abs().gt(1e-9).any():
        raise ValidationError("drafted_to_mlb_modern_validation.csv terminal probabilities do not sum to 1")
    counts = pd.to_numeric(df["drafted_count"], errors="coerce")
    underpowered = ((df["source_type"] == "all_drafted") & counts.lt(50)) | ((df["source_type"] != "all_drafted") & counts.lt(5))
    if underpowered.any():
        raise ValidationError("drafted_to_mlb_modern_validation.csv has underpowered draft buckets")
    outcomes_path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    validity_path = project_root / MODERN_DRAFT_VALIDITY_FILE
    if not outcomes_path.exists() or not validity_path.exists():
        raise ValidationError("modern draft validation output is present but raw extract or validity report is missing")
    outcomes = pd.read_csv(outcomes_path)
    if len(outcomes) < 8000:
        raise ValidationError("modern draft outcome extract has too few rows")
    validity = pd.read_csv(validity_path)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("modern draft outcome validity report contains failed checks")


def _validate_historical_draft_signing_status(df: pd.DataFrame, project_root: Path) -> None:
    populated_keys = df[pd.to_numeric(df["overall_pick"], errors="coerce").notna()].copy()
    if not populated_keys.empty:
        dupes = populated_keys.duplicated(["draft_year", "overall_pick"], keep=False)
        if dupes.any():
            keys = populated_keys.loc[dupes, ["draft_year", "overall_pick"]].head(5).to_dict("records")
            raise ValidationError(f"historical_draft_signing_status_2012_2025.csv has duplicate primary keys: {keys}")
    signed = df["signed_flag"].dropna().astype(str).str.strip()
    signed = signed[signed != ""]
    bad = signed[~signed.str.lower().isin({"signed", "unsigned"})]
    if not bad.empty:
        raise ValidationError("historical_draft_signing_status_2012_2025.csv signed_flag must be Signed, Unsigned, or blank")
    conflicts = df["source_conflict_flag"].astype(str).str.lower().isin(["true", "1"]) if "source_conflict_flag" in df else pd.Series(False, index=df.index)
    missing_notes = conflicts & (df["source_conflict_note"].fillna("").astype(str).str.strip() == "")
    if missing_notes.any():
        raise ValidationError("historical_draft_signing_status_2012_2025.csv has conflict flags without source_conflict_note")
    status_path = project_root / HISTORICAL_DRAFT_SIGNING_STATUS_FILE
    validity_path = project_root / HISTORICAL_DRAFT_SIGNING_VALIDITY_FILE
    if signed.empty:
        return
    if not status_path.exists() or not validity_path.exists():
        raise ValidationError("historical signed-status rows are present but raw extract or validity report is missing")
    validity = pd.read_csv(validity_path)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("historical signed-status validity report contains failed checks")


def _validate_signing_probability_modern(df: pd.DataFrame) -> None:
    usable = df[df["source_type"].astype(str) != "missing"].copy()
    if usable.empty:
        return
    sums = pd.to_numeric(usable["p_signed"], errors="coerce") + pd.to_numeric(usable["p_unsigned"], errors="coerce")
    if sums.sub(1.0).abs().gt(1e-9).any():
        raise ValidationError("signing_probability_modern_by_source_round.csv has p_signed + p_unsigned violation")
    coverage = pd.to_numeric(usable["coverage_share"], errors="coerce")
    if coverage.isna().any() or (coverage < -1e-12).any() or (coverage > 1 + 1e-12).any():
        raise ValidationError("signing_probability_modern_by_source_round.csv has invalid coverage_share")


def _validate_drafted_to_mlb_signed_modern(df: pd.DataFrame) -> None:
    usable = df[df["source_type"].astype(str) != "missing"].copy()
    if usable.empty:
        return
    terminal_cols = ["p_signed_milb_only", "p_signed_mlb_cup", "p_signed_mlb_1_to_3", "p_signed_mlb_3plus", "p_signed_mlb_superstar"]
    sums = usable[terminal_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1)
    if sums.sub(1.0).abs().gt(1e-9).any():
        raise ValidationError("drafted_to_mlb_signed_modern_validation.csv terminal probabilities do not sum to 1")


def _historical_signed_gate_passed(project_root: Path) -> bool:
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
    return set(rows["validity_check"]) == required and rows["status"].astype(str).str.lower().eq("pass").all()


def _validate_production_drafted_to_mlb_probability(df: pd.DataFrame, project_root: Path) -> None:
    if not _historical_signed_gate_passed(project_root):
        return
    non_production = df[(df["source_type"].astype(str) != "all_sources") | (df["position_group"].astype(str) != "all")]
    if not non_production.empty:
        raise ValidationError("drafted_to_mlb_probability.csv must not mix source-specific Karcher rows into production after modern gate passes")
    buckets = set(df["round_bucket"].astype(str))
    if buckets != MODEL_ROUND_BUCKETS:
        raise ValidationError(f"drafted_to_mlb_probability.csv modern production buckets mismatch: {sorted(buckets)}")
    bad_basis = df["probability_basis"].astype(str) != MODERN_SIGNED_PROBABILITY_BASIS
    if bad_basis.any():
        raise ValidationError("drafted_to_mlb_probability.csv must use modern signed-cohort probability_basis after gate passes")


def _validate_modern_vs_karcher_comparison(df: pd.DataFrame) -> None:
    usable = df[df["round_bucket"].fillna("").astype(str).str.strip() != ""].copy()
    if usable.empty:
        return
    buckets = set(usable["round_bucket"].astype(str))
    if buckets != MODEL_ROUND_BUCKETS:
        raise ValidationError(f"drafted_to_mlb_probability_modern_vs_karcher.csv bucket mismatch: {sorted(buckets)}")
    for _, row in usable.iterrows():
        if abs((float(row["modern_mlb_pct"]) - float(row["karcher_mlb_pct"])) - float(row["delta_mlb_pct"])) > 1e-9:
            raise ValidationError("drafted_to_mlb_probability_modern_vs_karcher.csv has invalid MLB delta")
        if abs((float(row["modern_3plus_pct"]) - float(row["karcher_3plus_pct"])) - float(row["delta_3plus_pct"])) > 1e-9:
            raise ValidationError("drafted_to_mlb_probability_modern_vs_karcher.csv has invalid 3-plus delta")


def _validate_retrosheet_role_validation(df: pd.DataFrame, project_root: Path) -> None:
    if df["retrosheet_match_status"].astype(str).eq("missing").all():
        return
    source_text = " ".join(
        df[col].fillna("").astype(str).str.cat(sep=" ")
        for col in ["source_url_or_file", "source_table"]
        if col in df
    ).lower()
    if "/gamelogs/" in source_text or "/boxesetc/" in source_text:
        raise ValidationError("retrosheet_mlb_career_role_validation_2012_2016.csv references a disallowed Retrosheet crawl path")
    if not df["limitation_note"].astype(str).str.contains("Retrosheet attribution", regex=False).all():
        raise ValidationError("Retrosheet role validation rows must carry Retrosheet attribution in limitation_note")
    keyed = df[pd.to_numeric(df["overall_pick"], errors="coerce").notna()].copy()
    if not keyed.empty:
        dupes = keyed.duplicated(["draft_year", "overall_pick"], keep=False)
        if dupes.any():
            raise ValidationError("retrosheet_mlb_career_role_validation_2012_2016.csv has duplicate draft_year + overall_pick rows")
    for rel in [RETROSHEET_BIOFILE_FILE, RETROSHEET_ALLPLAYERS_FILE, RETROSHEET_ZIP_INVENTORY_FILE, RETROSHEET_ROLE_VALIDATION_FILE, RETROSHEET_ROLE_VALIDITY_FILE]:
        if not (project_root / rel).exists():
            raise ValidationError(f"Retrosheet role validation output is present but {rel} is missing")
    mlb = df[df["mlb_appearance_flag_lahman"].astype(str).str.lower().isin(["true", "1"])].copy()
    identified = mlb[mlb["lahman_player_id"].fillna("").astype(str).str.strip() != ""]
    if not identified.empty:
        coverage = identified["retrosheet_id"].fillna("").astype(str).str.strip().ne("").mean()
        if coverage < 0.99:
            raise ValidationError("Retrosheet ID coverage for Lahman-identified MLB rows is below 99%")
    matched = df[df["retrosheet_id"].fillna("").astype(str).str.strip() != ""]
    if not matched.empty and matched["dominant_role"].fillna("").astype(str).eq("missing").mean() > 0.01:
        raise ValidationError("Retrosheet matched rows have too many missing dominant_role values")
    validity = pd.read_csv(project_root / RETROSHEET_ROLE_VALIDITY_FILE)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("Retrosheet role validation report contains failed checks")


def _validate_milb_level_progression(df: pd.DataFrame, project_root: Path) -> None:
    if df["acquisition_path"].astype(str).eq("missing").all():
        return
    bad_levels = set(df["level"].dropna().astype(str)) - KNOWN_MILB_LEVELS
    if bad_levels:
        raise ValidationError(f"milb_level_progression_2012_2016.csv has unknown levels: {sorted(bad_levels)}")
    fractions = pd.to_numeric(df["game_weighted_level_fraction"], errors="coerce")
    if fractions.isna().any() or (fractions < -1e-12).any() or (fractions > 1 + 1e-12).any():
        raise ValidationError("milb_level_progression_2012_2016.csv has invalid game-weighted fractions")
    sums = df.assign(_fraction=fractions).groupby(["draft_year", "overall_pick", "season"])["_fraction"].sum()
    if sums.gt(1.000001).any():
        raise ValidationError("milb_level_progression_2012_2016.csv player-season fractions sum above 1")
    if not df["duration_basis"].astype(str).str.contains("proxy", case=False, na=False).all():
        raise ValidationError("milb_level_progression_2012_2016.csv must label rows as a proxy, not exact service time")
    player_file = project_root / MILB_LEVEL_PROGRESSION_FILE
    validity_file = project_root / MILB_LEVEL_PROGRESSION_VALIDITY_FILE
    if not player_file.exists() or not validity_file.exists():
        raise ValidationError("MiLB level progression rows are present but raw extract or validity report is missing")
    validity = pd.read_csv(validity_file)
    failed = validity[validity["status"] == "fail"]
    if not failed.empty:
        raise ValidationError("MiLB level progression validity report contains failed checks")


def _validate_nil_research_register(df: pd.DataFrame, project_root: Path) -> None:
    actual_rows = df[df["amount_level"].astype(str).str.contains("actual_contract", case=False, na=False)]
    if not actual_rows.empty:
        allowed = actual_rows["actual_amount_allowed"].astype(str).str.lower().isin(["true", "1"])
        licensed_or_foia = actual_rows["nil_data_mode"].astype(str).isin(["licensed_actuals", "foia_redacted"])
        acquired = actual_rows["status"].astype(str).eq("acquired")
        if (~(allowed & licensed_or_foia & acquired)).any():
            raise ValidationError("NIL actual contract amounts may only be used from acquired licensed/FOIA/explicit public records")
    proxy_actuals = df[
        df["nil_data_mode"].astype(str).eq("proxy")
        & df["amount_level"].astype(str).str.contains("actual_contract", case=False, na=False)
    ]
    if not proxy_actuals.empty:
        raise ValidationError("NIL proxy rows are mislabeled as actual contracts")
    register_file = project_root / NIL_RESEARCH_REGISTER_FILE
    if not register_file.exists():
        raise ValidationError("NIL research register raw extract is missing")


def _validate_draft_pick_bio_status(df: pd.DataFrame, project_root: Path) -> None:
    keyed = df[pd.to_numeric(df["overall_pick"], errors="coerce").notna()].copy()
    if not keyed.empty:
        dupes = keyed.duplicated(["draft_year", "overall_pick"], keep=False)
        if dupes.any():
            raise ValidationError("draft_pick_bio_status_2025.csv has duplicate draft_year + overall_pick rows")
    if not df["too_recent_for_outcome_tracking"].astype(str).str.lower().isin(["true", "1"]).all():
        raise ValidationError("draft_pick_bio_status_2025.csv must keep too_recent_for_outcome_tracking=true")
    populated = df[["birth_date", "hometown", "highest_level_reached", "mlb_appearance_flag"]].fillna("").astype(str).apply(lambda col: col.str.strip() != "").any(axis=1)
    missing_source = populated & (df["source_table"].fillna("").astype(str).str.strip() == "")
    if missing_source.any():
        raise ValidationError("draft_pick_bio_status_2025.csv has populated bio/status rows without source_table")
    raw_file = project_root / DRAFT_PICK_BIO_STATUS_FILE
    if not raw_file.exists():
        raise ValidationError("2025 draft bio/status raw extract is missing")


def _validate_direct_hs_draft_rate_inputs(df: pd.DataFrame, project_root: Path) -> None:
    values = anchor_values(load_anchors(project_root))
    participant_total = float(values["HS_BASEBALL_PARTICIPANTS_2024_25"])
    denominator = participant_total / 4
    baseline = df[_truthy(df["baseline_year_flag"])]
    if len(baseline) != 1:
        raise ValidationError("direct_hs_draft_rate_inputs.csv must have exactly one baseline year row")
    baseline_row = baseline.iloc[0]
    if int(float(baseline_row["draft_year"])) != DIRECT_HS_DRAFT_BASELINE_YEAR:
        raise ValidationError("direct_hs_draft_rate_inputs.csv baseline row must be 2025")
    if (pd.to_numeric(df["hs_participants_total"], errors="coerce") - participant_total).abs().gt(1e-9).any():
        raise ValidationError("direct_hs_draft_rate_inputs.csv must keep NFHS total participants as denominator source")
    if (pd.to_numeric(df["cohort_denominator"], errors="coerce") - denominator).abs().gt(1e-9).any():
        raise ValidationError("direct_hs_draft_rate_inputs.csv must use HS_BASEBALL_PARTICIPANTS_2024_25 / 4 as the cohort denominator")
    if not df["limitation_note"].astype(str).str.contains(DIRECT_HS_DRAFT_DENOMINATOR_GAP, regex=False).all():
        raise ValidationError("direct_hs_draft_rate_inputs.csv must retain the senior-count denominator upgrade note")

    has_mlb_source = df["source_name"].astype(str).str.contains("MLB Stats API", regex=False).any()
    if not has_mlb_source:
        return
    years = set(pd.to_numeric(df["draft_year"], errors="coerce").dropna().astype(int))
    if years != set(range(2021, 2026)):
        raise ValidationError(f"direct_hs_draft_rate_inputs.csv MLB Stats API rows must cover 2021-2025, got {sorted(years)}")
    source_path = project_root / MLB_STATS_API_DRAFT_SOURCE_FILE
    if not source_path.exists():
        raise ValidationError("MLB Stats API direct-HS source table is missing")
    total = int(float(baseline_row["total_picks"]))
    hs_picks = int(float(baseline_row["hs_picks"]))
    if total != int(values["TBC_TOTAL_PICKS_2025"]):
        raise ValidationError(f"MLB Stats API 2025 total pick count {total} does not match Baseball Cube anchor {int(values['TBC_TOTAL_PICKS_2025'])}")
    if hs_picks != int(values["TBC_HIGH_SCHOOL_PLAYERS_2025"]):
        raise ValidationError(f"MLB Stats API 2025 high-school pick count {hs_picks} does not match Baseball Cube anchor {int(values['TBC_HIGH_SCHOOL_PLAYERS_2025'])}")


def _validate_direct_hs_transition(datasets: dict[str, pd.DataFrame]) -> None:
    direct = datasets["direct_hs_draft_rate_inputs.csv"]
    trans = datasets["transition_probabilities.csv"]
    baseline = direct[_truthy(direct["baseline_year_flag"])].iloc[0]
    expected_rate = float(baseline["direct_hs_draft_rate"])
    rows = trans[trans["node_id"] == "direct_hs_draft"]
    if set(rows["branch_id"]) != {"yes", "no"}:
        raise ValidationError("direct_hs_draft transition must have exactly yes/no branches")
    yes = rows[rows["branch_id"] == "yes"].iloc[0]
    no = rows[rows["branch_id"] == "no"].iloc[0]
    if abs(float(yes["probability"]) - expected_rate) > 1e-12:
        raise ValidationError("direct_hs_draft_yes probability does not match selected direct-HS rate input")
    if abs(float(no["probability"]) - (1 - expected_rate)) > 1e-12:
        raise ValidationError("direct_hs_draft_no probability does not complement selected direct-HS rate input")
    if not _truthy(rows["needs_upgrade"]).all():
        raise ValidationError("direct-HS transition rows must retain needs_upgrade=True")
    if not rows["limitation_note"].astype(str).str.contains(DIRECT_HS_DRAFT_DENOMINATOR_GAP, regex=False).all():
        raise ValidationError("direct-HS transition rows must retain the senior-count denominator upgrade note")
    source_name = str(yes["source_name"])
    if "MLB Stats API" in str(baseline["source_name"]):
        if "MLB Stats API" not in source_name or "NFHS" not in source_name:
            raise ValidationError("direct_hs_draft_yes source_name must name MLB Stats API and NFHS")


def _validate_branch_sums(datasets: dict[str, pd.DataFrame]) -> None:
    trans = datasets["transition_probabilities.csv"]
    for node_id, group in trans.groupby("node_id"):
        total = group["probability"].sum()
        if abs(total - 1.0) > 1e-9:
            raise ValidationError(f"transition node {node_id} sums to {total}")

    draft = datasets["draft_source_distribution.csv"]
    if abs(draft["probability"].sum() - 1.0) > 1e-9:
        raise ValidationError("draft_source_distribution probability does not sum to 1")

    signing = datasets["signing_probability_by_source_round.csv"]
    bad = (signing["p_signed"] + signing["p_unsigned"] - 1.0).abs() > 1e-9
    if bad.any():
        raise ValidationError("signing p_signed + p_unsigned violation")

    signing_prior = datasets["signing_probability_sabr_karcher_prior.csv"]
    prior_bad = (signing_prior["p_signed"] + signing_prior["p_unsigned"] - 1.0).abs() > 1e-9
    if prior_bad.any():
        raise ValidationError("SABR/Karcher signing prior p_signed + p_unsigned violation")

    modern_signing = datasets["signing_probability_modern_by_source_round.csv"]
    modern_usable = modern_signing[modern_signing["source_type"].astype(str) != "missing"]
    if not modern_usable.empty:
        modern_bad = (modern_usable["p_signed"] + modern_usable["p_unsigned"] - 1.0).abs() > 1e-9
        if modern_bad.any():
            raise ValidationError("modern signing p_signed + p_unsigned violation")

    mlb = datasets["drafted_to_mlb_probability.csv"]
    group_cols = ["source_type", "round_bucket"]
    if "position_group" in mlb.columns:
        group_cols = ["source_type", "position_group", "round_bucket"]
    for key, group in mlb.groupby(group_cols):
        total = group["probability"].sum()
        if abs(total - 1.0) > 1e-9:
            raise ValidationError(f"drafted_to_mlb group {key} sums to {total}")

    mlb_prior = datasets["drafted_to_mlb_probability_sabr_karcher_prior.csv"]
    prior_group_cols = ["source_type", "round_bucket"]
    if "position_group" in mlb_prior.columns:
        prior_group_cols = ["source_type", "position_group", "round_bucket"]
    for key, group in mlb_prior.groupby(prior_group_cols):
        total = group["probability"].sum()
        if abs(total - 1.0) > 1e-9:
            raise ValidationError(f"SABR/Karcher drafted_to_mlb prior group {key} sums to {total}")

    signed_modern = datasets["drafted_to_mlb_signed_modern_validation.csv"]
    signed_usable = signed_modern[signed_modern["source_type"].astype(str) != "missing"]
    if not signed_usable.empty:
        terminal_cols = ["p_signed_milb_only", "p_signed_mlb_cup", "p_signed_mlb_1_to_3", "p_signed_mlb_3plus", "p_signed_mlb_superstar"]
        sums = signed_usable[terminal_cols].sum(axis=1)
        if (sums - 1.0).abs().gt(1e-9).any():
            raise ValidationError("signed-conditioned modern terminal probabilities do not sum to 1")


def validate_outputs(output_dir: Path, project_root: Path | None = None) -> None:
    project_root = project_root or Path.cwd()
    validate_manual_sources(project_root)
    datasets: dict[str, pd.DataFrame] = {}
    for filename in EXPECTED_OUTPUTS:
        path = output_dir / filename
        if not path.exists():
            raise ValidationError(f"missing output: {path}")
        df = _read_csv(path)
        required = required_columns(filename)
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValidationError(f"{filename} missing columns: {missing}")
        _validate_metadata(df, filename)
        _validate_probabilities(df, filename)
        _validate_money(df, filename)
        if filename == "direct_hs_draft_rate_inputs.csv":
            _validate_direct_hs_draft_rate_inputs(df, project_root)
        if filename == "draft_pick_level_2025.csv":
            _validate_draft_pick_blanks(df)
        if filename == "mlb_salary_distribution_inputs.csv":
            _validate_mlb_salary_distribution(df, project_root)
        if filename == "salary_escalation_inputs.csv":
            _validate_salary_escalation_inputs(df, project_root)
        if filename == "signing_bonus_distribution.csv":
            _validate_signing_bonus_distribution(df, project_root)
        if filename == "milb_payoff_inputs.csv":
            _validate_milb_payoff_inputs(df, project_root)
        if filename == "career_length_distribution.csv":
            _validate_career_lengths(df, project_root)
        if filename == "superstar_tail_inputs.csv":
            _validate_superstar_tail(df, project_root)
        if filename == "drafted_to_mlb_modern_validation.csv":
            _validate_modern_draft_validation(df, project_root)
        if filename == "drafted_to_mlb_probability.csv":
            _validate_production_drafted_to_mlb_probability(df, project_root)
        if filename == "drafted_to_mlb_probability_modern_vs_karcher.csv":
            _validate_modern_vs_karcher_comparison(df)
        if filename == "historical_draft_signing_status_2012_2025.csv":
            _validate_historical_draft_signing_status(df, project_root)
        if filename == "signing_probability_modern_by_source_round.csv":
            _validate_signing_probability_modern(df)
        if filename == "drafted_to_mlb_signed_modern_validation.csv":
            _validate_drafted_to_mlb_signed_modern(df)
        if filename == "retrosheet_mlb_career_role_validation_2012_2016.csv":
            _validate_retrosheet_role_validation(df, project_root)
        if filename == "milb_level_progression_2012_2016.csv":
            _validate_milb_level_progression(df, project_root)
        if filename == "nil_baseball_player_level_research_register.csv":
            _validate_nil_research_register(df, project_root)
        if filename == "draft_pick_bio_status_2025.csv":
            _validate_draft_pick_bio_status(df, project_root)
        datasets[filename] = df
    _validate_no_download_paths(datasets)
    _validate_branch_sums(datasets)
    _validate_direct_hs_transition(datasets)

    payoff = datasets["milb_payoff_inputs.csv"]
    duration_states = set(payoff.loc[payoff["input_kind"] == "duration_by_terminal_state", "terminal_state"])
    if not TERMINAL_STATES <= duration_states:
        raise ValidationError(f"missing payoff inputs for terminal states: {TERMINAL_STATES - duration_states}")

    nil = datasets["nil_scenario_inputs.csv"]
    off = nil[nil["scenario"] == "off"]
    if off.empty or float(off.iloc[0]["p_nil_deal"]) != 0:
        raise ValidationError("NIL off scenario missing or nonzero")


def main() -> None:
    validate_outputs(Path("outputs/model_ready"), Path.cwd())


if __name__ == "__main__":
    main()
