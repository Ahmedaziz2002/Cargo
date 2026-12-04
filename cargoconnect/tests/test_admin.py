from uuid import uuid4

from fastapi.testclient import TestClient

from app.database.connection import Base, SessionLocal, engine
from app.database.models import User
from app.main import app
from app.services.auth_service import hash_password


def create_admin(email: str) -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        db.add(
            User(
                full_name="Test Administrator",
                email=email,
                password_hash=hash_password("AdminPass123!"),
                role="admin",
            )
        )
        db.commit()


def register_customer(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Shipment Customer",
            "email": f"shipment-{uuid4().hex}@example.test",
            "password": "CustomerPass123!",
        },
    )
    assert response.status_code == 201


def test_admin_update_preserves_history_and_notifies_customer():
    admin_email = f"admin-{uuid4().hex}@example.test"
    create_admin(admin_email)
    admin_client = TestClient(app)
    customer_client = TestClient(app)

    login = admin_client.post(
        "/api/auth/login",
        json={"email": admin_email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    admin_page = admin_client.get("/admin")
    assert admin_page.status_code == 200
    assert 'href="/admin">Dashboard</a>' in admin_page.text
    assert admin_page.text.count('id="logout-button"') == 1
    assert 'id="login-link"' not in admin_page.text
    assert 'href="/admin#support-inbox"' in admin_page.text
    assert 'id="support-inbox"' in admin_page.text
    assert "Support inbox" in admin_page.text
    assert admin_page.text.index('id="support-inbox"') > admin_page.text.index(
        'id="admin-consignment-list"'
    )

    register_customer(customer_client)
    created = customer_client.post(
        "/api/consignments",
        json={
            "origin": "Mombasa",
            "destination": "Nairobi",
            "goods_description": "Fictional test cargo",
        },
    )
    assert created.status_code == 201
    consignment = created.json()

    assert admin_client.get("/api/admin/dashboard").status_code == 200
    listed = admin_client.get("/api/admin/consignments")
    assert listed.status_code == 200
    assert any(item["id"] == consignment["id"] for item in listed.json())

    for status_value, location in (
        ("CONFIRMED", "Mombasa depot"),
        ("IN_TRANSIT", "Mariakani"),
        ("DELIVERED", "Nairobi"),
    ):
        updated = admin_client.post(
            f"/api/admin/consignments/{consignment['id']}/events",
            json={
                "status": status_value,
                "location": location,
                "description": f"Shipment is now {status_value.lower()}.",
            },
        )
        assert updated.status_code == 200

    customer_consignment = customer_client.get(
        f"/api/consignments/{consignment['id']}"
    )
    assert customer_consignment.status_code == 200
    assert customer_consignment.json()["status"] == "DELIVERED"
    assert [event["status"] for event in customer_consignment.json()["events"]] == [
        "REQUESTED",
        "CONFIRMED",
        "IN_TRANSIT",
        "DELIVERED",
    ]

    notifications = customer_client.get("/api/notifications")
    assert notifications.status_code == 200
    assert len(notifications.json()) == 3
    assert any("Mariakani" in item["message"] for item in notifications.json())

    customer_update = customer_client.post(
        f"/api/admin/consignments/{consignment['id']}/events",
        json={
            "status": "IN_TRANSIT",
            "location": "Unauthorized",
            "description": "Should not be accepted.",
        },
    )
    assert customer_update.status_code == 403


def test_admin_endpoint_rejects_anonymous_and_unknown_status():
    client = TestClient(app)
    assert client.get("/api/admin/dashboard").status_code == 401

    admin_email = f"invalid-status-{uuid4().hex}@example.test"
    create_admin(admin_email)
    assert client.post(
        "/api/auth/login",
        json={"email": admin_email, "password": "AdminPass123!"},
    ).status_code == 200
    response = client.post(
        "/api/admin/consignments/999999/events",
        json={
            "status": "ON_THE_MOON",
            "location": "Unknown",
            "description": "Invalid status should fail schema validation.",
        },
    )
    assert response.status_code == 422
