import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE
from baseball_upside.residual_research import (
    BREF_DRAFT_SIGNING_COMBINED_FILE,
    DRAFTED_TO_MLB_SIGNED_MODERN_VALIDATION_FILE,
    MILB_LEVEL_PROGRESSION_FILE,
    NIL_RESEARCH_REGISTER_FILE,
    SIGNING_PROBABILITY_MODERN_FILE,
    TBC_DRAFT_REGISTER_2025_FILES,
    TBC_MILB_STATS_FILES,
    drafted_to_mlb_signed_modern_validation,
    historical_draft_signing_status,
    milb_level_progression,
    nil_baseball_player_level_research_register,
    signing_probability_modern_by_source_round,
)


def _write_minimal_modern_outcomes(root):
    path = root / MODERN_DRAFT_OUTCOMES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "draft_year": 2012,
                "round": "1",
                "round_num": 1,
                "round_bucket": "1",
                "overall_pick": 1,
                "player_name": "Signed Player",
                "draft_team": "TST",
                "source_type": "college_or_other",
                "drafted_from": "Test University",
                "position": "SS",
                "mlb_appearance_flag": True,
                "terminal_state_as_of_2025": "SIGNED_MLB_CUP",
                "model_validation_cohort": True,
            },
            {
                "draft_year": 2012,
                "round": "1",
                "round_num": 1,
                "round_bucket": "1",
                "overall_pick": 2,
                "player_name": "Unsigned Player",
                "draft_team": "TST",
                "source_type": "high_school",
                "drafted_from": "Test High School",
                "position": "RHP",
                "mlb_appearance_flag": False,
                "terminal_state_as_of_2025": "SIGNED_MILB_ONLY",
                "model_validation_cohort": True,
            },
        ]
    ).to_csv(path, index=False)


def test_historical_bref_signing_fallback_normalizes_signed_status(tmp_path):
    _write_minimal_modern_outcomes(tmp_path)
    path = tmp_path / BREF_DRAFT_SIGNING_COMBINED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"Year": 2012, "Rnd": 1, "OvPck": 1, "Tm": "TST", "Signed": "Y", "Bonus": "$1,000", "Name": "Signed Player", "Pos": "SS", "Drafted Out of": "Test University"},
            {"Year": 2012, "Rnd": 1, "OvPck": 2, "Tm": "TST", "Signed": "", "Bonus": "", "Name": "Unsigned Player", "Pos": "RHP", "Drafted Out of": "Test High School"},
            {"Year": 2025, "Rnd": 20, "OvPck": 615, "Tm": "TST", "Signed": "Y", "Bonus": "$25,000", "Name": "Current Player", "Pos": "OF", "Drafted Out of": "Test College"},
        ]
    ).to_csv(path, index=False)

    out = historical_draft_signing_status(tmp_path)

    statuses = dict(zip(out["overall_pick"].astype(int), out["signed_flag"]))
    assert statuses == {1: "Signed", 2: "Unsigned", 615: "Signed"}
    assert out["signing_status_coverage_flag"].astype(bool).all()
    current = out[out["draft_year"].astype(int).eq(2025)].iloc[0]
    assert current["cohort_role"] == "current_20_round_signing_rate"


def test_signed_conditioned_outputs_build_from_historical_status(tmp_path):
    _write_minimal_modern_outcomes(tmp_path)
    path = tmp_path / BREF_DRAFT_SIGNING_COMBINED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"Year": 2012, "Rnd": 1, "OvPck": 1, "Tm": "TST", "Signed": "Y", "Bonus": "$1,000", "Name": "Signed Player", "Pos": "SS", "Drafted Out of": "Test University"},
            {"Year": 2012, "Rnd": 1, "OvPck": 2, "Tm": "TST", "Signed": "", "Bonus": "", "Name": "Unsigned Player", "Pos": "RHP", "Drafted Out of": "Test High School"},
        ]
    ).to_csv(path, index=False)

    status = historical_draft_signing_status(tmp_path)
    signing = signing_probability_modern_by_source_round(tmp_path, status)
    validation = drafted_to_mlb_signed_modern_validation(tmp_path, status)

    assert (tmp_path / SIGNING_PROBABILITY_MODERN_FILE).exists()
    assert (tmp_path / DRAFTED_TO_MLB_SIGNED_MODERN_VALIDATION_FILE).exists()
    assert abs((signing["p_signed"] + signing["p_unsigned"] - 1).max()) < 1e-9
    all_signed = validation[validation["source_type"] == "all_signed"].iloc[0]
    terminal_sum = all_signed[["p_signed_milb_only", "p_signed_mlb_cup", "p_signed_mlb_1_to_3", "p_signed_mlb_3plus", "p_signed_mlb_superstar"]].astype(float).sum()
    assert abs(terminal_sum - 1.0) < 1e-9


def test_tbc_milb_stats_history_builds_level_year_fractions(tmp_path):
    _write_minimal_modern_outcomes(tmp_path)
    path = tmp_path / TBC_MILB_STATS_FILES[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"year": 2013, "name": "Signed Player", "level": "A", "team": "Club A", "league": "League A", "g": 30},
            {"year": 2013, "name": "Signed Player", "level": "AA", "team": "Club AA", "league": "League AA", "g": 70},
        ]
    ).to_csv(path, index=False)

    out = milb_level_progression(tmp_path)

    assert (tmp_path / MILB_LEVEL_PROGRESSION_FILE).exists()
    assert set(out["level"]) == {"Single-A", "Double-A"}
    assert abs(out["game_weighted_level_fraction"].astype(float).sum() - 1.0) < 1e-9
    assert out["duration_basis"].str.contains("proxy").all()


def test_2025_tbc_bio_status_source_enriches_pick_level_output(tmp_path):
    raw = tmp_path / "data" / "raw" / "baseball_upside_raw_datasets" / "raw" / "external_downloads"
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "mlb_draft_2025_github_raw.json").write_text(
        '[{"Round":"1","Pick":"1","Player Name":"Bio Player","Drafted By":"TST","POS":"SS","Drafted From":"Test High School (TX)","Year":2025}]',
        encoding="utf-8",
    )
    path = tmp_path / TBC_DRAFT_REGISTER_2025_FILES[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "year": 2025,
                "pick": 1,
                "name": "Bio Player",
                "born": "2007-05-01",
                "birth_place": "Austin, TX",
                "height": "6-1",
                "weight": "190",
                "bats": "R",
                "throws": "R",
                "high_level": "Rookie",
                "mlb": "False",
                "tbc-player-id": "abc123",
                "mlbamid": "999999",
            }
        ]
    ).to_csv(path, index=False)

    out_dir = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out_dir)

    pick = pd.read_csv(out_dir / "draft_pick_level_2025.csv").iloc[0]
    bio = pd.read_csv(out_dir / "draft_pick_bio_status_2025.csv").iloc[0]
    assert pick["birth_date"] == "2007-05-01"
    assert pick["hometown"] == "Austin, TX"
    assert "too_recent_for_terminal_outcome_tracking" in pick["missing_data_reason"]
    assert bio["tbc_player_id"] == "abc123"


def test_nil_register_keeps_proxy_separate_from_actual_contracts(tmp_path):
    out = nil_baseball_player_level_research_register(tmp_path)

    assert (tmp_path / NIL_RESEARCH_REGISTER_FILE).exists()
    proxy = out[out["nil_data_mode"] == "proxy"]
    assert not proxy["amount_level"].str.contains("actual_contract", case=False).any()
    assert out.loc[out["nil_data_mode"] == "licensed_actuals", "allowed_model_use"].str.contains("actuals_after_license_only").any()
