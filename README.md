# Business Swarm — single-container business assistant

**Live Demo:** [https://milestone2project2-yv46smj2.back4.app/](https://www.google.com/search?q=https%3A%2F%2Fmilestone2project2-yv46smj2.back4.app%2F)

A four-agent business assistant built with **LangGraph Swarm**, **FastAPI**, and **OpenRouter**. The browser interface is a lightweight custom chat UI served by the same FastAPI process. There is no Streamlit, Open WebUI, separate frontend service, Node build, or Docker Compose dependency for deployment.

The intended Back4App deployment is a single GitHub repository, one root `Dockerfile`, one container, and one public port.

## Architecture

- `business_agent`: business reasoning, internal SOP lookup, inventory draft calculations, and decision matrices.
- `search_agent`: DuckDuckGo/Tavily web search, news, arXiv, Wikipedia, and public webpage reading.
- `math_agent`: deterministic financial and mathematical tools, including NPV, IRR, payback, ROI, and break-even.
- `analyst_agent`: reads supplied files from `knowledge/` and `data/`, and analyzes documents and tabular datasets.
- `server.py`: FastAPI application, browser login/session, streaming chat endpoint, health checks, and optional OpenAI-compatible `/v1` API.
- `static/index.html`: responsive chat interface served at `/` by the same FastAPI process.

### One-container request flow

```text
User browser
    │ HTTPS
    ▼
Back4App Container (one Docker image / one process)
    ├── GET /             → built-in chat UI
    ├── POST /api/login   → shared-password login + signed session cookie
    ├── POST /api/chat    → authenticated streaming chat
    ├── GET /health       → container health check
    ├── GET /ready        → OpenRouter connectivity check
    └── /v1/*             → optional bearer-key API
             │
             ▼
       LangGraph Swarm
       ├── Business Agent
       ├── Search Agent
       ├── Math Agent
       └── Analyst Agent
             │
             ▼
          OpenRouter
```

## Important limitations

1. This is a demonstration and human-reviewed decision-support tool, not an autonomous ERP, purchasing, accounting, or customer-service system.
2. No live SQL Server, ERP, CRM, order, inventory, payment, or courier integration is included. Inventory values must be supplied by the user or read from local project files.
3. No business action is executed. The assistant cannot issue purchase orders, approve refunds, move money, contact suppliers, send customer messages, or change inventory.
4. The browser UI uses one shared workspace password (`APP_ACCESS_PASSWORD`). Anyone who knows it can use the same workspace. There are no individual user accounts or per-user chat isolation in this lightweight UI. Use a unique strong password; do not treat this as enterprise multi-tenant authentication.
5. The browser's chat history is held in page memory and is not persisted in a database. Refreshing the page or starting a new chat clears it.
6. Keep real customer PII and confidential business data out of free model endpoints unless the provider's retention, training, and data-processing terms have been reviewed and approved.
7. Search providers can fail, rate-limit, or return incomplete evidence. Verify citations, dates, and calculations before making decisions.
8. The optional `/v1` API is protected by `API_KEY`. The browser UI does not receive or expose that bearer key.

## Back4App deployment — one app from GitHub

### 1. Prepare the repository

The repository root must contain these files/folders:

```text
business-swarm/
├── Dockerfile
├── requirements.txt
├── server.py
├── app.py
├── static/
│   └── index.html
├── src/
├── knowledge/
├── data/
├── tests/
└── .github/workflows/ci.yml
```

Make sure the Back4App app's **Root** is the folder containing the root `Dockerfile`. If the repository itself has this layout at its top level, choose `/` or leave Root at its default.

### 2. Configure Back4App

1. Open Back4App Containers and connect your GitHub account if needed.
2. Create one Container App and select this repository.
3. Choose the branch you want Back4App to deploy (normally `main`).
4. Set **Root** to the folder containing `Dockerfile` (normally `/`).
5. Choose Dockerfile as the build source if prompted.
6. Set the exposed/application TCP port to **8000**. The Dockerfile exposes 8000 and the app listens on `0.0.0.0`.
7. Enable **Auto Deployment** for the selected branch.
8. Add the environment variables below before deploying.

Back4App automatically builds from the Dockerfile. With Auto Deployment enabled, commits pushed to the selected branch trigger a new deployment. The platform requires a Dockerfile and an exposed TCP port for container web apps.

### 3. Add environment variables in Back4App

Required:

| Name | Value |
|---|---|
| `APP_ACCESS_PASSWORD` | A long, unique password that you share only with intended users |
| `SESSION_SECRET` | A separate random secret used to sign login cookies |
| `SESSION_COOKIE_SECURE` | `true` for the public HTTPS app |
| `OPENROUTER_API_KEY` | Your key from https://openrouter.ai/keys |

Recommended / optional:

| Name | Value |
|---|---|
| `PORT` | `8000` if Back4App does not inject it automatically |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b:free` (change if unavailable) |
| `OPENROUTER_FALLBACK_MODELS` | `nvidia/nemotron-3.5-super-vl:free,openrouter/free` |
| `API_KEY` | Optional secret for external callers of `/v1/*`; not used by browser UI |
| `TAVILY_API_KEY` | Optional; without it the app uses DuckDuckGo (`ddgs`) |
| `MAX_CONCURRENT_RUNS` | `2` |
| `MAX_HISTORY_MESSAGES` | `10` |
| `MAX_INPUT_CHARS` | `100000` |
| `LOG_LEVEL` | `INFO` |

Generate strong secrets locally (run the command separately for each secret):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit secrets to GitHub. Do not put them in source code or in the browser HTML. Set them only in Back4App's Environment Variables settings.

### 4. Deploy and verify

Click Create/Deploy. After the deployment reports Ready/Available, check the live deployment (for example, [https://milestone2project2-yv46smj2.back4.app/](https://www.google.com/search?q=https%3A%2F%2Fmilestone2project2-yv46smj2.back4.app%2F)):

- `https://YOUR-APP.back4.app/` — should display the Business Swarm login page.
- `https://YOUR-APP.back4.app/health` — should return `{"status":"ok"}`.
- `https://YOUR-APP.back4.app/ready` — should return `{"status":"ready"}` if the OpenRouter key is set and provider connectivity succeeds; otherwise it returns HTTP 503 with a configuration/connectivity message.

Sign in using `APP_ACCESS_PASSWORD`, then ask a simple question such as `Calculate 2 + 2`. Test each agent and monitor the Back4App runtime logs. The `/ready` endpoint checks provider connectivity but does not make an inference request.

### 5. Turn on automatic deployments

In Back4App App Settings, enable **Auto Deployment** for the selected GitHub branch (for example `main`). Then push updates to that branch:

```bash
git add .
git commit -m "Deploy single-container Business Swarm UI"
git push origin main
```

Back4App listens for commits to the selected branch and builds/deploys the new Docker image. A push triggers deployment; it does not guarantee the new deployment succeeds, so check its build and runtime logs after each change.

## Run locally with Docker

1. Copy the sample environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Generate values for `APP_ACCESS_PASSWORD`, `SESSION_SECRET`, and `OPENROUTER_API_KEY`. Set `SESSION_COOKIE_SECURE=false` for local HTTP testing.
3. Build and start the one-container stack:

   ```powershell
   docker compose up -d --build
   docker compose ps
   docker compose logs -f business-swarm
   ```
4. Open `http://localhost:8000/` and sign in using `APP_ACCESS_PASSWORD`.

Stop it with:

```powershell
docker compose down
```

## Run locally without Docker

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `APP_ACCESS_PASSWORD`, `SESSION_SECRET`, `SESSION_COOKIE_SECURE=false`, and `OPENROUTER_API_KEY` in `.env`, then run:

```powershell
uvicorn server:app --host 127.0.0.1 --port 8000
```

Open `http://localhost:8000/`.

## Tests

```bash
pip install -r requirements-dev.txt
python -m compileall -q src server.py app.py
python -m pytest -q
```

The GitHub Actions workflow installs the test dependencies, compiles the Python modules, runs pytest, and builds the Docker image on pushes and pull requests.

## Environment variable reference

| Variable | Required | Purpose |
|---|---|---|
| `APP_ACCESS_PASSWORD` | Yes | Shared workspace login password for the built-in UI |
| `SESSION_SECRET` | Yes | Signs the browser session cookie; keep stable and secret |
| `SESSION_COOKIE_SECURE` | Yes in public deployment | Set `true` when served over HTTPS; `false` only for local HTTP |
| `SESSION_MAX_AGE_SECONDS` | No | Session lifetime; default 12 hours |
| `OPENROUTER_API_KEY` | Yes for agent inference | Upstream model provider key |
| `OPENROUTER_BASE_URL` | No | Defaults to OpenRouter API base URL |
| `OPENROUTER_MODEL` | No | Primary model ID |
| `OPENROUTER_FALLBACK_MODELS` | No | Comma-separated fallback model IDs |
| `API_KEY` | No | Bearer key for optional external `/v1` API access |
| `TAVILY_API_KEY` | No | Enables Tavily search instead of DuckDuckGo fallback |
| `PORT` | No | HTTP port; defaults to 8000 |
| `MAX_CONCURRENT_RUNS` | No | Simultaneous agent runs; default 2 |
| `MAX_HISTORY_MESSAGES` | No | Conversation length guard |
| `MAX_INPUT_CHARS` | No | Maximum submitted conversation characters |

## Troubleshooting

- **Back4App says no Dockerfile:** set Root to the directory containing `Dockerfile`.
- **Container starts but URL is unavailable:** set Back4App application port to `8000`; the app listens on `0.0.0.0`, not `127.0.0.1`.
- **Login page opens but sign-in fails:** verify `APP_ACCESS_PASSWORD` and `SESSION_SECRET` are set in Back4App environment variables. Redeploy after changing settings if required.
- **Login succeeds but cookies are not retained:** set `SESSION_COOKIE_SECURE=true` for the public HTTPS site; do not use `true` on local plain HTTP.
- **Chat reports provider configuration error:** check `OPENROUTER_API_KEY` in Back4App settings.
- **`/ready` returns 503:** check the OpenRouter key, provider availability, and outbound connectivity.
- **The model returns a quota or rate-limit message:** check OpenRouter usage and the selected model's current limits.
- **A new GitHub commit does not deploy:** confirm Auto Deployment is enabled and is watching the branch you pushed to.
- **Deployment builds but runtime crashes:** inspect the Back4App runtime logs; verify Python package installation and that the app listens on the configured port.
