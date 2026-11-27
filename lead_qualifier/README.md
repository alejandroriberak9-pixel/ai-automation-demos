# AI Lead Qualifier & CRM Sync

Personal portfolio demo with fictional sample data; not client work. See the workspace README for install and n8n import steps.

Run from the workspace root with uvicorn lead_qualifier.main:app --reload --port 8000 and open http://127.0.0.1:8000.

The form and webhook normalize email and phone, route incomplete records to review_queue, then score and upsert valid leads in one SQLite transaction. Unique email and phone constraints prevent duplicate CRM rows. Direct local submissions get one initial write plus three retries; the n8n path delegates retries to n8n and records a final payload alert from its error branch.

Without OPENAI_API_KEY, a deterministic local heuristic supplies the score. With a key, an OpenAI-compatible chat completions endpoint supplies score and reason. Classification is derived from score: hot at 70+, warm at 40–69, cold below 40.

Local records live in data/leads.sqlite3 by default. Inspect /api/crm, /api/review, and /api/alerts.
