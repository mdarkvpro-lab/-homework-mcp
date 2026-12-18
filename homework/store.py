"""SQLite storage and input checks for homework. No MCP code here, so it is easy to test."""
import sqlite3
from datetime import date, timedelta

MAX_TEXT = 200
MAX_DAYS = 365


class InvalidInput(ValueError):
    """Raised for any input the tools must refuse. The message is shown to the caller."""


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS homework (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            subject  TEXT NOT NULL,
            title    TEXT NOT NULL,
            due_date TEXT NOT NULL,           -- ISO YYYY-MM-DD
            done     INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
            done_at  TEXT
        )""")
    db.commit()
    return db


def _text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidInput(f"{name} must be a non-empty string")
    value = value.strip()
    if len(value) > MAX_TEXT:
        raise InvalidInput(f"{name} must be at most {MAX_TEXT} characters (got {len(value)})")
    return value


def _due(value: object, today: date) -> str:
    if not isinstance(value, str):
        raise InvalidInput("due_date must be a string in YYYY-MM-DD format")
    try:
        if len(value) != 10:
            raise ValueError
        d = date.fromisoformat(value)
    except ValueError:
        raise InvalidInput(f"due_date must be a real date in YYYY-MM-DD format, got {value!r}") from None
    if d < today:
        raise InvalidInput(f"due_date {value} is in the past (today is {today.isoformat()})")
    return d.isoformat()


def _int(name: str, value: object, lo: int, hi: int | None = None) -> int:
    # bool is a subclass of int in Python; refuse it explicitly.
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidInput(f"{name} must be a whole number")
    if value < lo or (hi is not None and value > hi):
        raise InvalidInput(f"{name} must be between {lo} and {hi}" if hi is not None else f"{name} must be {lo} or more")
    return value


def _row(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "subject": r["subject"], "title": r["title"],
            "due_date": r["due_date"], "done": bool(r["done"])}


def add(db, subject, title, due_date, today: date | None = None) -> dict:
    today = today or date.today()
    subject, title, due = _text("subject", subject), _text("title", title), _due(due_date, today)
    with db:
        cur = db.execute("INSERT INTO homework (subject, title, due_date) VALUES (?, ?, ?)", (subject, title, due))
    return _row(db.execute("SELECT * FROM homework WHERE id = ?", (cur.lastrowid,)).fetchone())


def list_due(db, days, today: date | None = None) -> list[dict]:
    today = today or date.today()
    days = _int("days", days, 0, MAX_DAYS)
    end = (today + timedelta(days=days)).isoformat()
    # Overdue items that are still open are included: they are the most urgent.
    rows = db.execute(
        "SELECT * FROM homework WHERE done = 0 AND due_date <= ? ORDER BY due_date, id", (end,)).fetchall()
    return [_row(r) for r in rows]


def mark_done(db, id) -> dict:
    id = _int("id", id, 1)
    with db:
        cur = db.execute("UPDATE homework SET done = 1, done_at = datetime('now') WHERE id = ? AND done = 0", (id,))
        if cur.rowcount != 1:
            r = db.execute("SELECT done FROM homework WHERE id = ?", (id,)).fetchone()
            raise InvalidInput(f"homework {id} does not exist" if r is None else f"homework {id} is already done")
    return _row(db.execute("SELECT * FROM homework WHERE id = ?", (id,)).fetchone())
