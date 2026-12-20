from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from duckdb_demo import db


def test_load_sample_data_counts_books(con: duckdb.DuckDBPyConnection) -> None:
    assert db.count_books(con) == 4


def test_load_sample_data_is_idempotent(con: duckdb.DuckDBPyConnection) -> None:
    assert db.load_sample_data(con) == 4


def test_list_books_joins_country(con: duckdb.DuckDBPyConnection) -> None:
    books = db.list_books(con, author="William Gibson")
    assert [b.title for b in books] == ["Neuromancer", "Count Zero"]
    assert {b.country for b in books} == {"Canada"}


def test_author_stats(con: duckdb.DuckDBPyConnection) -> None:
    stats = db.author_stats(con)
    assert stats[0] == db.AuthorStats("William Gibson", 2, Decimal("8.25"))
    assert len(stats) == 3


def test_add_book_creates_author_and_next_id(con: duckdb.DuckDBPyConnection) -> None:
    book = db.Book(title="Excession", author="Iain M. Banks", year=1996, price=Decimal("9.50"))
    assert db.add_book(con, book, country="UK") == 5
    [added] = db.list_books(con, author="Iain M. Banks")
    assert added.country == "UK"
    assert added.price == Decimal("9.50")


def test_add_book_rolls_back_on_error(con: duckdb.DuckDBPyConnection) -> None:
    bad = db.Book(title="Too pricey", author="New Author", year=2000, price=Decimal("123456"))
    with pytest.raises(duckdb.Error):
        db.add_book(con, bad)
    rows = con.execute("SELECT count(*) FROM authors WHERE name = 'New Author'").fetchall()
    assert rows == [(0,)]


def test_apply_discount(con: duckdb.DuckDBPyConnection) -> None:
    assert db.apply_discount(con, before_year=1970, percent=Decimal(10)) == 2
    [dune] = [b for b in db.list_books(con) if b.title == "Dune"]
    assert dune.price == Decimal("8.99")


def test_data_survives_reopening(db_path: Path) -> None:
    with db.connect(db_path) as con:
        db.load_sample_data(con)
    assert not Path(f"{db_path}.wal").exists()
    with db.connect(db_path, read_only=True) as con:
        assert db.count_books(con) == 4


def test_read_only_connection_rejects_writes(con: duckdb.DuckDBPyConnection, db_path: Path) -> None:
    con.close()
    with db.connect(db_path, read_only=True) as ro, pytest.raises(duckdb.Error):
        ro.execute("DELETE FROM books")


@pytest.mark.parametrize("fmt", ["csv", "parquet"])
def test_export_then_import_round_trips(
    con: duckdb.DuckDBPyConnection, tmp_path: Path, fmt: str
) -> None:
    db.apply_discount(con, before_year=1970, percent=Decimal(10))
    export_dir = tmp_path / "export"
    files = {p.name for p in db.export_db(con, export_dir, fmt=fmt)}
    assert {"schema.sql", "load.sql", f"books.{fmt}", f"authors.{fmt}"} <= files

    with db.connect(tmp_path / "rebuilt.duckdb") as rebuilt:
        db.import_db(rebuilt, export_dir)
        assert db.list_books(rebuilt) == db.list_books(con)


def test_export_rejects_unknown_format(con: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported"):
        db.export_db(con, tmp_path / "x", fmt="xml")


def test_sql_string_escapes_quotes() -> None:
    assert db.sql_string("it's") == "'it''s'"
