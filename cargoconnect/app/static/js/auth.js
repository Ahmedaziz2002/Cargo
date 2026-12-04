async function submitAuthForm(formId, endpoint, errorId) {
    const form = document.querySelector(formId);
    if (!form) return;

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const error = document.querySelector(errorId);
        error.textContent = "";
        const submitButton = form.querySelector('button[type="submit"]');
        submitButton.disabled = true;

        const payload = Object.fromEntries(new FormData(form).entries());
        try {
            const response = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await response.json();
            if (!response.ok) {
                error.textContent = data.detail || "Authentication failed.";
                return;
            }
            window.location.href = data.role === "admin" ? "/admin" : "/dashboard";
        } catch (errorValue) {
            error.textContent = "Could not connect. Please try again.";
        } finally {
            submitButton.disabled = false;
        }
    });
}

submitAuthForm("#register-form", "/api/auth/register", "#register-error");
submitAuthForm("#login-form", "/api/auth/login", "#login-error");
