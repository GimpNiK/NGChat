// ws-client.js
const WS_URL = "ws://127.0.0.1:8000/ws";
let ws = null;
let wsHandlers = {};
let pingTimer = null;
let reconnectTimer = null;

function wsConnect() {
    const token = localStorage.getItem("access_token");
    if (!token) return;

    ws = new WebSocket(`${WS_URL}?token=${token}`);

    ws.onopen = () => {
        console.log("[WS] connected");
        clearInterval(pingTimer);
        pingTimer = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 60000);
    };

    ws.onmessage = (ev) => {
        if (ev.data === "pong") return;
        let msg;
        try { msg = JSON.parse(ev.data); }
        catch (e) { console.error("[WS] parse", e); return; }

        const handler = wsHandlers[msg.type];
        if (handler) {
            try { handler(msg); }
            catch (e) { console.error(`[WS] handler ${msg.type}`, e); }
        } else {
            console.debug("[WS] no handler for", msg.type);
        }
    };

    ws.onclose = (ev) => {
        console.warn("[WS] closed", ev.code, ev.reason);
        clearInterval(pingTimer);
        pingTimer = null;
        // авто-реконнект (если не 4001 — invalid token)
        if (ev.code !== 4001) {
            clearTimeout(reconnectTimer);
            reconnectTimer = setTimeout(wsConnect, 3000);
        }
    };

    ws.onerror = () => {
        try { ws.close(); } catch (_) {}
    };
}

window.wsOn = (type, fn) => { wsHandlers[type] = fn; };
window.wsConnect = wsConnect;
window.wsDisconnect = () => {
    clearTimeout(reconnectTimer);
    clearInterval(pingTimer);
    if (ws) try { ws.close(); } catch (_) {}
};

// Автозапуск, если токен есть
//if (localStorage.getItem("access_token")) wsConnect();