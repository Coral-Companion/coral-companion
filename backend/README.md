# Coral Companion Backend

Development and build instructions for the Coral Companion backend. It consists of 2 components: core and segmentation-worker. The former does everything except segmentation, which is what the latter is responsible for. This separation is necessary so that the heavy-load segmentation can be done on a GPU machine while the rest of the application runs on a lightweight machine.

## Prerequisites

### For Local Development
* Currently no local database setup provided. Running Supabase instance with url and key (```DATABASE_URL``` and ```SUPABASE_KEY```) in .env file or environment variables. Also ```DATABASE_URL``` so that albemic and sqlmodel can communicate with db (classic style: ```postgresql+psycopg://[username]:[password]@host.com:5432/postgres```)
* Currently no local storage bucket setup provided. Running Cloudflare R2 Bucket with name (```BUCKET_NAME``` for bucket name and ```R2_ACCOUNT_ID``` for cloudflare account id) defined in .env file or environment variables
* When variable ```PRODUCE_FIXTURES``` is set to ```True```, the coralscop segmentation will produce a development fixture for easier future testing (it will be saved in the dev_fixtures directory). Defaults to ```False``` and should be so in any non-local environment.


### For Cloudflare Deployment
Required Secrets and Variables:
* variable ```BUCKET_NAME``` the name of the Cloudflare R2 bucket where the coral colony images are going to be stored
* variable ```SEGMENTATION_PROVIDER``` either one of "coralscop" or "fixture". Set it to "fixture" if you want segmentation to only use the pre-segmented fixtures from the directory dev_fixtures (for testing and demonstration purposes). Use the images within dev_fixtures for such testing.
* secret ```SUPABASE_KEY```
* secret ```DATABASE_URL``` so that albemic and sqlmodel can communicate with db (ideally in the style: ```postgresql://postgres.[username]:[password]@[databaseurl]:5432/postgres```)
* secret ```SEGMENTATION_WORKER_URL``` url of deployed segmentation worker excluding api route (eg. ```https://localhost:8001```).

The variables and secrest are injected via the api-router worker. See the wrangler.jsonc for the variables. The secrets need to be created using wrangler secret put, eg. ```npx wrangler secret put DATABASE_URL```

## Run Locally
### Python Environment Setup
Each service is its own [uv](https://docs.astral.sh/uv/) project (`pyproject.toml` + `uv.lock`); see [Local development](../README.md#local-development) for the full guide.
```
$ cd core && uv sync
$ cd segmentation-worker && uv sync --extra cpu    # or --extra cuda on an NVIDIA GPU
```
Run any command inside a service's environment with `uv run <cmd>` (e.g. `uv run alembic ...`, `uv run pytest`).

The worker's `cuda` extra uses PyTorch's CUDA 13.2 wheels, which bundle the CUDA runtime: you only need an NVIDIA driver >= 580, not a CUDA toolkit. Production builds install from the same lock files (`core/Dockerfile`, `segmentation-worker/modal_worker.py`).

### DB Setup
```
# only for the very intitial setup
$ uv run alembic init migrations
# then edit alembic.ini for connection to your supabase

# to iterate on the schema git-commit-like
$ cd core
$ uv run alembic revision --autogenerate -m "Initial schema"

# actually create the database and run the migration path
$ uv run alembic upgrade head

```

### Example to run tests
```
$ cd core
$ uv run pytest -s test/analysis/measurement/scale_estimation_test.py
```

### Run core api
```
$ cd backend/core
$ uv run uvicorn app.api.main:app --reload --port 8000 --app-dir . --log-level debug
``` 

### Run segmentation-worker
In order for third party coralscop to be found, app directory needs to be set using the ```app-dir``` parameter.
```
$ cd backend/segmentation-worker
$ uv run uvicorn app.api.main:app --reload --port 8001 --app-dir . --log-level debug
``` 
