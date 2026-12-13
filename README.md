# Business Swarm Multi-Agent Assistant (`langgraph-swarm` + Open WebUI + OpenRouter)

A peer-to-peer **LangGraph Swarm** multi-agent business assistant powered by a **free model on OpenRouter** with an **OpenAI-compatible FastAPI backend (`server.py`)** for **Open WebUI**, plus a terminal CLI (`app.py`).

## Swarm Architecture

Instead of a single bottleneck supervisor, all four specialist agents are peers that dynamically hand off control to one another via `langgraph-swarm` (`create_handoff_tool`):

- **`business_agent` (default active agent):** Business strategy, SOP/policy compliance (`knowledge/*.md`), inventory reorder decisions, weighted decision matrices, and Do/Don't guardrails.
- **`search_agent`:** Web search (Tavily if `TAVILY_API_KEY` is set, automatic DuckDuckGo `ddgs` fallback), news search, ArXiv, Wikipedia, and webpage reader.
- **`math_agent`:** Business equations (`sympy`), annual income, growth % & CAGR, break-even & margins, ROI & payback, NPV & IRR, loan amortization, linear forecasting, and unit economics (CAC/LTV).
- **`analyst_agent`:** Reads and analyzes `.txt`, `.md`, `.pdf`, `.pptx`, `.docx`, `.csv`, `.xlsx`, and `.json` files, tabular aggregations (`pandas`), and numeric series statistics.

## Demo / Screenshots

Here is a look at the Terminal CLI (`app.py`) in action, demonstrating the dynamic peer-to-peer agent handoffs:

### 1. Startup & Project Files
![CLI Startup and File Listing](docs/img1.png)
*The CLI starts up, showing available commands and the project file structure.*

### 2. Dynamic Handoff to Math Agent (Compound Interest)
![Math Agent Handoff](docs/img2.png)
*The `business_agent` dynamically transfers control to the `math_agent` to calculate compound interest and return shipping costs.*

### 3. Analyst Agent Policy Compliance
![Analyst Agent Handoff](docs/img3.png)
*The `analyst_agent` takes over to calculate annual return costs and analyze policy compliance based on the `knowledge/` documents.*

### 4. Financial Analysis (NPV & IRR)
![NPV and IRR Calculation](docs/img4.png)
*Handoff to the `math_agent` to calculate the NPV and IRR for a potential investment.*

### 5. Investment Recommendation & Document Search
![Investment Recommendation and Search](docs/img5.png)
*The agent provides a recommendation ("Do not pursue this investment") and attempts to locate a missing Q3 earnings report while listing available documents.*

## Deploy with Docker

```bash
cp .env.example .env      # fill in OPENROUTER_API_KEY, API_KEY, WEBUI_SECRET_KEY
docker compose up -d --build
docker compose logs -f swarm-api
```

Open http://localhost:3000 and create your account straight away: the **first account becomes admin**.
Then pick `business-swarm`.

To put it on a server, keep `WEBUI_BIND=127.0.0.1` and place an HTTPS reverse proxy (Caddy, Nginx) in front.

## Free model limits and privacy

- `:free` models allow 20 requests per minute and 50 per day (1,000 per day after buying $10 of credits).
  One question can use several requests, because each agent step is one call.
- The default NVIDIA free endpoint **logs prompts and outputs**. Do not send confidential or personal data.
  For real customer data, use a paid model with a suitable data policy.
- If you see "No endpoints found matching your data policy", check the privacy settings of your OpenRouter account.
- Free models change often. Change `OPENROUTER_MODEL` in `.env` if one disappears; it must support tool calling.

## Run without Docker

```bash
pip install -r requirements.txt
cp .env.example .env   # add OPENROUTER_API_KEY
python app.py        # terminal chat
python server.py     # API on http://127.0.0.1:8000
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q  # offline, uses a fake model
```

## Safety and design

- The calculator parses expressions itself and never evaluates Python code.
- File tools can read only `knowledge/` and `data/`.
- The webpage reader refuses private and internal addresses, including after redirects.
  It does not fully defend against DNS rebinding; use a network egress rule if that matters.
- The API requires a key, limits concurrent runs, and keeps errors out of replies.
- The API is stateless: Open WebUI sends the history, so users never share memory.
  Tool results from earlier turns are not carried over, only the visible messages.
- Company knowledge is searched by section with BM25. Rebuild after editing documents.
