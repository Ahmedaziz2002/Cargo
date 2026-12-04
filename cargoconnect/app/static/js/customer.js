const consignmentList = document.querySelector("#consignment-list");

async function loadNotifications() {
    const notificationList = document.querySelector("#notification-list");
    if (!notificationList) return;
    try {
        const response = await fetch("/api/notifications");
        if (response.status === 401) {
            window.location.href = "/login";
            return;
        }
        if (!response.ok) throw new Error("Unable to load notifications.");
        const notifications = await response.json();
        if (!notifications.length) {
            notificationList.innerHTML = '<div class="empty-state">No shipment notifications yet.</div>';
            return;
        }
        notificationList.innerHTML = notifications.map((item) => `
            <article class="notification-row ${item.is_read ? "read" : "unread"}">
                <div>
                    <strong>${escapeHtml(item.title)}</strong>
                    <p>${escapeHtml(item.message)}</p>
                </div>
                <span>${formatDate(item.created_at)}</span>
            </article>
        `).join("");
    } catch (error) {
        notificationList.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
    }
}

async function loadConsignments() {
    if (!consignmentList) return;
    try {
        const response = await fetch("/api/consignments/my");
        if (response.status === 401) {
            window.location.href = "/login";
            return;
        }
        if (!response.ok) throw new Error("Unable to load shipments.");
        const consignments = await response.json();

        document.querySelector("#total-consignments").textContent = consignments.length;
        document.querySelector("#active-consignments").textContent =
            consignments.filter((item) => !["DELIVERED", "CANCELLED"].includes(item.status)).length;
        document.querySelector("#delivered-consignments").textContent =
            consignments.filter((item) => item.status === "DELIVERED").length;

        if (!consignments.length) {
            consignmentList.innerHTML = `
                <div class="empty-state">
                    You have no shipment requests yet.
                    <a href="/consignments/request">Request your first shipment</a>
                </div>`;
            return;
        }

        consignmentList.innerHTML = consignments.map((item) => `
            <article class="consignment-row">
                <div>
                    <strong>${escapeHtml(item.tracking_number)}</strong>
                    <div><span>${escapeHtml(item.origin)} to ${escapeHtml(item.destination)}</span></div>
                </div>
                <span>${formatDate(item.updated_at)}</span>
                <span class="status-badge ${item.status.toLowerCase()}">${escapeHtml(item.status.replaceAll("_", " "))}</span>
                <a class="text-button" href="/tracking/${encodeURIComponent(item.tracking_number)}">Track</a>
            </article>
        `).join("");
    } catch (error) {
        consignmentList.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
    }
}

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

const shipmentForm = document.querySelector("#shipment-request-form");
if (shipmentForm) {
    shipmentForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = document.querySelector("#request-error");
        error.textContent = "";
        const submitButton = shipmentForm.querySelector('button[type="submit"]');
        submitButton.disabled = true;

        const formData = new FormData(shipmentForm);
        const payload = {
            origin: formData.get("origin").trim(),
            destination: formData.get("destination").trim(),
            goods_description: formData.get("goods_description").trim(),
            weight: formData.get("weight") ? Number(formData.get("weight")) : null,
        };

        try {
            const response = await fetch("/api/consignments", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await response.json();
            if (!response.ok) {
                error.textContent = Array.isArray(data.detail)
                    ? data.detail.map((item) => item.msg).join(" ")
                    : data.detail || "Unable to submit the request.";
                return;
            }
            window.location.href = `/tracking/${encodeURIComponent(data.tracking_number)}?submitted=1`;
        } catch (errorValue) {
            error.textContent = "Could not connect. Please try again.";
        } finally {
            submitButton.disabled = false;
        }
    });
}

loadConsignments();
loadNotifications();
