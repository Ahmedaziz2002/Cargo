document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("#landing-tracking-form");
    if (form) {
        form.addEventListener("submit", (event) => {
            event.preventDefault();
            const input = form.querySelector("#landing-tracking-number");
            const message = form.querySelector("#tracking-message");
            const trackingNumber = input.value.trim();

            if (!trackingNumber) {
                message.textContent = "Enter a tracking reference.";
                return;
            }

            window.location.href = `/tracking/${encodeURIComponent(trackingNumber)}`;
        });
    }

    const logoutButton = document.querySelector("#logout-button");
    if (logoutButton) {
        logoutButton.addEventListener("click", async () => {
            logoutButton.disabled = true;
            const navStatus = document.querySelector("#nav-status");
            navStatus.textContent = "";
            try {
                const response = await fetch("/api/auth/logout", { method: "POST" });
                if (!response.ok) {
                    throw new Error("Could not log out. Please try again.");
                }
                window.location.href = "/";
            } catch (error) {
                navStatus.textContent = error.message || "Could not log out. Please try again.";
                logoutButton.disabled = false;
            }
        });
    }
});
