(() => {
    "use strict";
    const page = document.querySelector("[data-pdev-page]").dataset.pdevPage;
    const live = document.querySelector("#devLive");
    const status = document.querySelector("#devStatus");
    const search = document.querySelector("#pdevGlobalSearch");
    const base = "/api/platform/developer/";
    const sources = {
        dashboard:["dashboard"], "technical-issues":["issues"], "code-quality-assurance":["code-changes"],
        "release-management":["releases"], "deployment-management":["deployments"], "rollback-management":["rollbacks"],
        "database-integrations":["integrations","migrations","maintenance-requests"], "security-vulnerabilities":["vulnerabilities"],
        "backup-recovery":["backups","recovery"], "technical-documentation":["documentation"],
        "access-requests":["requests","access-grants"], "notifications-security":["notifications","profile"]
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
                body[control.name] = control.name === "passed" ? control.value === "Passed" : control.type === "checkbox" ? control.checked :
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
    const priority = ["LOW","MEDIUM","HIGH","CRITICAL"];
    const environments = ["DEVELOPMENT","TESTING","STAGING","PRODUCTION"];
    const categories = ["API","TEST_REPORT","RELEASE","DEPLOYMENT","RECOVERY","TECHNICAL_RECORD","AUDIT_REFERENCE"];
    function pageActions(block, path, data) {
        const add = (title, inputs, fixed = {}, target = path) => block.append(workflow(title,target,inputs,fixed));
        if (path === "issues") add("Report issue",{title:"text",description:"text",component:"text",priority});
        if (path === "code-changes") add("Create code change",{reference:"text",description:"text",component:"text"});
        if (path === "releases") add("Prepare release",{reference:"text",version:"text",change_id:"number",target_environment:["TESTING","STAGING","PRODUCTION"],validation_environment:["TESTING","STAGING"],description:"text",testing_summary:"text",deployment_plan:"text",rollback_plan:"text"});
        if (path === "requests") add("Request scoped access",{title:"text",reason:"text",scope:"text",resource:"text",environment:environments,requested_duration_minutes:"number",priority},{request_type:"DEVELOPER_ACCESS",requested_permissions:["READ"]});
        if (path === "deployments") add("Request deployment approval",{release_id:"number",title:"text",reason:"text"},{request_type:"DEPLOYMENT"},"requests");
        if (path === "rollbacks") add("Request rollback approval",{deployment_id:"number",reason:"text",plan:"text"});
        if (path === "maintenance-requests") {
            for (const kind of ["DATABASE","INTEGRATION","MIGRATION"]) {
                const inputs = {environment:environments,priority,access_requirement:"text",description:"text",safeguards:"text"};
                if (kind === "MIGRATION") inputs.migration_reference = "text";
                if (kind === "INTEGRATION") inputs.integration_id = "number";
                add("Request " + kind.toLowerCase() + " maintenance",inputs,{maintenance_type:kind});
            }
        }
        if (path === "documentation") add("Create document",{reference:"text",title:"text",category:categories,technical_summary:"text"});
        if (path === "profile") {
            block.append(workflow("Update profile",path,{first_name:"text",last_name:"text"},{},"PATCH",data.user));
            add("Change password",{current_password:"password",new_password:"password",confirm_password:"password"},{},"change-password");
        }
        if (path === "notifications" && data.unread_count)
            block.append(action("Mark all as read",() => mark(endpoint("notifications/read-all"))));
    }
    function recordActions(article,path,key,row,userId) {
        if (!row || typeof row !== "object") return;
        if (key === "notifications" && !row.is_read) {
            const url = row.read_url || endpoint("notifications/" + row.id + "/read");
            if (/^\/api\/platform\/developer\/notifications\/(events\/)?\d+\/read\/$/.test(url))
                article.append(action("Mark as read",() => mark(url)));
        }
        if (key === "grants" && row.active && row.resource === "PLATFORM_AUDIT_SUMMARY") {
            const panel = element("div");
            article.append(action("View authorized audit summary",async () => {
                panel.replaceChildren();
                panel.append(fields(await GabayAPI.request(endpoint("protected/audit-summary"))));
            }),panel);
        }
        if (!Number.isInteger(row.id)) return;
        const target = path + "/" + row.id;
        const add = (title,suffix,inputs,fixed = {},route = target) =>
            article.append(workflow(title,route + "/" + suffix,inputs,fixed));
        if (["issues","code_changes","releases","deployments","rollbacks","maintenance_requests","incidents","recoveries","documents"].includes(key)) {
            const panel = element("div");
            article.append(action("Details",async () => {
                const data = await GabayAPI.request(endpoint(target));
                panel.replaceChildren(fields(data));
            }),panel);
        }
        if (key === "issues") {
            const transitions = {OPEN:["IN_PROGRESS","BLOCKED"],IN_PROGRESS:["RESOLVED","BLOCKED"],BLOCKED:["IN_PROGRESS"]};
            if (transitions[row.status]) {
                add("Update issue","update",{status:transitions[row.status],reason:"text"});
                add("Record findings","update",{findings:"text",reason:"text"});
            }
            if (row.status === "RESOLVED") add("Resume investigation","update",{reason:"text"},{status:"IN_PROGRESS"});
        }
        if (key === "code_changes") {
            if (row.owner_id === userId && row.review_status === "DRAFT") add("Submit for review","submit",{});
            if (row.reviewer_id === userId && row.review_status === "UNDER_REVIEW") add("Review change","review",{decision:["ACCEPT","RETURN"],reason:"text"});
            if (row.owner_id === userId && ["RETURNED","ACCEPTED"].includes(row.review_status)) add("Revise change","revise",{description:"text"});
            if (row.review_status === "ACCEPTED") add("Record test result","tests",{test_type:["FUNCTIONAL","INTEGRATION","SECURITY","COMPATIBILITY"],result:["PASSED","FAILED","RETEST"],environment:["DEVELOPMENT","TESTING","STAGING"],findings:"text"});
        }
        if (key === "releases" && row.status === "PREPARED") add("Withdraw release","withdraw",{reason:"text"});
        if (["deployments","rollbacks","maintenance_requests"].includes(key) && ["PENDING","APPROVED"].includes(row.status))
            add("Cancel request","cancel",{reason:"text"});
        if (["deployments","rollbacks"].includes(key) && row.status === "APPROVED")
            add("Record manual result","result",{result:["SUCCESS","FAILED"],reason:"text",confirm_manual_result:"checkbox"},{},key === "deployments" ? "requests/" + row.id : target);
        if ((key === "deployments" && row.status === "EXECUTED" && row.execution_result === "SUCCESS") || (key === "rollbacks" && row.status === "RESULT_RECORDED"))
            add("Record validation","validate",{result:["PASSED","FAILED"],reason:"text"});
        if (key === "incidents" && row.status === "ASSIGNED") add("Submit findings","investigate",{findings:"text",recommended_correction:"text",risk:priority});
        if (key === "incidents" && row.status === "REMEDIATION_AUTHORIZED")
            add("Report validation","validate",{validation:"text",passed:["Passed","Failed"]});
        if (key === "recoveries" && ["ASSIGNED","REVISION_REQUIRED"].includes(row.status))
            add("Submit recovery plan","plan",{plan:"text",integrity_validation_plan:"text"});
        if (key === "documents" && row.owner_id === userId) {
            if (row.status === "DRAFT") add("Submit document","submit",{},{version:row.version});
            if (["DRAFT","RETURNED","PUBLISHED"].includes(row.status))
                article.append(workflow("Revise document",target + "/revise",{title:"text",category:categories,technical_summary:"text"},{version:row.version,related_record_type:row.related_record_type,related_record_id:row.related_record_id},"POST",row));
        }
    }
    const pages = new Map();
    let version = 0;
    function section(path,data,userId) {
        const block = element("section");
        block.className = "pdev-panel pdev-panel-body";
        block.append(element("h2",label(path)));
        pageActions(block,path,data);
        if (data.page_size && data.page) {
            const total = data.total ?? data.total_issues ?? data.total_requests;
            const count = Math.max(1,Math.ceil(total/data.page_size));
            const nav = element("nav");
            nav.setAttribute("aria-label",label(path) + " pages");
            for (const [title,number] of [["Previous",data.page-1],["Next",data.page+1]]) {
                const button = action(title,() => {pages.set(path,number); return load();});
                button.disabled = number < 1 || number > count;
                nav.append(button);
            }
            nav.append(element("span","Page " + data.page + " of " + count));
            block.append(nav);
        }
        for (const [key,value] of Object.entries(data)) {
            if (["page","page_size"].includes(key)) continue;
            if (path === "dashboard" && key === "summary") {
                const grid = element("div");
                grid.className = "pdev-stat-grid";
                const destinations = {assigned_issues:"technical-issues",in_progress:"technical-issues",
                    release_candidates:"release-management",access_requests:"access-requests"};
                for (const [name,count] of Object.entries(value)) {
                    const card = element("article");
                    card.dataset.record = "";
                    card.className = "pdev-stat-card";
                    const heading = element("div",label(name));
                    heading.className = "pdev-stat-top";
                    const number = element("strong",count);
                    number.className = "pdev-stat-value";
                    card.append(heading,number);
                    if (destinations[name]) {
                        const link = element("a","View " + label(name).toLowerCase());
                        link.className = "pdev-stat-link";
                        link.href = destinations[name] + ".html";
                        card.append(link);
                    }
                    grid.append(card);
                }
                block.append(grid);
                continue;
            }
            block.append(element("h3",label(key)));
            const rows = Array.isArray(value) ? value : [value];
            if (!rows.length) block.append(element("p","No records."));
            for (const row of rows) {
                const article = element("article");
                article.dataset.record = "";
                article.append(fields(row));
                recordActions(article,path,key,row,userId);
                block.append(article);
            }
        }
        return block;
    }
    async function load(prefix = "") {
        const current = ++version;
        status.textContent = prefix + "Loading…";
        try {
            const profile = await GabayAPI.request(endpoint("profile"));
            const sections = await Promise.all(sources[page].map(async path => {
                try {
                    const data = path === "profile" ? profile : await GabayAPI.request(endpoint(path) + (pages.has(path) ? "?page=" + pages.get(path) : ""));
                    return section(path,data,profile.user.id);
                } catch (error) {
                    if (path !== "migrations" || error.status !== 403) throw error;
                    return section(path,{access:error.message},profile.user.id);
                }
            }));
            if (current !== version) return;
            live.replaceChildren(...sections);
            filter();
            status.textContent = prefix + "Loaded.";
        } catch (error) {
            if (current !== version) return;
            live.replaceChildren(action("Retry",() => load()));
            status.textContent = prefix + error.message;
        }
    }
    search.addEventListener("input", filter);
    const date = new Date();
    for (const node of document.querySelectorAll("[data-pdev-date]"))
        node.textContent = date.toLocaleDateString("en-US", {weekday:"long", month:"long", day:"numeric", year:"numeric"});
    document.querySelector("[data-pdev-refresh]").addEventListener("click", () => load());
    const profile = document.querySelector("#pdevProfileButton");
    const menu = document.querySelector("#pdevProfileMenu");
    function showProfile(open) {
        menu.hidden = !open;
        profile.setAttribute("aria-expanded", String(open));
    }
    profile.addEventListener("click", () => showProfile(menu.hidden));
    document.addEventListener("click", event => {
        if (!event.target.closest("#pdevProfileWrapper")) showProfile(false);
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !menu.hidden) { showProfile(false); profile.focus(); }
    });
    document.querySelector("[data-pdev-signout]").addEventListener("click", async () => {
        try { await GabayAPI.logout(); location.replace("/pages/auth/login.html"); }
        catch (error) { status.textContent = error.message; }
    });
    load();
})();
