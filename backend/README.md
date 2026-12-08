# Backend

FastAPI service with the teaching engine (skills, problems, answer checking, hints, mastery, placement), learners and classes in a local SQLite database, the grown-ups PIN, and the AI helper (a local model through Ollama) for word problems, feedback lines and free questions. It also serves the built web app.

```bash
uv sync
cp .env.example .env
uv run fastapi dev main.py   # http://localhost:8000/docs
uv run pytest                # tests (model is mocked)
uv run ruff check . && uv run ruff format .
```

See [../docs/API.md](../docs/API.md) for endpoints and configuration, and [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) for how the code is organised.
