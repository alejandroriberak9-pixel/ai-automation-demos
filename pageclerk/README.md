# Pageclerk — Landing + AI Support Chat

A fictional personal portfolio demo, not client work. Start it from the workspace root with uvicorn pageclerk.main:app --reload --port 8001 and open http://127.0.0.1:8001.

The editable FAQ is knowledge_base.json. Without OPENAI_API_KEY, a local FAQ matcher answers supported questions. With a key, an OpenAI-compatible model answers from the FAQ and provides a confidence score. Low-confidence questions are logged to local SQLite and offered to a human through a mailto link. The browser opens an email draft; this demo does not send messages. Inspect the local hand-off log at GET /api/unanswered.
