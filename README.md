# Healthcare Backend

FastAPI + MySQL + SQLAlchemy modular monolith, following the *Backend Development Plan* (phases 1-10).

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # then edit DATABASE_URL and SECRET_KEY
alembic upgrade head          # creates all tables
python -m scripts.create_admin you@example.com "Your Name"
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs (interactive API docs / OpenAPI contract for the Flutter team) and `GET /health`.

Or with Docker: `docker compose up --build` (MySQL + Redis + API).

## Tests
```bash
pytest -q                                    # SQLite, no setup needed
TEST_DATABASE_URL='mysql+pymysql://user:pw@localhost/healthcare_test?charset=utf8mb4' pytest -q   # real MySQL
```

## Layout
`app/core` config/security/deps · `app/models` tables · `app/schemas` Pydantic · `app/routers` endpoints (thin) ·
`app/services` business rules and integrations · `alembic/` migrations · `tests/`

## Key rules baked in
* Public registration = patient only. GP/pharmacy/admin accounts are created by an admin (`POST /api/admin/users`).
* Red-flag rules run first and override everything; emergencies are `escalated`, never queued. AI (optional, consent-gated)
  can only raise urgency by one level and never clears a flag.
* Prescription codes: random, stored hashed, shown only to the patient, single-use, expiring, atomic claim.
* Payments: price set server-side, signed webhooks (HMAC-SHA512), idempotent via conditional UPDATE + unique ledger rows,
  amounts compared to what was requested, balance derived from the ledger. Amounts are integer pesewas.
* Every sensitive read/write is written to `audit_logs`.

## Moving pieces you must replace before real patient data
See "Manual configuration" in the delivery notes: clinical sign-off on `app/services/triage_rules.py`, secrets, HTTPS,
backups, a verified MySQL host, Paystack/Gemini keys, and a courier integration for delivery.
## AI Triage and Safety Module

This module provides:

- Patient symptom processing.
- AI-powered symptom summarization using Google Gemini.
- Basic emergency warning sign detection.
- Preliminary care pathway routing.
- First-aid guidance retrieval.
- Basic response safety checks.

### AI Integration

Google Gemini is used to summarize patient information.
It does not make diagnoses or independently determine emergency decisions.

### Additional Dependencies

- python-dotenv
- google-genai