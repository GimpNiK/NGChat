// profile.js
// Модалка профиля: свой (с редактированием разрешённых полей) и чужой (только чтение).
// Открытие:
//   window.openProfileModal()            — свой профиль
//   window.openUserProfile(userId)       — чужой профиль (по id)
//   window.openProfileModal(userId)      — универсально (если userId === CURRENT_USER.id — свой)

(function () {
    let modal, titleEl, bodyEl, editBtn, saveBtn, cancelBtn;
    let editing = false;
    let viewingUserId = null;

    function ensureDom() {
        if (modal) return;
        modal = document.createElement("div");
        modal.id = "profile-modal";
        modal.className = "modal-overlay";
        modal.innerHTML = `
            <div class="modal">
                <h2 id="profile-modal-title">Профиль</h2>
                <div id="profile-fields"></div>
                <div class="modal-actions">
                    <button class="btn btn-cancel" id="profile-cancel" type="button">Закрыть</button>
                    <button class="btn btn-primary" id="profile-edit" type="button">Редактировать</button>
                    <button class="btn btn-primary hidden" id="profile-save" type="button">Сохранить</button>
                </div>
            </div>`;
        document.body.appendChild(modal);

        titleEl   = modal.querySelector("#profile-modal-title");
        bodyEl    = modal.querySelector("#profile-fields");
        editBtn   = modal.querySelector("#profile-edit");
        saveBtn   = modal.querySelector("#profile-save");
        cancelBtn = modal.querySelector("#profile-cancel");

        cancelBtn.onclick = () => closeModal();
        modal.onclick = (e) => { if (e.target === modal) closeModal(); };
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && modal.style.display === "flex") closeModal();
        });

        editBtn.onclick = () => { editing = true; renderFields(true); toggleButtons(); };
        saveBtn.onclick = () => saveProfile();
    }

    function toggleButtons() {
        const isSelf = viewingUserId === window.CURRENT_USER?.id;
        editBtn.classList.toggle("hidden", editing || !isSelf);
        saveBtn.classList.toggle("hidden", !editing);
        cancelBtn.textContent = editing ? "Отмена" : "Закрыть";
    }

    function closeModal() {
        editing = false;
        viewingUserId = null;
        modal.style.display = "none";
    }

    // ---------- Рендер полей ----------
    function renderFields(editable) {
        const u = window._profileUser;
        if (!u) return;

        const isSelf = u.id === window.CURRENT_USER?.id;

        const fields = [
            { key: "full_name", label: "ФИО", editable: false },
            { key: "email",     label: "Email", editable: isSelf, type: "email" },
            { key: "phone",     label: "Телефон", editable: isSelf, type: "tel" },
        ];

        if (u.role === "STUDENT") {
            fields.push(
                { key: "group_name", label: "Группа", editable: false },
                { key: "grade_book", label: "Зачётная книжка", editable: isSelf },
            );
        } else if (u.role === "TEACHER") {
            fields.push(
                { key: "position", label: "Должность", editable: isSelf },
            );
        }

        bodyEl.innerHTML = fields.map(f => {
            const value = u[f.key] ?? "";
            const canEdit = editable && f.editable;
            if (canEdit) {
                return `
                    <label class="login-label" for="pf-${f.key}">${f.label}</label>
                    <input id="pf-${f.key}" type="${f.type || "text"}"
                           class="chat-input" style="width:100%; margin-bottom:15px;"
                           value="${escapeAttr(value)}">`;
            }
            return `
                <label class="login-label">${f.label}</label>
                <div class="profile-readonly" id="pf-${f.key}">${escapeHtml(String(value)) || "—"}</div>`;
        }).join("");
    }

    // ---------- Сохранение ----------
    async function saveProfile() {
        const u = window._profileUser;
        if (!u || u.id !== window.CURRENT_USER?.id) return;

        const data = {};
        const editableKeys = ["email", "phone"];
        if (u.role === "STUDENT") editableKeys.push("grade_book");
        if (u.role === "TEACHER") editableKeys.push("position");

        editableKeys.forEach(k => {
            const el = document.getElementById(`pf-${k}`);
            if (el) {
                const v = el.value.trim();
                data[k] = v || null;
            }
        });

        try {
            const res = await api("/api/users/me", {
                method: "PATCH",
                body: JSON.stringify(data),
            });
            window.CURRENT_USER = res;
            window._profileUser = res;
            editing = false;
            renderFields(false);
            toggleButtons();
            await uiAlert("Готово", "Профиль сохранён");
        } catch (e) {
            await uiAlert("Ошибка", e.message);
        }
    }

    // ---------- Утилиты ----------
    function escapeHtml(s) {
        if (!s) return "";
        return s.replace(/[&<>"']/g, c => ({
            "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
        }[c]));
    }
    function escapeAttr(s) {
        return escapeHtml(String(s));
    }

    // ---------- Открытие ----------
    async function openProfile(userId) {
        ensureDom();
        editing = false;

        if (!userId || userId === window.CURRENT_USER?.id) {
            // свой профиль
            viewingUserId = window.CURRENT_USER?.id;
            window._profileUser = window.CURRENT_USER;
            titleEl.textContent = "Мой профиль";
        } else {
            // чужой профиль — загружаем
            viewingUserId = userId;
            titleEl.textContent = "Профиль";
            try {
                const u = await api(`/api/users/${userId}`);
                window._profileUser = u;
                titleEl.textContent = `Профиль: ${u.full_name}`;
            } catch (e) {
                await uiAlert("Ошибка", "Не удалось загрузить профиль");
                return;
            }
        }

        renderFields(false);
        toggleButtons();
        modal.style.display = "flex";
    }

    window.openProfileModal = function (userId) { openProfile(userId); };
    window.openUserProfile = function (userId) { openProfile(userId); };

    // клик по имени в шапке → свой профиль
    const headerName = document.getElementById("header-user-name");
    if (headerName) {
        headerName.style.cursor = "pointer";
        headerName.title = "Открыть профиль";
        headerName.onclick = () => openProfile(window.CURRENT_USER?.id);
    }

    // кнопка 👤 в сайдбаре/шапке
    document.querySelectorAll(".nav-btn[title='Профиль'], .profile-btn").forEach(b => {
        b.onclick = () => openProfile(window.CURRENT_USER?.id);
    });

    // Глобальный делегат: клик по [data-user-profile] → чужой профиль
    document.addEventListener("click", (e) => {
        const el = e.target.closest("[data-user-profile]");
        if (!el) return;
        e.stopPropagation();
        openProfile(el.dataset.userProfile);
    });
})();