# MailPulse AI

A small, local-first email triage prototype. FastAPI serves a single-page workspace, and a LangGraph workflow pauses for human approval before recording proposed actions. The default client is deterministic and requires no API keys.

## Run

From the repository root, using Python 3.11 or newer

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app:app --reload
```

Open http://127.0.0.1:8000. Select an email to run triage, then review its trace and proposed action. Calendar downloads become available after approval. Ghosting drafts can be edited and copied.

## Tests

```powershell
python -m pytest
```

## Prototype scope

All data, preferences, approvals and graph checkpoints live in memory and reset when the server restarts. Alerting, flagging and draft saving are simulated. The MCP and PDF adapters are placeholders. Live mode reports that integrations are unavailable until they are implemented. The interface uses the Tailwind CDN when reachable and includes its own styles for offline use.
