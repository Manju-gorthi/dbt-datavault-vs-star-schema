import json
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dvstar.pipeline import run_all  # noqa: E402


@pytest.fixture(scope="session")
def warehouse(tmp_path_factory):
    """Generate the data and run the three daily loads once for the whole test session."""
    base = tmp_path_factory.mktemp("dv")
    raw, db = base / "raw", base / "wh" / "retail.duckdb"
    run_all(raw, db)
    return {"raw": raw, "db": db, "truth": json.loads((raw / "ground_truth.json").read_text())["days"]}


@pytest.fixture
def con(warehouse):
    c = duckdb.connect(str(warehouse["db"]), read_only=True)
    yield c
    c.close()
