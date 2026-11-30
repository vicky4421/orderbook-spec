# SPEC-001: Implement user registration endpoint (`POST /api/v1/users/register`)

| Field        | Value |
|--------------|-------|
| Status       | approved |
| Owner        | Vivek Sawant |
| Risk level   | HIGH (touches data model and stores customer PII/credentials) |
| Gates needed | Spec approval, Design approval (HIGH), Merge + release approval |

---

## 1. Goal
Allow new retail shop owners and suppliers to register an account on Orderbook via `POST /api/v1/users/register`, persisting validated user credentials securely in MongoDB Atlas so they can subsequently authenticate and manage supplier orders.

## 2. Context
- **Product requirement:** Core user onboarding for the Orderbook B2B supplier-ordering platform (`client/` + `server/`).
- **Stack and conventions:** Governed by `server/AGENT.md` (Python 3.13+, `uv`, FastAPI, `pymongo` `AsyncMongoClient` + `beanie`, `pwdlib[argon2]`, `pydantic-settings`, `pytest` + `httpx` + `mongomock-motor` for isolated in-memory test DBs).
- **Dependencies on other specs:** None (Phase 0 / first vertical slice).

## 3. Scope
**In scope:**
- Application configuration (`pydantic-settings`) and MongoDB Atlas / Beanie lifespan initialization (`core/config.py`, `core/db.py`).
- Argon2 password hashing utility (`core/security.py`).
- `User` Beanie document model (`models/user.py`) with unique indexes on `username` and `email`.
- Pydantic request/response schemas (`schemas/user.py`) and consistent JSON error handling.
- `POST /api/v1/users/register` endpoint (`routers/user.py`) and registration service (`services/user_service.py`).
- Pytest async integration tests covering happy path, validation errors, and duplicate user conflicts.

**Out of scope:**
- User login, JWT cookie issuance, token refresh, or logout (deferred to `SPEC-002`).
- Email verification OTPs, password reset, or profile updates.
- Rate limiting, CORS hardening, or client-side React integration.

## 4. Acceptance criteria
- **AC1 (Happy path):** Given a valid, unique registration payload (`username`, `email`, `password`, `name`, `contact_number`, `shop_name`, and optional `role` defaulting to `"shop_owner"`), when `POST /api/v1/users/register` is called, then the server returns HTTP `201 Created` with a JSON body containing `id` (string), `username`, `email`, `name`, `contact_number`, `shop_name`, `role`, and `created_at`, and persists the user in MongoDB with an Argon2-hashed `hashed_password` (never plaintext) and `refresh_token: null`.
- **AC2 (Duplicate email or username):** Given an existing user with `email="shop@example.com"` or `username="vivekshop"`, when `POST /api/v1/users/register` is called with the same `email` or `username` (case-insensitive normalized), then the server returns HTTP `409 Conflict` with a structured error message indicating the conflict without creating a duplicate record.
- **AC3 (Invalid input / validation):** Given missing required fields, an invalid email format, a password shorter than 8 characters, or an invalid `role` value (outside `"shop_owner"` / `"supplier"`), when `POST /api/v1/users/register` is called, then the server returns HTTP `422 Unprocessable Entity` with field-level validation details.
- **AC4 (Security & response hygiene):** Given any `201 Created` response from `POST /api/v1/users/register`, then the response JSON body MUST NOT contain `password`, `hashed_password`, `refresh_token`, or raw BSON `_id`.
- **AC5 (Health check / DB readiness):** Given the FastAPI app starts with a valid `MONGODB_URI`, when `GET /api/v1/health` is called, then it returns HTTP `200 OK` with `{"status": "ok"}`.

## 5. Files
**May create / modify:**
- `server/src/app/__init__.py`
- `server/src/app/main.py`
- `server/src/app/core/__init__.py`
- `server/src/app/core/config.py`
- `server/src/app/core/db.py`
- `server/src/app/core/security.py`
- `server/src/app/models/__init__.py`
- `server/src/app/models/user.py`
- `server/src/app/schemas/__init__.py`
- `server/src/app/schemas/user.py`
- `server/src/app/services/__init__.py`
- `server/src/app/services/user_service.py`
- `server/src/app/routers/__init__.py`
- `server/src/app/routers/user.py`
- `server/tests/__init__.py`
- `server/tests/conftest.py`
- `server/tests/test_user_register.py`
- `server/.env.example`

**Must not touch:**
- `client/**`
- `server/pyproject.toml`
- `server/uv.lock`
- `server/AGENT.md`
- `server/specs/**`
- `server/.env`

## 6. Decisions
| ID | Question | Status | Answer / Default | Decided by |
|----|----------|--------|------------------|------------|
| D1 | Does `POST /api/v1/users/register` log the user in immediately (setting JWT cookies) or require a separate `POST /api/v1/users/login` call? | SETTLED | Separate login call (`201 Created` returns user profile only; keeps registration and JWT cookie issuance cleanly isolated). | Vivek Sawant, 2026-11-30 |
| D2 | What are the exact allowed `role` values and default role on registration? | SETTLED | `Literal["shop_owner", "supplier"]`, defaulting to `"shop_owner"`. | Vivek Sawant, 2026-11-30 |
| D3 | Should `contact_number` and `shop_name` be required for all registrations or optional for suppliers? | DEFAULTED | Currently assumed required (`min_length=10` for `contact_number`, `min_length=2` for `shop_name`). Confirm before build. | Vivek Sawant, 2026-11-30 |
| D4 | Which database should `pytest` connect to so tests never pollute production/dev data? | SETTLED | Never call Atlas in tests. tests/conftest.py must initialize Beanie against an isolated in-memory MongoDB mock (mongomock-motor) per test function, with zero network calls to Atlas. | Vivek Sawant, 2026-11-30 |

## 7. Risk (computed, not self-assessed)
Rules that fired:
- [x] Touches authentication / authorization  -> HIGH
- [ ] Touches money / billing                 -> HIGH
- [x] Stores or exposes customer data / PII   -> HIGH
- [x] Changes a data model / migration        -> HIGH
- [x] Changes public API contract             -> MEDIUM
- [ ] Internal change, no data, well tested   -> LOW

**Result:** `HIGH`  
**Consequence:** Spec approval and design approval required before build; human reviews the merge; no autonomous merge.

## 8. Test plan (written BEFORE code; tests must fail first)
| Test name | Covers |
|-----------|--------|
| `test_health_check_returns_ok` | AC5 |
| `test_register_user_success_creates_hashed_user_and_hides_secrets` | AC1, AC4 |
| `test_register_duplicate_email_returns_409` | AC2 |
| `test_register_duplicate_username_case_insensitive_returns_409` | AC2 |
| `test_register_invalid_email_or_short_password_returns_422` | AC3 |
| `test_register_missing_required_fields_returns_422` | AC3 |
| `test_register_invalid_role_returns_422` | AC3 |

## 9. Evidence required to call this done
Save under `server/evidence/SPEC-001/`:
1. `01-red-test.txt`: `uv run pytest -v` output showing all 7 tests FAIL before implementation.
2. `02-green-test.txt`: `uv run pytest -v` output showing all 7 tests PASS after implementation.
3. `03-revert-check.txt`: Checker temporarily reverts the registration service/route logic and shows tests fail again, then restores it.
4. `04-review.md`: Checker's review against `SPEC-001` covering correctness, security (Argon2 hashing, no PII/hash leaks, index enforcement), performance, and maintainability.
5. `05-unrun.txt`: Explicit list of any checks not run (e.g., `ruff` or `mypy` if not installed) with reason.

## 10. Agent instructions
- **Builder:** Create `tests/conftest.py` (using mongomock-motor in-memory client—never Atlas) and `tests/test_user_register.py` first. Run `uv run pytest -v > evidence/SPEC-001/01-red-test.txt` before creating any `src/app/` implementation files. Never edit tests to make them pass. Touch ONLY files listed in Section 5.
- **Checker:** Separate session and context from the Builder. Audit the git diff strictly against Sections 3, 4, and 5, run the revert check into `03-revert-check.txt`, and write `04-review.md`.
- **Stop and ask a human if:** A new dependency is needed, MongoDB Atlas connection fails due to IP allowlist/URI format, or any decision in Section 6 changes.

## 11. Change log
| Date | Change | By |
|------|--------|----|
| 2026-11-30 | Created initial draft | Vivek Sawant |
| 2026-11-30 | Updated D4 to in-memory DB (mongomock-motor) and approved spec | Vivek Sawant |