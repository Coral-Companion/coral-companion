[![Build and Deployment Status](https://github.com/Coral-Companion/coral-companion/actions/workflows/deploy.yml/badge.svg)](https://github.com/Coral-Companion/coral-companion/actions/workflows/deploy.yml)

# Philosophy

**To make coral restoration monitoring accessible so that we can save the world’s reefs step by step, coral by coral**

Coral Companion is an open-source computer-vision platform that helps coral conservation and restoration projects monitor individual coral colonies over time.

It uses functionality of the AI and computer vision world to segment coral colonies, match them across surveys, and support automated measurement and longitudinal analysis. By turning underwater imagery into structured, comparable observations, Coral Companion aims to reduce manual effort, make monitoring more accessible, and help practitioners evaluate restoration outcomes.

Learn more at https://coralcompanion.earth.


# Overview
A typical workflow is:
1. Practitioner uploads one or many coral photograph(s)
1. Coral Companion detects and segments coral colonies
1. Practitioner reviews the detected segments and assigns the relevant colony to previous observations (or to a new coral colony)
1. Practitioner can review the colony's history across surveys and compare observations over time to help understand changes in the colony


## Roadmap
The long-term objective is to build a persistent history for individual coral colonies. This can support monitoring of metrics such as:
* colony growth
* survival and mortality
* partial tissue loss
* bleaching
* disease or other visible conditions
* changes in colony structure


# Local development

Quick start for humans and AI agents. Details per component: [backend](backend/README.md), [frontend](frontend/README.md), and [AGENTS.md](AGENTS.md) for conventions.

## 1. Prerequisites

| Tool | Why | Install |
|---|---|---|
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Python + dependencies (installs Python 3.12 itself) | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js 20+ | frontend, api-router | [nodejs.org](https://nodejs.org) or `nvm` |
| [gh](https://cli.github.com) (recommended) | PRs, workflow runs | then `gh auth login` |
| NVIDIA driver ≥ 580 (optional) | only for running segmentation on a local GPU; no CUDA toolkit needed | on WSL2: install the driver on Windows only |

Windows: use WSL2 and keep the repo on the Linux filesystem (e.g. `~/repos`, not `/mnt/c`).

## 2. Python backends

Each backend service is its own uv project with its own `.venv` and `uv.lock`. Never `pip install` into them; change dependencies with `uv add` / `uv remove` and commit `pyproject.toml` + `uv.lock` together.

```bash
# Core API
cd backend/core
uv sync                 # creates .venv from uv.lock
uv run pytest           # tests
uv run uvicorn app.api.main:app --reload --port 8000 --app-dir .

# Segmentation worker (only if you work on segmentation) - pick ONE extra
cd backend/segmentation-worker
uv sync --extra cpu     # no GPU (slow, but works)
uv sync --extra cuda    # NVIDIA GPU (CUDA 13.2 wheels, ~6 GB)
```

Lint with `uv run ruff check` (add `--fix` for auto-fixes) and format with `uv run ruff format`. Type-check `backend/core` with `uvx ty@1.5.0 check`. Install the git pre-commit hook once from the repo root with `uvx pre-commit install` to get the same lint and format checks on every commit; CI (`.github/workflows/ci.yml`) runs lint, type checks, tests and the frontend type-check/build on every push and PR.

**Updating dependencies.** [Dependabot](.github/dependabot.yml) opens weekly PRs for both uv projects (and for the frontend's npm dependencies): one grouped PR for minor/patch bumps, one for `torch` + `torchvision` together, and one per major bump. To update by hand:

```bash
uv lock --upgrade-package <pkg>   # one package, within pyproject.toml's constraints
uv lock --upgrade                 # everything (review the uv.lock diff carefully)
uv lock --check                   # verify uv.lock still matches pyproject.toml
```

Dockerfiles and the Modal image install with `--frozen` (exactly what `uv.lock` says, no re-resolving), and the deploy workflows install the Modal CLI at the version pinned in `backend/segmentation-worker/uv.lock`.

`uv run <cmd>` runs inside the project's `.venv` without activating it. Without a GPU, set `SEGMENTATION_PROVIDER=fixture` for core (see [backend/README.md](backend/README.md) for all env vars; there is no local DB/bucket).

## 3. Frontend

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

## 4. Editor & agent setup

- **VS Code:** open the repo root and accept the *recommended extensions* prompt (`.vscode/extensions.json`). The Python interpreter defaults to `backend/core/.venv`; debug configs for both services are in *Run and Debug*.
- **Jira (Atlassian MCP):** configured in `.mcp.json` (Claude Code) and `.vscode/mcp.json` (VS Code/Copilot). Authenticate once with your own Atlassian account: in Claude Code run `/mcp` → `atlassian` → *Authenticate*; in VS Code run *MCP: List Servers* → `atlassian` → *Start*. No tokens go in the repo.
- **Claude Code:** reads `CLAUDE.md` (symlink to `AGENTS.md`) automatically. Personal overrides go in `.claude/settings.local.json` / `CLAUDE.local.md` (git-ignored).
