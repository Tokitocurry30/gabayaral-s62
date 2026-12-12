"use strict";
document.addEventListener("DOMContentLoaded", () => {
    const api = window.GabayAPI;
    const id = name => document.getElementById(name);
    const field = name => id("teacherGuardian" + name);
    const main = document.querySelector(".teacher-content");
    const status = id("teacherLiveStatus");
    const base = "/api/guardians/teacher/connection-requests/";
    let schoolId, rows = [], busy = false;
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
    const modal = field("RequestDetailsModal");
    field("VerificationForm").addEventListener("submit", e => e.preventDefault());
    modal.querySelectorAll('[data-bs-dismiss="modal"]').forEach(el => el.onclick = () => modal.close());
    function details(row) {
        const body = field("RequestDetailsBody");
        const fields = [["Request ID",row.id],["Guardian",row.guardian_name],["Email",row.guardian_email],
            ["Student",row.student_name],["Grade level",row.grade_level],["Section",row.section],
            ["Relationship",row.relationship],["Status",row.status],["Submitted",new Date(row.created_at).toLocaleString()]];
        const list = document.createElement("dl");
        for (const [label,value] of fields) list.append(node("dt",label),node("dd",value));
        body.replaceChildren(list);
        modal.showModal();
    }
    function render() {
        const term = field("Search").value.trim().toLowerCase();
        const filter = field("StatusFilter").value;
        const body = field("TableBody");
        body.replaceChildren();
        for (const row of rows) {
            if (filter !== "all" && row.status !== filter) continue;
            if (![row.id,row.guardian_name,row.guardian_email,row.student_name,row.grade_level,row.section,row.relationship]
                .some(value => String(value).toLowerCase().includes(term))) continue;
            const tr = document.createElement("tr");
            const guardian = node("td","","teacher-guardian-person-cell");
            guardian.append(node("strong",row.guardian_name),node("small",row.guardian_email));
            const state = document.createElement("td");
            state.append(node("span",row.status,"teacher-guardian-status pending"));
            const action = document.createElement("td");
            action.append(button("Details",() => details(row),"teacher-guardian-view-button"));
            tr.append(node("td",row.id),guardian,node("td",row.student_name),node("td",row.section),
                node("td",row.relationship),node("td",new Date(row.created_at).toLocaleDateString()),state,action);
            body.append(tr);
        }
        field("RecordCount").textContent = body.rows.length + " of " + rows.length + " loaded";
        field("Empty").hidden = body.rows.length !== 0;
    }
    for (const input of [field("Search"),field("TopbarSearch")]) input.oninput = () => {
        field("Search").value = field("TopbarSearch").value = input.value;
        render();
    };
    field("StatusFilter").onchange = render;
    field("ClearFilters").onclick = () => {
        field("Search").value = field("TopbarSearch").value = "";
        field("StatusFilter").value = "all";
        render();
    };
    id("teacherNotificationButton").onclick = () => location.assign("notifications.html");
    function failed(error) {
        main.hidden = main.inert = true;
        status.replaceChildren(document.createTextNode(error.message + " "),
            button("Reload",() => location.reload(),"btn-ga btn-ga-outline"));
    }
    async function refresh() {
        const result = await api.request(base,{schoolId});
        if (!Array.isArray(result.requests) || !Number.isInteger(result.total_requests))
            throw new Error("Unexpected guardian directory response.");
        rows = result.requests;
        field("Total").textContent = field("Pending").textContent = result.total_requests;
        field("OnHold").textContent = field("Approved").textContent = "Unavailable";
        render();
        main.hidden = main.inert = false;
        main.setAttribute("aria-busy","false");
        status.textContent = "Guardian Requests: read-only";
    }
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
                } catch (error) { failed(error); }
            }, "school-select-option");
            option.disabled = s === current;
            schoolMenu.append(option);
        }
        await refresh();
    }
    start().catch(error => failed(error));
});
