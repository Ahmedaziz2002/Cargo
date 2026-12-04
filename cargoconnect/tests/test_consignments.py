from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def register_customer(prefix: str) -> str:
    email = f"{prefix}-{uuid4().hex}@example.test"
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": f"{prefix.title()} Customer",
            "email": email,
            "password": "SecurePass123!",
        },
    )
    assert response.status_code == 201
    return email


def test_customer_request_and_ownership():
    register_customer("owner")
    response = client.post(
        "/api/consignments",
        json={
            "origin": "Mombasa",
            "destination": "Nairobi",
            "goods_description": "Fictional packaged goods",
            "weight": 125.5,
        },
    )
    assert response.status_code == 201
    consignment = response.json()
    assert consignment["tracking_number"].startswith("CC-")
    assert consignment["status"] == "REQUESTED"
    assert len(consignment["events"]) == 1

    mine = client.get("/api/consignments/my")
    assert mine.status_code == 200
    assert any(
        item["tracking_number"] == consignment["tracking_number"]
        for item in mine.json()
    )

    register_customer("other")
    forbidden = client.get(f"/api/consignments/{consignment['id']}")
    assert forbidden.status_code == 403


def test_customer_cannot_add_tracking_event():
    register_customer("noadmin")
    consignment = client.post(
        "/api/consignments",
        json={
            "origin": "Kisumu",
            "destination": "Nakuru",
            "goods_description": "Test cargo",
        },
    ).json()
    response = client.post(
        f"/api/admin/consignments/{consignment['id']}/events",
        json={
            "status": "IN_TRANSIT",
            "location": "Mariakani",
            "description": "Cargo is moving.",
        },
    )
    assert response.status_code in (401, 403)
