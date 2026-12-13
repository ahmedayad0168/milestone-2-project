# Business Swarm — multi-agent business assistant

A four-agent peer-to-peer assistant built with **LangGraph Swarm**, **FastAPI**, **OpenRouter**, and **Open WebUI**. It is intended for demonstrations and human-reviewed business decision support. It is not an autonomous ERP, purchasing, accounting, or customer-service system.

## Architecture

- `business_agent`: business reasoning, internal SOP lookup, inventory draft calculations, and decision matrices.
- `search_agent`: DuckDuckGo/Tavily web search, news, arXiv, Wikipedia, and public webpage reading.
- `math_agent`: deterministic financial and mathematical tools, including NPV, IRR, payback, ROI, and break-even.
- `analyst_agent`: reads supplied files from `knowledge/` and `data/`, and analyzes documents and tabular datasets.
- `server.py`: stateless OpenAI-compatible FastAPI endpoint.
- Open WebUI: authenticated user interface. Its chat history is kept in the `open-webui-data` volume.

## Important scope and safety limitations

1. **No live business-system integration is included.** Inventory values are supplied by the user or read from files placed in `data/`. There is no SQL Server, ERP, CRM, order-management, supplier, or live carrier connection.
2. **No business action is executed.** The assistant cannot issue a purchase order, approve a refund, move money, contact suppliers, send customer messages, or change inventory.
3. **Policies are demo policies.** Review and approve them with the business owner before using them operationally. The overlapping inventory SOPs have been consolidated into `knowledge/inventory_and_purchasing_sop.md`, and overlapping shipping instructions into `knowledge/shipping_and_delivery.md`; superseded copies are archived under `docs/archived/` and are not searched at runtime.
4. **Inventory order quantity is a draft.** The active policy formula is `(average weekly sales × (lead time in weeks + 2)) − stock on hand`. Supplier pack-size rounding is applied only when the pack size is provided. Manager/owner approval remains mandatory.
5. **Do not put real customer PII or confidential company records into a free model endpoint.** Review the model provider's retention, training, and data-processing terms. Use synthetic data for demos.
6. **The API is intended to remain private behind Open WebUI.** Open WebUI authentication is the user-facing access control. The shared backend API key is not a per-user identity mechanism; do not publish port 8000 or provide the backend key to end users.
7. **External search can fail or return incomplete evidence.** Research answers must show actual source links/dates when available and disclose unavailable evidence.

## Requirements

- Python 3.12 (recommended; the Docker image uses Python 3.12).
- Docker Engine + Docker Compose plugin for container deployment.
- OpenRouter API key. Tavily is optional; DuckDuckGo search is used when no Tavily key is configured.
- For public hosting: a domain name, DNS A record pointing to the server, and inbound ports 80/443 open.

## Run locally with Docker Compose

1. Copy `.env.example` to `.env`.
2. Generate two independent secrets:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Run twice: one value for `API_KEY`, another for `WEBUI_SECRET_KEY`.
3. Add your OpenRouter key to `OPENROUTER_API_KEY`. Never commit `.env`.
4. Start the application:

   ```bash
   docker compose up -d --build
   docker compose ps
   docker compose logs -f swarm-api
   ```
5. Open `http://localhost:3000` and create the first administrator account. The template temporarily enables signup for this bootstrap step. Immediately open **Admin Settings → Authentication** and disable **New Sign Ups**, then also set `ENABLE_SIGNUP=false` in `.env` before exposing the service publicly. Keep authentication enabled.
6. Confirm `business-swarm` appears in the model selector. If it does not, check Open WebUI **Admin Settings → Connections** and verify the OpenAI-compatible connection URL `http://swarm-api:8000/v1` with the backend `API_KEY`.

The API has no published host port. It is reachable only by containers on the Compose network. `/health` checks the process; `/ready` checks OpenRouter connectivity without generating a model response.

## Public deployment with Caddy

Use a Linux server with Docker Compose. Set a DNS A record for your chosen hostname to the server's public IPv4 address. Keep `WEBUI_BIND=127.0.0.1` in `.env`, set `DOMAIN=chat.example.com`, and allow inbound TCP 80/443 (UDP 443 is optional for HTTP/3).

First start only the base Compose stack. Create the first administrator through an SSH tunnel, then disable **New Sign Ups** in Open WebUI Admin Settings → Authentication and change `ENABLE_SIGNUP=false` in `.env`. Do not start Caddy or open the public domain until signup is disabled. The login page remains public, but only existing users can sign in.

Start the production overlay:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f caddy
```

Caddy obtains and renews HTTPS certificates automatically. Do not expose the API's port 8000 or Open WebUI's port 3000 directly to the internet. Keep the Docker volumes `open-webui-data`, `caddy-data`, and `caddy-config`; back them up regularly.

## Run without Docker

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Windows: Copy-Item .env.example .env
```

Set `API_KEY` and `OPENROUTER_API_KEY` in `.env`, then:

```bash
python app.py
```

Or run the API locally:

```bash
uvicorn server:app --host 127.0.0.1 --port 8000
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m compileall -q src server.py app.py
python -m pytest -q
```

Tests use a fake chat model and do not need a live OpenRouter request. CI runs the test suite and builds the Docker image.

## Key environment variables

| Variable | Required | Purpose |
|---|---|---|
| `API_KEY` | Yes | Shared secret between Open WebUI and the private API |
| `WEBUI_SECRET_KEY` | Yes | Signs Open WebUI sessions; keep it stable and secret |
| `ENABLE_SIGNUP` | Bootstrap only | Set `true` only for the first private admin setup, then `false` before public exposure |
| `OPENROUTER_API_KEY` | Yes for model use | Upstream model provider key |
| `OPENROUTER_MODEL` | No | Primary OpenRouter model ID |
| `OPENROUTER_FALLBACK_MODELS` | No | Comma-separated OpenRouter fallback model IDs |
| `TAVILY_API_KEY` | No | Enables Tavily instead of DuckDuckGo for web search |
| `MAX_CONCURRENT_RUNS` | No | Maximum simultaneous swarm runs |
| `DOMAIN` | Public deployment only | Hostname served by Caddy |
| `WEBUI_BIND` | No | Defaults to `127.0.0.1`; keep loopback behind Caddy |

## Troubleshooting

- `API_KEY` or `WEBUI_SECRET_KEY` missing: create `.env` and set both secrets.
- API container unhealthy: run `docker compose logs swarm-api`; confirm the Python process starts and `/health` responds.
- `/ready` returns 503: verify `OPENROUTER_API_KEY`, provider connectivity, and account permissions.
- Model unavailable: check the exact model ID and its tool-calling support in OpenRouter; free model availability changes.
- Open WebUI cannot see the model: verify the internal URL `http://swarm-api:8000/v1`, the API key, and `/v1/models` from inside the Compose network.
- Domain has no HTTPS: confirm DNS points to the server, inbound ports 80/443 are reachable, and Caddy logs show successful certificate issuance.
- Port 3000 is already in use: do not start a second `docker run` container. Stop the duplicate or change the local host port in `docker-compose.yml`.
