import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.career_lengths import CAREER_LENGTH_VALIDITY_FILE, LAHMAN_APPEARANCES_FILE, LAHMAN_PEOPLE_FILE
from baseball_upside.validate import validate_outputs


def _write_lahman_fixture(root):
    app_rows = []
    people_rows = []
    player_num = 1
    specs = [("cup", 1, 12), ("short", 2, 80), ("regular", 6, 120), ("long", 12, 140)]
    for _, seasons, games in specs:
        for _ in range(120):
            player_id = f"p{player_num:05d}"
            player_num += 1
            debut = 1985 + (player_num % 10)
            for offset in range(seasons):
                app_rows.append({"yearID": debut + offset, "teamID": "TST", "lgID": "AL", "playerID": player_id, "G_all": games, "GS": 0, "G_batting": games, "G_defense": games, "G_p": 0})
            people_rows.append({"ID": player_num, "playerID": player_id, "nameFirst": "Test", "nameLast": player_id, "debut": f"{debut}-04-01", "finalGame": f"{debut + seasons - 1}-09-30"})
    app_path = root / LAHMAN_APPEARANCES_FILE
    people_path = root / LAHMAN_PEOPLE_FILE
    app_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(app_rows).to_csv(app_path, index=False)
    pd.DataFrame(people_rows).to_csv(people_path, index=False)


def test_lahman_career_lengths_populate_empirical_distribution(tmp_path):
    _write_lahman_fixture(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    career = pd.read_csv(out / "career_length_distribution.csv")
    mlb_rows = career[career["terminal_state"] != "SIGNED_MILB_ONLY"]
    assert mlb_rows["distribution_type"].eq("empirical_p10_median_p90").all()
    assert mlb_rows["player_count"].astype(float).ge(100).all()
    assert (tmp_path / CAREER_LENGTH_VALIDITY_FILE).exists()
    validate_outputs(out, tmp_path)


def test_missing_lahman_files_keep_documented_fallback(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    career = pd.read_csv(out / "career_length_distribution.csv")
    assert "triangular" in set(career["distribution_type"])
    assert career.loc[career["terminal_state"] != "SIGNED_MILB_ONLY", "needs_upgrade"].astype(str).str.lower().eq("true").all()
    validate_outputs(out, tmp_path)
