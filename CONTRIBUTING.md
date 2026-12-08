# Contributing to AnyCompany Monolith

Thanks for your interest in helping! Everyone is welcome to contribute, whether by fixing a bug, improving docs, adding tests, or proposing a feature.

## Getting started

1. Fork the repository and clone your fork.
2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Copy the example environment file (optional) and apply migrations:

   ```bash
   cp .env.example .env
   alembic upgrade head
   ```

4. Start the app:

   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

## Project layout

- `app/api` – HTTP routes
- `app/core` – configuration and shared infrastructure
- `app/models` – SQLAlchemy models
- `app/schemas` – Pydantic request/response schemas
- `app/services` – business logic
- `alembic/versions` – database migrations
- `tests` – pytest test suite

## Making changes

1. Create a branch from `main` with a descriptive name (e.g. `fix-cart-total`).
2. Keep each pull request focused on a single change.
3. Add or update tests for any behavior you change.
4. If you change a database model, add an Alembic migration:

   ```bash
   alembic revision --autogenerate -m "describe change"
   ```

5. Update `README.md` or other docs if behavior or endpoints change.

## Running tests

All tests must pass before you open a pull request:

```bash
DATABASE_URL=sqlite:///:memory: pytest -q
```

## Code style

- Follow [PEP 8](https://peps.python.org/pep-0008/) and use type hints where practical.
- Keep route handlers thin; put business logic in `app/services`.
- Match the conventions of the surrounding code.

## Submitting a pull request

1. Push your branch to your fork and open a pull request against `main`.
2. Describe what changed and why, and link any related issue.
3. Confirm the tests pass.
4. Be responsive to review feedback; a maintainer will merge once it is approved.

## Reporting bugs and requesting features

Open an issue with a clear title and, for bugs, steps to reproduce, expected vs. actual behavior, and your environment (Python version, OS). Please do not include secrets or real customer data. For security vulnerabilities, report them privately to the maintainers rather than in a public issue.

## Code of conduct

Be respectful and constructive. Harassment or discrimination of any kind is not tolerated.
