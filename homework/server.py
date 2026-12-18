"""Homework tracker MCP server. Run: uv run homework-mcp  (stdio)."""
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import store

DB_PATH = os.environ.get("HOMEWORK_DB", str(Path(__file__).resolve().parent.parent / "homework.db"))
store.connect(DB_PATH).close()  # create the table at start-up, so a bad path fails early

mcp = MCPServer("homework", instructions="Tracks the user's school homework: add items, see what is due, mark items done.")


def _call(fn, *args):
    # One connection per call: the SDK runs tools in worker threads, and a sqlite3
    # connection may only be used by the thread that opened it.
    db = store.connect(DB_PATH)
    try:
        return fn(db, *args)
    except store.InvalidInput as e:
        raise ToolError(str(e)) from None
    finally:
        db.close()


@mcp.tool()
def add_homework(subject: str, title: str, due_date: str) -> dict:
    """Save a new homework assignment. Use this when the user says they have been given homework,
    an essay, an exercise or a test to prepare, with a due date. Do not use it to change an existing item.
    due_date is YYYY-MM-DD and must be today or later; convert words like "Friday" to a date first.
    Returns the saved item with its id."""
    return _call(store.add, subject, title, due_date)


@mcp.tool()
def list_due(days: int) -> list[dict]:
    """List homework that is not done yet and is due within the next `days` days (0 = today only,
    7 = this week, at most 365). Overdue items that are still open are included first.
    Use this when the user asks what is due, what to work on, or needs an item's id before marking it done."""
    return _call(store.list_due, days)


@mcp.tool()
def mark_done(id: int) -> dict:
    """Mark one homework item as finished, by its id. Use this only when the user says they have
    finished a specific item; if you don't know its id, call list_due first. Changes that one item only.
    Fails if the id does not exist or the item is already done."""
    return _call(store.mark_done, id)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
