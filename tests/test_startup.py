"""Start-up schema updates (13 Dec 2026): done once per schema version, one process at a time on Postgres, so two cold
starts can no longer deadlock and turn a visitor's page into an error (fichua/db.py)."""
import sqlite3
import threading
import time

import pytest

from fichua import db as dbmod
from fichua.db import Database

VERSION = dbmod.schema_version(dbmod.SCHEMA_PATH.read_text(encoding="utf-8"))


def tables(path) -> set[str]:
    with sqlite3.connect(path) as raw:
        return {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def stored(path) -> str | None:
    with sqlite3.connect(path) as raw:
        row = raw.execute("SELECT value FROM settings WHERE key = '_schema'").fetchone()
    return row[0] if row else None


def test_the_schema_runs_once_per_version(tmp_path):
    path = tmp_path / "start.db"
    d = Database(f"sqlite:///{path.as_posix()}")
    d.migrate()
    assert "hotels" in tables(path) and stored(path) == VERSION
    with sqlite3.connect(path) as raw:
        raw.execute("DROP TABLE login_attempts")  # something the schema would bring back
    d.migrate()
    assert "login_attempts" not in tables(path)  # same version: nothing ran
    with sqlite3.connect(path) as raw:
        raw.execute("UPDATE settings SET value = 'older' WHERE key = '_schema'")
    d.migrate()
    assert "login_attempts" in tables(path) and stored(path) == VERSION  # a new version runs, once


class FakePostgres:
    """Records what a migration sends; answers the checks it makes."""

    def __init__(self, version):
        self.version, self.sent, self.committed = version, [], False

    def execute(self, sql, params=None):
        self.sent.append(sql)
        rows = []
        if "to_regclass" in sql:
            rows = [("settings",)]
        elif sql.startswith("SELECT value FROM settings") and self.version:
            rows = [(self.version,)]
        elif sql.startswith("SELECT column_name"):
            rows = [(column,) for table, column, _ in dbmod.COLUMN_MIGRATIONS if table == params[0]]
        self.last = Rows(rows)
        return self.last

    def cursor(self):
        return self

    def fetchall(self):  # as the cursor _existing_columns asks for
        return self.last.rows

    def commit(self):
        self.committed = True

    def close(self):
        pass


class Rows:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


@pytest.mark.parametrize("current", [True, False])
def test_on_postgres_one_start_up_migrates_at_a_time(current, monkeypatch):
    fake = FakePostgres(VERSION if current else "older")
    d = Database("postgresql://fichua.invalid/db")
    monkeypatch.setattr(d, "_open_raw", lambda: fake)
    d.migrate()
    assert fake.sent[0] == f"SELECT pg_advisory_xact_lock({dbmod.MIGRATION_LOCK})" and fake.committed
    ran_schema = any("CREATE TABLE IF NOT EXISTS" in s for s in fake.sent)
    saved = [s for s in fake.sent if s.startswith("INSERT INTO settings") and VERSION in s]
    if current:  # the lock and two checks; nothing that locks a table
        assert not ran_schema and not saved and len(fake.sent) == 3
    else:
        assert ran_schema and saved and fake.sent[-1] == saved[0]


def test_requests_wait_for_the_migration_and_a_failed_one_is_tried_again(tmp_path, monkeypatch):
    d = Database(f"sqlite:///{(tmp_path / 'wait.db').as_posix()}")
    runs = []

    def slow():
        runs.append(1)
        time.sleep(0.2)
        if len(runs) == 1:
            raise RuntimeError("deadlock detected")  # the first try fails

    monkeypatch.setattr(d, "migrate", slow)
    with pytest.raises(RuntimeError):
        d._open()
    opened = []
    threads = [threading.Thread(target=lambda: opened.append(d._open().close())) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(runs) == 2 and len(opened) == 8  # tried again once, while seven others waited for it
