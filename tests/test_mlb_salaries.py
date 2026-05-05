import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.mlb_salaries import AP_PLAYER_SALARY_NOLA_CSV, PLAYER_SALARY_COLUMNS, parse_ap_salary_text
from baseball_upside.validate import validate_outputs


def _write_player_salary_extract(root):
    salaries = [780000] * 423 + [1400000] * 96 + [7200000] * 255 + [10000000] * 94 + [20000000] * 55 + [35000000] * 19
    rows = []
    for idx, salary in enumerate(salaries, start=1):
        rows.append(
            {
                "salary_year": 2026,
                "team": "TEST CLUB",
                "player_name": f"Player {idx}",
                "injured_list_flag": False,
                "salary_usd": salary,
                "salary_text_raw": f"Player {idx} | {salary:,}",
                "source_name": "AP 2026 MLB player salary list test fixture",
                "source_url_or_file": "https://example.com/ap-mlb-salaries",
                "source_year": "2026",
                "quality_tier": "Tier 2",
                "confidence_label": "High",
                "input_type": "empirical",
                "needs_upgrade": False,
                "limitation_note": "Synthetic parser-compatible test fixture calibrated to AP anchors.",
            }
        )
    path = root / AP_PLAYER_SALARY_NOLA_CSV
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=PLAYER_SALARY_COLUMNS).to_csv(path, index=False)
    return path


def test_ap_salary_parser_handles_salary_variants_and_il_prefix():
    text = """
ATHLETICS
Salary
Luis Severino
$25,000,000
Jeff McNeil
16,250,000
BOSTON RED SOX
il-Tanner Houck
4,150,000
José O'Neill 1,400,000
"""
    df = parse_ap_salary_text(text, "AP fixture", "https://example.com")
    assert len(df) == 4
    assert df.loc[df["player_name"] == "Luis Severino", "salary_usd"].iloc[0] == 25000000
    assert df.loc[df["player_name"] == "Jeff McNeil", "salary_usd"].iloc[0] == 16250000
    assert bool(df.loc[df["player_name"] == "Tanner Houck", "injured_list_flag"].iloc[0]) is True
    assert df.loc[df["player_name"] == "José O'Neill", "team"].iloc[0] == "BOSTON RED SOX"


def test_build_uses_player_level_salary_file_when_present(tmp_path):
    _write_player_salary_extract(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    salary = pd.read_csv(out / "mlb_salary_distribution_inputs.csv")
    player = salary[salary["metric"] == "annual_salary_distribution_player_level"].iloc[0]
    assert player["player_count"] == 942
    assert abs(player["mean"] - 5335966) <= 5335966 * 0.10
    assert player["median"] == 1400000
    assert salary.loc[salary["metric"] == "current_player_level_salary_table", "input_type"].iloc[0] == "empirical"
    validate_outputs(out, tmp_path)


def test_missing_player_level_salary_file_falls_back_to_ap_proxy(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    salary = pd.read_csv(out / "mlb_salary_distribution_inputs.csv")
    assert "annual_salary_distribution_player_level" not in set(salary["metric"])
    placeholder = salary[salary["metric"] == "current_player_level_salary_table"].iloc[0]
    assert placeholder["input_type"] == "missing"
    validate_outputs(out, tmp_path)


def test_salary_metadata_excludes_downloads_paths(tmp_path):
    _write_player_salary_extract(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    text = (out / "mlb_salary_distribution_inputs.csv").read_text(encoding="utf-8")
    assert "\\Downloads\\" not in text
    assert "/Downloads/" not in text
