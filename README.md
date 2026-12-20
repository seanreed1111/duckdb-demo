# DuckDB basics: a database file you keep in a repo

DuckDB is an in-process SQL database. It needs no server: the whole database is one
file on disk, which makes it easy to keep in a git repo. It is built for analytics,
and it can query CSV, Parquet and JSON files directly.

This folder has two parts:

- **The demo project** (`duckdb-demo`): a small uv project that keeps a books database
  in `library.duckdb`, with a command-line tool, tests and a text export for git.
- **The shell tutorial** (sections 1 to 7): DuckDB basics in the `duckdb` shell, using a
  separate `tutorial.duckdb` file so it does not touch the demo database.

Tested with DuckDB v2.0.1, Python 3.12+ and uv. Run every command from this folder.

**Do you need DuckDB installed?** Not for the demo project. The `duckdb` Python package
brings its own copy of the database engine, so `uv sync` is all the Python code needs.
The shell tutorial uses the `duckdb` command-line tool, which you install separately:
see [Appendix: install the DuckDB CLI in WSL](#appendix-install-the-duckdb-cli-in-wsl).

## Contents

- [The demo project](#the-demo-project)
  - [Set up](#set-up)
  - [Try it](#try-it)
  - [Layout](#layout)
  - [Develop](#develop)
  - [A git workflow for the database](#a-git-workflow-for-the-database)
- Shell tutorial
  - [1. Create the database file](#1-create-the-database-file)
  - [2. Create a table and insert rows](#2-create-a-table-and-insert-rows)
  - [3. Query a CSV file directly, then load it](#3-query-a-csv-file-directly-then-load-it)
  - [4. Query it](#4-query-it)
  - [5. Write results out](#5-write-results-out)
  - [6. Use the same file from Python](#6-use-the-same-file-from-python)
  - [7. Keeping the file in git](#7-keeping-the-file-in-git)
    - [Alternative: commit text, rebuild the file](#alternative-commit-text-rebuild-the-file)
- [Cheat sheet](#cheat-sheet)
- [Appendix: install the DuckDB CLI in WSL](#appendix-install-the-duckdb-cli-in-wsl)

## The demo project

### Set up

```bash
uv sync                    # creates .venv and installs duckdb-demo in editable mode
uv run duckdb-demo --help
```

### Try it

```bash
uv run duckdb-demo init                      # create library.duckdb from the sample CSVs
uv run duckdb-demo books                     # list books, with each author's country
uv run duckdb-demo stats                     # book count and average price per author
uv run duckdb-demo add "Excession" "Iain M. Banks" --year 1996 --price 9.50 --country UK
uv run duckdb-demo discount --before 1970 --percent 10
uv run duckdb-demo sql "SELECT country, count(*) FROM books_with_country GROUP BY ALL"
uv run duckdb-demo export export             # dump to export/ as CSV + SQL
uv run duckdb-demo --db rebuilt.duckdb import export   # rebuild a new file from export/
```

`--db FILE` picks the database file (default `library.duckdb`). It goes before the
subcommand. Commands that only read (`books`, `stats`, `export`) open the file read-only,
and every command closes its connection when it finishes, so the `.duckdb` file is
complete and ready to commit.

### Layout

```text
pyproject.toml                    hatchling build, ruff, ty, pytest config
library.duckdb                    the database (commit it)
export/                           text dump of the database (commit it, for diffs)
src/duckdb_demo/
    db.py                         schema and all database operations
    cli.py                        the duckdb-demo command
    data/authors.csv, books.csv   sample data, shipped in the wheel
    tests/                        pytest tests (left out of the wheel and sdist)
```

`db.py` shows the main patterns:

- `?` placeholders for values (`con.execute(sql, [params])`), never string formatting.
- `read_csv(?)` to load a file straight into a table, with `ON CONFLICT DO NOTHING`
  so `init` can run twice.
- An explicit `BEGIN` / `COMMIT` / `ROLLBACK` transaction in `add_book`.
- A view (`books_with_country`) stored in the database file.
- `UPDATE ... RETURNING` to report how many rows changed.
- `EXPORT DATABASE` / `IMPORT DATABASE` for a git-friendly text copy.

### Develop

```bash
uv run pytest              # 16 tests, each against a temporary database file
uv run ruff check
uv run ruff format
uv run ty check
uv build                   # wheel + sdist in dist/
```

### A git workflow for the database

1. Change data with `duckdb-demo` or your own code. Close connections when you finish.
2. Refresh the text copy: `rm -rf export && uv run duckdb-demo export export`.
3. Commit `library.duckdb` and `export/` together. Review changes with `git diff export/`.

If `library.duckdb` is ever lost, or a DuckDB upgrade can't read it, rebuild it from the
text copy: `uv run duckdb-demo --db library.duckdb import export` (start with no
`library.duckdb` file).

## 1. Create the database file

```bash
duckdb tutorial.duckdb
```

If `tutorial.duckdb` does not exist, DuckDB creates it. You are now in the DuckDB shell.
Quit with `.quit` or Ctrl-D. Running `duckdb` with no file name gives an in-memory
database that disappears when you exit, so always pass the file name.

To run one statement without opening the shell:

```bash
duckdb tutorial.duckdb -c "SELECT 42"
```

## 2. Create a table and insert rows

```sql
CREATE TABLE authors (name VARCHAR PRIMARY KEY, country VARCHAR);

INSERT INTO authors VALUES
    ('Frank Herbert', 'USA'),
    ('William Gibson', 'Canada'),
    ('Ursula K. Le Guin', 'USA');
```

## 3. Query a CSV file directly, then load it

DuckDB can read a file without importing it first:

```sql
SELECT * FROM 'src/duckdb_demo/data/books.csv';
DESCRIBE SELECT * FROM 'src/duckdb_demo/data/books.csv';   -- shows the column types it inferred
```

To store the data in the database, create a table from the file:

```sql
CREATE TABLE books AS SELECT * FROM read_csv('src/duckdb_demo/data/books.csv');
SHOW TABLES;
```

`read_parquet('...')` and `read_json('...')` work the same way, and so do globs
such as `'data/*.csv'`.

## 4. Query it

```sql
-- aggregate
SELECT author, count(*) AS n, round(avg(price), 2) AS avg_price
FROM books
GROUP BY author
ORDER BY n DESC;

-- join
SELECT b.title, a.country
FROM books b
JOIN authors a ON a.name = b.author;

-- update
UPDATE books SET price = price * 0.9 WHERE year < 1970;

-- a view is a saved query, stored in the file too
CREATE VIEW gibson AS
SELECT title, year FROM books WHERE author = 'William Gibson';

FROM gibson;   -- DuckDB shorthand for SELECT * FROM gibson
```

## 5. Write results out

```sql
COPY books TO 'books.parquet' (FORMAT parquet);
COPY (SELECT * FROM gibson) TO 'gibson.csv' (HEADER);
```

## 6. Use the same file from Python

```bash
uv add duckdb   # in your own project; this one already has it
```

```python
import duckdb

with duckdb.connect("tutorial.duckdb") as con:
    rows = con.sql("SELECT title, price FROM books ORDER BY price").fetchall()
    print(rows)

    # use ? placeholders for values, never f-strings
    con.execute("INSERT INTO authors VALUES (?, ?)", ["Iain M. Banks", "UK"])
    con.sql("FROM authors").show()
```

`.df()` returns a pandas DataFrame and `.pl()` a Polars one, but only if that
library is installed. Pass `read_only=True` to `connect()` when you only read.

## 7. Keeping the file in git

The `.duckdb` file works in a repo, but a few things are worth knowing.

**Close or checkpoint before you commit.** While a connection is open, recent changes
can sit in a write-ahead log next to the file (`tutorial.duckdb.wal`). Closing the
connection folds the log back into the main file. To do it without closing, run:

```sql
CHECKPOINT;
```

Then ignore the log file so it never gets committed. Add this to `.gitignore`:

```gitignore
*.duckdb.wal
```

**Only one process can write at a time.** If the CLI has the file open, a Python
script that tries to write to it will fail with a lock error. Close one first.

**The file is binary.** `git diff` cannot show what changed, and every commit stores a
whole new copy. Even a tiny database takes about 1 MB, because DuckDB stores data in
fixed-size blocks. For a database that changes often or grows large, consider git LFS:

```bash
git lfs track "*.duckdb"
```

**Check the version.** A file written by a newer DuckDB may not open in an older one.
If other people or CI use the file, pin the same DuckDB version everywhere. To see
which version you have:

```sql
PRAGMA version;
```

### Alternative: commit text, rebuild the file

To get readable diffs and avoid version issues, commit an export instead of
(or as well as) the binary file:

```sql
EXPORT DATABASE 'export';                      -- CSV files by default
EXPORT DATABASE 'export' (FORMAT parquet);     -- smaller, keeps types exactly
```

This writes `export/schema.sql` (tables and views), `export/load.sql`
(the `COPY` statements) and one data file per table. To rebuild the database from the
export, start from an empty file:

```bash
duckdb tutorial.duckdb -c "IMPORT DATABASE 'export'"
```

With CSV export, `git diff` shows exactly which rows and schema changed.

## Cheat sheet

| Task | Command |
| --- | --- |
| Open or create a file | `duckdb tutorial.duckdb` |
| Run one statement | `duckdb tutorial.duckdb -c "..."` |
| Run a SQL script | `duckdb tutorial.duckdb < script.sql` |
| List tables | `SHOW TABLES;` or `.tables` |
| Show a table's columns | `DESCRIBE books;` |
| Read a file | `FROM 'file.csv'`, `read_parquet('f.parquet')` |
| Write a file | `COPY t TO 'out.parquet' (FORMAT parquet);` |
| Flush the WAL | `CHECKPOINT;` |
| Dump as text | `EXPORT DATABASE 'export';` |
| Rebuild from text | `IMPORT DATABASE 'export';` |
| Shell help | `.help` |

## Appendix: install the DuckDB CLI in WSL

You need this only for the shell tutorial. The Python code works without it.

DuckDB's command-line tool is one self-contained file, so installing it means downloading
that file and putting it in a folder on your `PATH`. No `sudo` is needed. These steps
install it in `~/.local/bin` (tested on Ubuntu in WSL 2).

1. Download the latest release for your CPU into an empty folder:

   ```bash
   mkdir -p ~/Downloads/duckdb-cli && cd ~/Downloads/duckdb-cli
   VERSION=$(curl -s https://api.github.com/repos/duckdb/duckdb/releases/latest \
     | grep -oP '"tag_name": "\K[^"]+')
   case "$(uname -m)" in x86_64) ARCH=amd64 ;; aarch64) ARCH=arm64 ;; esac
   echo "Installing DuckDB $VERSION for $ARCH"
   curl -fsSLO "https://github.com/duckdb/duckdb/releases/download/${VERSION}/duckdb-cli-linux-${ARCH}.tar.gz"
   ```

   The releases page is <https://github.com/duckdb/duckdb/releases> if you prefer to pick
   a version yourself.

2. Unpack it and install the binary:

   ```bash
   tar xzf "duckdb-cli-linux-${ARCH}.tar.gz"
   mkdir -p ~/.local/bin
   install -m 755 duckdb ~/.local/bin/duckdb
   ```

3. Make sure `~/.local/bin` is on your `PATH`. Ubuntu's `~/.profile` adds it at login
   if the folder exists, so open a new terminal and check:

   ```bash
   which duckdb          # should print /home/<you>/.local/bin/duckdb
   ```

   If it prints nothing, add this line to `~/.bashrc` and open a new terminal:

   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   ```

4. Check that it works:

   ```bash
   duckdb --version
   duckdb -c "SELECT 42 AS answer"
   ```

**To upgrade**, repeat steps 1 and 2. They overwrite the old binary.
**To uninstall**, run `rm ~/.local/bin/duckdb`.

Keep the CLI and the Python package on the same DuckDB version (`duckdb --version` and
`uv tree --depth 1`). A database file written by a newer DuckDB may not open in an
older one.
