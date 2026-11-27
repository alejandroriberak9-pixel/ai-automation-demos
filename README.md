# AI Lead Qualifier & CRM Sync + Pageclerk

Two independent, local-first portfolio demos by a freelance automation and AI developer. Both are personal demos with fictional sample data; neither is client work.

## Live demos

Both apps are live on Render's Free plan, running in deterministic mock mode with fictional sample data. These are personal portfolio demos, not client work.

- [Leadflow — AI lead qualifier](https://ai-lead-qualifier-demo.onrender.com)
- [Pageclerk — support chat](https://pageclerk-demo.onrender.com)

Free instances may sleep when idle, so the first load after a pause can take about 30–50 seconds.

## Quick start

Requirements: Python 3.10+ and pip. No paid accounts are needed. Without an API key, both apps use deterministic local mock behavior.

1. Create and activate a virtual environment:
   py -3 -m venv .venv
   .\\.venv\\Scripts\\Activate.ps1
   On macOS/Linux: python3 -m venv .venv && source .venv/bin/activate
2. Install dependencies with python -m pip install -r requirements.txt.
3. Optional: copy .env.example to .env and configure an OpenAI-compatible provider. Keep .env local; it is ignored by git.
4. Start each app in a separate terminal:
   uvicorn lead_qualifier.main:app --reload --port 8000
   uvicorn pageclerk.main:app --reload --port 8001
5. Open [Leadflow](http://127.0.0.1:8000) and [Pageclerk](http://127.0.0.1:8001).

The databases are created under data/, which is gitignored. Each app has a local health endpoint, and FastAPI interactive API docs are at /docs on its port.

## Deploy on Render

Both apps deploy as free Render web services from the Blueprint in `render.yaml`.

1. Push this repository to GitHub.
2. In Render, create a new Blueprint and point it at the repo.
3. Render starts two free Python services: `ai-lead-qualifier-demo` and `pageclerk-demo`.

Each service binds with `uvicorn … --host 0.0.0.0 --port $PORT`. Health checks use `GET /api/health`. Free instances may spin down after being idle, so the first request after a pause can take about a minute. Leave `OPENAI_API_KEY` unset to stay in mock mode; set it (and the other optional variables from `.env.example`) only in the Render dashboard if you want a provider-backed scorer or chat.

Screenshots for this README will live in `docs/screenshots/`.

## Demo 1 — AI Lead Qualifier & CRM Sync (priority 1)

![AI Lead Qualifier & CRM Sync demo](docs/screenshots/lead-qualifier.png)

The form accepts name, email, phone, message, and source. The included n8n webhook accepts the same JSON shape. The helper normalizes email and phone, checks either identifier against SQLite, and atomically inserts or updates one CRM row. If email and phone point at different records, the submission goes to review instead of being merged.

The scorer returns a 0–100 score, hot / warm / cold label, and short reason. OPENAI_API_KEY enables an OpenAI-compatible chat completions endpoint; with no key, a visible deterministic mock scores intent signals. The mock is a demo heuristic, not a trained model.

Incomplete or invalid leads go to the SQLite review queue. The CRM write is one SQLite transaction. Local form/API submissions retry a failed write up to three times after the first attempt; after a final failure the payload and error are stored in error_alerts. There is no partly committed CRM row. The n8n path lets n8n own retries and calls the helper alert endpoint once after its retry branch is exhausted. Alert records are visible at GET /api/alerts.

### Run and try it

- Choose Load sample, then Qualify this lead. The score and saved row appear in the CRM panel.
- Submit the sample again. It updates the existing row instead of adding a duplicate.
- Clear the email and phone or remove name/message to see the review queue path.
- GET /api/crm, GET /api/review, GET /api/alerts, and GET /api/health expose local demo state.

### Import the n8n workflow

1. Start the helper on port 8000.
2. Start a self-hosted local n8n instance (for example, run npx n8n in another terminal and open http://localhost:5678).
3. In n8n, import n8n/lead-qualifier-workflow.json from disk. It is inactive on import.
4. For a quick test, open the Lead intake webhook node and listen for a test event, then POST a JSON lead to its test URL. For ongoing use, publish/activate the workflow and POST to /webhook/lead-qualifier.
5. The HTTP node retries three times. If the helper still fails, the error output sends the item to POST /api/alerts, which stores an alert containing the payload.

The exported URL uses 127.0.0.1:8000, which works when n8n runs directly on the same computer. If n8n runs in Docker, change the host to host.docker.internal. The workflow has no n8n credentials or external CRM dependency. This demo uses SQLite; no Google Sheets account or API credentials are needed.

## Tests

Run python -m pytest -q.

The tests cover a new lead, email and phone deduplication, invalid input, conflicting identities, retry then success, and permanent CRM failure with a payload alert and no partial write.

## Demo 2 — Pageclerk: Landing + AI Support Chat (priority 2)

![Pageclerk landing and AI support chat demo](docs/screenshots/pageclerk.png)

Pageclerk is a fictional sample business landing page with an embedded support widget. Its small FAQ is editable in pageclerk/knowledge_base.json. With an API key, the assistant answers from that FAQ and returns confidence. Without one, a local FAQ matcher provides deterministic answers.

When confidence is low, the assistant says it does not know, logs the unanswered question in local SQLite, and offers a mailto link using PAGECLERK_SUPPORT_EMAIL. The browser opens an email draft; this demo does not send messages. Answered questions are not stored. Inspect hand-offs at GET /api/unanswered on port 8001.

Run the shared quick start, then open http://127.0.0.1:8001. Click Talk to us, ask “Can I try the demo locally?”, then ask an unrelated question. Edit the FAQ JSON and refresh to change what the assistant can answer.

## OpenAI-compatible provider (optional)

Copy .env.example to .env and set:
- OPENAI_API_KEY — local environment only; never put a real key in source or screenshots.
- OPENAI_BASE_URL — API root, such as https://api.openai.com/v1 or another compatible service.
- OPENAI_MODEL — model name exposed by that service.

Restart both app processes after editing .env. The health endpoints and interfaces show mock or provider-backed mode. The key is sent only to the configured API endpoint. Lead messages and Pageclerk questions are sent there only when provider-backed mode is enabled.

## Two-minute Loom walkthrough checklist

- 0:00–0:10 — Set context: these are personal portfolio demos with fictional sample data; point out mock mode.
- 0:10–0:35 — Qualify a lead: load and submit the sample; show score, reason, and CRM row.
- 0:35–0:50 — Deduplication and review: submit again to update the same row, then send an incomplete lead to review.
- 0:50–1:05 — Show orchestration: trace webhook → local helper → error-payload alert branch in n8n.
- 1:05–1:40 — Pageclerk: ask a FAQ question, then an unsupported question; show hand-off and email draft link.
- 1:40–2:00 — Close with the editable FAQ, local SQLite storage, tests, and runbook. Do not show .env values or real personal information.
