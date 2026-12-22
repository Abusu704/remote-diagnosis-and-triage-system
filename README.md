# Remote Diagnosis and Triage System — AI Triage Prototype

A small FastAPI prototype that accepts patient-reported symptoms, checks a limited set
of demonstration warning phrases, optionally creates a neutral Gemini summary, and
returns a conservative preliminary pathway.

> **Clinical safety:** This repository is not a clinically validated triage protocol
> or a medical device. Do not use it to make real patient-care decisions. A negative
> red-flag result does not rule out an emergency. Clinical content and rules require
> review, validation, and approval by qualified healthcare professionals before use.

## Run locally (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload
```

On macOS/Linux, activate with `source .venv/bin/activate`.
API: `http://127.0.0.1:8000`; interactive docs: `http://127.0.0.1:8000/docs`.

Set `GEMINI_API_KEY` in your local `.env` to enable optional summarization.
Set `GEMINI_MODEL` to a model available to your Google AI project. Gemini is not
used to detect emergencies or decide the care pathway.

## Docker

```bash
docker build -t remote-triage .
docker run --env-file .env -p 8000:8000 remote-triage
```

The Dockerfile starts the root-level `main.py` application. It does not run Alembic
migrations because this repository currently has no migration environment or
database-backed AI-triage implementation.

## Tests

```bash
pytest -q
```

## Current module layout

- `main.py` — FastAPI request validation and orchestration.
- `symptom_checker/` — patient-input normalization.
- `red_flag_detection/` — limited phrase-based demonstration checks.
- `triage/` — conservative pathway selection from explicit inputs.
- `ai_service/` — optional Gemini summarization only.
- `safety/` — response gates based on explicit trusted flags.
- `first_aid/` — lookup for clinician-approved entries (currently empty).
- `tests/` — unit tests.

## Known limitations and work still required

1. The red-flag phrase list is deliberately small and is not clinically complete.
   It needs clinician-authored rules, multilingual/local phrasing, validation data,
   and documented false-negative/false-positive testing.
2. There is no clinically approved urgency classifier yet. Until one is implemented,
   non-emergency cases return `assessment_required`; the system must not guess
   between urgent and routine GP care.
3. The first-aid knowledge base is empty. Do not add guidance without a qualified
   clinical reviewer, authoritative source, review date, and versioning.
4. The safety function checks explicit flags and response presence; it is not
   a reliable natural-language diagnosis or medication classifier.
5. Add authentication, consent, access controls, audit logging, encryption,
   retention/deletion controls, monitoring, and a privacy review before handling
   real patient data.
6. Configure production CORS origins and HTTPS. Never commit `.env` or secrets.
