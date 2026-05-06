import pandas as pd
import pytest

from baseball_upside.acquire import build_all
from baseball_upside.salary_escalation import (
    AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH,
    AP_CURRENT_CBA_AVG_SALARY_GROWTH,
    CBT_THRESHOLD_BY_YEAR,
    MINIMUM_SALARY_BY_YEAR,
    salary_escalation_inputs,
)
from baseball_upside.validate import ValidationError, validate_outputs


def test_salary_escalation_fallback_row_is_ordered(tmp_path):
    df = salary_escalation_inputs(tmp_path)
    row = df.iloc[0]
    assert row["metric"] == "salary_escalation_projection_v1"
    assert 0 <= row["low"] <= row["mode"] <= row["high"] < 0.12
    assert row["mode"] == AP_2026_CURRENT_YEAR_AVG_SALARY_GROWTH
    assert row["high"] == AP_CURRENT_CBA_AVG_SALARY_GROWTH
    assert row["needs_upgrade"] == True


def test_salary_escalation_output_builds_with_model_ready(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    df = pd.read_csv(out / "salary_escalation_inputs.csv")
    row = df.iloc[0]
    assert 0 <= row["low"] <= row["mode"] <= row["high"] < 0.12
    assert row["input_type"] == "assumption_proxy"
    validate_outputs(out, tmp_path)


def test_cba_anchor_constants_cover_required_years():
    assert MINIMUM_SALARY_BY_YEAR[2022] == 700000
    assert MINIMUM_SALARY_BY_YEAR[2026] == 780000
    assert min(MINIMUM_SALARY_BY_YEAR) <= 1990
    assert max(MINIMUM_SALARY_BY_YEAR) >= 2026
    assert CBT_THRESHOLD_BY_YEAR[2003] == 117000000
    assert CBT_THRESHOLD_BY_YEAR[2026] == 244000000


def test_salary_escalation_validation_rejects_core_revenue_row(tmp_path):
    out = tmp_path / "outputs" / "model_ready"
    build_all(project_root=tmp_path, output_dir=out)
    path = out / "salary_escalation_inputs.csv"
    df = pd.read_csv(path)
    df.loc[0, "metric"] = "league_revenue_growth_core"
    df.loc[0, "input_type"] = "derived"
    df.to_csv(path, index=False)
    with pytest.raises(ValidationError, match="revenue rows"):
        validate_outputs(out, tmp_path)
