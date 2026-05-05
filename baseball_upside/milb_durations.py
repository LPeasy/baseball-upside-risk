"""MiLB duration proxy from Chadwick Register professional playing spans."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd
import requests

from .modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE, build_modern_draft_outcomes

CHADWICK_REGISTER_URL = "https://github.com/chadwickbureau/register"
CHADWICK_REGISTER_RAW = "https://raw.githubusercontent.com/chadwickbureau/register/master/data/people-{suffix}.csv"
CHADWICK_REGISTER_DIR = Path("data/raw/source_artifacts/chadwick_register_people")
MILB_DURATION_PLAYER_FILE = Path("data/raw/manual_extracts/chadwick_register_milb_duration_2012_2016.csv")
MILB_DURATION_VALIDITY_FILE = Path("data/raw/manual_extracts/chadwick_register_milb_duration_validity_report.csv")
REGISTER_SUFFIXES = tuple("0123456789abcdef")
OBSERVATION_YEAR = 2026


def _norm(value: object) -> str:
    text = str(value or "").replace("\xa0", " ")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", text)


def acquire_chadwick_register(project_root: Path, allow_network: bool = True) -> bool:
    out_dir = project_root / CHADWICK_REGISTER_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = list(out_dir.glob("people-*.csv"))
    if len(existing) >= len(REGISTER_SUFFIXES):
        return True
    if existing and not allow_network:
        return True
    if not allow_network:
        return False
    for suffix in REGISTER_SUFFIXES:
        path = out_dir / f"people-{suffix}.csv"
        if path.exists():
            continue
        response = requests.get(CHADWICK_REGISTER_RAW.format(suffix=suffix), headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        response.raise_for_status()
        path.write_text(response.text, encoding="utf-8")
    return True


def _load_register(project_root: Path) -> pd.DataFrame:
    files = sorted((project_root / CHADWICK_REGISTER_DIR).glob("people-*.csv"))
    if not files:
        return pd.DataFrame()
    cols = ["key_person", "key_bbref", "name_first", "name_last", "birth_year", "pro_played_first", "pro_played_last", "mlb_played_first", "mlb_played_last"]
    frames = [pd.read_csv(path, usecols=cols, low_memory=False) for path in files]
    register = pd.concat(frames, ignore_index=True)
    register["name_key"] = (register["name_first"].fillna("") + " " + register["name_last"].fillna("")).map(_norm)
    for col in ["birth_year", "pro_played_first", "pro_played_last", "mlb_played_first", "mlb_played_last"]:
        register[col] = pd.to_numeric(register[col], errors="coerce")
    register = register[register["pro_played_first"].notna() & register["pro_played_last"].notna()].copy()
    return register


def _load_outcomes(project_root: Path, allow_network: bool) -> pd.DataFrame:
    path = project_root / MODERN_DRAFT_OUTCOMES_FILE
    if path.exists():
        return pd.read_csv(path)
    return build_modern_draft_outcomes(project_root, allow_network=allow_network)


def build_milb_duration_proxy(project_root: Path, allow_network: bool = True) -> pd.DataFrame:
    if not acquire_chadwick_register(project_root, allow_network=allow_network):
        return pd.DataFrame()
    outcomes = _load_outcomes(project_root, allow_network=allow_network)
    register = _load_register(project_root)
    if outcomes.empty or register.empty:
        return pd.DataFrame()

    cohort = outcomes[outcomes["model_validation_cohort"].astype(str).str.lower().isin(["true", "1"])].copy()
    cohort["name_key"] = cohort["player_name"].map(_norm)
    register_by_name = register[["key_person", "key_bbref", "name_key", "birth_year", "pro_played_first", "pro_played_last", "mlb_played_first", "mlb_played_last"]].copy()
    rows = []
    for _, row in cohort.iterrows():
        match = None
        status = "no_register_match"
        lahman_id = str(row.get("lahman_player_id", "") or "").strip()
        if lahman_id:
            bbref = register_by_name[register_by_name["key_bbref"] == lahman_id]
            if len(bbref) == 1:
                match = bbref.iloc[0]
                status = "bbref_id_match"
            elif len(bbref) > 1:
                status = "ambiguous_bbref_id_match"
        if match is None and not status.startswith("ambiguous"):
            candidates = register_by_name[register_by_name["name_key"] == row["name_key"]].copy()
            candidates = candidates[(candidates["pro_played_first"] <= row["draft_year"] + 2) & (candidates["pro_played_last"] >= row["draft_year"])]
            if len(candidates) == 1:
                match = candidates.iloc[0]
                status = "unique_name_pro_span_match"
            elif len(candidates) > 1:
                status = "ambiguous_name_pro_span_match"

        attrs = row.to_dict()
        attrs.update(
            {
                "register_key_person": "",
                "register_birth_year": "",
                "pro_played_first": "",
                "pro_played_last": "",
                "mlb_played_first": "",
                "mlb_played_last": "",
                "pro_calendar_years": "",
                "milb_duration_years_proxy": "",
                "right_censored_pro_span": "",
                "register_match_status": status,
                "duration_basis": "unmatched",
            }
        )
        if match is not None:
            pro_start = float(match["pro_played_first"])
            pro_end = float(match["pro_played_last"])
            pro_years = pro_end - pro_start + 1
            mlb_start = match["mlb_played_first"]
            mlb_end = match["mlb_played_last"]
            if pd.notna(mlb_start):
                milb_years = max(float(mlb_start) - pro_start, 0) + (max(pro_end - float(mlb_end), 0) if pd.notna(mlb_end) else 0)
                basis = "pre_mlb_plus_post_mlb_calendar_years"
            else:
                milb_years = pro_years
                basis = "professional_calendar_years_no_mlb_appearance"
            attrs.update(
                {
                    "register_key_person": match["key_person"],
                    "register_birth_year": match["birth_year"],
                    "pro_played_first": pro_start,
                    "pro_played_last": pro_end,
                    "mlb_played_first": mlb_start if pd.notna(mlb_start) else "",
                    "mlb_played_last": mlb_end if pd.notna(mlb_end) else "",
                    "pro_calendar_years": pro_years,
                    "milb_duration_years_proxy": max(milb_years, 0),
                    "right_censored_pro_span": pro_end >= OBSERVATION_YEAR,
                    "duration_basis": basis,
                }
            )
        rows.append(attrs)

    out = pd.DataFrame(rows)
    out_path = project_root / MILB_DURATION_PLAYER_FILE
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    write_milb_duration_validity_report(project_root, out)
    return out


def milb_duration_parameters(project_root: Path, allow_network: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    path = project_root / MILB_DURATION_PLAYER_FILE
    durations = pd.read_csv(path) if path.exists() else build_milb_duration_proxy(project_root, allow_network=allow_network)
    if durations.empty:
        return pd.DataFrame(), pd.DataFrame()
    matched = durations[pd.to_numeric(durations["milb_duration_years_proxy"], errors="coerce").notna()].copy()
    if matched.empty:
        return pd.DataFrame(), pd.DataFrame()
    matched["milb_duration_years_proxy"] = pd.to_numeric(matched["milb_duration_years_proxy"], errors="coerce")
    match_coverage_share = len(matched) / len(durations)
    rows = []
    for terminal_state, group in matched.groupby("terminal_state_as_of_2025"):
        values = group["milb_duration_years_proxy"]
        rows.append(
            {
                "terminal_state": terminal_state,
                "distribution_type": "empirical_p10_median_p90",
                "low": values.quantile(0.10),
                "mode": values.median(),
                "high": values.quantile(0.90),
                "unit": "MiLB/pro calendar years proxy",
                "player_count": len(group),
                "mean": values.mean(),
                "median": values.median(),
                "p90": values.quantile(0.90),
                "observed_min": values.min(),
                "observed_max": values.max(),
                "cohort_start": int(group["draft_year"].min()),
                "cohort_end": int(group["draft_year"].max()),
                "match_coverage_share": match_coverage_share,
                "right_censored_share": group["right_censored_pro_span"].astype(str).str.lower().isin(["true", "1"]).mean(),
                "source_table": str(MILB_DURATION_PLAYER_FILE),
                "validation_report": str(MILB_DURATION_VALIDITY_FILE),
                "derivation_note": "Chadwick Register professional span less MLB calendar span for MLB players; full professional span for no-MLB players.",
            }
        )
    validity = write_milb_duration_validity_report(project_root, durations)
    return pd.DataFrame(rows), validity


def write_milb_duration_validity_report(project_root: Path, durations: pd.DataFrame) -> pd.DataFrame:
    model_count = len(durations)
    matched = durations[pd.to_numeric(durations["milb_duration_years_proxy"], errors="coerce").notna()].copy()
    matched["milb_duration_years_proxy"] = pd.to_numeric(matched["milb_duration_years_proxy"], errors="coerce")
    ambiguous_share = durations["register_match_status"].astype(str).str.contains("ambiguous").mean() if model_count else 1
    matched_share = len(matched) / model_count if model_count else 0
    counts = matched["terminal_state_as_of_2025"].value_counts()
    milb_only = matched[matched["terminal_state_as_of_2025"] == "SIGNED_MILB_ONLY"]
    medians = matched.groupby("terminal_state_as_of_2025")["milb_duration_years_proxy"].median().to_dict()
    rows = [
        ("model_cohort_rows_2012_2016_rounds_1_20", model_count, "pass" if model_count >= 3000 else "review", "Modern draft validation cohort used for MiLB duration proxy."),
        ("register_match_coverage_share", matched_share, "pass" if matched_share >= 0.80 else "review", "Share of model cohort with a unique Chadwick Register professional-span match."),
        ("ambiguous_register_match_share", ambiguous_share, "pass" if ambiguous_share <= 0.05 else "review", "Ambiguous name/pro-span matches are excluded from the duration distribution."),
        ("milb_only_duration_player_count", int(counts.get("SIGNED_MILB_ONLY", 0)), "pass" if counts.get("SIGNED_MILB_ONLY", 0) >= 1000 else "review", "MiLB-only terminal state has the largest sample and drives the non-MLB payoff."),
        ("minimum_terminal_state_player_count", int(counts.min()) if not counts.empty else 0, "pass" if not counts.empty and counts.min() >= 30 else "review", "All terminal-state duration buckets should have enough matched players for p10/median/p90 parameters."),
        ("milb_only_right_censoring_share", milb_only["right_censored_pro_span"].astype(str).str.lower().isin(["true", "1"]).mean() if not milb_only.empty else 1, "pass" if not milb_only.empty and milb_only["right_censored_pro_span"].astype(str).str.lower().isin(["true", "1"]).mean() <= 0.05 else "review", "MiLB-only careers should mostly be complete for 2012-2016 draftees."),
        ("superstar_promotes_faster_than_regular", medians.get("SIGNED_MLB_SUPERSTAR", 99) <= medians.get("SIGNED_MLB_3PLUS", -1), "pass" if medians.get("SIGNED_MLB_SUPERSTAR", 99) <= medians.get("SIGNED_MLB_3PLUS", -1) else "review", "Top-tail MLB players should generally spend fewer calendar years in the minors than regular MLB players."),
    ]
    report = pd.DataFrame(rows, columns=["validity_check", "value", "status", "note"])
    path = project_root / MILB_DURATION_VALIDITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(path, index=False)
    return report
