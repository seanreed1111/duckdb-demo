from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

from duckdb_demo import db


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "library.duckdb"


@pytest.fixture
def con(db_path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    """A file-backed database loaded with the sample data."""
    with db.connect(db_path) as connection:
        db.load_sample_data(connection)
        yield connection
