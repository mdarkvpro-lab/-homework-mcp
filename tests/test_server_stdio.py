"""End-to-end: start the real server over stdio and call it like Claude Code does.
Regression test for the first Inspector run, where every valid call failed with
"SQLite objects created in a thread can only be used in that same thread"."""
import json
import sys
from datetime import date, timedelta

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def run_session(db_path, calls):
    async def go():
        params = StdioServerParameters(command=sys.executable, args=["-m", "homework.server"],
                                       env={"HOMEWORK_DB": str(db_path)})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = sorted(t.name for t in (await s.list_tools()).tools)
            return tools, [await s.call_tool(name, args) for name, args in calls]
    return anyio.run(go)


def text(res):
    return res.content[0].text if res.content else ""


def test_tools_over_stdio(tmp_path):
    soon = (date.today() + timedelta(days=3)).isoformat()
    tools, (ok_add, past_add, due, done, again) = run_session(tmp_path / "hw.db", [
        ("add_homework", {"subject": "Maths", "title": "Ex 4", "due_date": soon}),
        ("add_homework", {"subject": "Maths", "title": "Old", "due_date": "2020-01-01"}),
        ("list_due", {"days": 7}),
        ("mark_done", {"id": 1}),
        ("mark_done", {"id": 1}),
    ])
    assert tools == ["add_homework", "list_due", "mark_done"]
    assert not ok_add.is_error and json.loads(text(ok_add))["id"] == 1
    assert past_add.is_error and "in the past" in text(past_add)
    assert not due.is_error and "Ex 4" in text(due)
    assert not done.is_error and json.loads(text(done))["done"] is True
    assert again.is_error and "already done" in text(again)
