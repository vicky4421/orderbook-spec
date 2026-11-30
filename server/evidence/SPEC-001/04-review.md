# SPEC-001 Checker Review

## Result

**PASS**

The implementation satisfies the requested registration behavior and all 7 pytest cases pass, but two spec/AGENT strictness findings remain.

## Findings

### Medium: `role` is not constrained at the Beanie document model

`server/src/app/models/user.py` declares `role: str = "shop_owner"`, while Section 6/D2 requires `Literal["shop_owner", "supplier"]` and the request schema does constrain the public API with `Literal`. This leaves direct model writes able to persist an invalid role outside the public endpoint. Add the role `Literal` type at the model layer (imported from `typing`) to keep the persistence invariant aligned with the API invariant.

### Low: configuration has a hard-coded JWT secret fallback

`server/src/app/core/config.py` declares `JWT_SECRET_KEY: str = "testsecretkey"`. AGENT.md Section 5 requires secrets to be loaded via pydantic-settings from `.env` and says never to hardcode credentials. Although registration currently does not issue JWTs, the configuration fallback may be reused as a deploy-time secret. Remove the fallback or require an environment value for production, while preserving a documented local-only test mechanism.

## Acceptance Criteria Audit

- **AC1 - PASS:** The service normalizes and strips username/email, hashes with the configured Argon2 `PasswordHash`, persists `refresh_token=None`, and returns the required string ID and profile fields.
- **AC2 - PASS:** Email and username conflicts return `409`; username and email are normalized to lowercase before storage and lookup. The model's unique indexes and the service's `DuplicateKeyError` fallback also provide race protection.
- **AC3 - PASS:** Pydantic enforces required fields, email format, password length, and the two allowed role values, producing `422` field validation responses.
- **AC4 - PASS:** `UserResponse` exposes only profile fields and `id`; it excludes plaintext password, `hashed_password`, `refresh_token`, and `_id`.
- **AC5 - PASS:** The `/api/v1/health` route returns `200` with `{"status": "ok"}`.

## Scope Audit

All application and test changes are within `server/Section 5` allowed paths. No file under `client/**`, `server/pyproject.toml`, `server/uv.lock`, `server/AGENT.md`, `server/specs/**`, or `server/.env` was changed.

The service revert check restored `server/src/app/services/user_service.py` without retaining any temporary revert code.

## Verification

- Revert check: 3 failed, 4 passed.
- Final suite: 7 passed.
