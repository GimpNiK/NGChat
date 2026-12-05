(function () {
    const API = "http://127.0.0.1:8000";
    const LOGIN_URL = "/";
    const token = localStorage.getItem("access_token");
    if (!token) { window.location.replace(LOGIN_URL); return; }

    fetch(`${API}/api/users/me`, { headers: { "Authorization": `Bearer ${token}` } })
        .then(r => {
            if (r.status === 401 || r.status === 403) throw new Error("unauthorized");
            if (!r.ok) throw new Error("bad");
            return r.json();
        })
        .then(me => { window.CURRENT_USER = me; })
        .catch(() => {
            localStorage.clear();
            window.location.replace(LOGIN_URL);
        });
})();

window.logout = async function () {
    const API = "http://127.0.0.1:8000";
    const device_id = localStorage.getItem("device_id");
    const token = localStorage.getItem("access_token");
    if (device_id && token) {
        try {
            await fetch(`${API}/api/auth/logout`, {
                method: "POST",
                headers: { "Content-Type": "application/json", "Authorization": `Bearer ${token}` },
                body: JSON.stringify({ device_id }),
            });
        } catch (e) {}
    }
    localStorage.clear();
    window.location.href = "/";
};