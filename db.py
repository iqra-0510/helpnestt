
# db.py - The memory of HelpNest (SQLite file: helpnest.db)

import os
import sqlite3
import json
from datetime import datetime
from pathlib import Path

# In Docker, we point HELPNEST_DB to a mounted folder
# so the data survives container restarts.
DB_PATH = Path(
    os.getenv("HELPNEST_DB", Path(__file__).parent / "helpnest.db")
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session TEXT,
    role TEXT,
    text TEXT,
    time TEXT
);

CREATE TABLE IF NOT EXISTS tool_calls(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session TEXT,
    tool TEXT,
    args TEXT,
    result TEXT,
    ok INTEGER,
    time TEXT
);

CREATE TABLE IF NOT EXISTS bookings(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session TEXT,
    customer_name TEXT,
    provider_id TEXT,
    slot TEXT,
    status TEXT,
    time TEXT
);

CREATE TABLE IF NOT EXISTS tickets(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session TEXT,
    booking_id TEXT,
    issue TEXT,
    priority TEXT,
    status TEXT,
    time TEXT
);
"""


def _add_column_if_missing(con, table, column):
    """Add a missing column to an old database without deleting data."""
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]

    if column not in cols:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")


def connect():
    """Open the database and create tables if they do not exist."""

    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)

    _add_column_if_missing(con, "bookings", "session")
    _add_column_if_missing(con, "tickets", "session")

    return con


def init_db():
    """Make sure the database file and its 4 tables exist."""
    connect().close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def save_message(session, role, text):
    with connect() as con:
        con.execute(
            "INSERT INTO messages(session, role, text, time) VALUES (?,?,?,?)",
            (session, role, text, now())
        )


def save_tool_call(session, tool, args, result):
    with connect() as con:
        con.execute(
            """INSERT INTO tool_calls
            (session, tool, args, result, ok, time)
            VALUES (?,?,?,?,?,?)""",
            (
                session,
                tool,
                json.dumps(args),
                json.dumps(result),
                int(bool(result.get("ok"))),
                now()
            )
        )


def attach_legacy_records_to_session(session):
    """Attach older booking/ticket rows to the chat session that logged their tool call."""
    import json

    with connect() as con:
        rows = con.execute(
            "SELECT tool, args FROM tool_calls WHERE session = ?",
            (session,)
        ).fetchall()

        for tool, raw_args in rows:
            try:
                args = json.loads(raw_args or "{}")
            except (TypeError, ValueError):
                continue

            if tool == "create_booking":
                con.execute(
                    """UPDATE bookings SET session = ?
                       WHERE session IS NULL
                         AND customer_name = ?
                         AND provider_id = ?
                         AND slot = ?
                         AND status = 'Confirmed'""",
                    (
                        session,
                        args.get("customer_name"),
                        str(args.get("provider_id", "")).upper(),
                        args.get("slot"),
                    )
                )

            elif tool == "create_ticket":
                con.execute(
                    """UPDATE tickets SET session = ?
                       WHERE session IS NULL
                         AND booking_id = ?
                         AND issue = ?""",
                    (
                        session,
                        str(args.get("booking_id", "")).upper(),
                        args.get("issue"),
                    )
                )
