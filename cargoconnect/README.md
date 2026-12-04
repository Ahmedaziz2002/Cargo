# CargoConnect

CargoConnect is a FastAPI and SQLite logistics MVP for direct customer-to-company
shipment requests and operational tracking.

## Phase 1 status

The foundation is implemented:

- FastAPI application and startup database creation
- SQLAlchemy models for users, consignments, tracking events, messages and notifications
- Jinja2 landing page and responsive CSS
- SQLite configuration through environment variables
- Health endpoint

## Phase 2 status

Authentication and the customer shipment workflow are implemented:

- Customer registration and login using Argon2 password hashing
- Signed, HttpOnly session cookies
- Shipment request creation with a unique tracking reference
- Initial permanent tracking event
- Customer-owned consignment API routes
- Public, deliberately limited tracking lookup
- Customer dashboard, shipment request and tracking pages

## Phase 3 status

The staff workflow is implemented:

- Admin account creation is available only through the local CLI; there is no public admin registration endpoint.
- Admins can view dashboard metrics and all customer consignments at `/admin`.
- Staff updates append permanent tracking events, update the current shipment status, and create in-app customer notifications.
- Customers can see notification updates on their dashboard.

Create the first admin from the project directory:

```bash
../venv/bin/python -m app.create_admin
```

Enter the admin name, email and password when prompted. The password is not
displayed and is stored as an Argon2 hash. Then run the server and log in at
`http://127.0.0.1:8000/login`; admins are sent to `/admin`.

The CLI must only be run by a trusted developer or operator with local access
to the application environment and database.

Customers create accounts at `/register`. Customers and staff both use the same
`/login` page; use the email and password entered during admin creation to sign
in as staff. Successful login routes the account to the correct dashboard.
The navigation header changes to Dashboard and Log out while a session is active.

## Phase 4 status

Customer support messaging is available at `/support`:

- The rule-based assistant identifies greetings/thanks, shipment-status questions, known issue keywords, and unclear messages.
- It answers only from a customer's own recorded shipment status and latest event; casual conversation does not open a support ticket.
- Assistant questions and replies are saved per customer, with optional shipment context, and reappear when the support page is reopened.
- Clear issues such as delay, damage or cancellation are sent as messages attached to the selected shipment. Unclear messages get a clarification prompt instead of creating an admin ticket.
- Customers can also send a direct message to staff and view replies in that shipment's conversation.
- Admins can read and reply to customer conversations from the Support inbox on `/admin`.
- Incoming messages and replies create in-app notifications for the recipient.

The assistant is deterministic and uses application data only. It is not an
external AI integration, does not send SMS/email/WhatsApp, and does not change
shipment data. This lightweight intent detection is keyword/rule based and can
misunderstand unusual phrasing; customers can always use "Send to staff" to
contact an admin directly. They must select one of their own shipments before
sending a support message.

## Run locally

```bash
cd /home/ahmed/Projects/Hackathon/cargoconnect
../venv/bin/python -m pip install -r requirements.txt
../venv/bin/uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/` for the landing page.

Verify the foundation API:

```bash
curl http://127.0.0.1:8000/api/health
```

Run the Phase 1 tests:

```bash
../venv/bin/python -m pytest -q
```

## Configuration

Copy `.env.example` to `.env` and replace `SESSION_SECRET` with a long random
value for environments beyond local development.

The SQLite database is written to `cargoconnect.db` in this project directory.
Database files and `.env` are intentionally ignored by Git.
