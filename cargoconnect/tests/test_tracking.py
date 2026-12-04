from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_public_tracking_returns_progress_without_customer_details():
    email = f"tracking-{uuid4().hex}@example.test"
    assert client.post(
        "/api/auth/register",
        json={
            "full_name": "Tracking Customer",
            "email": email,
            "password": "SecurePass123!",
        },
    ).status_code == 201
    consignment = client.post(
        "/api/consignments",
        json={
            "origin": "Mombasa",
            "destination": "Nairobi",
            "goods_description": "Fictional shipment",
        },
    )
    assert consignment.status_code == 201
    created = consignment.json()

    response = client.get(
        f"/api/tracking/{created['tracking_number'].lower()}"
    )
    assert response.status_code == 200
    public_data = response.json()
    assert public_data["tracking_number"] == created["tracking_number"]
    assert public_data["origin"] == "Mombasa"
    assert public_data["destination"] == "Nairobi"
    assert len(public_data["events"]) >= 1
    assert "customer_id" not in public_data
    assert "email" not in str(public_data)
    assert "password_hash" not in str(public_data)


def test_missing_tracking_reference_returns_404():
    response = client.get("/api/tracking/CC-NOT-A-REAL-REFERENCE")
    assert response.status_code == 404
