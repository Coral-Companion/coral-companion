# AGENTS.md — backend (Python)

Python conventions for both backend services, `core/` and `segmentation-worker/`.
Extends the root [AGENTS.md](../AGENTS.md); service-specific rules (architecture, layering, schema changes) live in [core/AGENTS.md](core/AGENTS.md).

These are the target conventions. Existing code does not follow all of them yet: apply them to code you write or touch, and leave unrelated cleanups for a separate commit.

## Tooling

- **Python 3.12**, one [uv](https://docs.astral.sh/uv/) project per service. Dependency handling: see [root AGENTS.md → Commands](../AGENTS.md#commands).
- **ruff** is the linter and formatter. Its configuration is `[tool.ruff]` in each service's `pyproject.toml`; run `uv run ruff check .` and `uv run ruff format .` from the service directory. Don't add other formatters (black, isort, autopep8).
- Use syntax available in 3.12: `X | None` instead of `Optional[X]`, built-in generics (`list[int]`, `dict[str, Any]`) instead of `typing.List`/`Dict`, `match` where it reads better than an `if` chain.

## Code layout

- Every directory under `app/` that holds Python modules has an `__init__.py`.
- Absolute imports rooted at `app.` (`from app.domain.survey import Survey`). Relative imports only for siblings within the same package (`from .models import RulerGeometry`).
- Import order: standard library, third-party, `app.` — one blank line between groups (ruff's `I` rules / VS Code "organize imports" do this).
- No side effects at import time beyond defining things: no network, DB, model loading or file I/O at module level. Load heavy resources lazily or in a constructor (see `persistence/database.py`).
- Respect the package dependency direction documented in [core/AGENTS.md](core/AGENTS.md#architecture). Shared types go in `domain/`, not `api/`.
- Name modules and functions in `snake_case`, classes in `PascalCase`, constants in `UPPER_SNAKE_CASE`. Use the domain vocabulary from the root AGENTS.md (Survey, Observation, Colony).

## Types and data

- Annotate the signatures of all new or changed functions, including return types (`-> None` too).
- Pick the data container by role:
  - **SQLModel** (`table=True`) for DB entities in `domain/`.
  - **Pydantic / SQLModel** (no table) for API request/response schemas in `api/` and payloads crossing a service boundary.
  - **`@dataclass(slots=True)`** for internal value objects passed between packages (see `orchestration/models.py`, `vision/models.py`).
  - Avoid passing plain `dict`s across module boundaries.
- Abstract interfaces use `abc.ABC` + `@abstractmethod` (see `SegmentationProvider`); new implementations are registered in the factory.

## Configuration

- Read configuration from environment variables only, with a safe local default, and document new variables in [backend/README.md](README.md).
- Parse env values into their real type at the point of reading. `os.getenv` returns strings, so `os.getenv("FLAG", False)` is truthy for `"False"`. Use `app.utils.env.env_bool` for flags and `int(...)`/`float(...)` for numbers.
- Never log or hard-code secrets (`DATABASE_URL`, `SUPABASE_KEY`, R2 and Modal keys).

## Logging

- Use the `logging` module, never `print`, in application code. `print` is fine only in CLI entry points (`if __name__ == "__main__":`, `app/scripts/`).
- One module-level logger: `logger = logging.getLogger(__name__)`. Logging is configured once, at the service entry point (core: `app/api/main.py`); don't call `logging.basicConfig` anywhere else.
- Pass arguments instead of pre-formatting: `logger.info("Saved %d observations", n)`, not f-strings, so messages are only built when the level is enabled.
- Levels: `debug` for diagnostic detail (intermediate geometry, timings), `info` for lifecycle events, `warning` for recoverable problems, `exception` inside an `except` block to keep the traceback.

## Errors

- Raise specific built-in or domain exceptions (`ValueError`, `FileNotFoundError`, a custom `...Error`) from library code; translate them to `HTTPException` in `api/` only. Don't raise `HTTPException` from domain, persistence or analysis code in new work.
- Don't catch bare `Exception` unless the failure is deliberately non-critical; then log with `logger.exception(...)` and say why in a comment.
- Never use a bare `except:`.

## Docstrings and comments

- Public classes and non-trivial public functions get a docstring: one-line summary, then details. Use Google style sections (`Args:`, `Returns:`, `Raises:`) when the signature alone doesn't explain it.
- Comments explain *why*, not *what*. Remove commented-out code instead of committing it.

## Tests

- pytest, under `test/` mirroring `app/` (see [core/AGENTS.md → Tests](core/AGENTS.md#tests)).
- Name new test files `test_<module>.py` and test functions `test_<behaviour>`.
- Tests are deterministic and offline: no network, real DB, R2 or GPU. Use `monkeypatch` for env vars and `tmp_path` for files; use `dev_fixtures/` for segmentation results.
- Prefer small, focused tests with `@pytest.mark.parametrize` over one test with many asserts.
