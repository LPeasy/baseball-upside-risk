import zipfile

import pandas as pd

from baseball_upside.modern_draft_outcomes import MODERN_DRAFT_OUTCOMES_FILE
from baseball_upside.retrosheet import (
    RETROSHEET_ALLPLAYERS_FILE,
    RETROSHEET_ALLPLAYERS_ZIP,
    RETROSHEET_BIODATA_ZIP,
    RETROSHEET_BIOFILE_FILE,
    RETROSHEET_ROLE_VALIDITY_FILE,
    RETROSHEET_ZIP_INVENTORY_FILE,
    normalize_retrosheet_sources,
    retrosheet_mlb_career_role_validation,
)


def _write_zip(path, members):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text)


def _write_retrosheet_zips(root):
    bio_header = "id,lastname,usename,fullname,birthdate,birthcity,birthstate,birthcountry,debut_p,last_p,bats,throws,height,weight\n"
    bio_rows = "testp001,Player,Test,Test Player,19900101,Austin,TX,USA,20120601,20140901,R,R,73,190\n"
    filler = "id,value\n"
    _write_zip(
        root / RETROSHEET_BIODATA_ZIP,
        {
            "biofile0.csv": bio_header + bio_rows,
            "teams0.csv": filler,
            "ballparks0.csv": filler,
            "coaches0.csv": filler,
            "managers0.csv": filler,
            "umpires0.csv": filler,
            "relatives.csv": filler,
        },
    )
    allplayers = (
        "id,last,first,bat,throw,team,g,g_p,g_c,g_1b,g_2b,g_3b,g_ss,g_lf,g_cf,g_rf,g_dh,g_ph,g_pr,first_g,last_g,season\n"
        "testp001,Player,Test,R,R,TST,100,100,0,0,0,0,0,0,0,0,0,0,0,20120601,20140901,2012\n"
    )
    _write_zip(root / RETROSHEET_ALLPLAYERS_ZIP, {"allplayers.csv": allplayers})


def _write_modern_outcomes(root):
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
                "player_name": "Test Player",
                "draft_team": "TST",
                "source_type": "college_or_other",
                "position": "RHP",
                "lahman_player_id": "playete01",
                "career_games_as_of_2025": 100,
                "career_seasons_as_of_2025": 1,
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
                "player_name": "Never MLB",
                "draft_team": "TST",
                "source_type": "high_school",
                "position": "SS",
                "lahman_player_id": "",
                "career_games_as_of_2025": 0,
                "career_seasons_as_of_2025": 0,
                "mlb_appearance_flag": False,
                "terminal_state_as_of_2025": "SIGNED_MILB_ONLY",
                "model_validation_cohort": True,
            },
        ]
    ).to_csv(path, index=False)


def _write_chadwick_register(root):
    path = root / "data" / "raw" / "source_artifacts" / "chadwick_register_people" / "people-a.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"key_bbref": "playete01", "key_retro": "testp001", "key_mlbam": "999999"}]).to_csv(path, index=False)


def test_retrosheet_zip_inventory_and_normalization(tmp_path):
    _write_retrosheet_zips(tmp_path)

    paths = normalize_retrosheet_sources(tmp_path)
    inventory = pd.read_csv(tmp_path / RETROSHEET_ZIP_INVENTORY_FILE)

    assert paths["biofile"] == tmp_path / RETROSHEET_BIOFILE_FILE
    assert paths["allplayers"] == tmp_path / RETROSHEET_ALLPLAYERS_FILE
    assert {"biofile0.csv", "allplayers.csv"} <= set(inventory["member_name"])
    assert inventory.groupby("zip_name")["expected_member_present"].all().all()


def test_retrosheet_role_validation_joins_chadwick_and_aggregates_roles(tmp_path):
    _write_retrosheet_zips(tmp_path)
    normalize_retrosheet_sources(tmp_path)
    _write_modern_outcomes(tmp_path)
    _write_chadwick_register(tmp_path)

    out = retrosheet_mlb_career_role_validation(tmp_path, allow_network=False)
    report = pd.read_csv(tmp_path / RETROSHEET_ROLE_VALIDITY_FILE)

    matched = out[out["overall_pick"].astype(int).eq(1)].iloc[0]
    non_mlb = out[out["overall_pick"].astype(int).eq(2)].iloc[0]
    assert matched["retrosheet_id"] == "testp001"
    assert matched["retrosheet_match_status"] == "chadwick_bbref_to_retrosheet_id"
    assert matched["dominant_role"] == "pitcher"
    assert matched["career_games_reconciliation_flag"] in [True, "True", "true"]
    assert non_mlb["retrosheet_match_status"] == "not_applicable_no_lahman_mlb_appearance"
    assert report.loc[report["validity_check"].eq("retrosheet_id_coverage_lahman_mlb_rows"), "status"].iloc[0] == "pass"


def test_retrosheet_missing_output_blocks_without_sources(tmp_path):
    out = retrosheet_mlb_career_role_validation(tmp_path, allow_network=False)

    row = out.iloc[0]
    assert row["retrosheet_match_status"] == "missing"
    assert row["needs_upgrade"] in [True, "True", "true", 1]
    assert "biofile_or_allplayers" in row["missing_data_reason"]
