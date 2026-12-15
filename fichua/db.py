"""Tiny database layer: one API over SQLite (local) and Postgres (Supabase / AWS RDS).

Write SQL once with `:name` parameters. Results are plain dicts with JSON-friendly
values (dates -> ISO strings, decimals -> float, binary -> bytes) so both engines behave
the same. No ORM on purpose: the schema in `schema.sql` is plain, portable Postgres SQL.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from .config import settings

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_KEY = "_schema"  # settings row: the schema_version() the database last ran (an "_" key: off the Settings page)
MIGRATION_LOCK = int.from_bytes(b"fichua", "big")  # Postgres advisory lock: one start-up migrates at a time
_PARAM = re.compile(r"(?<![:\w]):([a-zA-Z_]\w*)")

# Columns added after the first release. Postgres and SQLite differ in how "add if missing"
# works, so they are applied here instead of in schema.sql. Append only; never edit old lines.
COLUMN_MIGRATIONS: list[tuple[str, str, str]] = [
    ("media", "thumb", "BYTEA"),
    ("bookings", "rooms", "INTEGER DEFAULT 1"),
    ("booking_nights", "units", "INTEGER DEFAULT 1"),
    ("messages", "template", "TEXT"),
    ("messages", "params", "TEXT"),
    ("hotels", "status", "TEXT DEFAULT 'live'"),
    ("hotels", "owner_id", "TEXT"),
    ("hotels", "commission_pct", "NUMERIC(5,2)"),
    ("hotels", "phone", "TEXT"),
    ("hotels", "whatsapp", "TEXT"),
    ("hotels", "email", "TEXT"),
    ("hotels", "area", "TEXT"),
    ("hotels", "cancellation_policy", "TEXT DEFAULT 'flexible'"),
    ("hotels", "children_allowed", "BOOLEAN DEFAULT TRUE"),
    ("hotels", "pets_allowed", "BOOLEAN DEFAULT FALSE"),
    ("hotels", "smoking_allowed", "BOOLEAN DEFAULT FALSE"),
    ("hotels", "review_note", "TEXT"),
    ("hotels", "submitted_at", "TIMESTAMP"),
    ("hotels", "approved_at", "TIMESTAMP"),
    ("hotels", "plan", "TEXT DEFAULT 'listing'"),
    ("hotels", "manager_free_until", "DATE"),
    ("hotels", "terms_accepted_at", "TIMESTAMP"),
    ("room_types", "total_rooms", "INTEGER"),
    ("room_types", "base_price", "NUMERIC(10,2)"),
    ("room_types", "weekend_price", "NUMERIC(10,2)"),
    ("room_types", "room_kind", "TEXT"),
    ("bookings", "source", "TEXT DEFAULT 'fichua'"),
    ("bookings", "payment_status", "TEXT DEFAULT 'n/a'"),
    ("bookings", "hold_expires_at", "TIMESTAMP"),
    ("bookings", "paid_at", "TIMESTAMP"),
    ("bookings", "commission_pct", "NUMERIC(5,2)"),
    ("bookings", "commission_amount", "NUMERIC(10,2)"),
    ("bookings", "payout_amount", "NUMERIC(10,2)"),
    ("bookings", "offline_source", "TEXT"),
    ("bookings", "guest_language", "TEXT"),
    ("bookings", "stripe_session_id", "TEXT"),
    # The host guests meet, shown only once the owner ticks consent (Briefs 1 and 2).
    ("hotels", "host_name", "TEXT"),
    ("hotels", "host_role", "TEXT"),
    ("hotels", "host_languages", "TEXT"),
    ("hotels", "host_welcome", "TEXT"),
    ("hotels", "host_consent_at", "TIMESTAMP"),
    # The business behind the hotel, printed on guests' receipts.
    ("hotels", "legal_name", "TEXT"),
    ("hotels", "tax_id", "TEXT"),
    # Who the guest's invoice is for, when they book for work (Brief 2, D3).
    ("bookings", "invoice_company", "TEXT"),
    ("bookings", "invoice_tax_id", "TEXT"),
    ("bookings", "invoice_address", "TEXT"),
    ("bookings", "invoice_reference", "TEXT"),
    # The kind of place travellers choose from (Brief 3 v3), its "good for" tags, and how it runs.
    ("hotels", "category", "TEXT"),
    ("hotels", "category_also", "TEXT"),
    ("hotels", "good_for", "TEXT"),
    ("hotels", "practice_people", "TEXT"),
    ("hotels", "practice_place", "TEXT"),
    ("hotels", "practice_money", "TEXT"),
    # Synthetic places used to show how Fichua works: labelled "Demo place", never "Reviewed" (design review F01).
    ("hotels", "is_demo", "BOOLEAN"),
    # Step 2 of the December brief (5 Dec 2026): how each check was done (in person or remotely) and the evidence
    # travellers read; then the team's reasons for choosing the place, signed and dated after the visit.
    ("hotel_checks", "method", "TEXT"),
    ("hotel_checks", "evidence", "TEXT"),
    ("hotels", "why_chosen", "TEXT"),
    ("hotels", "why_by", "TEXT"),
    ("hotels", "why_on", "DATE"),
    # Mobile money through PawaPay (8 Dec 2026). What the traveller paid in the place's currency, and the refund
    # sent back to the wallet that paid (sending | done | failed); `refund_attempts` makes each try's id.
    ("payments", "local_amount", "NUMERIC(14,2)"),
    ("payments", "local_currency", "TEXT"),
    ("payments", "refund_ref", "TEXT"),
    ("payments", "refund_status", "TEXT"),
    ("payments", "refund_note", "TEXT"),
    ("payments", "refund_attempts", "INTEGER DEFAULT 0"),
    # A mobile money payment the booking couldn't keep (paid twice, or after its room was taken: 15 Dec 2026) goes
    # straight back: PawaPay's refund id, and sending | done | failed.
    ("mobile_checkouts", "refund_ref", "TEXT"),
    ("mobile_checkouts", "refund_status", "TEXT"),
    # The host's share sent by mobile money: PawaPay's payout id, the amount in local currency and where it went.
    ("payouts", "provider_ref", "TEXT"),
    ("payouts", "local_amount", "NUMERIC(14,2)"),
    ("payouts", "local_currency", "TEXT"),
    ("payouts", "paid_to", "TEXT"),                       # network and number, e.g. MTN_MOMO_RWA 250783456789
    ("payouts", "attempts", "INTEGER DEFAULT 0"),
    # Where the host's payouts go, recorded by Fichua's team (not the partner) after checking it.
    ("hotels", "payout_network", "TEXT"),                 # PawaPay's code, e.g. MTN_MOMO_RWA
    ("hotels", "payout_phone", "TEXT"),                   # digits with the country code, e.g. 250783456789
    ("hotels", "payout_name", "TEXT"),                    # the name on the account
    # Taxes on stays (8 Dec 2026, services/taxes.py). The price before taxes and the taxes added to it; total_price
    # stays what the traveller pays. Old bookings have no room_total: their total had no taxes added.
    ("bookings", "room_total", "NUMERIC(10,2)"),
    ("bookings", "tax_total", "NUMERIC(10,2) DEFAULT 0"),
    # Set by the team: the place charges VAT (registered for it), and in Côte d'Ivoire its class for the night tax.
    ("hotels", "vat_registered", "BOOLEAN"),
    ("hotels", "tax_class", "TEXT"),
]

# Run on every start, so each must be safe to repeat. The synthetic seed (no owner, no phone, never approved,
# loaded before 27 Nov 2026) is marked demo once; places listed later are never touched.
DATA_MIGRATIONS: list[str] = [
    "UPDATE hotels SET is_demo = TRUE WHERE is_demo IS NULL AND owner_id IS NULL AND phone IS NULL "
    "AND approved_at IS NULL AND created_at < '2026-11-27'",
]


def utcnow() -> datetime:
    """Naive UTC timestamp — what both engines store in TIMESTAMP columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _clean(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, memoryview):
        return value.tobytes()
    return value


def _sqlite_param(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, bool):
        return int(value)
    return value


class Connection:
    """Wraps a DB-API connection with `all / one / scalar / run / run_many`."""

    def __init__(self, raw: Any, dialect: str):
        self.raw = raw
        self.dialect = dialect

    def _prepare(self, sql: str, params: Mapping[str, Any] | None):
        params = dict(params or {})
        if self.dialect == "postgres":
            return _PARAM.sub(r"%(\1)s", sql), params
        return sql, {k: _sqlite_param(v) for k, v in params.items()}

    def _rows(self, cursor) -> list[dict]:
        if cursor.description is None:
            return []
        cols = [c[0] for c in cursor.description]
        return [{c: _clean(v) for c, v in zip(cols, row)} for row in cursor.fetchall()]

    def all(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict]:
        cur = self.raw.cursor()
        cur.execute(*self._prepare(sql, params))
        return self._rows(cur)

    def one(self, sql: str, params: Mapping[str, Any] | None = None) -> dict | None:
        rows = self.all(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: Mapping[str, Any] | None = None) -> Any:
        row = self.one(sql, params)
        return next(iter(row.values())) if row else None

    def run(self, sql: str, params: Mapping[str, Any] | None = None) -> int:
        cur = self.raw.cursor()
        cur.execute(*self._prepare(sql, params))
        return cur.rowcount

    def run_many(self, sql: str, rows: Iterable[Mapping[str, Any]]) -> None:
        rows = list(rows)
        if not rows:
            return
        query, _ = self._prepare(sql, rows[0])
        if self.dialect == "sqlite":
            rows = [{k: _sqlite_param(v) for k, v in r.items()} for r in rows]
        self.raw.cursor().executemany(query, rows)

    def lock_clause(self) -> str:
        """Row-lock suffix for SELECTs that guard inventory or money (Postgres only)."""
        return " FOR UPDATE" if self.dialect == "postgres" else ""

    def in_params(self, values: Iterable[Any], prefix: str = "p") -> tuple[str, dict]:
        """`IN (...)` placeholders + params for a list of values."""
        params = {f"{prefix}{i}": v for i, v in enumerate(values)}
        return ", ".join(f":{k}" for k in params) or "NULL", params


def schema_version(sql: str) -> str:
    """Changes whenever schema.sql or the migrations above change."""
    return hashlib.sha256((sql + repr(COLUMN_MIGRATIONS) + repr(DATA_MIGRATIONS)).encode()).hexdigest()[:16]


class Database:
    def __init__(self, url: str):
        self.url = url
        self.dialect = "sqlite" if url.startswith("sqlite") else "postgres"
        self._migrated = not settings.auto_migrate
        self._migrating = threading.Lock()

    def _open(self):
        if not self._migrated:
            with self._migrating:  # requests arriving meanwhile wait for it; a failed one is tried again next time
                if not self._migrated:
                    self.migrate()  # opens its own connection (_open_raw), never this one
                    self._migrated = True
        return self._open_raw()

    def _open_raw(self):
        if self.dialect == "sqlite":
            path = self.url.split("sqlite:///", 1)[1]
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            raw = sqlite3.connect(path, timeout=10)
            raw.execute("PRAGMA foreign_keys = ON")
            return raw
        import psycopg  # imported lazily so local SQLite dev needs no Postgres driver

        # prepare_threshold=None keeps us compatible with Supabase's pgbouncer pooler.
        return psycopg.connect(self.url, prepare_threshold=None, connect_timeout=10)

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        """One transaction: commits on success, rolls back on error."""
        raw = self._open()
        try:
            yield Connection(raw, self.dialect)
            raw.commit()
        except Exception:
            raw.rollback()
            raise
        finally:
            raw.close()

    def _existing_columns(self, raw, table: str) -> set[str]:
        if self.dialect == "sqlite":
            return {row[1] for row in raw.execute(f"PRAGMA table_info({table})").fetchall()}
        cur = raw.cursor()
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = %s", (table,))
        return {row[0] for row in cur.fetchall()}

    def _stored_version(self, raw) -> str | None:
        if self.dialect == "sqlite":
            found = raw.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'settings'").fetchone()
        else:
            found = raw.execute("SELECT to_regclass('settings')").fetchone()[0]
        row = raw.execute(f"SELECT value FROM settings WHERE key = '{SCHEMA_KEY}'").fetchone() if found else None
        return row[0] if row else None

    def migrate(self) -> None:
        """Bring the database up to schema.sql and the migrations above. It runs at each process's first connection
        (each cold start on Vercel) but does the work only when they changed since the database last ran them, and on
        Postgres one process at a time (13 Dec 2026). Two cold starts migrating at once can deadlock, the likely cause
        of the occasional errors crawlers got that day: CREATE INDEX IF NOT EXISTS locks its table against writes even
        when the index exists, and each then waits for the other to write to hotels (DATA_MIGRATIONS)."""
        sql = SCHEMA_PATH.read_text(encoding="utf-8")
        version = schema_version(sql)
        raw = self._open_raw()
        try:
            if self.dialect == "postgres":
                raw.execute(f"SELECT pg_advisory_xact_lock({MIGRATION_LOCK})")  # held until commit or rollback
            if self._stored_version(raw) == version:
                raw.commit()
                return
            if self.dialect == "sqlite":
                raw.executescript(sql)
            else:
                raw.execute(sql)
            cache: dict[str, set[str]] = {}
            for table, column, ddl in COLUMN_MIGRATIONS:
                cols = cache.setdefault(table, self._existing_columns(raw, table))
                if column not in cols:
                    raw.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
                    cols.add(column)
            for statement in DATA_MIGRATIONS:
                raw.execute(statement)
            raw.execute(f"INSERT INTO settings (key, value) VALUES ('{SCHEMA_KEY}', '{version}') "
                        "ON CONFLICT (key) DO UPDATE SET value = excluded.value")
            raw.commit()
        finally:
            raw.close()


db = Database(settings.database_url)
