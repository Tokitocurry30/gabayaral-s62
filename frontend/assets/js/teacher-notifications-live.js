"use strict";
document.addEventListener("DOMContentLoaded", () => {
    const api = window.GabayAPI;
    const id = name => document.getElementById(name);
    const field = name => id("teacherNotification" + name);
    const main = document.querySelector(".teacher-content");
    const status = id("teacherLiveStatus");
    const base = "/api/communications/teacher/notifications/";
    let schoolId, rows = [], unread = 0, busy = false;
    const node = (tag, text, cls) => {
        const el = document.createElement(tag);
        el.textContent = text;
        if (cls) el.className = cls;
        return el;
    };
    const button = (text, action, cls) => {
        const el = node("button", text, cls);
        el.type = "button";
        el.onclick = action;
        return el;
    };
    const schoolMenu = id("teacherSchoolSelectMenu");
    const profileMenu = id("teacherProfileMenu");
    function menu(trigger, panel) {
        const close = () => {
            panel.hidden = true;
            trigger.setAttribute("aria-expanded", "false");
        };
        trigger.onclick = () => {
            panel.hidden = !panel.hidden;
            trigger.setAttribute("aria-expanded", String(!panel.hidden));
        };
        document.addEventListener("click", e => {
            if (!trigger.contains(e.target) && !panel.contains(e.target)) close();
        });
        document.addEventListener("keydown", e => {
            if (e.key === "Escape" && !panel.hidden) { close(); trigger.focus(); }
        });
    }
    menu(id("teacherSchoolSelectButton"), schoolMenu);
    menu(id("teacherProfileButton"), profileMenu);
    profileMenu.querySelectorAll("[data-profile-action]").forEach(el => {
        if (el.dataset.profileAction === "signout") {
            el.onclick = async () => {
                try { await api.logout(); location.assign("/pages/auth/login.html"); }
                catch (error) { status.textContent = error.message; }
            };
        } else el.disabled = true;
    });
    function render() {
        const query = field("Search").value.trim().toLowerCase();
        const filter = field("StatusFilter").value;
        const items = rows.filter(r => (filter === "all" || (r.is_read ? "read" : "unread") === filter)
            && (r.title + " " + r.message).toLowerCase().includes(query));
        const list = field("List");
        list.replaceChildren();
        for (const r of items) {
            const state = r.is_read ? "read" : "unread";
            const item = node("article", "", "teacher-notification-item " + state);
            const text = node("div", "", "teacher-notification-content");
            text.append(node("strong", r.title), node("p", r.message),
                node("small", new Date(r.created_at).toLocaleString(), "teacher-notification-meta"));
            const actions = node("div", "", "teacher-notification-actions");
            actions.append(node("span", r.is_read ? "Read" : "Unread", "teacher-notification-read-badge " + state));
            if (!r.is_read) actions.append(button("Mark as read", () => mark(r.id + "/read/"), "teacher-notification-action"));
            item.append(node("i", "", "bi bi-bell teacher-notification-icon"), text, actions);
            list.append(item);
        }
        field("RecordCount").textContent = items.length + " of " + rows.length + " loaded";
        field("Empty").hidden = items.length !== 0;
        field("MarkAll").disabled = busy || unread === 0;
    }
    async function refresh() {
        const [list, count] = await Promise.all([api.notificationDirectory(base, schoolId),
            api.request(base + "unread-count/", {schoolId})]);
        rows = list.notifications;
        unread = count.unread_count;
        field("Total").textContent = list.total_notifications;
        field("Unread").textContent = unread;
        field("Read").textContent = list.total_notifications - list.unread_count;
        field("Events").textContent = new Set(rows.map(r => r.event_id)).size;
        render();
        main.hidden = main.inert = false;
        main.setAttribute("aria-busy", "false");
        status.textContent = "Teacher Notifications";
    }
    function failed(error, saved) {
        main.hidden = main.inert = true;
        status.replaceChildren(document.createTextNode((saved ? "Read status saved. " : "") + error.message + " "),
            button("Reload", () => location.reload(), "btn-ga btn-ga-outline"));
    }
    async function mark(path) {
        if (busy) return;
        busy = true;
        main.inert = true;
        id("teacherSchoolSelectButton").disabled = true;
        schoolMenu.hidden = true;
        let saved = false;
        try {
            await api.request(base + path, {method:"POST", schoolId});
            saved = true;
            await refresh();
            status.textContent = "Read status saved.";
        } catch (error) { failed(error, saved); }
        finally {
            busy = false;
            field("MarkAll").disabled = unread === 0;
            id("teacherSchoolSelectButton").disabled = false;
        }
    }
    field("MarkAll").onclick = () => mark("read-all/");
    for (const input of [field("Search"), field("TopbarSearch")]) input.oninput = () => {
        field("Search").value = field("TopbarSearch").value = input.value;
        render();
    };
    field("StatusFilter").onchange = render;
    field("ClearFilters").onclick = () => {
        field("Search").value = field("TopbarSearch").value = "";
        field("StatusFilter").value = "all";
        render();
    };
    field("Button").onclick = () => field("Search").focus();
    async function start() {
        schoolId = (await api.request("/api/auth/me/")).active_school_id;
        if (!Number.isInteger(schoolId)) throw new Error("Select a Teacher workspace.");
        const data = await api.request("/api/auth/schools/", {schoolId});
        const schools = data.schools.filter(s => s.roles.includes("TEACHER"));
        const current = schools.find(s => Number(s.id) === schoolId);
        if (!current) throw new Error("Teacher membership unavailable.");
        id("teacherSchoolCurrentName").textContent = current.name;
        schoolMenu.replaceChildren();
        for (const s of schools) {
            const option = button(s.name, async () => {
                if (busy) return;
                busy = true;
                main.hidden = main.inert = true;
                schoolMenu.hidden = true;
                try {
                    const selected = await api.request("/api/auth/select-school/", {
                        method:"POST", schoolId, body:{school_id:s.id}});
                    if (Number(selected.school_id) !== Number(s.id) || !selected.roles.includes("TEACHER"))
                        throw new Error("School selection failed.");
                    location.reload();
                } catch (error) { failed(error, false); }
            }, "school-select-option");
            option.disabled = s === current;
            schoolMenu.append(option);
        }
        await refresh();
    }
    start().catch(error => failed(error, false));
});
