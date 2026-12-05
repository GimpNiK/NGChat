// const WS_URL = "ws://127.0.0.1:8000/ws";
// let ws = null;
// let wsHandlers = {};
// let pingTimer = null;

// function wsConnect() {
//     const token = localStorage.getItem("access_token");
//     if (!token) return;
//     ws = new WebSocket(`${WS_URL}?token=${token}`);

//     ws.onopen = () => {
//         pingTimer = setInterval(() => {
//             if (ws.readyState === WebSocket.OPEN) ws.send("ping");
//         }, 60000);
//     };

//     ws.onmessage = (ev) => {
//         if (ev.data === "pong") return;
//         try {
//             const msg = JSON.parse(ev.data);
//             const handler = wsHandlers[msg.type];
//             if (handler) handler(msg);
//         } catch (e) { console.error("ws parse", e); }
//     };

//     ws.onclose = () => {
//         clearInterval(pingTimer);
//         setTimeout(wsConnect, 3000);
//     };

//     ws.onerror = () => ws.close();
// }

// window.wsOn = (type, fn) => { wsHandlers[type] = fn; };
// wsConnect();