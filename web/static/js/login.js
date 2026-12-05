const API = "http://127.0.0.1:8000";
const stepEmail = document.getElementById("step-email");
const stepCode  = document.getElementById("step-code");
const emailInput = document.getElementById("email");
const codeInput  = document.getElementById("code");
const sentEmail  = document.getElementById("sent-email");
const msg        = document.getElementById("login-msg");
let currentEmail = "";

function showMsg(text, kind = "") {
    msg.textContent = text;
    msg.className = "login-msg" + (kind ? " " + kind : "");
}
function setLoading(form, loading) {
    const btn = form.querySelector("button[type=submit]");
    btn.disabled = loading;
    btn.textContent = loading ? "Подождите…" : btn.dataset.label;
}
document.querySelectorAll("button[type=submit]").forEach(b => b.dataset.label = b.textContent);

stepEmail.addEventListener("submit", async (e) => {
    e.preventDefault();
    currentEmail = emailInput.value.trim().toLowerCase();
    if (!currentEmail) return;
    showMsg("");
    setLoading(stepEmail, true);
    try {
        const res = await fetch(`${API}/api/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: currentEmail }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || `HTTP ${res.status}`);
        }
        sentEmail.textContent = currentEmail;
        stepEmail.classList.add("hidden");
        stepCode.classList.remove("hidden");
        codeInput.focus();
        showMsg("Код отправлен. Проверьте почту.", "success");
    } catch (err) {
        showMsg(err.message || "Не удалось отправить код", "error");
    } finally {
        setLoading(stepEmail, false);
    }
});

stepCode.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = codeInput.value.trim();
    if (!/^\d{6}$/.test(code)) { showMsg("Код — 6 цифр", "error"); return; }
    showMsg("");
    setLoading(stepCode, true);
    try {
        const res = await fetch(`${API}/api/auth/verify`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: currentEmail, code }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || "Неверный код");
        }
        const data = await res.json();
        localStorage.setItem("access_token", data.access_token);
        localStorage.setItem("refresh_token", data.refresh_token);
        localStorage.setItem("device_id", data.device_id);

        const me = await fetch(`${API}/api/users/me`, {
            headers: { Authorization: `Bearer ${data.access_token}` },
        }).then(r => r.json());

        const target = {
            STUDENT:       "/app/student",
            TEACHER:       "/app/teacher",
            SUPER_TEACHER: "/app/teacher",
            MODERATOR:     "/app/moderator",
        }[me.role] || "/app/student";
        window.location.href = target;
    } catch (err) {
        showMsg(err.message || "Неверный код", "error");
        codeInput.select();
    } finally {
        setLoading(stepCode, false);
    }
});

document.getElementById("back-to-email").addEventListener("click", () => {
    stepCode.classList.add("hidden");
    stepEmail.classList.remove("hidden");
    codeInput.value = "";
    showMsg("");
    emailInput.focus();
});

codeInput.addEventListener("input", () => {
    codeInput.value = codeInput.value.replace(/\D/g, "").slice(0, 6);
});