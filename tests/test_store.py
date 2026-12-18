from datetime import date

import pytest

from homework import store
from homework.store import InvalidInput

TODAY = date(2026, 12, 18)


@pytest.fixture
def db():
    return store.connect(":memory:")


def add(db, subject="Maths", title="Ex 4 p.52", due="2026-12-20"):
    return store.add(db, subject, title, due, today=TODAY)


def test_add_returns_saved_item(db):
    assert add(db) == {"id": 1, "subject": "Maths", "title": "Ex 4 p.52", "due_date": "2026-12-20", "done": False}


def test_add_accepts_today(db):
    assert add(db, due="2026-12-18")["due_date"] == "2026-12-18"


@pytest.mark.parametrize("due, msg", [
    ("2026-12-17", "in the past"),
    ("2026-02-30", "real date"),
    ("18/12/2026", "YYYY-MM-DD"),
    ("20261220", "YYYY-MM-DD"),
    ("", "YYYY-MM-DD"),
    (20261220, "string"),
])
def test_add_rejects_bad_dates(db, due, msg):
    with pytest.raises(InvalidInput, match=msg):
        add(db, due=due)


@pytest.mark.parametrize("field", ["subject", "title"])
@pytest.mark.parametrize("value", ["", "   ", None, 5, "x" * 201])
def test_add_rejects_bad_text(db, field, value):
    with pytest.raises(InvalidInput, match=field):
        add(db, **{field: value})


def test_rejected_add_writes_nothing(db):
    with pytest.raises(InvalidInput):
        add(db, due="2020-01-01")
    assert db.execute("SELECT count(*) FROM homework").fetchone()[0] == 0


def test_list_due_window_order_and_overdue(db):
    add(db, title="later", due="2026-12-30")
    add(db, title="soon", due="2026-12-20")
    add(db, title="today", due="2026-12-18")
    # An open item that became overdue (inserted directly: add() refuses past dates).
    db.execute("INSERT INTO homework (subject, title, due_date) VALUES ('History', 'overdue', '2026-12-10')")
    titles = [h["title"] for h in store.list_due(db, 7, today=TODAY)]
    assert titles == ["overdue", "today", "soon"]
    assert [h["title"] for h in store.list_due(db, 0, today=TODAY)] == ["overdue", "today"]


def test_list_due_hides_done(db):
    a = add(db)
    store.mark_done(db, a["id"])
    assert store.list_due(db, 7, today=TODAY) == []


@pytest.mark.parametrize("days", [-1, 366, 2.5, "7", True, None])
def test_list_due_rejects_bad_days(db, days):
    with pytest.raises(InvalidInput, match="days"):
        store.list_due(db, days, today=TODAY)


def snapshot(db):
    return [tuple(r) for r in db.execute("SELECT * FROM homework ORDER BY id")]


def test_mark_done_changes_one_row_and_nothing_else(db):
    for i in range(5):
        add(db, title=f"item {i}")
    before = snapshot(db)
    store.mark_done(db, 3)
    after = snapshot(db)
    changed = [i for i, (b, a) in enumerate(zip(before, after)) if b != a]
    assert len(after) == len(before)
    assert changed == [2]                                # only id 3
    b, a = before[2], after[2]
    assert a[:4] == b[:4]                                # id, subject, title, due_date untouched
    assert (b[4], a[4]) == (0, 1) and a[5] is not None   # done flipped, done_at set


@pytest.mark.parametrize("bad, msg", [(99, "does not exist"), (0, "1 or more"), (-1, "1 or more"),
                                      ("1", "whole number"), (1.0, "whole number"), (True, "whole number")])
def test_mark_done_rejects_bad_ids(db, bad, msg):
    add(db)
    before = snapshot(db)
    with pytest.raises(InvalidInput, match=msg):
        store.mark_done(db, bad)
    assert snapshot(db) == before


def test_mark_done_twice_fails(db):
    add(db)
    store.mark_done(db, 1)
    with pytest.raises(InvalidInput, match="already done"):
        store.mark_done(db, 1)
