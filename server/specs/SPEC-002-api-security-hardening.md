# SPEC-002: API Security Hardening (Headers, CORS, Rate Limiting & Input Sanitization)

- **Status:** released
- **Owner:** Vivek Sawant
- **Component:** `server` (FastAPI Backend)
- **Depends On:** `SPEC-001-user-register.md` (`released`)

---

## 1. Objective

Harden the FastAPI backend (`server/`) against common web and API attack vectors before adding authentication tokens or order endpoints:
1. Enforce strict HTTP security headers on every response (including `4xx`/`5xx` error responses).
2. Tighten CORS policy to explicit origins, methods, and headers (no wildcard `*`).
3. Add IP-based rate limiting on `POST /api/v1/users/register` (with safe default limits for general endpoints) to prevent registration spam and credential-stuffing abuse.
4. Harden input sanitization on `UserRegisterRequest` (reject control characters/null bytes, strip leading/trailing whitespace, collapse internal whitespace runs on human text fields, and enforce strict contact number format) and block MongoDB operator injection (`$` / `.` key injection) at the API boundary.

---

## 2. Tech Stack & Dependency Rules

- **Runtime:** Python 3.13, FastAPI, Pydantic v2, Beanie, PyMongo (`AsyncMongoClient`).
- **Rate Limiting Library:** `slowapi` (Starlette/FastAPI-compatible Limiter).
  - **Preferred (Zero-New-Dependency or `slowapi`):** If adding `slowapi`, install via `uv add slowapi` inside `server/` so `pyproject.toml` and `uv.lock` stay synchronized. Do **not** use `pip`.
- **Forbidden:** Do **not** import `motor` in `src/app/**`, do **not** hardcode secrets or allow `allow_origins=["*"]`, and do **not** expose stack traces in `500` responses.

---

## 3. Architectural Decisions

- **D1 — Security Headers Middleware (`src/app/core/security_headers.py`):**
  - Implement a custom ASGI/BaseHTTPMiddleware (or pure ASGI middleware) attached in `src/app/main.py` that sets the following headers on **all** HTTP responses:
    - `X-Content-Type-Options: nosniff`
    - `X-Frame-Options: DENY`
    - `Referrer-Policy: strict-origin-when-cross-origin`
    - `Permissions-Policy: geolocation=(), microphone=(), camera=()`
    - `Cache-Control: no-store` (for `/api/v1/**` responses so sensitive registration/auth payloads are never cached by intermediaries)
    - `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on `/api/v1/**` JSON endpoints (exempt `/docs`, `/redoc`, and `/openapi.json` so Swagger UI continues working in development).
- **D2 — Strict CORS Configuration (`src/app/main.py`):**
  - Configure `CORSMiddleware` using `settings.CORS_ORIGINS` (from `pydantic-settings`).
  - Explicitly restrict:
    - `allow_origins=settings.CORS_ORIGINS` (never `["*"]`)
    - `allow_credentials=True`
    - `allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`
    - `allow_headers=["Authorization", "Content-Type", "X-Request-ID"]`
- **D3 — Rate Limiting (`src/app/core/rate_limit.py`):**
  - Protect `POST /api/v1/users/register` with a strict limit of **`5 requests per minute per client IP`** (`5/minute`).
  - General API routes default to **`60 requests per minute per client IP`** (`60/minute`), excluding `/api/v1/health`.
  - When exceeded, return HTTP **`429 Too Many Requests`** with a JSON body (`{"detail": "Rate limit exceeded. Try again later."}`) and a `Retry-After` header.
  - **Test Isolation Rule:** Rate-limiter storage **must** be reset between tests in `tests/conftest.py` (autouse fixture) so normal functional tests never trip `429` due to previous test cases, while dedicated rate-limit tests in `tests/test_security_hardening.py` can deterministically trigger and assert `429`.
- **D4 — Input Sanitization & NoSQL Injection Defense (`src/app/schemas/user.py` & `src/app/core/sanitization.py`):**
  - Create reusable Pydantic v2 `BeforeValidator` / field validators in `src/app/core/sanitization.py`:
    1. **Reject Null Bytes & Control Characters:** Any string containing `\x00` or ASCII control chars (`\x01`–`\x1f`, `\x7f`, excluding standard space) must raise a `ValueError` (`422 Unprocessable Entity`).
    2. **Whitespace Normalization:** Strip leading/trailing whitespace on `username`, `email`, `name`, `contact_number`, and `shop_name`; collapse consecutive internal spaces on `name` and `shop_name` (`"  Sawant   Retail  "` -> `"Sawant Retail"`).
    3. **Strict Username & Contact Validation:**
       - `username`: lowercase alphanumeric + underscores/hyphens only (`^[a-z0-9_-]{3,30}$`) after stripping/lowercasing—blocks MongoDB `$` operators and dot-notation injection (`$ne`, `$gt`, `admin.role`).
       - `contact_number`: digits only (optionally prefixed with `+`), `10` to `15` digits (`^\+?[0-9]{10,15}$`) after stripping spaces/hyphens.
    4. **Password Policy:** Minimum `8` characters, maximum `128` characters (prevents Argon2 CPU DoS from multi-megabyte password strings), reject null bytes (`\x00`), and **never** `.strip()` passwords.
  - **Request Body Size Cap:** Reject oversized JSON payloads (`> 64 KB`) with HTTP **`413 Content Too Large`** (or `413 Request Entity Too Large`) before reading unbounded bodies into memory.

---

## 4. Acceptance Criteria

- **AC1 (Security Headers):** Every `/api/v1/**` response (both `200`/`201` and `409`/`422`) includes `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cache-Control: no-store`, and `Content-Security-Policy`, while `/docs` remains accessible without breaking Swagger assets.
- **AC2 (CORS Enforcement):** Preflight `OPTIONS` requests from an origin in `settings.CORS_ORIGINS` return `Access-Control-Allow-Origin` matching that origin; requests from an untrusted origin (`https://evil.example.com`) do **not** receive `Access-Control-Allow-Origin`.
- **AC3 (Rate Limiting):** Sending 6 consecutive `POST /api/v1/users/register` requests from the same client IP within 1 minute allows the first 5 and rejects the 6th with HTTP **`429`** and a `Retry-After` header.
- **AC4 (Input Sanitization & Injection Blocking):**
  - Null bytes (`"vivek\x00shop"`) or control characters (`"Sawant\nRetail"`) in string fields return **`422`**.
  - MongoDB operator-style usernames (`"$ne"`, `{"$gt": ""}`, `"user.admin"`) return **`422`**.
  - Passwords longer than `128` characters return **`422`** (DoS protection).
  - Valid payloads with extra whitespace in `name` / `shop_name` (`"  Vivek   Sawant  "`) are normalized cleanly (`"Vivek Sawant"`) and persisted.
- **AC5 (Payload Size Limit):** A `POST /api/v1/users/register` request exceeding `64 KB` is rejected with HTTP **`413`**.
- **AC6 (Regression Safety):** All 7 existing tests in `tests/test_user_register.py` continue to pass unmodified.

---

## 5. File Scope & Boundaries

### Allowed Paths (Builder may create/edit ONLY these)
- `server/pyproject.toml` & `server/uv.lock` (only if `uv add slowapi` is used)
- `server/src/app/main.py`
- `server/src/app/core/config.py`
- `server/src/app/core/security_headers.py` (new)
- `server/src/app/core/rate_limit.py` (new)
- `server/src/app/core/sanitization.py` (new)
- `server/src/app/schemas/user.py`
- `server/src/app/routers/user.py`
- `server/tests/conftest.py`
- `server/tests/test_security_hardening.py` (new)

### Forbidden Paths (Must NOT be modified)
- `server/tests/test_user_register.py` (existing regression suite must remain untouched)
- `server/AGENT.md`
- `server/specs/**`
- `server/.env`
- `client/**`

---

## 6. Test Plan (`tests/test_security_hardening.py`)

Write asynchronous pytest tests using `httpx.AsyncClient` (`ASGITransport`):
1. `test_api_responses_include_security_headers`: Verify `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control`, and `Content-Security-Policy` on `/api/v1/health` and `/api/v1/users/register`.
2. `test_docs_endpoint_exempt_from_strict_api_csp`: Verify `GET /docs` returns `200` and does not send `default-src 'none'`.
3. `test_cors_allows_configured_origin_and_blocks_unknown_origin`: Verify `OPTIONS /api/v1/users/register` with `Origin: http://localhost:5173` succeeds with CORS headers, while `Origin: https://evil.example.com` is rejected/omitted.
4. `test_register_rate_limit_returns_429_on_sixth_request`: Send 6 registration attempts from the same IP; verify requests 1–5 are not rate-limited and request 6 returns `429` with `Retry-After`.
5. `test_sanitization_rejects_null_bytes_control_chars_and_nosql_operators`: Verify `422` for `\x00`, `\n` in `shop_name`, `$ne` / `admin.role` in `username`, invalid phone characters, and `>128`-char passwords.
6. `test_sanitization_normalizes_whitespace_on_valid_registration`: Submit `"  Vivek   Sawant  "` and `"  Sawant   Retail  "` and verify `201` response returns `"Vivek Sawant"` and `"Sawant Retail"`.
7. `test_oversized_payload_returns_413`: Send a `>64 KB` JSON payload to `/api/v1/users/register` and verify `413`.

---

## 7. Builder & Checker Workflow (`evidence/SPEC-002/`)

1. **Red Phase:** Builder creates `tests/test_security_hardening.py`, runs `uv run pytest -v`, and saves failing output to `evidence/SPEC-002/01-red-test.txt`.
2. **Green Phase:** Builder implements `security_headers.py`, `rate_limit.py`, `sanitization.py`, updates `schemas/user.py`, `routers/user.py`, `main.py`, and `conftest.py`, runs `uv run pytest -v`, and saves all passing tests (`test_user_register.py` + `test_security_hardening.py`) to `evidence/SPEC-002/02-green-test.txt`.
3. **Checker Audit (Separate Session):**
   - Temporarily disables security headers / rate-limit enforcement to verify tests fail -> `evidence/SPEC-002/03-revert-check.txt`, then restores code and re-verifies green suite.
   - Audits `git diff` against Sections 2–5 -> `evidence/SPEC-002/04-review.md`.
   - Logs unrun checks -> `evidence/SPEC-002/05-unrun.txt`.