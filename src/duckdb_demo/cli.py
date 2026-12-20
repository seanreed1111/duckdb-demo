"""Command line for the demo: `duckdb-demo --help`."""

import argparse
import sys
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import duckdb

from duckdb_demo import db

DEFAULT_DB = Path("library.duckdb")


def _cmd_init(con: duckdb.DuckDBPyConnection, _args: argparse.Namespace) -> None:
    n = db.load_sample_data(con)
    print(f"Database ready with {n} books.")


def _cmd_books(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    for b in db.list_books(con, author=args.author):
        print(f"{b.id:>3}  {b.title:<30} {b.author:<20} {b.country or '-':<8} {b.year}  {b.price}")


def _cmd_stats(con: duckdb.DuckDBPyConnection, _args: argparse.Namespace) -> None:
    for s in db.author_stats(con):
        print(f"{s.author:<20} books={s.books}  avg_price={s.avg_price}")


def _cmd_add(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    book = db.Book(title=args.title, author=args.author, year=args.year, price=args.price)
    new_id = db.add_book(con, book, country=args.country)
    print(f"Added book {new_id}: {args.title}")


def _cmd_discount(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    n = db.apply_discount(con, before_year=args.before, percent=args.percent)
    print(f"Discounted {n} books by {args.percent}%.")


def _cmd_sql(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    con.sql(args.query).show()


def _cmd_export(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    for path in db.export_db(con, args.directory, fmt=args.format):
        print(path)


def _cmd_import(con: duckdb.DuckDBPyConnection, args: argparse.Namespace) -> None:
    db.import_db(con, args.directory)
    print(f"Imported {db.count_books(con)} books from {args.directory}.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="duckdb-demo", description=__doc__)
    parser.add_argument(
        "--db", type=Path, default=DEFAULT_DB, help=f"database file (default: {DEFAULT_DB})"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the schema and load the sample CSVs").set_defaults(
        func=_cmd_init, write=True
    )

    p = sub.add_parser("books", help="list books")
    p.add_argument("--author")
    p.set_defaults(func=_cmd_books, write=False)

    sub.add_parser("stats", help="book count and average price per author").set_defaults(
        func=_cmd_stats, write=False
    )

    p = sub.add_parser("add", help="add a book")
    p.add_argument("title")
    p.add_argument("author")
    p.add_argument("--year", type=int)
    p.add_argument("--price", type=Decimal, required=True)
    p.add_argument("--country", help="used only if the author is new")
    p.set_defaults(func=_cmd_add, write=True)

    p = sub.add_parser("discount", help="cut prices of books published before a year")
    p.add_argument("--before", type=int, required=True)
    p.add_argument("--percent", type=Decimal, default=Decimal(10))
    p.set_defaults(func=_cmd_discount, write=True)

    p = sub.add_parser("sql", help="run any SQL and print the result")
    p.add_argument("query")
    p.set_defaults(func=_cmd_sql, write=True)

    p = sub.add_parser("export", help="dump the database to a folder (diffable in git)")
    p.add_argument("directory", type=Path)
    p.add_argument("--format", choices=["csv", "parquet"], default="csv")
    p.set_defaults(func=_cmd_export, write=False)

    p = sub.add_parser("import", help="rebuild an empty database from an export folder")
    p.add_argument("directory", type=Path)
    p.set_defaults(func=_cmd_import, write=True)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.write and not args.db.exists():
        print(f"{args.db} does not exist; run `duckdb-demo init` first.", file=sys.stderr)
        return 1
    try:
        # closing the connection checkpoints, so the .duckdb file is complete afterwards
        with db.connect(args.db, read_only=not args.write) as con:
            args.func(con, args)
    except duckdb.Error as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
