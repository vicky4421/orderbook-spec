import pytest
from app.models.user import User


@pytest.mark.asyncio
async def test_health_check_returns_ok(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_register_user_success_creates_hashed_user_and_hides_secrets(client):
    payload = {
        "username": "vivekshop",
        "email": "vivek@example.com",
        "password": "securepassword123",
        "name": "Vivek Sawant",
        "contact_number": "9876543210",
        "shop_name": "Sawant Retail",
        "role": "shop_owner",
    }
    response = await client.post("/api/v1/users/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["username"] == "vivekshop"
    assert data["email"] == "vivek@example.com"
    assert data["name"] == "Vivek Sawant"
    assert data["contact_number"] == "9876543210"
    assert data["shop_name"] == "Sawant Retail"
    assert data["role"] == "shop_owner"
    assert "created_at" in data

    # Verify response hygiene (AC4): no password, hashed_password, refresh_token, or _id
    assert "password" not in data
    assert "hashed_password" not in data
    assert "refresh_token" not in data
    assert "_id" not in data

    # Verify DB persistence & password hashing (AC1): password is not stored plaintext
    user_in_db = await User.find_one(User.email == "vivek@example.com")
    assert user_in_db is not None
    assert user_in_db.hashed_password != "securepassword123"
    assert user_in_db.refresh_token is None


@pytest.mark.asyncio
async def test_register_duplicate_email_returns_409(client):
    payload = {
        "username": "user1",
        "email": "shared@example.com",
        "password": "securepassword123",
        "name": "User One",
        "contact_number": "9876543210",
        "shop_name": "Shop One",
    }
    response1 = await client.post("/api/v1/users/register", json=payload)
    assert response1.status_code == 201

    payload2 = {
        "username": "user2",
        "email": "shared@example.com",
        "password": "securepassword123",
        "name": "User Two",
        "contact_number": "9876543211",
        "shop_name": "Shop Two",
    }
    response2 = await client.post("/api/v1/users/register", json=payload2)
    assert response2.status_code == 409


@pytest.mark.asyncio
async def test_register_duplicate_username_case_insensitive_returns_409(client):
    payload = {
        "username": "VivekShop",
        "email": "vivek1@example.com",
        "password": "securepassword123",
        "name": "Vivek Sawant",
        "contact_number": "9876543210",
        "shop_name": "Sawant Retail",
    }
    response1 = await client.post("/api/v1/users/register", json=payload)
    assert response1.status_code == 201

    payload2 = {
        "username": "vivekshop",
        "email": "vivek2@example.com",
        "password": "securepassword123",
        "name": "Another Vivek",
        "contact_number": "9876543211",
        "shop_name": "Other Retail",
    }
    response2 = await client.post("/api/v1/users/register", json=payload2)
    assert response2.status_code == 409


@pytest.mark.asyncio
async def test_register_invalid_email_or_short_password_returns_422(client):
    payload = {
        "username": "user3",
        "email": "not-an-email",
        "password": "securepassword123",
        "name": "User Three",
        "contact_number": "9876543210",
        "shop_name": "Shop Three",
    }
    response = await client.post("/api/v1/users/register", json=payload)
    assert response.status_code == 422

    payload2 = {
        "username": "user4",
        "email": "user4@example.com",
        "password": "short",
        "name": "User Four",
        "contact_number": "9876543210",
        "shop_name": "Shop Four",
    }
    response2 = await client.post("/api/v1/users/register", json=payload2)
    assert response2.status_code == 422


@pytest.mark.asyncio
async def test_register_missing_required_fields_returns_422(client):
    payload = {"username": "user5"}
    response = await client.post("/api/v1/users/register", json=payload)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_role_returns_422(client):
    payload = {
        "username": "user6",
        "email": "user6@example.com",
        "password": "securepassword123",
        "name": "User Six",
        "contact_number": "9876543210",
        "shop_name": "Shop Six",
        "role": "invalid_role",
    }
    response = await client.post("/api/v1/users/register", json=payload)
    assert response.status_code == 422
