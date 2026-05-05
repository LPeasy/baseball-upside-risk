from pathlib import Path

from baseball_upside.schemas import EXPECTED_OUTPUTS, REQUIRED_METADATA, required_columns
from baseball_upside.validate import validate_manual_sources


def test_schemas_load():
    assert "transition_probabilities.csv" in EXPECTED_OUTPUTS
    for filename in EXPECTED_OUTPUTS:
        cols = required_columns(filename)
        assert "record_id" in cols
        for col in REQUIRED_METADATA:
            assert col in cols


def test_manual_source_tables_validate():
    validate_manual_sources(Path.cwd())
