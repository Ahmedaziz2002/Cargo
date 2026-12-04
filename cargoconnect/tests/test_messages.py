from uuid import uuid4

from fastapi.testclient import TestClient

from app.database.connection import Base, SessionLocal, engine
from app.database.models import User
from app.main import app
from app.services.auth_service import hash_password


def create_admin() -> str:
    email = f"support-admin-{uuid4().hex}@example.test"
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        db.add(
            User(
                full_name="Support Administrator",
                email=email,
                password_hash=hash_password("SupportAdminPass123!"),
                role="admin",
            )
        )
        db.commit()
    return email


def register_customer(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Support Customer",
            "email": f"support-customer-{uuid4().hex}@example.test",
            "password": "SupportCustomerPass123!",
        },
    )
    assert response.status_code == 201


def create_consignment(client: TestClient) -> dict:
    response = client.post(
        "/api/consignments",
        json={
            "origin": "Mombasa",
            "destination": "Nairobi",
            "goods_description": "Fictional support test goods",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_support_assistant_handoff_and_admin_reply():
    admin_email = create_admin()
    admin_client = TestClient(app)
    customer_client = TestClient(app)
    assert admin_client.post(
        "/api/auth/login",
        json={"email": admin_email, "password": "SupportAdminPass123!"},
    ).status_code == 200
    register_customer(customer_client)
    consignment = create_consignment(customer_client)
    consignment_id = consignment["id"]

    factual_answer = customer_client.post(
        "/api/support/assistant",
        json={
            "question": "Where is my shipment right now?",
            "consignment_id": consignment_id,
        },
    )
    assert factual_answer.status_code == 200
    assert factual_answer.json()["intent"] == "shipment_info"
    assert factual_answer.json()["forwarded_to_staff"] is False
    assert "REQUESTED" in factual_answer.json()["answer"]

    status_definition = customer_client.post(
        "/api/support/assistant",
        json={"question": "What does delayed mean?"},
    )
    assert status_definition.status_code == 200
    assert status_definition.json()["forwarded_to_staff"] is False
    assert "delay has been recorded" in status_definition.json()["answer"]

    handoff = customer_client.post(
        "/api/support/assistant",
        json={
            "question": "My shipment is damaged and I need help.",
            "consignment_id": consignment_id,
        },
    )
    assert handoff.status_code == 200
    assert handoff.json()["intent"] == "needs_staff"
    assert handoff.json()["forwarded_to_staff"] is True
    assert "sent your message" in handoff.json()["answer"]

    thread = customer_client.get(
        f"/api/consignments/{consignment_id}/messages"
    )
    assert thread.status_code == 200
    assert len(thread.json()) == 1
    customer_message_id = thread.json()[0]["id"]

    inbox = admin_client.get("/api/admin/messages")
    assert inbox.status_code == 200
    assert any(item["id"] == customer_message_id for item in inbox.json())

    reply = admin_client.post(
        f"/api/admin/messages/{customer_message_id}/reply",
        json={"message": "We are sorry this happened. Our team is reviewing it."},
    )
    assert reply.status_code == 201

    refreshed_thread = customer_client.get(
        f"/api/consignments/{consignment_id}/messages"
    )
    assert refreshed_thread.status_code == 200
    assert len(refreshed_thread.json()) == 2
    assert refreshed_thread.json()[1]["message"].startswith("We are sorry")
    notifications = customer_client.get("/api/notifications")
    assert notifications.status_code == 200
    assert any(
        item["title"] == "Reply from CargoConnect support"
        for item in notifications.json()
    )


def test_customer_cannot_read_other_customer_support_thread_or_admin_inbox():
    create_admin()
    first_customer = TestClient(app)
    second_customer = TestClient(app)
    register_customer(first_customer)
    consignment = create_consignment(first_customer)
    register_customer(second_customer)

    response = second_customer.get(
        f"/api/consignments/{consignment['id']}/messages"
    )
    assert response.status_code == 404
    bot_response = second_customer.post(
        "/api/support/assistant",
        json={
            "question": "Where is my shipment?",
            "consignment_id": consignment["id"],
        },
    )
    assert bot_response.status_code == 404
    assert second_customer.get("/api/admin/messages").status_code == 403


def test_support_assistant_requires_login():
    response = TestClient(app).post(
        "/api/support/assistant",
        json={"question": "Where is my shipment?"},
    )
    assert response.status_code == 401


def test_assistant_separates_chat_clarification_and_customer_status_questions():
    customer = TestClient(app)
    register_customer(customer)
    consignment = create_consignment(customer)

    greeting = customer.post(
        "/api/support/assistant",
        json={"question": "Hello there!"},
    )
    assert greeting.status_code == 200
    assert greeting.json()["intent"] == "conversation"
    assert greeting.json()["forwarded_to_staff"] is False

    thanks = customer.post(
        "/api/support/assistant",
        json={"question": "Thanks!"},
    )
    assert thanks.status_code == 200
    assert thanks.json()["intent"] == "conversation"

    unclear = customer.post(
        "/api/support/assistant",
        json={"question": "Can you help me with something?"},
    )
    assert unclear.status_code == 200
    assert unclear.json()["intent"] == "clarify"
    assert unclear.json()["forwarded_to_staff"] is False

    tracking_question = customer.post(
        "/api/support/assistant",
        json={
            "question": "Can you help me check the status?",
            "consignment_id": consignment["id"],
        },
    )
    assert tracking_question.status_code == 200
    assert tracking_question.json()["intent"] == "shipment_info"
    assert tracking_question.json()["forwarded_to_staff"] is False

    issue_without_shipment = customer.post(
        "/api/support/assistant",
        json={"question": "My package is damaged."},
    )
    assert issue_without_shipment.status_code == 200
    assert issue_without_shipment.json()["intent"] == "needs_staff"
    assert issue_without_shipment.json()["forwarded_to_staff"] is False

    delayed_issue = customer.post(
        "/api/support/assistant",
        json={
            "question": "My package has been delayed.",
            "consignment_id": consignment["id"],
        },
    )
    assert delayed_issue.status_code == 200
    assert delayed_issue.json()["intent"] == "needs_staff"
    assert delayed_issue.json()["forwarded_to_staff"] is True

    thread = customer.get(f"/api/consignments/{consignment['id']}/messages")
    assert thread.status_code == 200
    assert len(thread.json()) == 1
    assert thread.json()[0]["message"] == "My package has been delayed."

    general_history = customer.get("/api/support/assistant/history")
    assert general_history.status_code == 200
    assert [item["sender_role"] for item in general_history.json()] == [
        "customer",
        "assistant",
        "customer",
        "assistant",
        "customer",
        "assistant",
        "customer",
        "assistant",
    ]
    shipment_history = customer.get(
        f"/api/support/assistant/history?consignment_id={consignment['id']}"
    )
    assert shipment_history.status_code == 200
    assert len(shipment_history.json()) == 12
    assert shipment_history.json()[-2]["message"] == "My package has been delayed."


def test_assistant_history_rejects_another_customers_shipment():
    first_customer = TestClient(app)
    second_customer = TestClient(app)
    register_customer(first_customer)
    consignment = create_consignment(first_customer)
    register_customer(second_customer)

    response = second_customer.get(
        f"/api/support/assistant/history?consignment_id={consignment['id']}"
    )
    assert response.status_code == 404
