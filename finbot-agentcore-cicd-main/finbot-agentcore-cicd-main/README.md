# FinBot — Finance Research Agent

FinBot is an AI **equity-research assistant**. Ask it about a stock and it
returns a concise, structured analyst brief from live data (fundamentals +
news). A lightweight **intent router** screens every question first, so
off-topic requests are refused cheaply before the main agent ever runs.

## How it works

1. **Route** — `router.classify()` tags the query (`stock_analysis`,
   `market_news`, `general_finance`, `meta`) or refuses it as out-of-scope.
2. **Research** — for in-scope queries, the agent calls tools: Yahoo Finance
   fundamentals, Yahoo Finance news, and Google News (last 24h) via SerpAPI.
3. **Synthesize** — returns a structured brief (fundamentals → valuation signal
   → news sentiment → risks → outlook). It never gives buy/sell advice.

```mermaid
flowchart LR
    Q[User query] --> R{router.classify}
    R -->|out of scope| X[Polite refusal]
    R -->|in scope| A[FinBot agent]
    A --> T1[fundamentals · yfinance]
    A --> T2[news · Yahoo]
    A --> T3[news · SerpAPI]
    T1 --> B[Structured analyst brief]
    T2 --> B
    T3 --> B
```

## Quickstart (local)

```bash
uv sync                        # install dependencies
cp .env.example .env           # then add your GROQ_API_KEY + SERPAPI_API_KEY
uv run python main.py "Give me an analyst brief on NVDA"
```

- Interactive REPL: `uv run python main.py`
- Out-of-scope demo (refused before any agent call):
  `uv run python main.py "suggest me a diet plan"`

## CI/CD — automated deploy

Push to `main` → **CI** (ruff lint + pytest + a live-agent eval) → if green,
**CD** builds an ARM64 image, pushes it to ECR, and updates the `finbot_cicd`
Amazon Bedrock AgentCore runtime. Pull requests run CI only.

First-time setup (AWS resources + GitHub Secrets/Variables) is a one-time
walkthrough: **[`docs/SETUP.md`](docs/SETUP.md)**.

## Tech stack

**Groq** (`gpt-oss-20b` agent + `llama-3.1-8b-instant` router) · **LangChain /
LangGraph** · **yfinance** + **SerpAPI** · **Amazon Bedrock AgentCore** (ARM64
serverless container) · **uv**.

> AgentCore is the hosting/runtime — the LLM is still Groq, not a Bedrock model.

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `GROQ_API_KEY` | ✅ | Groq LLM access (agent + router) |
| `SERPAPI_API_KEY` | ✅ (news tool) | Google News search |
| `MAIN_MODEL` | — | Override the agent model (default `openai/gpt-oss-20b`) |
