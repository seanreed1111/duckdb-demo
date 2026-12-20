from pathlib import Path

import pytest

from duckdb_demo.cli import main


def run(db_path: Path, *args: str) -> int:
    return main(["--db", str(db_path), *args])


def test_full_workflow(db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db_path, "init") == 0
    assert "4 books" in capsys.readouterr().out

    assert run(db_path, "add", "Excession", "Iain M. Banks", "--year", "1996",
               "--price", "9.50", "--country", "UK") == 0  # fmt: skip
    assert "Added book 5" in capsys.readouterr().out

    assert run(db_path, "discount", "--before", "1970") == 0
    assert "Discounted 2 books" in capsys.readouterr().out

    assert run(db_path, "stats") == 0
    assert "William Gibson       books=2" in capsys.readouterr().out

    assert run(db_path, "books", "--author", "Iain M. Banks") == 0
    assert "Excession" in capsys.readouterr().out

    export_dir = tmp_path / "export"
    assert run(db_path, "export", str(export_dir)) == 0
    assert (export_dir / "books.csv").exists()

    rebuilt = tmp_path / "rebuilt.duckdb"
    assert run(rebuilt, "import", str(export_dir)) == 0
    assert "Imported 5 books" in capsys.readouterr().out


def test_read_command_without_db_fails(db_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db_path, "books") == 1
    assert "run `duckdb-demo init` first" in capsys.readouterr().err
    assert not db_path.exists()


def test_sql_error_is_reported(db_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(db_path, "init")
    assert run(db_path, "sql", "SELECT * FROM nope") == 1
    assert "error:" in capsys.readouterr().err
