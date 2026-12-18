# Contributing

Thanks for contributing to the AnyCompany Monolith.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # optional
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Tests

Run the suite before opening a PR:

```bash
DATABASE_URL=sqlite:///:memory: pytest -q
```

Add or update tests in `tests/` for any behavior you change.

## Code style

No formatter or linter is configured yet, so follow the existing code:

- Follow PEP 8 with 4-space indentation and a trailing comma in multi-line calls.
- Group imports as standard library, third-party, then `app.*`, separated by blank lines.
- Use absolute imports (`from app.core.config import settings`).
- Keep endpoints in `app/api/v1/endpoints/` and business logic out of route handlers where practical.

## Database changes

Include an Alembic migration (`alembic revision --autogenerate -m "message"`) with any model change, and review the generated file.

## Pull requests

- Branch from `main` and keep each PR focused on one change.
- Use a clear title (reference the ticket, e.g. `MCK-27: ...`) and describe what and why.
- Make sure tests pass and new code is covered.
- Don't commit secrets or `.env` files.
- Update the README or docs if behavior or endpoints change.
