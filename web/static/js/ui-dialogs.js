// ui-dialogs.js
// Кастомные замены window.confirm / alert / prompt.
// API:
//   await uiConfirm(title, text, {okText, cancelText, danger}) -> boolean
//   await uiAlert(title, text, {okText}) -> void
//   await uiPrompt(title, text, {defaultValue, placeholder, okText}) -> string | null

(function () {
    // ---------- Создание DOM один раз ----------
    let overlay, modal, titleEl, textEl, inputEl, okBtn, cancelBtn, closeBtn;
    let resolveFn = null;
    let mode = "confirm"; // confirm | alert | prompt

    function ensureDom() {
        if (overlay) return;
        overlay = document.createElement("div");
        overlay.className = "ui-dialog-overlay";
        overlay.innerHTML = `
            <div class="ui-dialog" role="dialog" aria-modal="true">
                <div class="ui-dialog-header">
                    <h2 class="ui-dialog-title"></h2>
                    <button class="ui-dialog-close" type="button" aria-label="Закрыть">✕</button>
                </div>
                <div class="ui-dialog-text"></div>
                <input class="ui-dialog-input hidden" type="text">
                <div class="ui-dialog-actions">
                    <button class="btn btn-cancel ui-dialog-cancel" type="button">Отмена</button>
                    <button class="btn btn-primary ui-dialog-ok" type="button">ОК</button>
                </div>
            </div>`;
        document.body.appendChild(overlay);

        modal     = overlay.querySelector(".ui-dialog");
        titleEl   = overlay.querySelector(".ui-dialog-title");
        textEl    = overlay.querySelector(".ui-dialog-text");
        inputEl   = overlay.querySelector(".ui-dialog-input");
        okBtn     = overlay.querySelector(".ui-dialog-ok");
        cancelBtn = overlay.querySelector(".ui-dialog-cancel");
        closeBtn  = overlay.querySelector(".ui-dialog-close");

        closeBtn.onclick  = () => close(false);
        cancelBtn.onclick = () => close(false);
        okBtn.onclick     = () => {
            if (mode === "prompt") close(inputEl.value);
            else close(true);
        };
        overlay.onclick = (e) => {
            if (e.target === overlay) close(false);
        };
        document.addEventListener("keydown", (e) => {
            if (!overlay || overlay.style.display !== "flex") return;
            if (e.key === "Escape") close(false);
            if (e.key === "Enter" && document.activeElement !== inputEl) {
                e.preventDefault();
                okBtn.click();
            }
        });
    }

    function open(opts) {
        ensureDom();
        mode = opts.mode;
        titleEl.textContent = opts.title || "";
        textEl.textContent  = opts.text || "";
        textEl.style.display = opts.text ? "" : "none";

        if (mode === "prompt") {
            inputEl.classList.remove("hidden");
            inputEl.value = opts.defaultValue || "";
            inputEl.placeholder = opts.placeholder || "";
        } else {
            inputEl.classList.add("hidden");
        }

        okBtn.textContent     = opts.okText || "ОК";
        cancelBtn.textContent = opts.cancelText || "Отмена";
        cancelBtn.style.display = (mode === "alert") ? "none" : "";
        okBtn.classList.toggle("btn-danger", !!opts.danger);
        okBtn.classList.toggle("btn-primary", !opts.danger);

        overlay.style.display = "flex";
        // фокус
        setTimeout(() => {
            if (mode === "prompt") { inputEl.focus(); inputEl.select(); }
            else okBtn.focus();
        }, 0);

        return new Promise((resolve) => { resolveFn = resolve; });
    }

    function close(result) {
        if (!overlay) return;
        overlay.style.display = "none";
        if (resolveFn) {
            const r = resolveFn;
            resolveFn = null;
            r(result);
        }
    }

    // ---------- Публичный API ----------
    window.uiConfirm = function (title, text, opts = {}) {
        return open({ mode: "confirm", title, text, ...opts });
    };
    window.uiAlert = function (title, text, opts = {}) {
        return open({ mode: "alert", title, text, ...opts });
    };
    window.uiPrompt = function (title, text, opts = {}) {
        return open({ mode: "prompt", title, text, ...opts });
    };
})();