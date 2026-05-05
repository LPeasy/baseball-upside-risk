import pandas as pd
import pytest
import json

from baseball_upside.acquire import build_all
from baseball_upside.schemas import EXPECTED_OUTPUTS, TERMINAL_STATES
from baseball_upside.sources import ensure_manual_upgrade_templates
from baseball_upside.validate import validate_outputs


def _write_raw_draft_json(root):
    path = root / "data" / "raw" / "baseball_upside_raw_datasets" / "raw" / "external_downloads"
    path.mkdir(parents=True, exist_ok=True)
    rows = [{"Round": "1", "Pick": "1", "Phase": "JR", "Player Name": "Eli Willits", "Drafted By": "Washington Nationals", "POS": "SS", "Drafted From": "Fort Cobb-Broxton High School (Fort Cobb, OK)", "Year": 2025}]
    (path / "mlb_draft_2025_github_raw.json").write_text(json.dumps(rows), encoding="utf-8")


def test_all_model_ready_outputs_exist(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    for filename in EXPECTED_OUTPUTS:
        assert (out / filename).exists()
    assert (out / "model_ready_inputs.xlsx").exists()
    validate_outputs(out, tmp_path)


def test_draft_pick_schema_exists(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "draft_pick_level_2025.csv")
    assert {"draft_year", "overall_pick", "player_name", "signed_flag", "signing_bonus"} <= set(df.columns)
    assert {"signed_flag_source", "slot_value_source", "signing_bonus_source", "bio_source", "career_status_source", "missing_data_reason"} <= set(df.columns)


def test_manual_templates_load(tmp_path):
    ensure_manual_upgrade_templates(tmp_path)
    for name in ["draft_pick_signing_status_2025.csv", "draft_slot_values_2025.csv", "signing_bonuses_2025.csv", "draft_pick_player_bio_2025.csv", "draft_pick_career_status_2025.csv"]:
        assert (tmp_path / "data" / "manual" / name).exists()


def test_manual_upgrades_populate_pick_fields(tmp_path):
    _write_raw_draft_json(tmp_path)
    ensure_manual_upgrade_templates(tmp_path)
    manual = tmp_path / "data" / "manual"
    (manual / "draft_pick_signing_status_2025.csv").write_text("draft_year,overall_pick,player_name,draft_team,school_or_team,signed_flag,source_name,source_url_or_file,source_year,confidence_label,limitation_note\n2025,1,,,,Signed,Manual tracker,https://example.com,2025,High,test row\n", encoding="utf-8")
    (manual / "draft_slot_values_2025.csv").write_text("draft_year,overall_pick,player_name,draft_team,school_or_team,slot_value,currency,reference_year,source_name,source_url_or_file,source_year,confidence_label,limitation_note\n2025,1,,,,11075900,USD,2025,MLB slot table,https://example.com,2025,High,test row\n", encoding="utf-8")
    (manual / "signing_bonuses_2025.csv").write_text("draft_year,overall_pick,player_name,draft_team,school_or_team,signing_bonus,currency,reference_year,source_name,source_url_or_file,source_year,confidence_label,limitation_note\n2025,1,,,,9000000,USD,2025,Manual bonus tracker,https://example.com,2025,High,test row\n", encoding="utf-8")
    (manual / "draft_pick_player_bio_2025.csv").write_text("draft_year,overall_pick,player_name,draft_team,school_or_team,birth_date,hometown,source_name,source_url_or_file,source_year,confidence_label,limitation_note\n2025,1,,,,2007-01-01,\"Fort Cobb, OK\",Manual bio,https://example.com,2025,Medium,test row\n", encoding="utf-8")
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    row = pd.read_csv(out / "draft_pick_level_2025.csv").iloc[0]
    assert row["signed_flag"] == "Signed"
    assert row["slot_value"] == 11075900
    assert row["signing_bonus"] == 9000000
    assert row["birth_date"] == "2007-01-01"
    assert row["signed_flag_source"] == "Manual tracker"
    assert "career_status:too_recent_for_outcome_tracking" in row["missing_data_reason"]


def test_missing_pick_fields_require_blocker_reason(tmp_path):
    _write_raw_draft_json(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    row = pd.read_csv(out / "draft_pick_level_2025.csv").iloc[0]
    assert pd.isna(row["signed_flag"])
    assert row["needs_upgrade"] in [True, "True", "true", 1]
    assert "signed_flag:source_file_not_provided_or_premium_locked" in row["missing_data_reason"]
    assert row["signed_flag"] != 576 / 615


def test_duplicate_manual_keys_fail(tmp_path):
    _write_raw_draft_json(tmp_path)
    ensure_manual_upgrade_templates(tmp_path)
    path = tmp_path / "data" / "manual" / "draft_pick_signing_status_2025.csv"
    path.write_text("draft_year,overall_pick,player_name,draft_team,school_or_team,signed_flag,source_name,source_url_or_file,source_year,confidence_label,limitation_note\n2025,1,,,,Signed,Source A,https://example.com/a,2025,High,test\n2025,1,,,,Unsigned,Source B,https://example.com/b,2025,High,test\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate primary manual keys"):
        build_all(project_root=tmp_path, output_dir=tmp_path / "outputs" / "model_ready")


def test_immature_2025_career_status_stays_blank_without_real_file(tmp_path):
    _write_raw_draft_json(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    row = pd.read_csv(out / "draft_pick_level_2025.csv").iloc[0]
    assert pd.isna(row["highest_level_reached"])
    assert pd.isna(row["mlb_appearance_flag"])
    assert "career_status:too_recent_for_outcome_tracking" in row["missing_data_reason"]


def test_terminal_payoff_inputs_exist(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "milb_payoff_inputs.csv")
    states = set(df.loc[df["input_kind"] == "duration_by_terminal_state", "terminal_state"])
    assert TERMINAL_STATES <= states


def test_weak_proxy_assumptions_are_flagged(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    bonus = pd.read_csv(out / "signing_bonus_distribution.csv")
    nil = pd.read_csv(out / "nil_scenario_inputs.csv")
    assert bonus.loc[bonus["bonus_bucket"] == "rounds_11_20", "needs_upgrade"].astype(str).str.lower().eq("true").all()
    assert nil.loc[nil["scenario"] != "off", "input_type"].isin(["assumption_proxy"]).all()


def test_nil_off_does_not_break_core_outputs(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    nil = pd.read_csv(out / "nil_scenario_inputs.csv")
    off = nil[nil["scenario"] == "off"].iloc[0]
    assert off["enabled"] in [False, "False", "false"]
    assert off["p_nil_deal"] == 0
    core = pd.read_csv(out / "transition_probabilities.csv")
    assert not core.empty


def test_baseball_nil_anchors_calibrate_nil_scenarios(tmp_path):
    manual = tmp_path / "data" / "manual"
    manual.mkdir(parents=True, exist_ok=True)
    (manual / "nil_baseball_specific_anchors.csv").write_text(
        "anchor_id,value,unit,source_name,source_url_or_file,source_year,quality_tier,confidence_label,input_type,needs_upgrade,limitation_note\n"
        "DERIVED_NIL_BASEBALL_EST_EARNING_PROBABILITY_NCAA_PARTICIPANT,0.075,probability,NCAA NIL Assist,https://nilassist.ncaa.org/data-dashboard/,2025,Tier 4,Low-medium,derived_proxy,True,test\n"
        "NCAA_NIL_BASEBALL_MEDIAN_DISCLOSURE_VALUE_2025_JAN_JUL,40,USD,NCAA NIL Assist,https://nilassist.ncaa.org/data-dashboard/,2025,Tier 3,Medium,empirical,True,test\n"
        "NCAA_NIL_BASEBALL_AVG_DISCLOSURE_VALUE_2025_JAN_JUL,1067,USD,NCAA NIL Assist,https://nilassist.ncaa.org/data-dashboard/,2025,Tier 3,Medium,empirical,True,test\n"
        "NCAA_NIL_BASEBALL_MEDIAN_TOTAL_ATHLETE_EARNINGS_2025_JAN_JUL,246,USD,NCAA NIL Assist,https://nilassist.ncaa.org/data-dashboard/,2025,Tier 3,Medium,empirical,True,test\n"
        "NCAA_NIL_BASEBALL_AVG_TOTAL_ATHLETE_EARNINGS_2025_JAN_JUL,4140,USD,NCAA NIL Assist,https://nilassist.ncaa.org/data-dashboard/,2025,Tier 3,Medium,empirical,True,test\n"
        "OPENDORSE_NIL_AT_3_BASEBALL_TOP25_EXPECTED_ANNUAL_EARNINGS,47710,USD/year,Opendorse,https://example.com,2024,Tier 3,Medium,proxy,True,test\n",
        encoding="utf-8",
    )
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    nil = pd.read_csv(out / "nil_scenario_inputs.csv")
    central = nil[nil["scenario"] == "central"].iloc[0]
    assert central["p_nil_deal"] == 0.075
    assert central["amount_mode"] == 4140
    assert central["amount_high"] == 47710
