const adminList = document.querySelector("#admin-consignment-list");
const adminError = document.querySelector("#admin-error");
const statuses = [
    "REQUESTED",
    "CONFIRMED",
    "GOODS_RECEIVED",
    "PROCESSING",
    "IN_TRANSIT",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "DELAYED",
    "CANCELLED",
];

function escapeHtml(value) {
    const element = document.createElement("div");
    element.textContent = value ?? "";
    return element.innerHTML;
}

function formatDate(value) {
    return new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(new Date(value));
}

async function loadAdminDashboard() {
    adminError.textContent = "";
    try {
        const [dashboardResponse, consignmentsResponse, messagesResponse] = await Promise.all([
            fetch("/api/admin/dashboard"),
            fetch("/api/admin/consignments"),
            fetch("/api/admin/messages"),
        ]);
        if (dashboardResponse.status === 401) {
            window.location.href = "/login";
            return;
        }
        if (dashboardResponse.status === 403) {
            window.location.href = "/dashboard";
            return;
        }
        const dashboard = await dashboardResponse.json();
        const consignments = await consignmentsResponse.json();
        const messages = await messagesResponse.json();
        if (!dashboardResponse.ok || !consignmentsResponse.ok || !messagesResponse.ok) {
            throw new Error(dashboard.detail || consignments.detail || messages.detail || "Unable to load admin dashboard.");
        }

        document.querySelector("#admin-total").textContent = dashboard.total_consignments;
        document.querySelector("#admin-pending").textContent = dashboard.pending_requests;
        document.querySelector("#admin-transit").textContent = dashboard.in_transit;
        document.querySelector("#admin-delivered").textContent = dashboard.delivered;
        document.querySelector("#admin-delayed").textContent = dashboard.delayed;

        if (!consignments.length) {
            adminList.innerHTML = '<div class="empty-state">No consignments to manage yet.</div>';
        } else {
            adminList.innerHTML = consignments.map(renderConsignment).join("");
            adminList.querySelectorAll(".tracking-update-form").forEach((form) => {
                form.addEventListener("submit", submitTrackingUpdate);
            });
        }
        renderAdminMessages(messages);
    } catch (error) {
        adminError.textContent = error.message || "Unable to load admin dashboard.";
    }
}

function renderAdminMessages(messages) {
    const messageList = document.querySelector("#admin-message-list");
    if (!messages.length) {
        messageList.innerHTML = '<div class="empty-state">No customer support messages yet.</div>';
        return;
    }

    const conversations = new Map();
    for (const message of messages) {
        if (!conversations.has(message.consignment_id)) {
            conversations.set(message.consignment_id, []);
        }
        conversations.get(message.consignment_id).push(message);
    }

    messageList.innerHTML = Array.from(conversations.values()).map((conversation) => {
        const latest = conversation[0];
        const history = conversation.slice().reverse().map((message) => `
            <article class="inbox-message ${message.sender_role === "admin" ? "staff-message" : "customer-message"}">
                <div class="inbox-message-meta">
                    <strong>${escapeHtml(message.sender_name)}</strong>
                    <span>${formatDate(message.created_at)}</span>
                </div>
                <p>${escapeHtml(message.message)}</p>
            </article>
        `).join("");
        return `
            <article class="inbox-conversation">
                <header class="admin-card-heading">
                    <div>
                        <span class="tracking-ref">${escapeHtml(latest.tracking_number)}</span>
                        <h3>${escapeHtml(latest.customer_name)} <span class="customer-email">${escapeHtml(latest.customer_email)}</span></h3>
                    </div>
                    <span class="status-badge">${conversation.length} message${conversation.length === 1 ? "" : "s"}</span>
                </header>
                <div class="inbox-history">${history}</div>
                <form class="admin-reply-form" data-message-id="${latest.id}">
                    <label class="sr-only" for="reply-${latest.id}">Reply to ${escapeHtml(latest.customer_name)}</label>
                    <textarea id="reply-${latest.id}" name="message" rows="2" maxlength="5000" required placeholder="Write a reply to the customer"></textarea>
                    <button class="button button-primary" type="submit">Send reply</button>
                </form>
            </article>`;
    }).join("");

    messageList.querySelectorAll(".admin-reply-form").forEach((form) => {
        form.addEventListener("submit", submitAdminReply);
    });
}

function renderConsignment(item) {
    const statusOptions = statuses.map((status) =>
        `<option value="${status}" ${status === item.status ? "selected" : ""}>${status.replaceAll("_", " ")}</option>`
    ).join("");

    return `
        <article class="admin-consignment-card">
            <header class="admin-card-heading">
                <div>
                    <span class="tracking-ref">${escapeHtml(item.tracking_number)}</span>
                    <h3>${escapeHtml(item.origin)} <span aria-hidden="true">&rarr;</span> ${escapeHtml(item.destination)}</h3>
                </div>
                <span class="status-badge ${item.status.toLowerCase()}">${escapeHtml(item.status.replaceAll("_", " "))}</span>
            </header>
            <div class="admin-customer-info">
                <span><strong>Customer:</strong> ${escapeHtml(item.customer_name)} (${escapeHtml(item.customer_email)})</span>
                <span><strong>Requested:</strong> ${formatDate(item.created_at)}</span>
            </div>
            <p class="goods-description">${escapeHtml(item.goods_description)}</p>
            <details class="admin-history">
                <summary>Tracking history (${item.events.length})</summary>
                ${item.events.map((event) => `
                    <p><strong>${escapeHtml(event.status.replaceAll("_", " "))}</strong> · ${escapeHtml(event.location)} — ${escapeHtml(event.description)}</p>
                `).join("")}
            </details>
            <form class="tracking-update-form" data-consignment-id="${item.id}">
                <h4>Record a tracking update</h4>
                <div class="admin-form-grid">
                    <label>Status
                        <select name="status" required>${statusOptions}</select>
                    </label>
                    <label>Location
                        <input name="location" maxlength="255" placeholder="e.g. Mariakani" required>
                    </label>
                    <label class="description-field">Progress note
                        <textarea name="description" rows="2" maxlength="5000" required placeholder="Describe the latest progress"></textarea>
                    </label>
                    <button class="button button-primary update-button" type="submit">Save update</button>
                </div>
            </form>
        </article>`;
}

async function submitTrackingUpdate(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');
    const payload = Object.fromEntries(new FormData(form).entries());
    button.disabled = true;
    adminError.textContent = "";
    try {
        const response = await fetch(
            `/api/admin/consignments/${form.dataset.consignmentId}/events`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            },
        );
        const data = await response.json();
        if (!response.ok) {
            adminError.textContent = data.detail || "Unable to save tracking update.";
            return;
        }
        await loadAdminDashboard();
    } catch (error) {
        adminError.textContent = "Could not connect. Please try again.";
    } finally {
        button.disabled = false;
    }
}

async function submitAdminReply(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');
    const message = new FormData(form).get("message").trim();
    button.disabled = true;
    adminError.textContent = "";
    try {
        const response = await fetch(
            `/api/admin/messages/${form.dataset.messageId}/reply`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message }),
            },
        );
        const data = await response.json();
        if (!response.ok) {
            adminError.textContent = data.detail || "Unable to send reply.";
            return;
        }
        await loadAdminDashboard();
    } catch (error) {
        adminError.textContent = "Could not connect. Please try again.";
    } finally {
        button.disabled = false;
    }
}

document.querySelector("#admin-refresh").addEventListener("click", loadAdminDashboard);
document.querySelector("#admin-refresh-messages").addEventListener("click", loadAdminDashboard);

loadAdminDashboard();
