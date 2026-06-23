# SQL Agent (Chinook) — OpenAI SDK + SQLite + Live Tool Trace

A small SQL “agent” for the `Chinook.db` SQLite database. It uses the **OpenAI Python SDK Responses API** for function calling, and a **Gradio** frontend that shows **live tool calls** and **executed SQL** while you chat.

## What it can do

- List available tables (`list_tables`)
- Fetch table schemas (`get_table_schema`)
- Generate and run `SELECT` queries (`execute_query`)
- Retry on SQL errors (model revises the query)
- Show a **live trace** of tool calls + SQL in the UI

## Project files

- `db_utils.py`: minimal SQLite helpers (list tables, fetch schema, execute query)
- `sql_agent_core.py`: agent loop using `client.responses.create(...)` + `response.output`
- `app.py`: Gradio chat UI + live trace panel
- `Chinook.db`: SQLite database (bundled in this repo)
- `requirements.txt`: Python dependencies
- `.env.example`: environment variable template (copy to `.env`)

## Setup

### 1) Create `.env`

Copy the example file and add your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```bash
OPENAI_API_KEY=your_key_here
```

### 2) Install dependencies

If you don’t already have a virtualenv:

```bash
python3 -m venv venv
```

Install requirements:

```bash
./venv/bin/python -m pip install -r requirements.txt
```

## Run the web app (recommended)

```bash
./venv/bin/python app.py
```

Gradio will print a local URL like:

`http://127.0.0.1:7861`

Open it in your browser.

### Live tool trace

The right panel shows events like:

- `Calling tool get_table_schema ...`
- `Executing SQL: SELECT ...`
- tool outputs (trimmed if large)

## Run the CLI agent (optional)

`agent.py` is a minimal console runner using the Responses API. Run it with:

```bash
./venv/bin/python agent.py
```

## Notes

- **Database path**: `db_utils.py` expects `Chinook.db` in the project root (`DB_PATH = "Chinook.db"`).
- **Safety**: `db_utils.execute_query()` only allows queries starting with `SELECT`.
- **Model**: the UI agent uses `gpt-5` by default. If you want to switch models, update the `model=` passed in `app.py` / `sql_agent_core.py`.

