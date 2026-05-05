import pandas as pd

from baseball_upside.milb_durations import CHADWICK_REGISTER_DIR, MILB_DURATION_PLAYER_FILE, milb_duration_parameters
from baseball_upside.modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE


def test_chadwick_register_spans_create_milb_duration_proxy(tmp_path):
    outcomes_path = tmp_path / MODERN_DRAFT_OUTCOMES_FILE
    outcomes_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "draft_year": 2012,
                "round_num": 1,
                "round_bucket": "1",
                "overall_pick": 1,
                "player_name": "Minor Only",
                "lahman_player_id": "",
                "terminal_state_as_of_2025": "SIGNED_MILB_ONLY",
                "model_validation_cohort": True,
            },
            {
                "draft_year": 2012,
                "round_num": 1,
                "round_bucket": "1",
                "overall_pick": 2,
                "player_name": "Major Cup",
                "lahman_player_id": "cupma01",
                "terminal_state_as_of_2025": "SIGNED_MLB_CUP",
                "model_validation_cohort": True,
            },
        ]
    ).to_csv(outcomes_path, index=False)

    register_dir = tmp_path / CHADWICK_REGISTER_DIR
    register_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"key_person": "p1", "key_bbref": "", "name_first": "Minor", "name_last": "Only", "birth_year": 1994, "pro_played_first": 2012, "pro_played_last": 2015, "mlb_played_first": "", "mlb_played_last": ""},
            {"key_person": "p2", "key_bbref": "cupma01", "name_first": "Major", "name_last": "Cup", "birth_year": 1993, "pro_played_first": 2012, "pro_played_last": 2016, "mlb_played_first": 2015, "mlb_played_last": 2015},
        ]
    ).to_csv(register_dir / "people-0.csv", index=False)

    params, _ = milb_duration_parameters(tmp_path, allow_network=False)
    raw = pd.read_csv(tmp_path / MILB_DURATION_PLAYER_FILE)
    assert set(params["terminal_state"]) == {"SIGNED_MILB_ONLY", "SIGNED_MLB_CUP"}
    assert raw.loc[raw["player_name"] == "Minor Only", "milb_duration_years_proxy"].iloc[0] == 4
    assert raw.loc[raw["player_name"] == "Major Cup", "milb_duration_years_proxy"].iloc[0] == 4
