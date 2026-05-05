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
from .mlb_salaries import AP_SALARY_ANCHORS, find_player_salary_extract, validate_player_salary_extract
from .modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE, MODERN_DRAFT_VALIDITY_FILE
from .milb_durations import MILB_DURATION_PLAYER_FILE, MILB_DURATION_VALIDITY_FILE


class ValidationError(ValueError):
    pass


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"source_year": "string", "reference_year": "string"})


def _key_int(value: object) -> int | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return None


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

    mlb = datasets["drafted_to_mlb_probability.csv"]
    group_cols = ["source_type", "round_bucket"]
    if "position_group" in mlb.columns:
        group_cols = ["source_type", "position_group", "round_bucket"]
    for key, group in mlb.groupby(group_cols):
        total = group["probability"].sum()
        if abs(total - 1.0) > 1e-9:
            raise ValidationError(f"drafted_to_mlb group {key} sums to {total}")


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
        if filename == "draft_pick_level_2025.csv":
            _validate_draft_pick_blanks(df)
        if filename == "mlb_salary_distribution_inputs.csv":
            _validate_mlb_salary_distribution(df, project_root)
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
        datasets[filename] = df
    _validate_no_download_paths(datasets)
    _validate_branch_sums(datasets)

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
