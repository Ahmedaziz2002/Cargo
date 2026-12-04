from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_register_login_logout_and_me():
    email = f"customer-{uuid4().hex}@example.test"
    registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Customer",
            "email": email,
            "password": "SecurePass123!",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["role"] == "customer"
    assert "password_hash" not in registration.json()

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "SecurePass123!"},
    )
    assert login.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_duplicate_registration_is_rejected():
    email = f"duplicate-{uuid4().hex}@example.test"
    payload = {
        "full_name": "Duplicate Customer",
        "email": email,
        "password": "SecurePass123!",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_public_registration_cannot_assign_admin_role():
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Role Safety Customer",
            "email": f"role-{uuid4().hex}@example.test",
            "password": "SecurePass123!",
            "role": "admin",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "customer"


def test_authenticated_customer_sees_dashboard_navigation_not_signup_ctas():
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Navigation Customer",
            "email": f"navigation-{uuid4().hex}@example.test",
            "password": "SecurePass123!",
        },
    )
    assert response.status_code == 201

    home = client.get("/")
    dashboard = client.get("/dashboard")
    assert 'href="/dashboard">Dashboard</a>' in home.text
    assert 'id="logout-button"' in home.text
    assert 'id="login-link"' not in home.text
    assert 'href="/register">Get started</a>' not in home.text
    assert 'href="/consignments/request">Request a shipment</a>' in home.text
    assert 'href="/support"' in home.text
    assert "Help &amp; support" in home.text
    assert 'href="/support"' in dashboard.text
    assert dashboard.text.count('id="logout-button"') == 1

    client.post("/api/auth/logout")
    anonymous_home = client.get("/")
    assert 'id="login-link"' in anonymous_home.text
    assert 'href="/register">Get started</a>' in anonymous_home.text
    assert "support-launcher" not in anonymous_home.text
