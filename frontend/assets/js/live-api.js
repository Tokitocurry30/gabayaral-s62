/* Same-origin session transport. No credentials or tokens are persisted. */
"use strict";
window.GabayAPI = (() => {
    class ApiError extends Error {
        constructor(status, message) { super(message); this.status = status; }
    }
    async function request(path, {method = "GET", body, schoolId} = {}) {
        if (typeof path !== "string" || !path.startsWith("/api/") || path.includes("\\") || path.includes("..")) throw new Error("Invalid API route.");
        const headers = {Accept: "application/json"};
        if (schoolId != null) headers["X-GabayAral-School"] = String(schoolId);
        if (method !== "GET") {
            const csrf = await request("/api/auth/csrf/");
            if (typeof csrf.csrfToken !== "string") throw new Error("CSRF token unavailable.");
            headers["X-CSRFToken"] = csrf.csrfToken;
            headers["Content-Type"] = "application/json";
        }
        let response;
        try { response = await fetch(path, {method, headers, credentials:"same-origin", cache:"no-store", redirect:"error", ...(method === "GET" ? {} : {body:JSON.stringify(body || {})})}); }
        catch (_) { throw new ApiError(0, "Unable to reach the backend. Check the local server and retry."); }
        let data;
        try { data = await response.json(); } catch (_) { throw new ApiError(response.status, `Request failed (${response.status}).`); }
        if (!response.ok) throw new ApiError(response.status, (typeof data.error === "string" ? data.error : `Request failed (${response.status}).`) + (Array.isArray(data.details) ? " " + data.details.filter(x=>typeof x==="string").join(" ") : ""));
        if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("Unexpected API response.");
        return data;
    }
    async function notificationDirectory(path, schoolId) {
        const result = await request(path, {schoolId});
        let cursor = result.next_before;
        while (cursor != null) {
            const page = await request(path + "?before=" + encodeURIComponent(cursor), {schoolId});
            if (page.next_before != null && page.next_before >= cursor) {
                throw new Error("Invalid notification page sequence.");
            }
            result.notifications.push(...page.notifications);
            cursor = page.next_before;
        }
        return result;
    }
    async function logout() {
        try { await request("/api/auth/logout/", {method:"POST"}); } catch(e) { if(e.status !== 401) throw e; }
        try { await request("/api/auth/me/"); } catch(e) { if(e.status===401) return; throw e; }
        throw new Error("Session is still active. Retry sign out.");
    }
    return Object.freeze({request, notificationDirectory, logout, ApiError});
})();

// Conceal an authenticated document before a browser history snapshot is taken.
if (/^\/(pages\/|s61\/workspace\/)/.test(location.pathname)) {
    window.addEventListener("pagehide", event => {
        if (event.persisted) document.documentElement.hidden = true;
    });
    window.addEventListener("pageshow", event => {
        if (event.persisted) location.reload();
    });
}
