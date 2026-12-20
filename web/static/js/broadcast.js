const bgList = document.getElementById("broadcast-groups-list");
const bgModal = document.getElementById("broadcast-modal");
const confirmModal = document.getElementById("confirm-modal");
const sendModal = document.getElementById("send-broadcast-modal");

// Элементы формы создания группы
const bgTitleInput = document.getElementById("bg-title");
const targetSearchInput = document.getElementById("target-search");
const targetListContainer = document.getElementById("target-list");
const selectedTargetsContainer = document.getElementById("selected-targets");
const broadcastTextInput = document.getElementById("broadcast-text");

let bgTargets = []; // Хранит объекты { id, type, name }
let pendingAction = null;
let availableTargets = [];
let currentBroadcastGroupId = null;

// ==========================================
// 1. КАСТОМНЫЙ CONFIRM
// ==========================================
function showConfirm(title, text, onConfirm) {
    document.getElementById("confirm-title").textContent = title;
    document.getElementById("confirm-text").textContent = text;
    pendingAction = onConfirm;
    confirmModal.style.display = "flex";
}

document.getElementById("confirm-cancel").onclick = () => {
    confirmModal.style.display = "none";
    pendingAction = null;
};

document.getElementById("confirm-ok").onclick = () => {
    if (pendingAction) pendingAction();
    confirmModal.style.display = "none";
    pendingAction = null;
};

// ==========================================
// 2. ЗАГРУЗКА ГРУПП РАССЫЛКИ
// ==========================================
async function loadBroadcastGroups() {
    const search = (document.getElementById("broadcast-search")?.value || "").toLowerCase();
    try {
        const data = await api("/api/broadcasts/groups?page=1&limit=100");
        bgList.innerHTML = "";
        
        const filtered = (data.items || []).filter(g => !search || g.title.toLowerCase().includes(search));
        
        if (filtered.length === 0) {
            bgList.innerHTML = `<div style="padding:20px; text-align:center; color:var(--text-muted)">Нет групп рассылки</div>`;
            return;
        }

        filtered.forEach(g => {
            const el = document.createElement("div");
            el.className = "broadcast-card";
            el.innerHTML = `
                <div class="broadcast-card-title">${escapeHtml(g.title)}</div>
                <div class="broadcast-card-meta">${g.targets_count || 0} целей</div>
                <div style="margin-top:12px; display:flex; gap:8px;">
                    <button class="btn btn-primary" style="flex:1; padding:8px;" data-send="${g.id}">Отправить</button>
                    <button class="btn btn-danger" style="padding:8px;" data-del="${g.id}">Удалить</button>
                </div>`;
            bgList.appendChild(el);
        });

        bgList.querySelectorAll("[data-send]").forEach(b => b.onclick = () => openSendModal(b.dataset.send));
        bgList.querySelectorAll("[data-del]").forEach(b => b.onclick = () => {
            showConfirm("Удаление группы", `Вы уверены, что хотите удалить группу "${b.closest('.broadcast-card').querySelector('.broadcast-card-title').textContent}"?`, () => {
                deleteGroup(b.dataset.del);
            });
        });
    } catch (e) {
        bgList.innerHTML = `<div style="color:red; padding:10px;">Ошибка загрузки</div>`;
    }
}

// ==========================================
// 3. СОЗДАНИЕ ГРУППЫ (С ПОИСКОМ И ФИЛЬТРАЦИЕЙ DM)
// ==========================================
document.getElementById("new-broadcast-btn")?.addEventListener("click", async () => {
    bgTargets = [];
    bgTitleInput.value = "";
    renderSelectedTargets();
    
    targetListContainer.innerHTML = "<div style='padding:10px; text-align:center'>Загрузка...</div>";
    try {
        const [users, chats] = await Promise.all([
            api("/api/users/?page=1&limit=100"),
            api("/api/chats/?page=1&limit=100")
        ]);
        
        availableTargets = [
            ...users.items.map(u => ({ id: u.id, type: "USER", name: u.full_name, sub: u.role })),
            // ИСПРАВЛЕНИЕ: Фильтруем чаты, исключая тип DM
            ...chats.items
                .filter(c => c.type !== "DM") 
                .map(c => ({ id: c.id, type: "CHAT", name: c.title || "Без названия", sub: c.type }))
        ];
        renderTargetList("");
    } catch (e) {
        targetListContainer.innerHTML = "<div style='color:red; padding:10px'>Ошибка</div>";
    }
    
    bgModal.style.display = "flex";
});

bgModal?.querySelectorAll("[data-close]").forEach(b => b.onclick = () => bgModal.style.display = "none");

if (targetSearchInput) {
    targetSearchInput.addEventListener("input", (e) => renderTargetList(e.target.value));
}

function renderTargetList(query) {
    const q = query.toLowerCase();
    const filtered = availableTargets.filter(t => t.name.toLowerCase().includes(q));
    
    if (filtered.length === 0) {
        targetListContainer.innerHTML = "<div style='padding:10px; text-align:center; color:var(--text-muted)'>Ничего не найдено</div>";
        return;
    }

    targetListContainer.innerHTML = filtered.map(t => {
        const isSelected = bgTargets.some(bg => bg.id === t.id && bg.type === t.type);
        return `
            <div class="target-item ${isSelected ? 'selected' : ''}" data-id="${t.id}" data-type="${t.type}">
                <span>${t.type === "USER" ? "👤" : "💬"}</span>
                <div style="flex:1">
                    <div style="font-weight:bold; font-size:13px">${escapeHtml(t.name)}</div>
                    <div style="font-size:11px; color:var(--text-muted)">${t.sub}</div>
                </div>
                ${isSelected ? '<span style="color:var(--accent)">✓</span>' : ''}
            </div>
        `;
    }).join("");

    targetListContainer.querySelectorAll(".target-item").forEach(item => {
        item.onclick = () => toggleTarget(item.dataset.id, item.dataset.type);
    });
}

function toggleTarget(id, type) {
    const index = bgTargets.findIndex(t => t.id === id && t.type === type);
    const original = availableTargets.find(a => a.id === id && a.type === type);
    
    if (index === -1) {
        if (original) bgTargets.push({ id, type, name: original.name });
    } else {
        bgTargets.splice(index, 1);
    }
    renderTargetList(targetSearchInput.value);
    renderSelectedTargets();
}

function renderSelectedTargets() {
    selectedTargetsContainer.innerHTML = bgTargets.map((t, i) => `
        <div class="target-tag">
            ${escapeHtml(t.name)}
            <span class="remove" onclick="removeTarget(${i})">×</span>
        </div>
    `).join("");
}

window.removeTarget = function(index) {
    bgTargets.splice(index, 1);
    renderTargetList(targetSearchInput.value);
    renderSelectedTargets();
};

document.getElementById("bg-save")?.addEventListener("click", async () => {
    const title = bgTitleInput.value.trim();
    if (!title) { await uiAlert("Ошибка", "Введите название группы"); return; }
    if (bgTargets.length === 0) { await uiAlert("Ошибка", "Выберите хотя бы одну цель"); return; }

    try {
        // Отправляем массив объектов, как требует бэкенд
        await api("/api/broadcasts/groups", {
            method: "POST",
            body: JSON.stringify({ title, targets: bgTargets }), 
        });
        bgModal.style.display = "none";
        loadBroadcastGroups();
    } catch (e) { 
            await uiAlert("Ошибка", e.message);
    }
});

// ==========================================
// 4. ОТПРАВКА РАССЫЛКИ (МОДАЛКА ВМЕСТО PROMPT)
// ==========================================
function openSendModal(groupId) {
    currentBroadcastGroupId = groupId;
    broadcastTextInput.value = "";
    sendModal.style.display = "flex";
}

document.getElementById("confirm-send-broadcast")?.addEventListener("click", async () => {
    const text = broadcastTextInput.value.trim();
    if (!text) return;
    try {
        await api("/api/broadcasts/send", {
            method: "POST",
            body: JSON.stringify({ target: { type: "BROADCAST_GROUP", id: currentBroadcastGroupId }, text }),
        });
        sendModal.style.display = "none";
        await uiAlert("Готово", "Рассылка успешно отправлена!");
    } catch (e) {
        await uiAlert("Ошибка отправки", e.message);
    }
});

async function deleteGroup(id) {
    try {
        await api(`/api/broadcasts/groups/${id}`, { method: "DELETE" });
        loadBroadcastGroups();
    } catch (e) {
        await uiAlert("Ошибка", e.message);
    }
}

document.getElementById("broadcast-search")?.addEventListener("input", loadBroadcastGroups);

if (window.CURRENT_USER) loadBroadcastGroups();
else {
    const wait = setInterval(() => {
        if (window.CURRENT_USER) { clearInterval(wait); loadBroadcastGroups(); }
    }, 100);
}