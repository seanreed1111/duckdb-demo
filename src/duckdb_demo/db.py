"""Database operations for the demo: one DuckDB file that holds books and authors."""

from dataclasses import dataclass
from decimal import Decimal
from importlib import resources
from pathlib import Path

import duckdb

SCHEMA = """
CREATE TABLE IF NOT EXISTS authors (
    name    VARCHAR PRIMARY KEY,
    country VARCHAR
);

CREATE TABLE IF NOT EXISTS books (
    id     INTEGER PRIMARY KEY,
    title  VARCHAR NOT NULL,
    author VARCHAR NOT NULL REFERENCES authors (name),
    year   INTEGER,
    price  DECIMAL(6, 2) NOT NULL
);

CREATE OR REPLACE VIEW books_with_country AS
SELECT b.id, b.title, b.author, a.country, b.year, b.price
FROM books b
JOIN authors a ON a.name = b.author;
"""


@dataclass(frozen=True, slots=True)
class Book:
    title: str
    author: str
    year: int | None
    price: Decimal
    id: int | None = None
    country: str | None = None


@dataclass(frozen=True, slots=True)
class AuthorStats:
    author: str
    books: int
    avg_price: Decimal


def sample_data_dir() -> Path:
    """Folder of the CSV files shipped with the package."""
    return Path(str(resources.files("duckdb_demo") / "data"))


def sql_string(value: str) -> str:
    """Quote a value as a SQL string literal, for statements that take no parameters."""
    return "'" + value.replace("'", "''") + "'"


def connect(path: Path | str, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open the database file, creating it if needed. Use ':memory:' for a throwaway one."""
    return duckdb.connect(str(path), read_only=read_only)


def create_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(SCHEMA)


def load_sample_data(con: duckdb.DuckDBPyConnection, data_dir: Path | None = None) -> int:
    """Create the schema and load authors.csv and books.csv. Returns the number of books."""
    data_dir = data_dir or sample_data_dir()
    create_schema(con)
    con.execute(
        "INSERT INTO authors SELECT name, country FROM read_csv(?) ON CONFLICT DO NOTHING",
        [str(data_dir / "authors.csv")],
    )
    con.execute(
        """
        INSERT INTO books
        SELECT id, title, author, year, price FROM read_csv(?)
        ON CONFLICT DO NOTHING
        """,
        [str(data_dir / "books.csv")],
    )
    return count_books(con)


def count_books(con: duckdb.DuckDBPyConnection) -> int:
    row = con.execute("SELECT count(*) FROM books").fetchone()
    return 0 if row is None else int(row[0])


def list_books(con: duckdb.DuckDBPyConnection, author: str | None = None) -> list[Book]:
    query = "SELECT id, title, author, country, year, price FROM books_with_country"
    params: list[object] = []
    if author is not None:
        query += " WHERE author = ?"
        params.append(author)
    query += " ORDER BY id"
    return [
        Book(id=r[0], title=r[1], author=r[2], country=r[3], year=r[4], price=r[5])
        for r in con.execute(query, params).fetchall()
    ]


def author_stats(con: duckdb.DuckDBPyConnection) -> list[AuthorStats]:
    rows = con.execute(
        """
        SELECT author, count(*) AS books, CAST(avg(price) AS DECIMAL(6, 2)) AS avg_price
        FROM books
        GROUP BY author
        ORDER BY books DESC, author
        """
    ).fetchall()
    return [AuthorStats(author=r[0], books=r[1], avg_price=r[2]) for r in rows]


def add_book(con: duckdb.DuckDBPyConnection, book: Book, country: str | None = None) -> int:
    """Insert a book (and its author if new) in one transaction. Returns the new id."""
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute(
            "INSERT INTO authors VALUES (?, ?) ON CONFLICT DO NOTHING", [book.author, country]
        )
        row = con.execute(
            """
            INSERT INTO books
            SELECT coalesce(max(id), 0) + 1, ?, ?, ?, ? FROM books
            RETURNING id
            """,
            [book.title, book.author, book.year, book.price],
        ).fetchone()
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    if row is None:
        msg = "INSERT returned no id"
        raise RuntimeError(msg)
    return int(row[0])


def apply_discount(con: duckdb.DuckDBPyConnection, before_year: int, percent: Decimal) -> int:
    """Cut the price of books published before a year. Returns the number of rows changed."""
    factor = (Decimal(100) - percent) / Decimal(100)
    changed = con.execute(
        "UPDATE books SET price = round(price * ?, 2) WHERE year < ? RETURNING id",
        [factor, before_year],
    ).fetchall()
    return len(changed)


def checkpoint(con: duckdb.DuckDBPyConnection) -> None:
    """Write the write-ahead log into the main file, so the file alone is complete."""
    con.execute("CHECKPOINT")


def export_db(con: duckdb.DuckDBPyConnection, directory: Path, fmt: str = "csv") -> list[Path]:
    """Dump schema and data as text/Parquet files. Returns the files written."""
    if fmt not in {"csv", "parquet"}:
        msg = f"unsupported export format: {fmt}"
        raise ValueError(msg)
    con.execute(f"EXPORT DATABASE {sql_string(str(directory))} (FORMAT {fmt})")
    return sorted(directory.iterdir())


def import_db(con: duckdb.DuckDBPyConnection, directory: Path) -> None:
    """Rebuild an empty database from an export folder."""
    con.execute(f"IMPORT DATABASE {sql_string(str(directory))}")
