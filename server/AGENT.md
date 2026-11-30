# AGENT.md — Orderbook Server

## 1. Project Overview
- **Domain:** B2B supplier ordering and order-tracking system for small retail shops (Shop owners, Suppliers, Products, Purchase Orders).
- **Architecture:** Monorepo (`client/` React + Vite + TS, `server/` FastAPI + Python 3.13+). This file governs `server/`.
- **Database:** MongoDB Atlas using `pymongo` (`AsyncMongoClient`) and `beanie` (Pydantic-based async ODM). Schemas are defined from scratch in Python using `snake_case` field names.

## 2. Tech Stack & Tooling
- **Language:** Python 3.13+ (strict PEP 604 type hints: `str | None`, `list[str]`, Pydantic v2).
- **Package Manager:** `uv` ONLY. Never use `pip`, `poetry`, or `requirements.txt`.
- **Core Packages:** `fastapi`, `beanie`, `pymongo`, `pydantic-settings`, `pydantic[email]`, `pyjwt`, `pwdlib[argon2]`, `uvicorn[standard]`.
- **Testing:** `pytest`, `pytest-asyncio`, `httpx` (`AsyncClient`), `mongomock-motor`.

## 3. Exact Verification Commands
Run inside `orderbook/server` via `uv`:
- **Run all tests:** `uv run pytest -v`
- **Run single test file:** `uv run pytest tests/test_<name>.py -v`
- **Start dev server:** `uv run uvicorn app.main:app --reload`

## 4. Directory Structure
```text
server/
  src/
    app/
      core/        # config.py (pydantic-settings), db.py (Atlas + Beanie init), security.py (Argon2 + PyJWT)
      models/      # Beanie Document models (DB schemas)
      schemas/     # Pydantic request/response DTOs
      routers/     # FastAPI route handlers (thin: validate -> service -> response/cookies)
      services/    # Business logic & Beanie queries
      main.py      # FastAPI app instance, CORS, lifespan, exception handlers
  tests/           # Pytest suite (mirrors src/app/)
  specs/           # Feature specs (SPEC-XXX-<slug>.md)
  evidence/        # Saved test/review artifacts per spec (evidence/SPEC-XXX/)
```

## 5. Auth & API Conventions
- **JWT Delivery:** Access and refresh tokens MUST be issued and read via httpOnly, Secure (configurable via settings for local HTTP dev), SameSite=Lax cookies—never expose tokens in response JSON bodies.
- **Password Hashing:** Use pwdlib (PasswordHash.recommended() with Argon2). Never store or log plaintext passwords.
- **Response Discipline:** Serialize MongoDB PydanticObjectId to id: str in response schemas. Never return hashed_password or refresh_token fields in API responses.
- **Environment:** Load secrets (MONGODB_URI, DB_NAME, JWT_SECRET_KEY, CORS_ORIGINS) via pydantic-settings from .env. Never hardcode credentials or commit .env.

## 6. Non-Negotiable SDD Rules
1. **Spec-First:** Never write or modify application code without an approved SPEC-XXX file in specs/. Touch ONLY the files listed in Section 5 of the active spec.

2. **Builder Workflow (Red -> Green):**

- Write failing tests from Section 8 of the spec FIRST.

- Run uv run pytest -v and save output to evidence/SPEC-XXX/01-red-test.txt.

- Implement minimal code until tests pass, then save output to evidence/SPEC-XXX/02-green-test.txt.

- NEVER edit a failing test to make it pass.

3. **Checker Workflow (Separate Session):**

- Review the git diff strictly against the spec's Acceptance Criteria.

- Temporarily revert the implementation, confirm tests fail again, and save output to evidence/SPEC-XXX/03-revert-check.txt (then restore the fix).

- Write review findings to evidence/SPEC-XXX/04-review.md.

- Stop Conditions: Stop and ask the human if a task requires files outside Section 5, a new uv add dependency, or if any Acceptance Criterion is ambiguous.