import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.spotrac_pdf import (
    SPOTRAC_CANONICAL_URL,
    SPOTRAC_SOURCE_LOCAL_FILE,
    parse_spotrac_text,
    write_manual_upgrade_files,
)


def _spotrac_fixture_text():
    return """
Pick
Team
Player
1
WSH
Eli Willits
SS
17.6
S
HS
Fort Cobb-Broxton HS (OK)
$11,075,900
$8,200,000
$2,875,900
2
LAA
Forfeit
3
LAA
Tyler
Bremner
P
21.2
R
CO
California-Santa
Barbara
$10,252,700
Unsigned
4
BOS
MIL > BOS Marcus
Phillips
P
21.0
R
JC
Tallahassee CC (FL)
$2,698,300
$2,500,000
$198,300
5
NYY
Bryce Martin-
Grudzielanek
SS
18.1
R
HS
JSerra Catholic HS
(CA)
$2,000,000
$1,900,000
$100,000
BONUS POOL
1 BAL $19,144,500
2 ARI $17,933,000
1 BAL $0
2 ARI $87,174
RECENT NEWS
"""


def test_spotrac_parser_handles_wrapping_labels_unsigned_and_forfeits():
    picks, pool = parse_spotrac_text(_spotrac_fixture_text())
    assert set(picks["overall_pick"]) == {1, 3, 4, 5}
    assert picks.loc[picks["overall_pick"] == 3, "signed_flag"].iloc[0] == "Unsigned"
    assert pd.isna(picks.loc[picks["overall_pick"] == 3, "signing_bonus"].iloc[0])
    assert picks.loc[picks["overall_pick"] == 4, "player_name"].iloc[0] == "Marcus Phillips"
    assert picks.loc[picks["overall_pick"] == 5, "player_name"].iloc[0] == "Bryce Martin-Grudzielanek"
    assert picks.loc[picks["overall_pick"] == 5, "pre_draft_team"].iloc[0] == "JSerra Catholic HS (CA)"
    assert len(pool) == 4


def test_spotrac_manual_files_populate_pick_level_outputs(tmp_path):
    pick_df, _ = parse_spotrac_text(_spotrac_fixture_text())
    raw_dir = tmp_path / "data" / "raw" / "manual_extracts"
    raw_dir.mkdir(parents=True)
    pick_df.to_csv(raw_dir / "spotrac_2025_mlb_draft_picks.csv", index=False)
    write_manual_upgrade_files(pick_df, tmp_path)

    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    draft = pd.read_csv(out / "draft_pick_level_2025.csv")
    row = draft[draft["overall_pick"] == 1].iloc[0]
    assert row["signed_flag"] == "Signed"
    assert row["slot_value"] == 11075900
    assert row["signing_bonus"] == 8200000
    assert "Spotrac 2025 MLB Draft Tracker" in row["signed_flag_source"]
    bonus = pd.read_csv(out / "signing_bonus_distribution.csv")
    first_bucket = bonus[bonus["bonus_bucket"] == "pick_1_10"].iloc[0]
    assert first_bucket["bonus_basis"] == "actual_bonus"
    assert first_bucket["actual_bonus_count"] == 3
    assert first_bucket["bonus_coverage_share"] == 1


def test_spotrac_source_metadata_uses_repo_local_pdf_and_canonical_url(tmp_path):
    pick_df, _ = parse_spotrac_text(_spotrac_fixture_text())
    write_manual_upgrade_files(pick_df, tmp_path)
    manual = pd.read_csv(tmp_path / "data" / "manual" / "draft_slot_values_2025.csv")
    row = manual.iloc[0]
    assert row["source_local_file"] == SPOTRAC_SOURCE_LOCAL_FILE
    assert row["source_canonical_url"] == SPOTRAC_CANONICAL_URL
    assert SPOTRAC_SOURCE_LOCAL_FILE in row["source_url_or_file"]
    assert SPOTRAC_CANONICAL_URL in row["source_url_or_file"]


def test_generated_outputs_do_not_reference_downloads(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    markers = ["\\".join(["", "Downloads", ""]), "/".join(["", "Downloads", ""])]
    for path in out.glob("*.csv"):
        text = path.read_text(encoding="utf-8")
        assert not any(marker in text for marker in markers)
