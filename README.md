# EvalForge 2.0
Distributed benchmark evaluation studio with React, FastAPI, PostgreSQL, Redis, Celery and a restricted expression evaluator.

## Run the complete stack
Requires Docker Desktop or Docker Engine with Compose.
```sh
docker compose up --build
```
Open http://127.0.0.1:8000 (API docs at /docs).
The default benchmark tests whether an expression squares an input. Create benchmark, then submit expression `x*x`. Expected score: 100%. Jobs are queued via Redis and processed by a separate Celery worker; the dashboard polls for updates.

## Architecture
```mermaid
flowchart LR
  React --> FastAPI
  FastAPI --> PostgreSQL
  FastAPI --> Redis
  Redis --> Celery
  Celery --> Interpreter[Restricted AST interpreter]
  Celery --> PostgreSQL
  PostgreSQL --> FastAPI
```

## Local mode (no Redis or PostgreSQL required)
Install requirements, then run the API in one terminal:
```sh
python -m pip install -r requirements-dev.txt
python -m uvicorn app:app --reload
```
In another terminal:
```sh
cd frontend
npm install
npm run dev
```
Open the Vite URL printed by the command. Local mode uses SQLite and synchronous processing, not distributed workers. Do not reuse a version-1 SQLite database; use a new data directory or EVALFORGE_DB.
## Testing
```sh
python -m unittest discover -s tests -v
# With full Docker Compose stack running:
python scripts/smoke.py
```
11 local tests passed. CI configuration builds React and exercises the complete Docker stack via a smoke test. These distributed integration checks have not run in the current environment (Docker and package dependencies unavailable). The React source is implemented but not build-tested here.

## Evaluation types
- JSON: compares exact values and numeric tolerance; missing keys fail.
- Expression: evaluates one bounded expression against per-case scalar inputs. Supports arithmetic, comparison and conditional expressions, with length, depth and numeric bounds. No calls, imports, attributes, loops, comprehensions or arbitrary Python.
- Weighted score = 100 × passing weights / total weights.

## Security boundaries and production limitations
Worker runs without elevated capabilities, with read-only filesystem, memory/CPU/PID limits and no host Docker socket. The AST evaluator never uses eval or exec. This is **not** a general-purpose untrusted-code sandbox. The worker shares the internal database and broker network; do not run arbitrary programs there. A production code judge requires a separately isolated runtime, network denial, per-job resource enforcement and independent security review.
Local-only single-user demonstration, no authentication or multi-tenant authorization. Do not deploy publicly as-is. Broker publication and DB writes are not atomic; a worker crash may leave a job running. Production job recovery should use leases, reconciliation and an outbox. Local demo credentials must be changed before any shared environment.
No live deployment or GitHub push has been performed.

## 2.1 portfolio release

The editorial UI now renders its original artwork as an image element. Optional password protection covers dashboard, API, documentation and assets. Run the local benchmark:
```sh
python3 scripts/benchmark.py --jobs 50 --concurrency 4 > performance.json
```
This creates a clearly named test benchmark and 50 submissions in the current database. Report performance only for the environment measured. The bundled development measurement uses SQLite inline mode, not the distributed stack.

### Protected demo
Generate a unique password locally (do not commit or share it in screenshots). Copy .env.example to .env and fill it in. Then:
```sh
docker compose -f compose.yaml -f compose.demo.yaml up --build -d
```
Open localhost:8000; sign in using the configured demo credentials. The usual Compose command without the override remains a local development mode.
 
### Deployment boundary
This is a single-user shared-password demo, not a multi-tenant SaaS. Do not expose the Docker port directly on the internet. For remote access, use a host with Docker Compose, a private network or authenticated HTTPS reverse proxy with access controls and rate limiting. Keep PostgreSQL and Redis internal. Change local database credentials for remote environments; do not reuse an existing PostgreSQL volume with different credentials without migrating the database role. Never submit personal or confidential information. A public multi-user version still needs account-based auth, tenant isolation, abuse limits, durable job recovery, and independent security review. No public hosting account or domain has been configured.

13 local backend tests passed, including password protection. The UI redraw requires a fresh Docker frontend build on the target computer.
