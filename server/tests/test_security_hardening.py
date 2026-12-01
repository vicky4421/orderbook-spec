import pytest
import pytest_asyncio
from app.main import app
from httpx import ASGITransport, AsyncClient


def valid_payload(**overrides):
    payload = {
        "username": "securityuser",
        "email": "security@example.com",
        "password": "securepassword123",
        "name": "Vivek Sawant",
        "contact_number": "9876543210",
        "shop_name": "Sawant Retail",
        "role": "shop_owner",
    }
    payload.update(overrides)
    return payload


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.mark.asyncio
async def test_api_responses_include_security_headers(async_client):
    health_response = await async_client.get("/api/v1/health")
    register_response = await async_client.post(
        "/api/v1/users/register",
        json=valid_payload(),
    )

    for response in (health_response, register_response):
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert (
            response.headers["Referrer-Policy"]
            == "strict-origin-when-cross-origin"
        )
        assert response.headers["Permissions-Policy"] == (
            "geolocation=(), microphone=(), camera=()"
        )
        assert response.headers["Cache-Control"] == "no-store"
        assert (
            response.headers["Content-Security-Policy"]
            == "default-src 'none'; frame-ancestors 'none'"
        )


@pytest.mark.asyncio
async def test_docs_endpoint_exempt_from_strict_api_csp(async_client):
    response = await async_client.get("/docs")

    assert response.status_code == 200
    assert "default-src 'none'" not in response.headers.get(
        "Content-Security-Policy", ""
    )


@pytest.mark.asyncio
async def test_cors_allows_configured_origin_and_blocks_unknown_origin(async_client):
    trusted_response = await async_client.options(
        "/api/v1/users/register",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    unknown_response = await async_client.options(
        "/api/v1/users/register",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert trusted_response.status_code == 200
    assert (
        trusted_response.headers["Access-Control-Allow-Origin"]
        == "http://localhost:5173"
    )
    assert "Access-Control-Allow-Origin" not in unknown_response.headers


@pytest.mark.asyncio
async def test_register_rate_limit_returns_429_on_sixth_request(async_client):
    for index in range(6):
        response = await async_client.post(
            "/api/v1/users/register",
            json=valid_payload(
                username=f"rateuser{index}",
                email=f"rate{index}@example.com",
                contact_number=f"987654321{index}",
            ),
        )
        if index < 5:
            assert response.status_code in (201, 409)
        else:
            assert response.status_code == 429
            assert "Retry-After" in response.headers
            assert response.json() == {
                "detail": "Rate limit exceeded. Try again later."
            }


@pytest.mark.asyncio
async def test_sanitization_rejects_null_bytes_control_chars_and_nosql_operators(
    async_client,
):
    invalid_payloads = [
        valid_payload(username="vivekshop", shop_name="vivek\x00shop"),
        valid_payload(username="vivekshop", shop_name="Sawant\nRetail"),
        valid_payload(username="$ne"),
        valid_payload(username="admin.role"),
        valid_payload(username={"$gt": ""}),
        valid_payload(contact_number="98765-43210"),
        valid_payload(password="a" * 129),
        valid_payload(password="pass\x00word123"),
    ]

    for index, payload in enumerate(invalid_payloads):
        payload = dict(payload)
        payload["email"] = f"invalid{index}@example.com"
        response = await async_client.post(
            "/api/v1/users/register",
            json=payload,
        )
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_sanitization_normalizes_whitespace_on_valid_registration(
    async_client,
):
    response = await async_client.post(
        "/api/v1/users/register",
        json=valid_payload(
            username="  VivekShop  ",
            email="  viveknormalized@example.com  ",
            name="  Vivek   Sawant  ",
            contact_number="  9876543210  ",
            shop_name="  Sawant   Retail  ",
        ),
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Vivek Sawant"
    assert response.json()["shop_name"] == "Sawant Retail"


@pytest.mark.asyncio
async def test_oversized_payload_returns_413(async_client):
    response = await async_client.post(
        "/api/v1/users/register",
        json={
            "username": "oversized",
            "email": "oversized@example.com",
            "password": "securepassword123",
            "name": "Oversized User",
            "contact_number": "9876543210",
            "shop_name": "Oversized Shop",
            "extra": "x" * (64 * 1024),
        },
    )

    assert response.status_code == 413
