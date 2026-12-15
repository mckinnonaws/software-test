# Contributing

Thanks for contributing to the AnyCompany monolith.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # optional; adjust values as needed
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Tests

Run the full suite before opening a PR:

```bash
DATABASE_URL=sqlite:///:memory: pytest -q
```

Add or update tests in `tests/` for any behavior change.

## Database changes

Schema changes need an Alembic migration (`alembic revision --autogenerate -m "message"`). Review the generated file before committing.

## Pull requests

- Branch from `main` and keep each PR focused on one change.
- Reference the ticket in the PR title and commit message (e.g. `MCK-27: ...`).
- Describe what changed and how you verified it.
- Make sure tests pass and no secrets (`.env`, credentials) are committed.
- Update the README or docs when behavior or endpoints change.
