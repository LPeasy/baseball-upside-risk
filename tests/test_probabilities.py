import pandas as pd

from baseball_upside.acquire import build_all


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
