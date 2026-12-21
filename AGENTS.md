# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.
Component-specific rules live in nested `AGENTS.md` files; the closest one to the file you are editing takes precedence.

## What this is

Coral Companion is an open-source computer-vision platform for coral restoration monitoring.
Practitioners upload underwater photos; the system segments coral colonies, matches them to previously observed colonies, and supports measurement and comparison over time.

Core flow: **upload image → segment colonies → identify/match against earlier observations → confirm → measure & compare across surveys**.

Domain vocabulary (use these terms consistently in code, UI and commits):
- **Survey** – one monitoring visit/campaign (formerly "monitoring session"; do not reintroduce the old name).
- **Observation** – one coral colony captured in one survey.
- **Colony** – the physical coral tracked across observations.

## Repository map

| Path | What | Stack | Docs |
|---|---|---|---|
| `backend/` | Python conventions shared by both backend services | | [backend/AGENTS.md](backend/AGENTS.md) |
| `backend/core/` | Main API: persistence, matching, measurement, analysis | Python 3.12, FastAPI, SQLModel, Alembic, Postgres (Supabase), Cloudflare R2 | [backend/README.md](backend/README.md), [backend/core/AGENTS.md](backend/core/AGENTS.md) |
| `backend/segmentation-worker/` | GPU segmentation service (CoralSCOP), deployed on Modal | Python, PyTorch | [README](backend/segmentation-worker/README.md) |
| `frontend/` | Practitioner UI | Vue 3, TypeScript, Vite, Pinia, Tailwind, ECharts | [README](frontend/README.md) |
| `api-router/` | Cloudflare Worker: serves the frontend, routes `/api/*` to the core container, injects env/secrets | TypeScript, Wrangler | `wrangler.jsonc` |
| `.github/workflows/` | `ci.yml`: lint, type checks, tests, frontend type-check/build on every push & PR. `deploy.yml`: build & deploy on push to `main` | GitHub Actions | |

## Commands

Python is managed with [uv](https://docs.astral.sh/uv/): each backend service is its own project (`pyproject.toml` + `uv.lock` + `.venv`), Python 3.12. Full setup guide: [README.md → Local development](README.md#local-development).

```bash
# Backend core
cd backend/core
uv sync                                  # install/refresh .venv from uv.lock
uv run pytest                            # runs backend/core/test/
uv run pytest app/embedding              # co-located embedding tests (not in default testpaths)
uv run uvicorn app.api.main:app --reload --port 8000 --app-dir . --log-level debug

# Segmentation worker: pick exactly one torch variant
cd backend/segmentation-worker
uv sync --extra cpu                      # or: uv sync --extra cuda (NVIDIA GPU)

# Dependencies: never pip install; always commit pyproject.toml + uv.lock together
uv add <pkg>                             # also: uv remove <pkg>, uv lock --upgrade-package <pkg>

# Frontend
cd frontend
npm install
npm run dev                              # http://localhost:5173
npm run type-check
npm run build

# api-router
cd api-router && npm ci && npx wrangler dev
```

Recommended tool: the [GitHub CLI](https://cli.github.com) (`gh`) for PRs, issues and checking workflow runs (`gh pr create`, `gh run list`). Run `gh auth login` once.

Linting: [ruff](https://docs.astral.sh/ruff/), configured under `[tool.ruff]` in each backend `pyproject.toml` (`uv run ruff check`, `uv run ruff check --fix`). Rules: pyflakes, basic pycodestyle errors, import sorting (`I`), pyupgrade (`UP`) and bugbear (`B`). Formatting is `ruff format` (`uv run ruff format`). CI enforces both, plus tests; a pre-commit hook runs `ruff check --fix` and `ruff format` on every commit (`uvx pre-commit install`, once). VS Code is set up to format Python with ruff and organize imports on save.

Type checking: [ty](https://docs.astral.sh/ty/) for `backend/core` (`uvx ty@1.5.0 check` from `backend/core`, after `uv sync`), configured under `[tool.ty]` in its `pyproject.toml` and enforced in CI. It started lean: rules that fire on existing code only warn. Don't add new warnings; when you fix the last warning of a rule, delete its line from `[tool.ty.rules]` so it becomes an error.

## Before you call a change done

- Backend change → `uv run ruff check` and `uv run ruff format --check` pass in the changed service; for `backend/core` also `uvx ty@1.5.0 check` and `uv run pytest`.
- Python dependency change → made via `uv add`/`uv remove`/`uv lock`, with `uv.lock` committed; Dockerfiles and Modal install with `--frozen`, so an out-of-date lock breaks the build.
- Frontend change → `npm run type-check` and `npm run build` in `frontend` pass.
- DB model change → an Alembic migration is included (see `backend/core/AGENTS.md`).
- Renamed a domain concept or endpoint → updated across backend, frontend types/services and docs.
- If you could not run a check (e.g. no DB or GPU available), say so explicitly.

## Boundaries

- **Never commit secrets** or `.env` files. Config is injected via env vars; deployment variables/secrets are defined in `api-router/wrangler.jsonc` / `wrangler secret`. See [backend/README.md](backend/README.md) for the full list.
- **Do not modify `backend/segmentation-worker/third_party/`** (vendored CoralSCOP, CC BY-NC-SA 4.0) beyond minimal integration changes, and keep its LICENSE/NOTICE intact.
- **Do not hand-edit `backend/core/dev_fixtures/`**; fixtures are generated by the segmentation provider (`PRODUCE_FIXTURES=True`).
- **Do not edit or delete existing Alembic migrations** in `backend/core/migrations/versions/`; add new ones.
- Do not touch `.github/workflows/` or `api-router/wrangler.jsonc` deployment settings unless the task is explicitly about deployment. Pushing to `main` deploys.
- No local DB/storage is provided: the backend needs a Supabase Postgres (`DATABASE_URL`) and R2 bucket. Don't run migrations or scripts against a database without being asked.
- Segmentation needs a GPU. For local work without one, use `SEGMENTATION_PROVIDER=fixture` (serves pre-segmented results from `dev_fixtures/`).

## Work tracking (Jira)

Work is tracked in Jira Cloud, project **`COCO`**: https://coral-companion.atlassian.net/jira/software/projects/COCO

- Branch names start with the issue key: `COCO-42-short-description`.
- Commit messages and PR titles include the key after the gitmoji: `✨ COCO-42 add colony growth chart`. This links them to the issue via Jira's GitHub integration.
- When given an issue key, read the issue (description, acceptance criteria, comments) before starting.
- Only change an issue's status, assignee or fields, or post comments, when explicitly asked.
- Jira access for agents is via the Atlassian MCP server (`https://mcp.atlassian.com/v2/mcp`), configured in `.mcp.json` (Claude Code) and `.vscode/mcp.json` (VS Code). Each developer authenticates with their own Atlassian account (OAuth) on first use (Claude Code: `/mcp`); no tokens go in the repo.

## Conventions

- Commit messages: short, imperative, lowercase, optionally prefixed with a [gitmoji](https://gitmoji.dev) (`✨` feature, `🐛` fix, `🧹` cleanup, `🚚` move/rename, `🖊️` docs, `🚀` deploy).
- Keep changes focused; don't mix refactors with feature work.
- Python code follows [backend/AGENTS.md](backend/AGENTS.md) (typing, logging, config, errors, tests).
- Prefer updating the existing component README over adding new docs files.
