# CustomerPulse AI

AI-powered Customer Success Intelligence platform (sentiment analysis, conversation
summarization, account health). **Status: Phase 1 foundation only. No business features yet.**

| Layer | Tech |
|---|---|
| Frontend | Next.js, React, TypeScript (strict), Tailwind CSS |
| Backend | FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Data | PostgreSQL 16, Redis 7 |
| Background jobs | Celery (Redis broker) |
| AI (later) | Claude API via a dedicated service |

## Prerequisites (Windows)

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with the WSL 2 backend enabled
- [Python 3.12+](https://www.python.org/downloads/) (only needed to run the backend outside Docker)
- [Node.js 22+](https://nodejs.org/) (only needed to run the frontend outside Docker)
- Git

Check with: `docker --version`, `py -3.12 --version`, `node --version`.

## Quick start (everything in Docker)

Run these in PowerShell from the repo root:

```powershell
Copy-Item .env.example .env
notepad .env          # set a real POSTGRES_PASSWORD
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Liveness | http://localhost:8000/api/v1/health |
| Readiness | http://localhost:8000/api/v1/health/ready |

**Port conflicts:** if you already run PostgreSQL or Redis on Windows/WSL, `docker compose up` will fail
with "port is already allocated". Set `POSTGRES_HOST_PORT` / `REDIS_HOST_PORT` in `.env`
(for example `5433` and `6380`). Containers talk to each other on the internal network, so this only
affects access from your host.

## Running without Docker for the app (infra in Docker)

```powershell
docker compose up -d postgres redis

# Backend
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env       # match the host ports and password from the root .env
uvicorn app.main:app --reload

# Celery worker (second terminal, venv active)
celery -A app.workers.celery_app worker --loglevel=info --pool=solo

# Frontend (third terminal)
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

`--pool=solo` is needed for Celery on native Windows (the default prefork pool is unsupported).
Inside Docker (Linux) it is not needed.

## Common commands

```powershell
docker compose exec backend pytest                      # backend tests
docker compose exec backend ruff check .                # lint
docker compose exec backend alembic revision --autogenerate -m "message"
docker compose exec backend alembic upgrade head        # apply migrations
docker compose logs -f worker                           # watch the Celery worker
docker compose down                                     # stop (keeps data)
docker compose down -v                                  # stop and DELETE database data

cd frontend; npm run lint; npx tsc --noEmit; npm run build
```

## Project layout

```
backend/app/
  api/v1/        HTTP routes (thin: validate input, call a service)
  core/          settings (env-based config)
  db/            SQLAlchemy base and session
  models/        SQLAlchemy models
  schemas/       Pydantic request/response models
  repositories/  database access
  services/      business logic (including the future Claude service)
  workers/       Celery app and tasks
backend/alembic/ migrations
frontend/src/app Next.js App Router pages
```

## Secrets

- Real `.env` files are gitignored; only `.env.example` files (placeholders) are committed.
- Never put API keys in code, compose files, or `.env.example`. The Claude API key will be added as an
  environment variable when AI features are built.
- Check before committing: `git status` should never list a `.env` file other than `.env.example`.

## Troubleshooting

- **Docker daemon not found:** start Docker Desktop and wait until it reports "running".
- **Hot reload not working:** file events over Windows bind mounts are unreliable. Polling is enabled for
  the frontend; the backend uses uvicorn `--reload`. Keeping the repo inside the WSL filesystem is faster.
- **Backend can't connect to the database from the host:** check the host port in `backend/.env`
  matches `POSTGRES_HOST_PORT`, and that no other Postgres owns that port.
