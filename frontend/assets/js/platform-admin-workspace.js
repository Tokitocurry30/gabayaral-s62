(() => {
    "use strict";
    const page = document.querySelector("[data-pa-page]").dataset.paPage;
    const live = document.querySelector("#paLive");
    const status = document.querySelector("#paStatus");
    const search = document.querySelector("#paSearch");
    const base = "/api/platform/admin/";
    const school = new URLSearchParams(location.search).get("school");
    const sources = {
        dashboard: ["dashboard"],
        "school-workspaces": ["schools", "school-registrations"],
        "workspace-details": [school && /^\d+$/.test(school) ? "schools/" + school : "schools"],
        "platform-accounts": ["accounts"],
        "role-authorization": ["role-authorizations"],
        "deactivation-requests": ["requests"],
        "deactivation-review": ["requests"],
        "restoration-review": ["restoration-requests"],
        "developer-access-requests": ["requests", "access-grants"],
        "governance-oversight": ["issues", "code-changes", "releases", "deployments", "rollbacks", "maintenance-requests", "documentation", "integrations", "migrations"],
        "audit-events": ["audit-events"],
        "service-health": ["service-health"],
        "maintenance-announcements": ["maintenance"],
        "backup-recovery": ["backups", "recovery"],
        "security-incidents": ["incidents"],
        "notifications-security": ["notifications", "profile"],
        "platform-settings": ["settings", "settings/proposals"]
    };
    function element(tag, value) {
        const node = document.createElement(tag);
        if (value != null) node.textContent = value;
        return node;
    }
    function label(key) {
        const words = key.replace(/[-_/]/g, " ");
        return words.charAt(0).toUpperCase() + words.slice(1);
    }
    function fields(value) {
        if (value == null) return element("span", "—");
        if (typeof value === "boolean") return element("span", value ? "Yes" : "No");
        if (typeof value !== "object") return element("span", value);
        if (Array.isArray(value)) {
            const list = element("ul");
            for (const item of value) {
                const li = element("li");
                li.append(fields(item));
                list.append(li);
            }
            return value.length ? list : element("span", "None");
        }
        const list = element("dl");
        for (const [key, item] of Object.entries(value)) {
            if (key.endsWith("_url")) continue;
            const description = element("dd");
            description.append(fields(item));
            list.append(element("dt", label(key)), description);
        }
        return list;
    }
    function filter() {
        const term = search.value.trim().toLowerCase();
        for (const row of live.querySelectorAll("[data-record]")) {
            row.hidden = !row.textContent.toLowerCase().includes(term);
        }
    }
    function action(title, callback) {
        const button = element("button", title);
        button.type = "button";
        button.addEventListener("click", async () => {
            button.disabled = true;
            try { await callback(); }
            catch (error) { status.textContent = error.message; }
            finally { button.disabled = false; }
        });
        return button;
    }
    async function mark(path) {
        await GabayAPI.request(path, {method: "POST"});
        await load("Marked as read. ");
    }
    function endpoint(path) {
        return (path === "issues" || path.startsWith("issues/") ? "/api/platform/" : base) + path + "/";
    }
    function workflow(title, path, inputs, fixed = {}, method = "POST", initial = {}) {
        const details = element("details");
        details.append(element("summary", title));
        const form = element("form");
        for (const [key, options] of Object.entries(inputs)) {
            const caption = element("label", label(key) + " ");
            const control = element(Array.isArray(options) ? "select" : "input");
            if (Array.isArray(options)) {
                for (const value of ["", ...options]) control.append(element("option", value));
            } else control.type = options;
            if (key === "approved_permissions") control.multiple = true;
            if (initial[key] != null) control.value = initial[key];
            control.name = key;
            control.required = true;
            caption.append(control);
            form.append(caption);
        }
        const submit = element("button", title);
        submit.type = "submit";
        form.append(submit);
        form.addEventListener("submit", async event => {
            event.preventDefault();
            if (submit.disabled) return;
            const body = {...fixed};
            for (const control of form.elements) {
                if (!control.name) continue;
                body[control.name] = control.multiple ? Array.from(control.selectedOptions, option => option.value).filter(Boolean) : control.type === "checkbox" ? control.checked :
                    control.type === "number" ? control.valueAsNumber :
                    control.type === "datetime-local" ? new Date(control.value).toISOString() : control.value;
            }
            submit.disabled = true;
            try {
                await GabayAPI.request(endpoint(path), {method, body});
                form.reset();
                await load(title + " succeeded. ");
            } catch (error) { status.textContent = error.message; }
            finally { submit.disabled = false; }
        });
        details.append(form);
        return details;
    }
    function pageActions(block, path, data) {
        if (path === "settings/proposals") block.append(workflow("Submit proposal", path, {
            area: ["GENERAL_PLATFORM", "SECURITY", "PLATFORM_NOTIFICATIONS", "MAINTENANCE"], proposed_change: "text", reason: "text"
        }));
        if (path === "integrations") block.append(workflow("Record integration observation", path, {
            reference:"text",name:"text",purpose:"text",availability:["UNKNOWN","AVAILABLE","UNAVAILABLE"],
            status:["UNKNOWN","OPERATIONAL","DEGRADED","FAILED"]
        }));
        if (path === "issues") block.append(workflow("Open governance case", path, {
            title:"text", description:"text", component:"text", priority:["LOW","MEDIUM","HIGH","CRITICAL"]
        }));
        if (path === "maintenance") block.append(workflow("Schedule maintenance notice", path, {
            title:"text",message:"text",audience:["ALL_SCHOOL_WORKSPACES","PLATFORM_ADMINISTRATORS","PLATFORM_DEVELOPERS"],
            starts_at:"datetime-local",ends_at:"datetime-local"
        }, {category:"MAINTENANCE_NOTICE"}));
        if (path === "incidents") block.append(workflow("Report incident", path, {
            title: "text", component: "text", description: "text", severity: ["LOW","MEDIUM","HIGH","CRITICAL"]
        }));
        const environments = ["DEVELOPMENT","TESTING","STAGING","PRODUCTION"];
        if (path === "backups") block.append(workflow("Record backup observation", path, {
            reference:"text", evidence_reference:"text", environment:environments, outcome:["SUCCESS","FAILED"], observed_at:"datetime-local"
        }));
        if (path === "recovery") block.append(workflow("Assign recovery investigation", path, {
            concern:"text", environment:environments, priority:["LOW","MEDIUM","HIGH","CRITICAL"],assigned_to_id:"number"
        }));
        if (path === "profile") {
            block.append(workflow("Update profile", path, {first_name:"text",last_name:"text"}, {}, "PATCH"));
            block.append(workflow("Change password", "change-password", {current_password:"password",new_password:"password",confirm_password:"password"}));
        }
        if (path === "restoration-requests" && data.request_intake_enabled)
            block.append(workflow("Request restoration", path, {school_id:"number",reason:"text"}));
        if (path === "role-authorizations" && data.can_manage_roles)
            block.append(workflow("Appoint developer", path + "/appoint-developer", {user_id:"number",reason:"text"}));
        if (path === "maintenance") block.append(workflow("Create announcement draft", path, {
            title:"text", message:"text", category:["SERVICE_INFORMATION","SECURITY_NOTICE","PLATFORM_ADVISORY"],
            audience:["ALL_SCHOOL_WORKSPACES","PLATFORM_ADMINISTRATORS","PLATFORM_DEVELOPERS"]
        }));
    }
    function recordActions(article, path, key, row, data) {
        const details = (title, suffix) => {
            const panel = element("div");
            article.append(action(title, async () => {
                const response = await GabayAPI.request(endpoint(suffix));
                panel.replaceChildren(fields(response));
            }), panel);
        };
        if (key === "events" && typeof row.id === "string")
            details("View audit event", path + "/" + encodeURIComponent(row.id));
        if (key === "assignments" && row.assignment_id)
            details("View role history", path + "/" + row.assignment_id + "/history");
        if (key === "assignments" && row.assignment_id && data.manageable_roles.includes(row.role)) {
            const assignment = path + "/" + row.assignment_id;
            if (row.effective_active)
                article.append(workflow("Revoke role", assignment + "/revoke", {reason:"text"}));
            else if (data.can_reactivate_roles && row.role === "PLATFORM_DEVELOPER")
                article.append(workflow("Reactivate developer", assignment + "/reactivate", {reason:"text",security_clearance:"text",scope_revalidated:"checkbox"}));
        }
        if (!row || !Number.isInteger(row.id)) return;
        const record = path + "/" + row.id;
        if (["issues","announcements","incidents"].includes(key) || (path === "requests" && key === "requests"))
            details("View history", record + "/history");
        if (["documents","code_changes","releases","deployments","rollbacks","maintenance_requests","recoveries"].includes(key))
            details("View details", record);
        const form = (title, suffix, inputs, fixed) =>
            article.append(workflow(title, record + "/" + suffix, inputs, fixed));
        if (key === "issues") {
            const transitions = {OPEN:["IN_PROGRESS","BLOCKED"], IN_PROGRESS:["RESOLVED","BLOCKED"],
                BLOCKED:["IN_PROGRESS"], RESOLVED:["CLOSED","IN_PROGRESS"], CLOSED:["OPEN"]};
            if (!["RESOLVED","CLOSED"].includes(row.status)) {
                form("Assign case", "assign", {developer_id:"number",reason:"text"});
                form("Record findings", "update", {findings:"text",reason:"text"});
            }
            if (transitions[row.status]) form("Update case status", "update", {status:transitions[row.status],reason:"text"});
        }
        if (key === "documents" && row.status === "SUBMITTED")
            form("Review documentation", "review", {decision:["PUBLISH","RETURN"],reason:"text"}, {version:row.version});
        if (key === "code_changes" && row.review_status === "UNDER_REVIEW")
            form("Assign technical reviewer", "assign", {reviewer_id:"number"});
        if (key === "announcements" && row.status === "DRAFT")
            article.append(workflow("Edit announcement", record, {title:"text",message:"text",reason:"text"},
                {expected_version:row.version}, "PATCH", row));
        if (key === "registrations" && row.status === "PENDING")
            form("Review school registration", "review", {action:["APPROVE","REJECT"],reason:"text"});
        if (path === "restoration-requests" && key === "requests") {
            if (row.status === "PENDING") {
                form("Reject restoration", "review", {reason:"text"}, {decision:"REJECT"});
                article.append(action("Inspect access records", async () => {
                    const detail = await GabayAPI.request(base + record + "/");
                    const snapshot = detail.revalidation;
                    const panel = element("div");
                    panel.append(fields(snapshot), workflow("Approve reviewed access records", record + "/review",
                        {eligibility_confirmed:"checkbox",retention_integrity_confirmed:"checkbox",holds_cleared:"checkbox",reason:"text"},
                        {decision:"APPROVE",fingerprint:snapshot.fingerprint,reviewed_ids:snapshot.ids}));
                    article.querySelector("[data-snapshot]")?.remove();
                    panel.dataset.snapshot = "";
                    article.append(panel);
                }));
            }
            if (row.status === "APPROVED")
                form("Restore workspace", "execute", {reason:"text",confirm_restoration:"checkbox"});
            if (["PENDING","APPROVED"].includes(row.status)) form("Cancel restoration", "cancel", {reason:"text"});
        }
        if (key === "incidents") {
            if (row.status !== "CLOSED")
                form(row.status === "OPEN" ? "Assign investigator" : "Reassign investigator",
                    row.status === "OPEN" ? "assign" : "reassign", {developer_id:"number",reason:"text"});
            if (row.status === "FINDINGS_SUBMITTED") form("Authorize remediation", "authorize", {scope:"text",reason:"text"});
            if (["FINDINGS_SUBMITTED","VALIDATION_SUBMITTED","REMEDIATION_AUTHORIZED"].includes(row.status))
                form("Request reinvestigation", "reinvestigate", {reason:"text"});
            if (["OPEN","FINDINGS_SUBMITTED"].includes(row.status) || (row.status === "VALIDATION_SUBMITTED" && row.validation_passed))
                form("Close incident", "close", {reason:"text"});
        }
        if (key === "recoveries" && row.status === "PLAN_SUBMITTED")
            form("Review recovery plan", "review", {decision:["APPROVE","RETURN"],reason:"text"});
        if (key === "recoveries" && row.status === "VALIDATION_SUBMITTED") {
            form("Accept recovery validation", "validation-review", {reason:"text",integrity_reviewed:"checkbox",integrity_evidence:"text"}, {decision:"ACCEPT"});
            form("Return recovery validation", "validation-review", {reason:"text"}, {decision:"RETURN"});
        }
        if (key === "proposals" && row.status === "PENDING")
            article.append(workflow("Review proposal", record + "/review", {decision:["APPROVED","REJECTED"],reason:"text"}));
        if (path === "requests" && key === "requests" && row.request_type === "DEVELOPER_ACCESS" && row.status === "PENDING") {
            form("Reject access", "review", {reason:"text"}, {decision:"REJECT"});
            if (row.requested_permissions?.length)
                form("Approve scoped access", "review", {approved_permissions:row.requested_permissions,expires_at:"datetime-local",reason:"text"}, {decision:"APPROVE"});
        }
        if (["rollbacks","maintenance_requests","deployments"].includes(key)) {
            if (row.status === "PENDING") {
                const review = key === "deployments" ? "requests/" + row.id + "/review" : record + "/review";
                article.append(workflow("Review " + label(path), review, {decision:["APPROVE","REJECT"],reason:"text"}));
            }
            if (["PENDING","APPROVED"].includes(row.status)) form("Cancel " + label(path), "cancel", {reason:"text"});
        }
        if (path === "requests" && key === "requests" && row.request_type !== "DEVELOPER_ACCESS" && row.status === "PENDING")
            article.append(workflow("Review request", record + "/review", {decision:["APPROVE","REJECT"],reason:"text"}));
        if (page === "deactivation-review" && key === "requests" && row.status === "APPROVED")
            article.append(workflow("Deactivate workspace", record + "/deactivate", {reason:"text",confirm_deactivation:"checkbox"}));
        if (key === "announcements" && ["DRAFT","PUBLISHED"].includes(row.status)) {
            const verb = row.status === "DRAFT" ? "publish" : "retire";
            article.append(workflow(label(verb) + " announcement", record + "/" + verb, {reason:"text"}, {expected_version:row.version}));
        }
        if (key === "grants" && row.active)
            article.append(workflow("Revoke access grant", record + "/revoke", {reason:"text"}));
    }
    const pages = new Map();
    let loadVersion = 0;
    function section(path, data) {
        const block = element("section");
        block.className = "pa-page-section";
        block.append(element("h2", path === "dashboard" ? "Platform Summary" : label(path)));
        if (path === "dashboard") {
            const grid = element("div");
            grid.className = "pa-stat-grid";
            const cards = [
                ["Platform Health",data.service_health?.platform_health,"service-health","bi-activity","blue"],
                ["School Workspaces",data.summary?.workspaces,"school-workspaces","bi-buildings","teal"],
                ["Platform Accounts",data.summary?.accounts,"platform-accounts","bi-people","purple"],
                ["Pending Requests",data.summary?.pending_actions,"deactivation-requests","bi-inbox","amber"]
            ];
            for (const [title,value,target,icon,color] of cards) {
                const card = element("article");
                card.className = "pa-stat-card";
                card.dataset.record = "";
                const heading = element("div");
                heading.className = "pa-stat-top";
                const badge = element("span");
                badge.className = "pa-stat-icon pa-icon-" + color;
                const glyph = element("i");
                glyph.className = "bi " + icon;
                badge.append(glyph);
                heading.append(badge,title);
                const count = element("strong", value ?? "Unknown");
                count.className = "pa-stat-value";
                const link = element("a","View " + title);
                link.className = "pa-btn-link mt-2";
                link.href = target + ".html";
                card.append(heading,count,link);
                grid.append(card);
            }
            block.append(grid);
        }
        if (path === "audit-events") {
            const link = element("a", "Export audit events");
            link.href = base + "audit-events/export/";
            block.append(link);
        }
        if (path === "notifications" && data.unread_count > 0)
            block.append(action("Mark all as read", () => mark(base + "notifications/read-all/")));
        if (data.page_size > 0 && Number.isInteger(data.page)) {
            const count = Math.max(1, Math.ceil((data.total ?? data.total_issues ?? data.total_schools ?? data.total_role_assignments ?? data.total_requests) / data.page_size));
            const pager = element("nav");
            pager.setAttribute("aria-label", label(path) + " pages");
            for (const [title, target] of [["Previous page",data.page-1],["Next page",data.page+1]]) {
                const button = action(title, async () => { pages.set(path, target); await load(); });
                button.disabled = target < 1 || target > count;
                pager.append(button);
            }
            pager.append(element("span", "Page " + data.page + " of " + count));
            block.append(pager);
        }
        pageActions(block, path, data);
        for (const [key, value] of Object.entries(data)) {
            if (path === "dashboard" && key === "summary") continue;
            const group = element("div");
            group.className = "pa-panel pa-panel-body pa-live-group";
            group.append(element("h3", label(key)));
            block.append(group);
            let rows = Array.isArray(value) ? value : [value];
            if (path === "requests" && key === "requests") {
                const type = page === "developer-access-requests" ? "DEVELOPER_ACCESS" : "WORKSPACE_DEACTIVATION";
                rows = rows.filter(row => row.request_type === type);
            }
            if (!rows.length) group.append(element("p", "No records."));
            for (const row of rows) {
                const article = element("article");
                article.dataset.record = "";
                article.append(fields(row));
                if (key === "schools" && row.id) {
                    const link = element("a", "Workspace details");
                    link.href = "workspace-details.html?school=" + encodeURIComponent(row.id);
                    article.append(link);
                }
                if (key === "notifications" && !row.is_read && row.id) {
                    const path = row.read_url || base + "notifications/" + row.id + "/read/";
                    if (/^\/api\/platform\/admin\/notifications\/(events\/)?\d+\/read\/$/.test(path))
                        article.append(action("Mark as read", () => mark(path)));
                }
                recordActions(article, path, key, row, data);
                group.append(article);
            }
        }
        return block;
    }
    async function load(prefix = "") {
        const version = ++loadVersion;
        status.textContent = prefix + "Loading…";
        try {
            const sections = await Promise.all(sources[page].map(async path => {
                const params = new URLSearchParams();
                if (pages.has(path)) params.set("page", pages.get(path));
                if (path === "requests") params.set("request_type", page === "developer-access-requests" ? "DEVELOPER_ACCESS" : "WORKSPACE_DEACTIVATION");
                const query = params.toString();
                return section(path, await GabayAPI.request(endpoint(path) + (query ? "?" + query : "")));
            }));
            if (version !== loadVersion) return;
            live.replaceChildren(...sections);
            filter();
            status.textContent = prefix + "Loaded.";
        } catch (error) {
            if (version !== loadVersion) return;
            live.replaceChildren(action("Retry", () => load()));
            status.textContent = prefix + error.message;
        }
    }
    search.addEventListener("input", filter);
    const date = new Date();
    for (const node of document.querySelectorAll("[data-pa-date]"))
        node.textContent = date.toLocaleDateString("en-US", {weekday:"long", month:"long", day:"numeric", year:"numeric"});
    document.querySelector("[data-pa-year]").textContent = date.getFullYear();
    document.querySelector("[data-pa-refresh]").addEventListener("click", () => load());
    const profile = document.querySelector("#paProfileButton");
    const menu = document.querySelector("#paProfileMenu");
    function showProfile(open) {
        menu.hidden = !open;
        profile.setAttribute("aria-expanded", String(open));
    }
    profile.addEventListener("click", () => showProfile(menu.hidden));
    document.addEventListener("click", event => {
        if (!event.target.closest("#paProfileWrapper")) showProfile(false);
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !menu.hidden) { showProfile(false); profile.focus(); }
    });
    document.querySelector("#paLogout").addEventListener("click", async () => {
        try { await GabayAPI.logout(); location.replace("/pages/auth/login.html"); }
        catch (error) { status.textContent = error.message; }
    });
    load();
})();
