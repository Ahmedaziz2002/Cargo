const supportPage = document.querySelector("#support-page");
const consignmentSelect = document.querySelector("#support-consignment");
const customerThread = document.querySelector("#customer-message-thread");
const supportError = document.querySelector("#support-error");
const questionForm = document.querySelector("#support-question-form");
const assistantLog = document.querySelector("#assistant-chat-log");
const sendToStaffButton = document.querySelector("#send-support-message");
const initialAssistantMarkup = assistantLog.innerHTML;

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

function updateSendToStaffButton() {
    sendToStaffButton.disabled = !consignmentSelect.value;
}

async function loadAssistantHistory() {
    const parameters = new URLSearchParams();
    if (consignmentSelect.value) {
        parameters.set("consignment_id", consignmentSelect.value);
    }
    const response = await fetch(`/api/support/assistant/history?${parameters}`);
    if (response.status === 401) {
        window.location.href = "/login";
        return;
    }
    if (!response.ok) throw new Error("Unable to load your assistant conversation.");

    const messages = await response.json();
    if (!messages.length) {
        assistantLog.innerHTML = initialAssistantMarkup;
        return;
    }
    assistantLog.replaceChildren();
    for (const message of messages) {
        appendAssistantMessage(
            message.sender_role === "customer" ? "You" : "Assistant",
            message.message,
            message.sender_role === "customer",
        );
    }
}

async function loadCustomerConsignments() {
    const response = await fetch("/api/consignments/my");
    if (response.status === 401) {
        window.location.href = "/login";
        return;
    }
    if (!response.ok) throw new Error("Unable to load your shipments.");

    const consignments = await response.json();
    for (const item of consignments) {
        const option = document.createElement("option");
        option.value = item.id;
        option.textContent = `${item.tracking_number} — ${item.origin} to ${item.destination}`;
        consignmentSelect.append(option);
    }
    updateSendToStaffButton();
    if (consignments.length) {
        customerThread.innerHTML = '<p class="empty-state">Choose the shipment you need help with to view its support conversation.</p>';
    } else {
        customerThread.innerHTML = '<p class="empty-state">You need a shipment before you can open a support conversation. The assistant can still answer general tracking questions.</p>';
    }
    await loadAssistantHistory();
}

async function loadCustomerThread() {
    const consignmentId = consignmentSelect.value;
    if (!consignmentId) {
        customerThread.innerHTML = '<p class="empty-state">Select one of your shipments to view its support conversation.</p>';
        return;
    }
    try {
        const response = await fetch(`/api/consignments/${consignmentId}/messages`);
        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || "Unable to load this conversation.");
        }
        const messages = await response.json();
        if (!messages.length) {
            customerThread.innerHTML = '<p class="empty-state">No messages for this shipment yet.</p>';
            return;
        }
        const customerId = Number(supportPage.dataset.userId);
        customerThread.innerHTML = messages.map((message) => {
            const isCustomer = message.sender_id === customerId;
            return `
                <article class="thread-message ${isCustomer ? "customer-message" : "staff-message"}">
                    <strong>${isCustomer ? "You" : "CargoConnect staff"}</strong>
                    <p>${escapeHtml(message.message)}</p>
                    <time datetime="${escapeHtml(message.created_at)}">${formatDate(message.created_at)}</time>
                </article>`;
        }).join("");
        customerThread.scrollTop = customerThread.scrollHeight;
    } catch (error) {
        customerThread.innerHTML = `<p class="empty-state">${escapeHtml(error.message)}</p>`;
    }
}

function appendAssistantMessage(author, text, isCustomer = false) {
    const bubble = document.createElement("article");
    bubble.className = `chat-bubble ${isCustomer ? "customer-bubble" : "assistant-bubble"}`;
    const heading = document.createElement("strong");
    heading.textContent = author;
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    bubble.append(heading, paragraph);
    assistantLog.append(bubble);
    assistantLog.scrollTop = assistantLog.scrollHeight;
}

async function submitSupportQuestion(event) {
    event.preventDefault();
    const submitter = event.submitter;
    const action = submitter?.value || "ask";
    const questionField = document.querySelector("#support-question");
    const question = questionField.value.trim();
    if (!question) return;

    supportError.textContent = "";
    questionForm.querySelectorAll("button").forEach((button) => {
        button.disabled = true;
    });
    try {
        const consignmentId = consignmentSelect.value;
        if (action === "send") {
            if (!consignmentId) throw new Error("Select a shipment before messaging staff.");
            const response = await fetch(`/api/consignments/${consignmentId}/messages`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: question }),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Unable to send your message.");
            appendAssistantMessage("Assistant", "Your message has been sent to CargoConnect staff.");
            questionField.value = "";
            await loadCustomerThread();
            return;
        }

        const response = await fetch("/api/support/assistant", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                question,
                consignment_id: consignmentId ? Number(consignmentId) : null,
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "The assistant is unavailable. Please try again.");
        appendAssistantMessage("You", question, true);
        appendAssistantMessage("Assistant", data.answer);
        if (data.intent !== "needs_staff" || data.forwarded_to_staff) {
            questionField.value = "";
        }
        if (data.forwarded_to_staff) await loadCustomerThread();
    } catch (error) {
        supportError.textContent = error.message || "Could not connect. Please try again.";
    } finally {
        questionForm.querySelectorAll("button").forEach((button) => {
            button.disabled = button.value === "send" && !consignmentSelect.value;
        });
    }
}

consignmentSelect.addEventListener("change", () => {
    updateSendToStaffButton();
    loadCustomerThread();
    loadAssistantHistory().catch((error) => {
        supportError.textContent = error.message || "Unable to load your assistant conversation.";
    });
});
document.querySelector("#refresh-customer-thread").addEventListener("click", loadCustomerThread);
questionForm.addEventListener("submit", submitSupportQuestion);
loadCustomerConsignments().catch((error) => {
    supportError.textContent = error.message || "Unable to load support.";
});
