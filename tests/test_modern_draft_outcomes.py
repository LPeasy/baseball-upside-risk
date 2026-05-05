import json

import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.modern_draft_outcomes import MODERN_DRAFT_JSON_DIR, MODERN_DRAFT_OUTCOMES_FILE, MODERN_DRAFT_VALIDITY_FILE, MODERN_DRAFT_YEARS
from baseball_upside.career_lengths import LAHMAN_APPEARANCES_FILE, LAHMAN_PEOPLE_FILE
from baseball_upside.validate import validate_outputs


def _write_modern_draft_fixture(root):
    json_dir = root / MODERN_DRAFT_JSON_DIR
    json_dir.mkdir(parents=True, exist_ok=True)
    people = []
    appearances = []
    player_idx = 1
    for year in MODERN_DRAFT_YEARS:
        rows = []
        pick = 1
        for round_num in range(1, 21):
            matched_per_round = max(1, 52 - round_num * 3)
            for player_in_round in range(58):
                first = f"First{year}{round_num:02d}{player_in_round:02d}"
                last = f"Last{year}{round_num:02d}{player_in_round:02d}"
                rows.append(
                    {
                        "Round": str(round_num),
                        "Pick": str(pick),
                        "Phase": "JR",
                        "Player Name": f"{first} {last}",
                        "Drafted By": "Test Club",
                        "POS": "P",
                        "Drafted From": "Test High School" if player_in_round % 2 == 0 else "Test University",
                        "Year": year,
                    }
                )
                if year <= 2016 and player_in_round < matched_per_round:
                    player_id = f"p{player_idx:06d}"
                    player_idx += 1
                    seasons = 1 if player_in_round % 4 == 0 else 2 if player_in_round % 4 == 1 else 4
                    people.append({"ID": player_idx, "playerID": player_id, "nameFirst": first, "nameLast": last, "debut": f"{year + 2}-04-01", "finalGame": f"{year + 1 + seasons}-09-30"})
                    for offset in range(seasons):
                        appearances.append({"yearID": year + 2 + offset, "teamID": "TST", "lgID": "AL", "playerID": player_id, "G_all": 10, "GS": 0, "G_batting": 10, "G_defense": 10, "G_p": 10})
                pick += 1
        (json_dir / f"mlb_draft_{year}.json").write_text(json.dumps(rows), encoding="utf-8")
    people_path = root / LAHMAN_PEOPLE_FILE
    appearances_path = root / LAHMAN_APPEARANCES_FILE
    people_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(people).to_csv(people_path, index=False)
    pd.DataFrame(appearances).to_csv(appearances_path, index=False)


def test_modern_draft_validation_missing_sources_is_documented(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "drafted_to_mlb_modern_validation.csv")
    assert df.iloc[0]["source_type"] == "missing"
    assert df.iloc[0]["input_type"] == "missing"
    validate_outputs(out, tmp_path)


def test_modern_draft_validation_populates_from_json_and_lahman(tmp_path):
    _write_modern_draft_fixture(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "drafted_to_mlb_modern_validation.csv")
    assert "all_drafted" in set(df["source_type"])
    assert df["drafted_count"].astype(float).min() >= 10
    assert (tmp_path / MODERN_DRAFT_OUTCOMES_FILE).exists()
    assert (tmp_path / MODERN_DRAFT_VALIDITY_FILE).exists()
    validate_outputs(out, tmp_path)
