# homework-mcp

An MCP server that tracks homework in SQLite. Course Project 06.

| Tool | Use it when | Refuses |
|---|---|---|
| `add_homework(subject, title, due_date)` | the user has new homework with a due date | empty or over-200-character text, dates that are not real `YYYY-MM-DD` dates, dates in the past |
| `list_due(days)` | the user asks what is due (0 = today, 7 = this week); open overdue items come first | `days` outside 0–365, or not a whole number |
| `mark_done(id)` | the user finished one specific item | ids that don't exist, are under 1, are not whole numbers, or are already done |

`mark_done` runs a single `UPDATE ... WHERE id = ? AND done = 0` and checks that exactly one row changed. `test_mark_done_changes_one_row_and_nothing_else` compares every row before and after the call.

## Run

```sh
uv sync
uv run pytest                     # 36 tests, including one end-to-end test over stdio
claude mcp add homework -- uv run --directory "$PWD" homework-mcp
```

Data goes to `homework.db` in this folder; set `HOMEWORK_DB` to put it somewhere else.

Inspector (CLI mode):

```sh
npx @modelcontextprotocol/inspector --cli uv run --directory "$PWD" homework-mcp \
  --method tools/call --tool-name list_due --tool-arg days=7
```

## Proof

- [`inspector-results.txt`](inspector-results.txt): each tool called in the Inspector with valid and invalid input, plus the database rows afterwards.
- [`claude-code-transcript.txt`](claude-code-transcript.txt): Claude Code adding homework, answering "What homework is due this week?" and marking an item done.

## What broke

In the first Inspector run, every *valid* call failed with `Error executing tool add_homework`. The server log showed
`ProgrammingError: SQLite objects created in a thread can only be used in that same thread`. The MCP SDK runs each tool
in a worker thread, but the server opened one shared connection in the main thread. The unit tests didn't catch it
because they call the storage code directly. The fix is to open a connection for each call. `tests/test_server_stdio.py`
now starts the real server over stdio: it fails with the old code and passes with the fix.
