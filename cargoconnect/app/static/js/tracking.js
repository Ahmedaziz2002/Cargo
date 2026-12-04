const searchForm = document.querySelector("#tracking-search-form");
const trackingNumberInput = document.querySelector("#tracking-number");
const trackingResult = document.querySelector("#tracking-result");
const trackingError = document.querySelector("#tracking-error");

function escapeHtml(value) {
    const element = document.createElement("div");
    element.textContent = value ?? "";
    return element.innerHTML;
}

async function lookupTracking() {
    const trackingNumber = trackingNumberInput.value.trim();
    if (!trackingNumber) return;
    trackingError.textContent = "";
    trackingResult.hidden = true;

    try {
        const response = await fetch(`/api/tracking/${encodeURIComponent(trackingNumber)}`);
        const data = await response.json();
        if (!response.ok) {
            trackingError.textContent = data.detail || "Tracking reference not found.";
            return;
        }

        const submitted = new URLSearchParams(window.location.search).get("submitted");
        const timeline = data.events.map((event) => `
            <article class="timeline-item">
                <h3>${escapeHtml(event.status.replaceAll("_", " "))}</h3>
                <p><strong>${escapeHtml(event.location)}</strong></p>
                <p>${escapeHtml(event.description)}</p>
                <p>${new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(event.created_at))}</p>
            </article>
        `).join("");

        trackingResult.innerHTML = `
            ${submitted ? `<p class="form-message"><strong>Your shipment request was submitted successfully.</strong></p>` : ""}
            <div class="tracking-summary">
                <article><span>Tracking reference</span><strong>${escapeHtml(data.tracking_number)}</strong></article>
                <article><span>Route</span><strong>${escapeHtml(data.origin)} to ${escapeHtml(data.destination)}</strong></article>
                <article><span>Current status</span><strong>${escapeHtml(data.status.replaceAll("_", " "))}</strong></article>
            </div>
            <section class="timeline" aria-label="Shipment timeline">
                ${timeline || '<p class="empty-state">No progress updates are available yet.</p>'}
            </section>
        `;
        trackingResult.hidden = false;
    } catch (error) {
        trackingError.textContent = "Could not load tracking details. Please try again.";
    }
}

if (searchForm) {
    searchForm.addEventListener("submit", (event) => {
        event.preventDefault();
        lookupTracking();
    });
}

if (trackingNumberInput && trackingNumberInput.value) {
    lookupTracking();
}
