import pandas as pd

from baseball_upside.acquire import build_all
from baseball_upside.career_earnings import BREF_CAREER_SALARY_FILE, SPOTRAC_CAREER_EARNINGS_FILE, parse_bref_career_salary, parse_spotrac_career_earnings
from baseball_upside.validate import validate_outputs


def _write_top_tail_fixture(root):
    earnings = [500_000_000 - i * 3_500_000 for i in range(100)]
    spotrac = pd.DataFrame(
        {
            "rank": range(1, 101),
            "player_name": [f"Player {i}" for i in range(1, 101)],
            "position": ["SP"] * 100,
            "draft": ["2000-R1"] * 100,
            "years_of_experience": [10] * 100,
            "teams_text": ["TST: $1.00M"] * 100,
            "career_earnings_usd": earnings,
            "source_name": "Spotrac MLB career earnings ranking",
            "source_url_or_file": "https://www.spotrac.com/mlb/rankings/earnings-career",
            "source_year": "2026",
            "quality_tier": "Tier 2",
            "confidence_label": "Medium-high",
            "input_type": "empirical",
            "needs_upgrade": False,
            "limitation_note": "test fixture",
        }
    )
    bref = pd.DataFrame(
        {
            "rank": range(1, 101),
            "player_name": [f"Player {i}" for i in range(1, 101)],
            "career_salary_usd": [v * 0.98 for v in earnings],
            "source_name": "Baseball-Reference career salary leaders",
            "source_url_or_file": "https://www.baseball-reference.com/leaders/leaders_salaries.shtml",
            "source_year": "2026",
            "quality_tier": "Tier 2",
            "confidence_label": "Medium",
            "input_type": "empirical",
            "needs_upgrade": False,
            "limitation_note": "test fixture",
        }
    )
    spotrac_path = root / SPOTRAC_CAREER_EARNINGS_FILE
    bref_path = root / BREF_CAREER_SALARY_FILE
    spotrac_path.parent.mkdir(parents=True, exist_ok=True)
    spotrac.to_csv(spotrac_path, index=False)
    bref.to_csv(bref_path, index=False)


def test_career_earnings_parsers_handle_public_tables():
    spotrac_html = b"""
    <table><tr><th>Rank</th><th>Player</th><th>Pos</th><th>Draft</th><th>YOE</th><th>Teams</th><th>Earnings</th></tr>
    <tr><td>1</td><td>Alex Sample</td><td>SP</td><td>2000-R1</td><td>12.0</td><td>NYY: $1.00M</td><td>$485,159,552</td></tr></table>
    """
    bref_html = b"""
    <table><tr><th>Rank</th><th>Player</th><th>Career Salary</th></tr>
    <tr><td>1</td><td>Alex&nbsp;Sample</td><td>$399,285,104</td></tr></table>
    """
    spotrac = parse_spotrac_career_earnings(spotrac_html)
    bref = parse_bref_career_salary(bref_html)
    assert spotrac.iloc[0]["career_earnings_usd"] == 485159552
    assert bref.iloc[0]["player_name"] == "Alex Sample"
    assert bref.iloc[0]["career_salary_usd"] == 399285104


def test_superstar_tail_uses_empirical_top100_when_present(tmp_path):
    _write_top_tail_fixture(tmp_path)
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    tail = pd.read_csv(out / "superstar_tail_inputs.csv")
    row = tail[tail["metric"] == "superstar_career_earnings_distribution"].iloc[0]
    assert row["distribution_type"] == "empirical_top100_p10_median_p90"
    assert row["player_count"] == 100
    assert row["observed_max"] == 500000000
    validate_outputs(out, tmp_path)


def test_missing_top_tail_keeps_documented_assumption(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    tail = pd.read_csv(out / "superstar_tail_inputs.csv")
    row = tail[tail["metric"] == "superstar_career_earnings_distribution"].iloc[0]
    assert row["distribution_type"] == "triangular"
    assert row["needs_upgrade"] in [True, "True", "true", 1]
    validate_outputs(out, tmp_path)
