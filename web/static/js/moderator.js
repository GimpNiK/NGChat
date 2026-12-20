const API = "http://127.0.0.1:8000";
function authHeaders() {
    return { "Authorization": `Bearer ${localStorage.getItem("access_token")}`, "Content-Type": "application/json" };
}
async function api(path, opts = {}) {
    const res = await fetch(`${API}${path}`, { headers: authHeaders(), ...opts });
    if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
            const err = await res.json();
            if (err?.detail) detail = err.detail;
        } catch (_) {}
        throw new Error(detail);
    }
    if (res.status === 204) return null;          // ← вот фикс
    const text = await res.text();
    return text ? JSON.parse(text) : null;         // ← страховка на пустое тело
}
function escapeHtml(s) {
    return (s || "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const ROLE_LABEL = {
    STUDENT: "Студент", TEACHER: "Преподаватель",
    SUPER_TEACHER: "Деканат", MODERATOR: "Модератор",
};

const userList = document.getElementById("users-list");
const userModal = document.getElementById("user-modal");
const usersCount = document.getElementById("users-count");
let editingUserId = null;

async function loadUsers() {
    const role = document.getElementById("user-role-filter").value;
    const q = document.getElementById("user-search").value;
    let url = "/api/users/?page=1&limit=100";
    if (role) url += `&role=${role}`;
    if (q) url += `&q=${encodeURIComponent(q)}`;
    const data = await api(url);

    userList.innerHTML = "";
    if (!data.items.length) {
        userList.innerHTML = `<tr><td colspan="7" class="users-empty">Пользователи не найдены</td></tr>`;
        usersCount.textContent = "0 записей";
        return;
    }

    data.items.forEach(u => {
        const tr = document.createElement("tr");
        const sub = u.group_name || u.position || "—";
        const lastSeen = u.last_seen_at
            ? new Date(u.last_seen_at).toLocaleString("ru", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })
            : "—";
        tr.innerHTML = `
            <td class="user-name-cell">${escapeHtml(u.full_name)}</td>
            <td><span class="user-role-badge ${u.role}">${ROLE_LABEL[u.role] || u.role}</span></td>
            <td>${escapeHtml(sub)}</td>
            <td>${escapeHtml(u.email || "—")}</td>
            <td>${escapeHtml(u.phone || "—")}</td>
            <td>${lastSeen}</td>
            <td class="user-actions-cell">
                <button class="icon-btn" data-edit="${u.id}" title="Редактировать">✏️</button>
                <button class="icon-btn danger" data-del="${u.id}" title="Удалить">🗑️</button>
            </td>`;
        userList.appendChild(tr);
    });

    usersCount.textContent = `${data.items.length} из ${data.total}`;
    userList.querySelectorAll("[data-edit]").forEach(b => b.onclick = () => editUser(b.dataset.edit));
    userList.querySelectorAll("[data-del]").forEach(b => b.onclick = () => deleteUser(b.dataset.del));
}

document.getElementById("user-search").addEventListener("input", loadUsers);
document.getElementById("user-role-filter").addEventListener("change", loadUsers);

document.getElementById("new-user-btn").addEventListener("click", () => {
    editingUserId = null;
    document.getElementById("user-modal-title").textContent = "Новый пользователь";
    ["u-role", "u-full-name", "u-group-name", "u-grade-book", "u-position", "u-email", "u-phone"]
        .forEach(id => document.getElementById(id).value = "");
    document.getElementById("u-delete").classList.add("hidden");
    userModal.style.display = "flex";
});

async function editUser(id) {
    const u = await api(`/api/users/${id}`);
    editingUserId = id;
    document.getElementById("user-modal-title").textContent = "Редактировать";
    document.getElementById("u-role").value = u.role;
    document.getElementById("u-full-name").value = u.full_name || "";
    document.getElementById("u-group-name").value = u.group_name || "";
    document.getElementById("u-grade-book").value = u.grade_book || "";
    document.getElementById("u-position").value = u.position || "";
    document.getElementById("u-email").value = u.email || "";
    document.getElementById("u-phone").value = u.phone || "";
    document.getElementById("u-delete").classList.remove("hidden");
    userModal.style.display = "flex";
}

async function deleteUser(id) {
    const ok = await uiConfirm("Удаление", "Удалить пользователя?", { danger: true });
    if (!ok) return;
    await api(`/api/users/${id}`, { method: "DELETE" });
    loadUsers();
}

userModal.querySelectorAll("[data-close]").forEach(b => b.onclick = () => userModal.style.display = "none");

document.getElementById("u-save").addEventListener("click", async () => {
    const data = {
        role: document.getElementById("u-role").value,
        full_name: document.getElementById("u-full-name").value.trim(),
        group_name: document.getElementById("u-group-name").value.trim() || null,
        grade_book: document.getElementById("u-grade-book").value.trim() || null,
        position: document.getElementById("u-position").value.trim() || null,
        email: document.getElementById("u-email").value.trim() || null,
        phone: document.getElementById("u-phone").value.trim() || null,
    };
    if (!data.full_name) { await uiAlert("Ошибка", "ФИО обязательно"); return; }
    try {
        if (editingUserId) {
            await api(`/api/users/${editingUserId}`, { method: "PATCH", body: JSON.stringify(data) });
        } else {
            await api("/api/users/", { method: "POST", body: JSON.stringify(data) });
        }
        userModal.style.display = "none";
        loadUsers();
    } catch (e) {
        await uiAlert("Ошибка", e.message);
    }
});

document.getElementById("u-delete").addEventListener("click", async () => {
    if (!editingUserId) return;
    const ok = await uiConfirm("Удаление", "Удалить пользователя?", { danger: true });
    if (!ok) return;
    await api(`/api/users/${editingUserId}`, { method: "DELETE" });
    userModal.style.display = "none";
    loadUsers();
});

//wsOn("userUpdated", () => loadUsers());

function start() {
    if (window.CURRENT_USER) loadUsers();
    else {
        const wait = setInterval(() => {
            if (window.CURRENT_USER) { clearInterval(wait); loadUsers(); }
        }, 100);
    }
}
start();