const API = "http://127.0.0.1:8000";

function authHeaders() {
    return { 
        "Authorization": `Bearer ${localStorage.getItem("access_token")}`, 
        "Content-Type": "application/json" 
    };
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

let currentChatId = null;
let currentFilter = "all";
let currentChatType = null;
let usersMap = {}; // Словарь для быстрого поиска имен по ID: { "uuid": "Иван Иванов" }
let replyTo = null; // { id, authorName, text }
// ==========================================
// 1. СПИСОК ЧАТОВ
// ==========================================
async function loadChats() {
    try {
        const data = await api("/api/chats/?page=1&limit=100");
        const list = document.getElementById("chat-list");
        if (!list) return;

        list.innerHTML = "";
        const search = (document.getElementById("chat-search")?.value || "").toLowerCase();

        data.items
            .filter(c => {
                if (currentFilter === "all") return true;
                if (currentFilter === "CLASS") return c.type === "CLASS";
                if (currentFilter === "DM") return c.type === "DM";
                return true;
            })
            .filter(c => !search || (c.title || "").toLowerCase().includes(search))
            .forEach(c => {
                const el = document.createElement("div");
                el.className = "chat-item" + (c.id === currentChatId ? " active" : "");
                el.dataset.id = c.id;
                
                const name = c.title || "ЛС";
                const initials = name.split(" ").map(w => w[0]).slice(0, 2).join("").toUpperCase();
                const preview = c.last_message ? c.last_message.text.slice(0, 40) : "Нет сообщений";
                
                el.innerHTML = `
                    <div class="chat-avatar">${initials}</div>
                    <div class="chat-info">
                        <div class="chat-name">${escapeHtml(name)}</div>
                        <div class="chat-last-msg">${escapeHtml(preview)}</div>
                    </div>`;
                el.onclick = () => openChat(c.id, name, c.type);
                list.appendChild(el);
            });
            
        if (list.children.length === 0) {
            list.innerHTML = `<div style="padding:20px; text-align:center; color:var(--text-muted)">Чаты не найдены</div>`;
        }
    } catch (e) { 
        console.error("Ошибка загрузки чатов:", e); 
    }
}

// ==========================================
// 2. ОТКРЫТИЕ ЧАТА И ЗАГРУЗКА ПОЛЬЗОВАТЕЛЕЙ
// ==========================================
async function openChat(chatId, title, type) {
    currentChatId = chatId;
    currentChatType = type;

    const titleEl = document.getElementById("chat-title");
    if (titleEl) titleEl.textContent = title;

    document.querySelectorAll(".chat-item").forEach(el => {
        el.classList.toggle("active", el.dataset.id === chatId);
    });

    // ---- Кнопки управления чатом в шапке ----
    let actionsEl = document.getElementById("chat-header-actions");
    if (!actionsEl) {
        actionsEl = document.createElement("div");
        actionsEl.id = "chat-header-actions";
        actionsEl.className = "chat-header-actions";
        document.querySelector(".chat-header")?.appendChild(actionsEl);
    }
    actionsEl.innerHTML = "";

    // Переименовать — только для не-DM
    if (type !== "DM") {
        const editBtn = document.createElement("button");
        editBtn.className = "icon-btn";
        editBtn.title = "Переименовать чат";
        editBtn.textContent = "✏️";
        editBtn.onclick = () => renameChat(chatId, title);
        actionsEl.appendChild(editBtn);
    }

    // Покинуть чат — всегда
    const leaveBtn = document.createElement("button");
    leaveBtn.className = "icon-btn danger";
    leaveBtn.title = "Покинуть чат";
    leaveBtn.textContent = "🚪";
    leaveBtn.onclick = () => leaveChat(chatId);
    actionsEl.appendChild(leaveBtn);

    // Удалить чат — всегда (бэкенд проверит права)
    const deleteBtn = document.createElement("button");
    deleteBtn.className = "icon-btn danger";
    deleteBtn.title = "Удалить чат";
    deleteBtn.textContent = "🗑";
    deleteBtn.onclick = () => deleteChat(chatId);
    actionsEl.appendChild(deleteBtn);

    // ---- Кнопка добавления участников (только не-DM) ----
    const addMemberBtn = document.getElementById("add-member-btn");
    if (addMemberBtn) {
        addMemberBtn.style.display = (type === "DM") ? "none" : "flex";
    }

    // ---- Карта пользователей ----
    if (Object.keys(usersMap).length === 0) {
        await loadUsersMap();
    }

    // ---- Сообщения и участники ----
    await loadMessages();
    loadChatMembers(chatId);

    // ---- Пометить прочитанным ----
    try {
        await api(`/api/messages/read`, {
            method: "POST",
            body: JSON.stringify({ chat_id: chatId, up_to_message_id: null }),
        });
    } catch (e) {}
}

function appendMessage(m) {
    const box = document.getElementById("messages-container");
    if (!box) return;

    const el = document.createElement("div");
    const isMine = m.author_id === window.CURRENT_USER?.id;
    el.className = "message " + (isMine ? "out" : "in");
    el.dataset.id = m.id;
    if (m.recipients) {
    el.dataset.recipients = JSON.stringify(m.recipients);
}

    if (!isMine) {
        const colors = getRoleColor(m.author_role || "STUDENT");
        el.style.backgroundColor = colors.bg;
        el.style.color = colors.text;
    }

    let statusIcon = "";
    if (isMine) {
        if (m.id.startsWith("temp_")) {
            statusIcon = "⏳";
        } else if (m.status === "DELETED") {
            statusIcon = "🗑";
        } else if (m.recipients && m.recipients.length > 0) {
            const allRead = m.recipients.every(r => r.status === "READ");
            statusIcon = allRead ? "✓✓" : "✓";
        } else {
            statusIcon = "✓";
        }
    }

    const time = new Date(m.created_at).toLocaleTimeString("ru", { hour: "2-digit", minute: "2-digit" });
    const authorName = usersMap[m.author_id] || "Пользователь";

    const authorNameHtml = !isMine
    ? `<div class="message-author profile-link" data-user-profile="${m.author_id}">${escapeHtml(authorName)}</div>`
    : '';

    // Reply quote (if this message is a reply)
    let replyQuote = "";
    if (m.reply_to_id) {
        const parent = box.querySelector(`[data-id="${m.reply_to_id}"]`);
        const parentText = parent?.querySelector(".message-text")?.textContent || "…";
        const parentAuthor = parent?.querySelector(".message-author")?.textContent || "";
        replyQuote = `
            <div class="message-reply-quote">
                ${!isMine ? `<b>${escapeHtml(parentAuthor)}</b>: ` : ''}${escapeHtml(parentText.slice(0, 80))}
            </div>`;
    }

    const editedHtml = m.edited_at ? `<span class="message-edited">(изм.)</span>` : "";

    // Action buttons
    const actions = [];
    actions.push(`<button class="message-action-btn" data-act="reply" title="Ответить">↩</button>`);
    if (isMine && !m.id.startsWith("temp_") && m.status !== "DELETED") {
        actions.push(`<button class="message-action-btn" data-act="edit" title="Изменить">✏️</button>`);
        actions.push(`<button class="message-action-btn" data-act="delete" title="Удалить">🗑</button>`);
    }

    el.innerHTML = `
        ${authorNameHtml}
        ${replyQuote}
        <div class="message-text">${escapeHtml(m.text)}${editedHtml}</div>
        <div class="message-meta">
            <span class="message-time">${time}</span>
            <span class="message-status">${statusIcon}</span>
        </div>
        <div class="message-actions">${actions.join("")}</div>`;

    // Wire actions
    el.querySelectorAll(".message-action-btn").forEach(btn => {
        btn.onclick = (e) => {
            e.stopPropagation();
            const act = btn.dataset.act;
            if (act === "reply") startReply(m);
            else if (act === "edit") startEdit(m, el);
            else if (act === "delete") deleteMessage(m, el);
        };
    });

    box.appendChild(el);
}

async function sendMessage() {
    const input = document.getElementById("message-input");
    const text = input?.value.trim();
    if (!text || !currentChatId) return;

    input.value = "";
    const tempId = "temp_" + Date.now();
    const pendingReply = replyTo;
    clearReply();

    appendMessage({
        id: tempId, author_id: window.CURRENT_USER?.id, text,
        status: "SENDING", created_at: new Date().toISOString(),
        reply_to_id: pendingReply?.id || null,
    });
    const box = document.getElementById("messages-container");
    box.scrollTop = box.scrollHeight;

    try {
        let res;
        if (pendingReply) {
            res = await api("/api/messages/reply", {
                method: "POST",
                body: JSON.stringify({
                    chat_id: currentChatId,
                    reply_to_id: pendingReply.id,
                    text,
                }),
            });
        } else {
            res = await api("/api/messages/", {
                method: "POST",
                body: JSON.stringify({ chat_id: currentChatId, text }),
            });
        }

        const tempEl = document.querySelector(`[data-id="${tempId}"]`);
        if (tempEl) {
            const realEl = document.querySelector(`[data-id="${res.id}"]`);
            if (realEl) {
                // WS уже вставил настоящее сообщение — temp не нужен
                tempEl.remove();
            } else {
                // WS ещё не пришёл — помечаем temp как отправленное
                tempEl.dataset.serverId = res.id;
                tempEl.classList.remove("sending");
                tempEl.classList.add("sent");
                const statusEl = tempEl.querySelector(".message-status");
                if (statusEl) statusEl.textContent = "✓";
            }
        }
        await loadChats();
    } catch (e) {
        const tempEl = document.querySelector(`[data-id="${tempId}"]`);
        if (tempEl) {
            tempEl.classList.remove("sending");
            tempEl.classList.add("failed");
            const statusEl = tempEl.querySelector(".message-status");
            if (statusEl) statusEl.textContent = "✗";
        }
    }
}

async function loadMessages() {
    if (!currentChatId) return;
    try {
        const data = await api(`/api/messages/chat/${currentChatId}?limit=50`);
        const box = document.getElementById("messages-container");
        if (box) {
            box.innerHTML = "";
            data.items.forEach(m => appendMessage(m));
            box.scrollTop = box.scrollHeight;
        }
    } catch (e) { console.error("Ошибка загрузки сообщений:", e); }
}

// ==========================================
// 4. СОЗДАНИЕ ЧАТА
// ==========================================
const chatModal = document.getElementById("chat-modal");
if (chatModal) {
    const newChatBtn = document.getElementById("new-chat-btn");
    const cTitle = document.getElementById("c-title");
    const cSave = document.getElementById("c-save");

    newChatBtn?.addEventListener("click", async () => {
        if (cTitle) cTitle.value = "";
        const cMembers = document.getElementById("c-members");
        if (cMembers) cMembers.innerHTML = "<div style='padding:10px; text-align:center'>Загрузка...</div>";
        
        try {
            const data = await api("/api/users/?page=1&limit=100");
            const me = window.CURRENT_USER?.id;
            
            if (cMembers && data.items) {
                const users = data.items.filter(u => u.id !== me);
                
                if (users.length === 0) {
                    cMembers.innerHTML = "<div style='padding:10px; text-align:center; color:var(--text-muted)'>Нет доступных пользователей</div>";
                } else {
                    cMembers.innerHTML = users.map(u => `
                        <label class="user-row">
                            <input type="checkbox" value="${u.id}" class="c-member-check">
                            <div class="user-row-info">
                                <div class="user-row-name">${escapeHtml(u.full_name)}</div>
                                <div class="user-row-meta">${u.role}</div>
                            </div>
                        </label>`).join("");
                }
            }
        } catch (e) { 
            if (cMembers) cMembers.innerHTML = "<div style='color:red; padding:10px'>Ошибка загрузки</div>"; 
        }
        chatModal.style.display = "flex";
    });

    chatModal.querySelectorAll("[data-close]").forEach(b => b.onclick = () => chatModal.style.display = "none");

    cSave?.addEventListener("click", async () => {
        const title = cTitle ? cTitle.value.trim() : null;
        const member_ids = Array.from(document.querySelectorAll(".c-member-check:checked")).map(c => c.value);
        
        if (!title) { await uiAlert("Ошибка", "Укажите название чата"); return; }
        if (member_ids.length === 0) { await uiAlert("Ошибка", "Добавьте хотя бы одного участника"); return; }
        
        try {
            await api("/api/chats/", {
                method: "POST",
                body: JSON.stringify({ type: "CUSTOM", title, group_name: null, member_ids }),
            });
            chatModal.style.display = "none";
            loadChats();
        } catch (e) { 
            await uiAlert("Ошибка", e.message); 
        }
    });
}

// ==========================================
// 5. УПРАВЛЕНИЕ УЧАСТНИКАМИ
// ==========================================
const addMemberModal = document.getElementById("add-member-modal");
const membersListContainer = document.getElementById("members-list-container");

document.getElementById("add-member-btn")?.addEventListener("click", async () => {
    if (!currentChatId) { await uiAlert("Внимание", "Сначала выберите чат"); return; }

    const list = document.getElementById("add-member-list");
    if (!list) return;

    list.innerHTML = "<div style='padding:10px; text-align:center'>Загрузка...</div>";
    addMemberModal.style.display = "flex";

    try {
        const [usersData, membersResp] = await Promise.all([
            api("/api/users/?page=1&limit=100"),
            api(`/api/chats/${currentChatId}/members`),
        ]);

        const membersData = membersResp.items || [];          // ← вот фикс
        const existingIds = new Set(membersData.map(m => m.user_id));
        const me = window.CURRENT_USER?.id;

        const availableUsers = (usersData.items || [])
            .filter(u => u.id !== me && !existingIds.has(u.id));

        if (availableUsers.length === 0) {
            list.innerHTML = "<div style='padding:10px; text-align:center; color:var(--text-muted)'>Нет доступных пользователей</div>";
        } else {
            list.innerHTML = availableUsers.map(u => `
                <div class="user-row" style="cursor:pointer; padding:8px 0; display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-color);" data-uid="${u.id}">
                    <div class="user-row-info">
                        <div class="user-row-name" style="font-weight:bold">${escapeHtml(u.full_name)}</div>
                        <div class="user-row-meta" style="font-size:12px; color:var(--text-muted)">${u.role}</div>
                    </div>
                    <button class="btn btn-primary" style="padding:4px 12px; font-size:12px;">Добавить</button>
                </div>`).join("");

            list.querySelectorAll(".user-row").forEach(row => {
        row.onclick = async () => {
            const uid = row.dataset.uid;
            const btn = row.querySelector("button");
            btn.textContent = "...";
            btn.disabled = true;
            try {
                await api(`/api/chats/${currentChatId}/members`, {
                    method: "POST",
                    body: JSON.stringify({ user_id: uid, role: "MEMBER" }),
                });
                addMemberModal.style.display = "none";
                loadChatMembers(currentChatId);
                await uiAlert("Готово", "Участник успешно добавлен");
            } catch (e) {
                await uiAlert("Ошибка", e.message);
                btn.textContent = "Добавить";
                btn.disabled = false;
            }
        };
    });
        }
    } catch (e) {
        list.innerHTML = "<div style='color:red; padding:10px'>Ошибка загрузки данных</div>";
    }
});

addMemberModal?.querySelectorAll("[data-close]").forEach(b => b.onclick = () => addMemberModal.style.display = "none");

async function loadChatMembers(chatId) {
    if (!membersListContainer) return;

    try {
        const membersResp = await api(`/api/chats/${chatId}/members`);
        const members = membersResp.items || [];   // ← вот фикс

        const usersData = await api("/api/users/?page=1&limit=100");
        const userMap = {};
        (usersData.items || []).forEach(u => userMap[u.id] = u);

        membersListContainer.innerHTML = members.map(m => {
            const u = userMap[m.user_id] || { full_name: "Неизвестно", role: "" };
            const isMe = m.user_id === window.CURRENT_USER?.id;

            return `
            <div class="user-row" style="padding:10px 0; display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-color);">
                <div class="user-row-info">
                    <div class="user-row-name profile-link" data-user-profile="${m.user_id}" style="font-weight:bold; font-size:14px;">${escapeHtml(u.full_name)} ${isMe ? '(Вы)' : ''}</div>
                    <div class="user-row-meta" style="font-size:12px; color:var(--text-muted)">${u.role || m.role}</div>
                </div>
                ${!isMe ? `<button class="icon-btn danger" onclick="removeMember('${chatId}', '${m.user_id}')" title="Удалить из чата">🗑️</button>` : ''}
            </div>`;
        }).join("");

        if (members.length === 0) {
            membersListContainer.innerHTML = "<div style='padding:10px; color:var(--text-muted)'>В чате пока только вы</div>";
        }
    } catch (e) {
        console.error("Ошибка загрузки участников", e);
    }
}

window.removeMember = async function (chatId, userId) {
    const ok = await uiConfirm("Удаление участника", "Удалить этого участника из чата?", { danger: true });
    if (!ok) return;

    try {
        await api(`/api/chats/${chatId}/members/${userId}`, { method: "DELETE" });
        loadChatMembers(chatId);
        if (userId === window.CURRENT_USER?.id) {
            currentChatId = null;
            loadChats();
            document.getElementById("messages-container").innerHTML = "";
            document.getElementById("chat-title").textContent = "Выберите чат";
        }
    } catch (e) {
        await uiAlert("Ошибка удаления", e.message);
    }
};

// ==========================================
// 6. ПОИСК С ВЫПАДАЮЩИМ СПИСКОМ
// ==========================================
const searchInput = document.getElementById("chat-search");
if (searchInput) {
    let searchDropdown = document.getElementById("search-dropdown");
    if (!searchDropdown) {
        searchDropdown = document.createElement("div");
        searchDropdown.id = "search-dropdown";
        searchDropdown.className = "search-dropdown hidden";
        searchInput.parentElement.style.position = "relative";
        searchInput.parentElement.appendChild(searchDropdown);
    }

    let searchTimeout;
    searchInput.addEventListener("input", (e) => {
        clearTimeout(searchTimeout);
        const q = e.target.value.trim();
        if (q.length < 2) {
            searchDropdown.classList.add("hidden");
            if (!q) loadChats(); 
            return;
        }
        searchTimeout = setTimeout(() => performSearch(q), 300);
    });

    async function performSearch(q) {
        try {
            const data = await api(`/api/search/?q=${encodeURIComponent(q)}`);
            renderSearchDropdown(data);
        } catch (e) {}
    }

    function renderSearchDropdown(data) {
        searchDropdown.innerHTML = "";
        if (data.users.length === 0 && data.chats.length === 0) {
            searchDropdown.innerHTML = `<div class="search-empty">Ничего не найдено</div>`;
            searchDropdown.classList.remove("hidden");
            return;
        }
        if (data.users.length > 0) {
            const usersHeader = document.createElement("div");
            usersHeader.className = "search-section-header";
            usersHeader.textContent = "Пользователи";
            searchDropdown.appendChild(usersHeader);
            data.users.forEach(u => {
                const item = document.createElement("div");
                item.className = "search-item";
                item.innerHTML = `<span class="search-icon">👤</span> <b>${escapeHtml(u.full_name)}</b> <span class="search-meta">(${u.role})</span>`;
                item.onclick = () => createOrOpenDM(u.id);
                searchDropdown.appendChild(item);
            });
        }
        const nonDmChats = data.chats.filter(c => c.type !== "DM");
        if (nonDmChats.length > 0) {
            const chatsHeader = document.createElement("div");
            chatsHeader.className = "search-section-header";
            chatsHeader.textContent = "Группы и чаты";
            searchDropdown.appendChild(chatsHeader);
            nonDmChats.forEach(c => {
                const item = document.createElement("div");
                item.className = "search-item";
                item.innerHTML = `<span class="search-icon">💬</span> <b>${escapeHtml(c.title)}</b> <span class="search-meta">(${c.type})</span>`;
                item.onclick = () => {
                    openChat(c.id, c.title, c.type);
                    searchInput.value = "";
                    searchDropdown.classList.add("hidden");
                };
                searchDropdown.appendChild(item);
            });
        }
        if (data.users.length > 0 || nonDmChats.length > 0) {
            searchDropdown.classList.remove("hidden");
        }
    }

    document.addEventListener("click", (e) => {
        if (!e.target.closest(".search-container")) searchDropdown.classList.add("hidden");
    });

    async function createOrOpenDM(userId) {
        searchInput.value = "";
        searchDropdown.classList.add("hidden");
        try {
            await api("/api/chats/", { method: "POST", body: JSON.stringify({ type: "DM", member_ids: [userId] }) });
            await loadChats();
        } catch (e) {
            if (e.message.includes("already exists")) await loadChats();
            else await uiAlert("Ошибка", e.message);
        }
    }
}

// ==========================================
// 7. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
// ==========================================
function escapeHtml(s) {
    if (!s) return "";
    return s.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function getRoleColor(role) {
    const map = {
        "STUDENT":       "#FFF8E1",
        "TEACHER":       "#FFE0B2",
        "SUPER_TEACHER": "#FFCCBC",
        "MODERATOR":     "#EF9A9A",
        "SYSTEM":        "#BDBDBD"
    };
    const textColorMap = {
        "STUDENT":       "#5D4037",
        "TEACHER":       "#E65100",
        "SUPER_TEACHER": "#BF3602",
        "MODERATOR":     "#B71C1C",
        "SYSTEM":        "#424242"
    };
    return { bg: map[role] || "#f5f5f5", text: textColorMap[role] || "#333" };
}
document.getElementById("send-btn")?.addEventListener("click", sendMessage);
document.getElementById("message-input")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});

document.querySelectorAll(".tab").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentFilter = btn.dataset.tab;
        loadChats();
    });
});

document.getElementById("chat-search")?.addEventListener("input", () => loadChats());
// ==========================================
// 8. WEBSOCKET EVENTS
// ==========================================
function registerWsHandlers() {
    if (typeof wsOn !== "function") return;

    // Новое сообщение
    wsOn("message.new", (ev) => {
        const m = ev.message;
        if (!m) return;

        // Если это наш собственный optimistic temp — удаляем его
        const tempEl = document.querySelector(`[data-server-id="${m.id}"]`);
        if (tempEl) tempEl.remove();

        if (m.chat_id === currentChatId) {
            if (!document.querySelector(`[data-id="${m.id}"]`)) {
                appendMessage(m);
                const box = document.getElementById("messages-container");
                if (box) box.scrollTop = box.scrollHeight;
            }
            api(`/api/messages/read`, {
                method: "POST",
                body: JSON.stringify({ chat_id: currentChatId, up_to_message_id: null }),
            }).catch(() => {});
        }
        loadChats();
    });

    // Сообщение отредактировано
    wsOn("message.edited", (ev) => {
        const el = document.querySelector(`[data-id="${ev.message_id}"]`);
        if (!el) return;
        const textEl = el.querySelector(".message-text");
        if (textEl) {
            textEl.innerHTML = `${escapeHtml(ev.text)}<span class="message-edited">(изм.)</span>`;
        }
    });

    // Сообщение удалено
    wsOn("message.deleted", (ev) => {
        const el = document.querySelector(`[data-id="${ev.message_id}"]`);
        if (el) el.remove();
    });

    // Прочитано
    wsOn("message.read", (ev) => {
    const el = document.querySelector(`[data-id="${ev.message_id}"]`);
    if (!el) return;
    const statusEl = el.querySelector(".message-status");
    if (!statusEl) return;

    let rec = [];
    try { rec = JSON.parse(el.dataset.recipients || "[]"); } catch (_) {}
    rec = rec.map(r => r.user_id === ev.user_id ? { ...r, status: "READ" } : r);
    el.dataset.recipients = JSON.stringify(rec);

    const allRead = rec.length > 0 && rec.every(r => r.status === "READ");
    statusEl.textContent = allRead ? "✓✓" : "✓";
});

    // Чат создан
    wsOn("chat.created", () => loadChats());

    // Чат обновлён (название)
    wsOn("chat.updated", (ev) => {
        loadChats();
        if (ev.chat_id === currentChatId) {
            // обновим заголовок при следующем openChat; пока просто перезагрузим список
        }
    });

    // Изменился состав участников
    wsOn("chat.members_changed", (ev) => {
        if (ev.chat_id === currentChatId) loadChatMembers(currentChatId);
    });

    // Чат удалён
    wsOn("chat.deleted", (ev) => {
        if (ev.chat_id === currentChatId) {
            currentChatId = null;
            document.getElementById("messages-container").innerHTML = "";
            document.getElementById("chat-title").textContent = "Выберите чат";
            const actions = document.getElementById("chat-header-actions");
            if (actions) actions.innerHTML = "";
        }
        loadChats();
    });

    // Профиль пользователя обновлён
    wsOn("user.profile_updated", () => {
        // можно перезагрузить usersMap
        usersMap = {};
        loadUsersMap();
    });
}

registerWsHandlers();
if (window.CURRENT_USER) loadChats();
else {
    const wait = setInterval(() => {
        if (window.CURRENT_USER) { clearInterval(wait); loadChats(); }
    }, 100);
}
async function startReply(m) {
    if (m.id.startsWith("temp_")) {
        await uiAlert("Подождите", "Сообщение ещё отправляется");
        return;
    }
    replyTo = {
        id: m.id,
        authorName: usersMap[m.author_id] || "Пользователь",
        text: m.text,
    };
    document.getElementById("reply-banner-author").textContent = replyTo.authorName;
    document.getElementById("reply-banner-text").textContent = replyTo.text;
    document.getElementById("reply-banner").classList.remove("hidden");
    document.getElementById("message-input").focus();
}

function clearReply() {
    replyTo = null;
    document.getElementById("reply-banner").classList.add("hidden");
}

document.getElementById("reply-cancel")?.addEventListener("click", clearReply);

async function startEdit(m, el) {
    const newText = await uiPrompt("Изменить сообщение", "", {
        defaultValue: m.text,
        okText: "Сохранить",
    });
    if (newText === null) return;
    const trimmed = newText.trim();
    if (!trimmed || trimmed === m.text) return;

    try {
        const res = await api(`/api/messages/${m.id}`, {
            method: "PATCH",
            body: JSON.stringify({ text: trimmed }),
        });
        const textEl = el.querySelector(".message-text");
        if (textEl) {
            textEl.innerHTML = `${escapeHtml(res.text)}<span class="message-edited">(изм.)</span>`;
        }
    } catch (e) {
        await uiAlert("Ошибка редактирования", e.message);
    }
}
async function deleteMessage(m, el) {
    const ok = await uiConfirm("Удаление", "Удалить сообщение?", { danger: true });
    if (!ok) return;
    try {
        await api(`/api/messages/${m.id}`, { method: "DELETE" });
        el.remove();
    } catch (e) {
        await uiAlert("Ошибка удаления", e.message);
    }
}

async function renameChat(chatId, oldTitle) {
    const newTitle = await uiPrompt("Переименовать чат", "", {
        defaultValue: oldTitle || "",
        okText: "Сохранить",
    });
    if (newTitle === null) return;
    const trimmed = newTitle.trim();
    if (!trimmed || trimmed === oldTitle) return;
    try {
        await api(`/api/chats/${chatId}`, {
            method: "PATCH",
            body: JSON.stringify({ title: trimmed }),
        });
        document.getElementById("chat-title").textContent = trimmed;
        loadChats();
    } catch (e) {
        await uiAlert("Ошибка", e.message);
    }
}

async function leaveChat(chatId) {
    const ok = await uiConfirm("Выход", "Покинуть чат?");
    if (!ok) return;
    try {
        await api(`/api/chats/${chatId}/leave`, { method: "POST" });
        currentChatId = null;
        document.getElementById("messages-container").innerHTML = "";
        document.getElementById("chat-title").textContent = "Выберите чат";
        document.getElementById("chat-header-actions").innerHTML = "";
        loadChats();
    } catch (e) {
        await uiAlert("Ошибка", e.message);
    }
}

async function deleteChat(chatId) {
    const ok = await uiConfirm("Удаление чата", "Удалить чат? Это действие необратимо.", { danger: true });
    if (!ok) return;
    try {
        await api(`/api/chats/${chatId}`, { method: "DELETE" });
        currentChatId = null;
        document.getElementById("messages-container").innerHTML = "";
        document.getElementById("chat-title").textContent = "Выберите чат";
        document.getElementById("chat-header-actions").innerHTML = "";
        loadChats();
    } catch (e) {
        await uiAlert("Ошибка", e.message);
    }
}
// Функция загрузки всех пользователей в память
async function loadUsersMap() {
    try {
        const data = await api("/api/users/?page=1&limit=100");
        (data.items || []).forEach(u => {
            usersMap[u.id] = u.full_name;
        });
    } catch (e) {
        console.error("Не удалось загрузить список пользователей для отображения имен", e);
    }
}
registerWsHandlers();
if (localStorage.getItem("access_token")) wsConnect();