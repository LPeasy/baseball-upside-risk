import json

import pandas as pd
import pytest

from baseball_upside.acquire import build_all
from baseball_upside.direct_hs_draft import (
    DIRECT_HS_DRAFT_DENOMINATOR_GAP,
    MLB_STATS_API_DRAFT_CACHE_DIR,
    direct_hs_draft_rate_inputs,
    normalize_mlb_stats_api_draft_source,
)
from baseball_upside.sources import anchor_values, ensure_manual_sources, load_anchors
from baseball_upside.validate import ValidationError


def _school_class(index: int, hs_sr_count: int, hs_jr_count: int) -> str:
    if index <= hs_sr_count:
        return "HS SR"
    if index <= hs_sr_count + hs_jr_count:
        return "HS JR"
    return "4YR JR"


def _write_draft_payload(root, year: int, total_picks: int, hs_sr_count: int, hs_jr_count: int = 0) -> None:
    picks = []
    for pick_number in range(1, total_picks + 1):
        school_class = _school_class(pick_number, hs_sr_count, hs_jr_count)
        picks.append(
            {
                "pickNumber": pick_number,
                "displayPickNumber": str(pick_number),
                "pickRound": str(((pick_number - 1) // 30) + 1),
                "person": {"id": 100000 + pick_number, "fullName": f"Player {year}-{pick_number}"},
                "team": {"name": f"Team {pick_number % 30}"},
                "school": {"name": f"School {pick_number}", "schoolClass": school_class, "state": "CA", "country": "USA"},
            }
        )
    payload = {"drafts": {"rounds": [{"round": "all", "picks": picks}]}}
    path = root / MLB_STATS_API_DRAFT_CACHE_DIR / f"mlb_stats_api_draft_{year}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _write_five_year_fixture(root, hs_2025: int = 123, total_2025: int = 615) -> None:
    for year, total, hs_sr, hs_jr in [
        (2021, 612, 110, 5),
        (2022, 616, 118, 0),
        (2023, 614, 124, 0),
        (2024, 615, 113, 0),
        (2025, total_2025, hs_2025 - 1, 1),
    ]:
        _write_draft_payload(root, year, total, hs_sr, hs_jr)


def test_mlb_stats_api_direct_hs_normalization_counts_hs_classes(tmp_path):
    _write_five_year_fixture(tmp_path)
    source = normalize_mlb_stats_api_draft_source(tmp_path)
    assert set(source["draft_year"]) == {2021, 2022, 2023, 2024, 2025}
    assert source.loc[source["school_class"] == "HS SR", "hs_class_flag"].all()
    assert source.loc[source["school_class"] == "HS JR", "hs_class_flag"].all()

    ensure_manual_sources(tmp_path)
    values = anchor_values(load_anchors(tmp_path))
    rates = direct_hs_draft_rate_inputs(tmp_path, values)
    row_2025 = rates[rates["draft_year"] == 2025].iloc[0]
    assert len(rates) == 5
    assert row_2025["total_picks"] == 615
    assert row_2025["hs_picks"] == 123
    assert row_2025["hs_sr_picks"] == 122
    assert row_2025["hs_jr_picks"] == 1
    assert row_2025["direct_hs_draft_rate"] == pytest.approx(123 / (472598 / 4))


def test_transition_uses_mlb_stats_api_and_nfhs_metadata(tmp_path):
    _write_five_year_fixture(tmp_path)
    normalize_mlb_stats_api_draft_source(tmp_path)

    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    transition = pd.read_csv(out / "transition_probabilities.csv")
    direct = transition[(transition["node_id"] == "direct_hs_draft") & (transition["branch_id"] == "yes")].iloc[0]
    assert direct["probability"] == pytest.approx(123 / (472598 / 4))
    assert "MLB Stats API" in direct["source_name"]
    assert "NFHS" in direct["source_name"]
    assert direct["needs_upgrade"] in [True, "True", "true", 1]
    assert DIRECT_HS_DRAFT_DENOMINATOR_GAP in direct["limitation_note"]


def test_mlb_stats_api_2025_baseball_cube_mismatch_fails_validation(tmp_path):
    _write_five_year_fixture(tmp_path, hs_2025=122)
    normalize_mlb_stats_api_draft_source(tmp_path)

    with pytest.raises(ValidationError, match="MLB Stats API 2025 high-school pick count"):
        build_all(project_root=tmp_path, output_dir=tmp_path / "outputs" / "model_ready")
