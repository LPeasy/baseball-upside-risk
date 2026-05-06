import pandas as pd

from baseball_upside.acquire import (
    MODERN_SIGNED_PROBABILITY_BASIS,
    build_all,
    drafted_to_mlb_probability,
    drafted_to_mlb_probability_modern_vs_karcher,
    drafted_to_mlb_probability_sabr_karcher_prior,
    signing_probability_by_source_round,
)
from baseball_upside.modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE
from baseball_upside.residual_research import BREF_DRAFT_SIGNING_COMBINED_FILE, historical_draft_signing_status


MODEL_BUCKET_ROUNDS = [("1", 1), ("2", 2), ("3", 3), ("4", 4), ("5", 5), ("6", 6), ("7", 7), ("8", 8), ("9", 9), ("10", 10), ("11_to_15", 11), ("16_to_20", 16)]
TERMINAL_BY_BUCKET = {
    "1": "SIGNED_MLB_SUPERSTAR",
    "2": "SIGNED_MLB_3PLUS",
    "3": "SIGNED_MLB_1_TO_3",
    "4": "SIGNED_MLB_CUP",
    "5": "SIGNED_MILB_ONLY",
    "6": "SIGNED_MLB_3PLUS",
    "7": "SIGNED_MILB_ONLY",
    "8": "SIGNED_MLB_CUP",
    "9": "SIGNED_MLB_1_TO_3",
    "10": "SIGNED_MLB_3PLUS",
    "11_to_15": "SIGNED_MILB_ONLY",
    "16_to_20": "SIGNED_MLB_3PLUS",
}
TERMINAL_COLUMNS = {
    "SIGNED_MILB_ONLY": "p_signed_milb_only",
    "SIGNED_MLB_CUP": "p_signed_mlb_cup",
    "SIGNED_MLB_1_TO_3": "p_signed_mlb_1_to_3",
    "SIGNED_MLB_3PLUS": "p_signed_mlb_3plus",
    "SIGNED_MLB_SUPERSTAR": "p_signed_mlb_superstar",
}


def _write_passing_modern_signed_fixture(root):
    bref_rows = []
    modern_rows = []
    pick = 1
    for bucket, round_num in MODEL_BUCKET_ROUNDS:
        state = TERMINAL_BY_BUCKET[bucket]
        bref_rows.append(
            {
                "Year": 2012,
                "Rnd": round_num,
                "OvPck": pick,
                "Tm": "TST",
                "Signed": "Y",
                "Bonus": "$1,000",
                "Name": f"Modern Player {pick}",
                "Pos": "SS",
                "Drafted Out of": "Test University",
            }
        )
        modern_rows.append(
            {
                "draft_year": 2012,
                "round": str(round_num),
                "round_num": round_num,
                "round_bucket": bucket,
                "overall_pick": pick,
                "player_name": f"Modern Player {pick}",
                "draft_team": "TST",
                "source_type": "college_or_other",
                "drafted_from": "Test University",
                "position": "SS",
                "mlb_appearance_flag": state != "SIGNED_MILB_ONLY",
                "mlb_3plus_seasons_flag": state in {"SIGNED_MLB_3PLUS", "SIGNED_MLB_SUPERSTAR"},
                "terminal_state_as_of_2025": state,
                "model_validation_cohort": True,
            }
        )
        pick += 1
    for _, round_num in MODEL_BUCKET_ROUNDS:
        bref_rows.append(
            {
                "Year": 2021,
                "Rnd": round_num,
                "OvPck": pick,
                "Tm": "TST",
                "Signed": "Y",
                "Bonus": "$1,000",
                "Name": f"Current Player {pick}",
                "Pos": "SS",
                "Drafted Out of": "Test University",
            }
        )
        pick += 1
    bref_path = root / BREF_DRAFT_SIGNING_COMBINED_FILE
    bref_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(bref_rows).to_csv(bref_path, index=False)
    modern_path = root / MODERN_DRAFT_OUTCOMES_FILE
    modern_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(modern_rows).to_csv(modern_path, index=False)
    historical_draft_signing_status(root)


def test_transition_probabilities_are_coherent(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "transition_probabilities.csv")
    assert ((df["probability"] >= 0) & (df["probability"] <= 1)).all()
    sums = df.groupby("node_id")["probability"].sum()
    assert ((sums - 1.0).abs() < 1e-9).all()


def test_published_anchors_are_reproduced(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    anchors = pd.read_csv(tmp_path / "data" / "manual" / "source_anchors.csv")
    values = dict(zip(anchors["anchor_id"], anchors["value"]))
    assert values["HS_BASEBALL_PARTICIPANTS_2024_25"] == 472598
    assert values["NCAA_BASEBALL_PARTICIPANTS_2024_25"] == 41580
    assert values["HS_TO_NCAA_BASEBALL_RATE"] == 0.088
    assert values["NCAA_DRAFT_ELIGIBLE_BASEBALL_2025"] == 9240
    assert values["MLB_DRAFT_PICKS_2025"] == 615
    assert values["NCAA_DRAFTEES_2025"] == 452
    assert values["NCAA_TO_MAJOR_PRO_DRAFT_RATE"] == 0.049
    assert values["TBC_TOTAL_PICKS_2025"] == 615
    assert values["TBC_HIGH_SCHOOL_PLAYERS_2025"] == 123
    assert values["TBC_COLLEGE_PLAYERS_2025"] == 491
    assert values["TBC_SIGNED_2025"] == 576
    assert values["TBC_UNSIGNED_2025"] == 39


def test_terminal_outcome_probabilities_sum_to_one(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "drafted_to_mlb_probability.csv")
    sums = df.groupby(["source_type", "round_bucket"])["probability"].sum()
    assert ((sums - 1.0).abs() < 1e-9).all()


def test_modern_signed_rows_become_production_outcomes_when_gate_passes(tmp_path):
    _write_passing_modern_signed_fixture(tmp_path)

    production = drafted_to_mlb_probability(tmp_path)
    signed = pd.read_csv(tmp_path / "data" / "raw" / "manual_extracts" / "drafted_to_mlb_signed_modern_validation.csv")
    signed = signed[signed["source_type"] == "all_signed"].set_index("round_bucket")

    assert set(production["source_type"]) == {"all_sources"}
    assert set(production["position_group"]) == {"all"}
    assert set(production["probability_basis"]) == {MODERN_SIGNED_PROBABILITY_BASIS}
    for _, row in production.iterrows():
        expected = signed.loc[row["round_bucket"], TERMINAL_COLUMNS[row["terminal_state"]]]
        assert abs(row["probability"] - expected) < 1e-12


def test_sabr_karcher_prior_output_retains_branch_sums(tmp_path):
    prior = drafted_to_mlb_probability_sabr_karcher_prior(tmp_path)

    sums = prior.groupby(["source_type", "position_group", "round_bucket"])["probability"].sum()
    assert ((sums - 1.0).abs() < 1e-9).all()
    round_1_milb = prior[
        (prior["source_type"] == "all_sources")
        & (prior["position_group"] == "all")
        & (prior["round_bucket"].astype(str) == "1")
        & (prior["terminal_state"] == "SIGNED_MILB_ONLY")
    ].iloc[0]
    assert abs(round_1_milb["probability"] - 0.333) < 1e-12


def test_modern_vs_karcher_comparison_deltas_match_sources(tmp_path):
    _write_passing_modern_signed_fixture(tmp_path)

    comparison = drafted_to_mlb_probability_modern_vs_karcher(tmp_path)

    assert set(comparison["round_bucket"].astype(str)) == {bucket for bucket, _ in MODEL_BUCKET_ROUNDS}
    assert ((comparison["modern_mlb_pct"] - comparison["karcher_mlb_pct"] - comparison["delta_mlb_pct"]).abs() < 1e-9).all()
    assert ((comparison["modern_3plus_pct"] - comparison["karcher_3plus_pct"] - comparison["delta_3plus_pct"]).abs() < 1e-9).all()


def test_modern_signing_production_prefers_current_calibration(tmp_path):
    _write_passing_modern_signed_fixture(tmp_path)

    signing = signing_probability_by_source_round(tmp_path)

    assert set(signing["source_type"]) == {"all_sources"}
    assert set(signing["position_group"]) == {"all"}
    assert signing["probability_basis"].astype(str).str.contains("current_20_round_signing_rate").all()
    assert signing["p_signed"].eq(1.0).all()
