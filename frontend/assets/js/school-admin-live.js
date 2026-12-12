 
"use strict";

/*
 * Live School Administrator pages.
 * Backend remains the authority for every action.
 */

document.addEventListener("DOMContentLoaded", () => {

    const api = window.GabayAPI;
    const $ = id => document.getElementById(id);

    const page =
        document.body.dataset.gaPage ||
        location.pathname.split("/").pop();

    if (!api || !$("gaLiveStatus")) return;

    const main = document.querySelector(".main-content");

    if (!main) return;

    let schoolId = null;
    let pending = false;
    let activityTabController = null;

    // ==========================================
    // NOTIFICATION HASH NAVIGATION
    // ==========================================

    window.addEventListener("hashchange", () => {

        if (activityTabController) {

            activityTabController(
                location.hash === "#notifications"
                    ? "notifications"
                    : "activities"
            );

        }

    });

    // ==========================================
    // SHARED UTILITIES
    // ==========================================

    const elem = (tag, text, cls) => {

        const el = document.createElement(tag);

        if (text != null) {
            el.textContent = String(text);
        }

        if (cls) {
            el.className = cls;
        }

        return el;

    };

    const text = (id, value) => {

        const el = $(id);

        if (el) {
            el.textContent =
                value == null ? "Not available" : String(value);
        }

    };

    const stat = (key, value) => {

        for (const el of document.querySelectorAll("[data-stat]")) {

            if (el.dataset.stat === key) {

                el.textContent =
                    value == null ? "Not available" : String(value);

            }

        }

    };

    const status = (message, error = false) => {

        text("gaLiveStatus", message);

        $("gaLiveStatus")?.classList.toggle(
            "ga-error",
            error
        );

    };

    const get = path => api.request(
        path,
        { schoolId }
    );

    const post = (path, body) => api.request(
        path,
        {
            method: "POST",
            body,
            schoolId
        }
    );

    const academic = resource =>
        `/api/academics/${resource}/`;

    const records = async resource => {

        const data = await get(academic(resource));

        return data[resource.replaceAll("-", "_")];

    };

    const date = value => {

        return value && !Number.isNaN(Date.parse(value))
            ? new Date(value).toLocaleString()
            : "Not available";

    };

    const lower = value =>
        String(value ?? "").toLocaleLowerCase();

    const matches = (record, query) =>

        Object.values(record).some(value =>
            lower(value).includes(lower(query))
        );

    const count = (prefix, rows, total = rows.length) => {

        text(prefix + "TotalCount", total);

        text(
            prefix + "ActiveCount",
            rows.filter(item => item.is_active).length
        );

        text(
            prefix + "ArchivedCount",
            rows.filter(item => !item.is_active).length
        );

    };

    function button(
        label,
        fn,
        cls = "btn-ga btn-ga-outline"
    ) {

        const b = elem("button", label, cls);

        b.type = "button";

        b.addEventListener("click", () => fn(b));

        return b;

    }

    function link(label, path) {

        const a = elem("a", label);

        a.href = path;

        return a;

    }

    function showError(error) {

        status(
            error.message || "Request failed.",
            true
        );

        if (
            error.status === 401 ||
            error.status === 403 ||
            (
                error.status === 409 &&
                String(error.message).includes("Workspace changed")
            )
        ) {

            main.inert = true;
            main.hidden = true;

            closeAll();

        }

    }

    async function run(fn, errorId) {

        if (pending) return;

        pending = true;

        try {

            await fn();

        } catch (error) {

            if (errorId) {
                text(errorId, error.message);
            }

            showError(error);

        } finally {

            pending = false;

        }

    }

    function setOptions(
        id,
        rows,
        display = row => row.name,
        first = "",
        firstLabel = "Select a record"
    ) {

        const el = $(id);

        if (!el) return;

        const old = el.value;

        el.replaceChildren();

        if (first !== null) {

            const option = elem("option", firstLabel);

            option.value = first;

            el.append(option);

        }

        for (const record of rows) {

            const option = elem(
                "option",
                display(record)
            );

            option.value = String(record.id);

            el.append(option);

        }

        if ([...el.options].some(option => option.value === old)) {
            el.value = old;
        }

    }

    function row(table, values, actions = []) {

        const tr = elem("tr");

        for (const value of values) {

            const td = elem("td");

            td.textContent =
                value == null ? "Not available" : String(value);

            tr.append(td);

        }

        if (actions.length) {

            const td = elem("td");

            const box = elem(
                "div",
                null,
                "ga-live-actions"
            );

            box.append(...actions);

            td.append(box);

            tr.append(td);

        }

        table.append(tr);

    }

    function empty(
        tableId,
        emptyId,
        resultId,
        rows,
        render,
        total = null
    ) {

        const tbody = $(tableId);

        if (!tbody) return;

        tbody.replaceChildren();

        for (const record of rows) {
            render(tbody, record);
        }

        if ($(emptyId)) {
            $(emptyId).hidden = rows.length !== 0;
        }

        text(
            resultId,
            `${rows.length} displayed${
                total != null ? ` / ${total} total` : ""
            }`
        );

    }

    function watch(ids, fn) {

        for (const id of ids) {

            const el = $(id);

            if (!el) continue;

            el.addEventListener(
                el.tagName === "SELECT" ? "change" : "input",
                fn
            );

        }

    }

    // ==========================================
    // MODAL MANAGEMENT
    // ==========================================

    function showModal(id) {

        const modal = $(id);

        if (!modal) return;

        modal.classList.add(
            "ga-live-modal",
            "show"
        );

        modal.hidden = false;

        document.querySelector(".app-shell").inert = true;

        modal.inert = false;

        modal.querySelector(
            'input:not([type="hidden"]),select,button'
        )?.focus();

    }

    function closeModal(modal) {

        if (!modal) return;

        modal.hidden = true;

        modal.classList.remove("show");

        document.querySelector(".app-shell").inert = false;

    }

    function closeAll() {

        for (const el of document.querySelectorAll(
            ".modal:not([hidden])"
        )) {

            closeModal(el);

        }

        for (const el of document.querySelectorAll(
            "dialog[open]"
        )) {

            el.close();

        }

    }

    for (const b of document.querySelectorAll("[data-ga-close]")) {

        b.addEventListener("click", () => {

            closeModal(
                b.closest(".modal")
            );

        });

    }

    document.addEventListener("keydown", event => {

        if (event.key === "Escape" && !pending) {
            closeAll();
        }

    });

    // ==========================================
    // SECURE REASON DIALOG
    // ==========================================

    function reasonDialog(
        title,
        description,
        identity = false
    ) {

        return new Promise(resolve => {

            const dialog = elem(
                "dialog",
                null,
                "ga-reason-dialog"
            );

            const form = elem("form");

            const heading = elem("h2", title);

            heading.id = "gaReasonTitle";

            dialog.setAttribute(
                "aria-labelledby",
                heading.id
            );

            form.append(
                heading,
                elem("p", description)
            );

            const label = elem(
                "label",
                "Reason (required)"
            );

            label.htmlFor = "gaReason";

            const textarea = elem(
                "textarea",
                null,
                "form-control"
            );

            textarea.id = "gaReason";
            textarea.required = true;
            textarea.maxLength = 2000;
            textarea.rows = 4;

            form.append(label, textarea);

            let check;

            if (identity) {

                const box = elem(
                    "label",
                    null,
                    "d-block my-3"
                );

                check = elem("input");

                check.type = "checkbox";
                check.required = true;

                box.append(
                    check,
                    document.createTextNode(
                        " I have verified the guardian's identity and exact student placement."
                    )
                );

                form.append(box);

            }

            const actions = elem(
                "div",
                null,
                "ga-live-actions mt-3"
            );

            const confirm = elem(
                "button",
                "Confirm",
                "btn-ga btn-ga-primary"
            );

            confirm.type = "submit";

            actions.append(
                button("Cancel", () => dialog.close()),
                confirm
            );

            form.append(actions);

            form.addEventListener("submit", event => {

                event.preventDefault();

                if (!textarea.value.trim()) {

                    textarea.setCustomValidity(
                        "Enter a reason."
                    );

                    textarea.reportValidity();

                    textarea.setCustomValidity("");

                    return;

                }

                dialog.returnValue = "confirm";

                dialog.close();

            });

            dialog.append(form);

            document.body.append(dialog);

            dialog.addEventListener(
                "close",
                () => {

                    const data =
                        dialog.returnValue === "confirm"
                            ? {
                                reason: textarea.value.trim(),
                                ...(identity
                                    ? { identity_verified: check.checked }
                                    : {})
                            }
                            : null;

                    dialog.remove();

                    resolve(data);

                },
                { once: true }
            );

            dialog.showModal();

        });

    }

    function revealToken(token) {

        const dialog = elem(
            "dialog",
            null,
            "ga-reason-dialog"
        );

        dialog.append(
            elem("h2", "Invitation code"),

            elem(
                "p",
                "Share securely with the intended teacher. This code is shown only now; no email delivery has been confirmed."
            ),

            elem("p", token, "ga-secret"),

            button("Close", () => dialog.close())
        );

        document.body.append(dialog);

        dialog.addEventListener(
            "close",
            () => dialog.remove(),
            { once: true }
        );

        dialog.showModal();

    }

    // ==========================================
    // ACADEMIC ARCHIVE AND RESTORE
    // ==========================================

    function changeAction(resource, record, action) {

        return run(async () => {

            const info = await reasonDialog(
                action === "ARCHIVE" ? "Archive record" : "Restore record",
                `${record.name || record.subject || record.id}. The server checks all dependencies.`
            );

            if (!info) return;

            status("Saving changes...");

            await post(
                `/api/academics/management/${resource}/${record.id}/`,
                {
                    action,
                    ...info
                }
            );

            await refresh();

            status("Record updated successfully.");

        });

    }

    // ==========================================
    // SIGN OUT
    // ==========================================

    async function signout() {

        await run(async () => {

            await api.logout();

            location.replace("/pages/auth/login.html");

        });

    }

    $("gaSignOut")?.addEventListener(
        "click",
        signout
    );

    $("adminSignOutButton")?.addEventListener(
        "click",
        signout
    );

    $("gaRefresh")?.addEventListener(
        "click",
        () => run(refresh)
    );

    // ==========================================
    // DROPDOWN MENUS
    // ==========================================

    function toggle(btnId, menuId) {

        const buttonElement = $(btnId);
        const menu = $(menuId);

        if (buttonElement && menu) {

            buttonElement.addEventListener("click", () => {

                menu.hidden = !menu.hidden;

                buttonElement.setAttribute(
                    "aria-expanded",
                    String(!menu.hidden)
                );

            });

        }

    }

    toggle(
        "schoolSelectButton",
        "schoolSelectMenu"
    );

    toggle(
        "adminProfileButton",
        "adminProfileMenu"
    );

    // ==========================================
    // AUTHENTICATED SCHOOL WORKSPACE
    // ==========================================

    async function common() {

        const me = await api.request(
            "/api/auth/me/"
        );

        if (!Number.isInteger(me.active_school_id)) {

            throw new Error(
                "Select an authorized school workspace first."
            );

        }

        schoolId = me.active_school_id;

        const [overview, schools, accessibility] = await Promise.all([

            get("/api/auth/school-admin/overview/"),

            get("/api/auth/schools/"),
            get("/api/accessibility/school-admin/preferences/")
        ]);
        document.documentElement.style.fontSize = accessibility.preferences.text_size + "%";

        if (overview.school.id !== schoolId) {

            throw new Error(
                "Workspace changed. Reload this page."
            );

        }

        text(
            "schoolSelectCurrentName",
            overview.school.name
        );

        for (const el of document.querySelectorAll(
            "#adminProfileButton > span:not(.avatar), #adminProfileMenu .admin-profile-menu-header strong"
        )) {

            el.textContent = overview.administrator.name;

        }

        const schoolName = document.querySelector(
            ".sa-school-info strong"
        );

        if (schoolName) {
            schoolName.textContent = overview.school.name;
        }

        const menu = $("schoolSelectMenu");

        if (menu) {

            for (const b of menu.querySelectorAll(
                ".school-select-option"
            )) {

                b.remove();

            }

            const footer = menu.querySelector(
                ".school-select-menu-footer"
            );

            for (const school of schools.schools.filter(
                item => item.roles.includes("SCHOOL_ADMIN")
            )) {

                const b = button(

                    school.name +
                    (school.id === schoolId ? " (current)" : ""),

                    () => run(async () => {

                        const result = await api.request(
                            "/api/auth/select-school/",
                            {
                                method: "POST",
                                body: {
                                    school_id: school.id
                                }
                            }
                        );

                        if (
                            result.school_id !== school.id ||
                            !result.roles.includes("SCHOOL_ADMIN")
                        ) {

                            throw new Error(
                                "School Admin access is no longer available."
                            );

                        }

                        closeAll();

                        main.hidden = true;

                        location.reload();

                    }),

                    "school-select-option"

                );

                b.setAttribute("role", "menuitemradio");

                b.setAttribute(
                    "aria-checked",
                    String(school.id === schoolId)
                );

                if (footer) {
                    menu.insertBefore(b, footer);
                } else {
                    menu.append(b);
                }

            }

        }

        text(
            "saCurrentDate",
            new Date().toLocaleDateString()
        );

        text(
            "saFooterYear",
            new Date().getFullYear()
        );

        return overview;

    }

    // ==========================================
    // SCHOOL ADMIN DASHBOARD
    // ==========================================

    async function dashboard(overview) {

        for (const [key, value] of Object.entries(
            overview.statistics
        )) {

            stat(key, value);

        }

        const [grades, sections] = await Promise.all([

            get("/api/academics/management/grade-levels/?status=ARCHIVED"),

            get("/api/academics/management/sections/?status=ARCHIVED")

        ]);

        stat(
            "archived_grade_levels",
            grades.total_records
        );

        stat(
            "archived_sections",
            sections.total_records
        );

        const [bulletins,inbox] = await Promise.all([
            get("/api/communications/school-admin/bulletins/"),
            get("/api/communications/school-admin/notifications/")
        ]);
        const feed=$("gaBulletins");
        feed.replaceChildren();
        if(!bulletins.announcements.length) feed.textContent="No school announcements.";
        for(const bulletin of bulletins.announcements.slice(0,5)) feed.append(elem("p",bulletin.title));
        $("gaDashboardInbox").textContent=inbox.unread_count+" unread notifications";
        for(const notification of inbox.notifications.slice(0,5)) $("gaDashboardInbox").append(elem("p",notification.title));
        const historyContainer = $("gaRecentHistory");

        if (!historyContainer) return;

        historyContainer.replaceChildren();

        for (const item of overview.recent_management_actions) {

            const div = elem(
                "div",
                null,
                "sa-activity-item"
            );

            const details = elem(
                "div",
                null,
                "sa-activity-details"
            );

            details.append(

                elem(
                    "strong",
                    `${item.action} — ${item.resource_type} #${item.resource_id}`
                ),

                elem(
                    "small",
                    `${item.actor} · ${date(item.created_at)}`
                )

            );

            div.append(details);

            historyContainer.append(div);

        }

        if (!historyContainer.children.length) {

            historyContainer.append(
                elem(
                    "p",
                    "No academic management actions recorded."
                )
            );

        }

    }

    // ==========================================
    // ACADEMIC PAGE CONFIGURATION
    // ==========================================

    const specs = {

        "grade-levels.html": {
            resource: "grade-levels",
            p: "grade",
            stem: "gradeLevel",
            add: "createGradeLevelButton",
            name: "gradeLevelName",
            title: "Grade-Level Space"
        },

        "sections.html": {
            resource: "sections",
            p: "section",
            stem: "section",
            add: "createSectionButton",
            name: "sectionName",
            title: "Section"
        },

        "subject-library.html": {
            resource: "subjects",
            p: "subject",
            stem: "subject",
            add: "createSubjectButton",
            name: "subjectName",
            title: "Subject"
        },

        "subject-offerings.html": {
            resource: "subject-offerings",
            p: "offering",
            stem: "offering",
            add: "createOfferingButton",
            title: "Subject Offering"
        }

    };

    // ==========================================
    // ACADEMIC STRUCTURE MANAGEMENT
    // ==========================================

    async function academicPage(config) {

        const k = config.stem;

        const form = $(k + "Form");
        const modal = $(k + "Modal");

        let rows = [];
        let grades = [];
        let sections = [];
        let subjects = [];

        [
            rows,
            grades,
            sections,
            subjects
        ] = await Promise.all([

            records(config.resource),

            config.p === "section" || config.p === "offering"
                ? records("grade-levels")
                : [],

            config.p === "offering"
                ? records("sections")
                : [],

            config.p === "offering"
                ? records("subjects")
                : []

        ]);

        const placements = config.p === "section" ? await records("section-enrollments") : [];
        const [assigned,enrolled] = config.p === "offering"
            ? await Promise.all([records("teacher-assignments"),records("subject-enrollments")]) : [[],[]];
        count(config.p, rows);

        let edit = null;

        if (config.p === "section") {

            setOptions(
                "sectionGradeFilter",
                grades,
                item => item.name,
                "all",
                "All grade levels"
            );

            setOptions(
                "sectionGradeLevel",
                grades.filter(item => item.is_active)
            );

        }

        if (config.p === "offering") {

            setOptions(
                "offeringGradeFilter",
                grades,
                item => item.name,
                "all",
                "All grade levels"
            );

            setOptions(
                "offeringSectionFilter",
                sections,
                item => `${item.grade_level} — ${item.name}`,
                "all",
                "All sections"
            );

            setOptions(
                "offeringSubjectFilter",
                subjects,
                item => item.name,
                "all",
                "All subjects"
            );

            setOptions(
                "offeringGradeLevel",
                grades.filter(item => item.is_active)
            );

            setOptions(
                "offeringSubject",
                subjects.filter(item => item.is_active),
                item => `${item.name} (${item.code})`
            );

            $("offeringGradeLevel").onchange = () => {

                setOptions(
                    "offeringSection",
                    sections.filter(item =>
                        item.is_active &&
                        String(item.grade_level_id) ===
                            $("offeringGradeLevel").value
                    )
                );

            };

            $("offeringGradeLevel").onchange();

        }

        function render() {

            const query =
                $(k + "Search")?.value || "";

            const selectedStatus =
                $(k + "StatusFilter")?.value || "all";

            const filtered = rows.filter(item => {

                const searchMatch = matches(item, query);

                const statusMatch =
                    selectedStatus === "all" ||
                    item.is_active === (selectedStatus === "active");

                const sectionMatch =
                    config.p !== "section" ||
                    $("sectionGradeFilter").value === "all" ||
                    String(item.grade_level_id) ===
                        $("sectionGradeFilter").value;

                const offeringGradeMatch =
                    config.p !== "offering" ||
                    $("offeringGradeFilter").value === "all" ||
                    sections.some(section =>
                        section.id === item.section_id &&
                        String(section.grade_level_id) ===
                            $("offeringGradeFilter").value
                    );

                const offeringSectionMatch =
                    config.p !== "offering" ||
                    $("offeringSectionFilter").value === "all" ||
                    String(item.section_id) ===
                        $("offeringSectionFilter").value;

                const offeringSubjectMatch =
                    config.p !== "offering" ||
                    $("offeringSubjectFilter").value === "all" ||
                    String(item.subject_id) ===
                        $("offeringSubjectFilter").value;

                return (
                    searchMatch &&
                    statusMatch &&
                    sectionMatch &&
                    offeringGradeMatch &&
                    offeringSectionMatch &&
                    offeringSubjectMatch
                );

            });

            empty(

                k + "TableBody",

                config.p + "EmptyState",

                config.p + "ResultCount",

                filtered,

                (table, item) => {

                    let fields;

                    if (config.p === "grade") {

                        fields = [item.name];

                    } else if (config.p === "section") {

                        fields = [
                            item.name,
                            item.grade_level,
                            placements.filter(r=>r.is_active && r.section_id===item.id).length
                        ];

                    } else if (config.p === "subject") {

                        fields = [
                            item.name,
                            item.code
                        ];

                    } else {

                        fields = [
                            item.subject,
                            item.grade_level,
                            item.section,
                            assigned.filter(r=>r.is_active && r.subject_offering_id===item.id).map(r=>r.teacher_name || r.email).join(", ") || "None",
                            enrolled.filter(r=>r.is_active && r.subject_offering_id===item.id).map(r=>r.student_name || "Placement "+r.section_enrollment_id).join(", ") || "None"
                        ];

                    }

                    const actions = [];

                    if (config.name && item.is_active) {

                        actions.push(
                            button(
                                "Edit",
                                () => open(item)
                            )
                        );

                    }

                    actions.push(
                        button(
                            item.is_active ? "Archive" : "Restore",
                            () => changeAction(
                                config.resource,
                                item,
                                item.is_active ? "ARCHIVE" : "RESTORE"
                            )
                        )
                    );

                    row(
                        table,
                        [
                            ...fields,
                            item.is_active ? "Active" : "Archived"
                        ],
                        actions
                    );

                }

            );

        }

        function open(record = null) {

            edit = record;

            form.reset();

            text(
                k + "ModalTitle",
                `${record ? "Edit" : "Create"} ${config.title}`
            );

            text(
                k + "ModalMessage",
                ""
            );

            if (config.name) {

                const field = $(config.name);

                field.value = record?.name || "";

                field.maxLength =
                    config.p === "subject" ? 150 : 100;

            }

            if (config.p === "subject") {

                $("subjectCode").value =
                    record?.code || "";

            }

            if (config.p === "section") {

                $("sectionGradeLevel").disabled = !!record;

                if (record) {

                    $("sectionGradeLevel").value =
                        String(record.grade_level_id);

                }

            }

            if (config.p === "offering") {

                $("offeringGradeLevel").onchange();

            }

            if ($("gaEditReasonGroup")) {

                $("gaEditReasonGroup").hidden = !record;

                $("gaEditReason").required = !!record;

            }

            form.querySelector(
                'button[type="submit"]'
            ).disabled = false;

            showModal(k + "Modal");

        }

        $(config.add).onclick = () => open();

        for (const id of [

            k + "Search",
            k + "StatusFilter",
            "sectionGradeFilter",
            "offeringGradeFilter",
            "offeringSectionFilter",
            "offeringSubjectFilter"

        ]) {

            const el = $(id);

            if (el) {

                el.oninput = render;

                el.onchange = render;

            }

        }

        render();

        form.onsubmit = async event => {

            event.preventDefault();

            if (pending || !form.reportValidity()) return;

            const submit = form.querySelector(
                'button[type="submit"]'
            );

            submit.disabled = true;

            pending = true;

            try {

                const body = {};

                if (config.name) {
                    body.name = $(config.name).value;
                }

                if (config.p === "subject") {
                    body.code = $("subjectCode").value;
                }

                if (config.p === "section" && !edit) {

                    body.grade_level_id =
                        Number($("sectionGradeLevel").value);

                }

                if (config.p === "offering") {

                    body.section_id =
                        Number($("offeringSection").value);

                    body.subject_id =
                        Number($("offeringSubject").value);

                }

                if (edit) {

                    await post(
                        `/api/academics/management/${config.resource}/${edit.id}/`,
                        {
                            action: "EDIT",
                            reason: $("gaEditReason").value,
                            ...body
                        }
                    );

                } else {

                    await post(
                        academic(config.resource),
                        body
                    );

                }

                closeModal(modal);

                await refresh();

                status("Record saved successfully.");

            } catch (error) {

                text(
                    k + "ModalMessage",
                    error.message
                );

                showError(error);

            } finally {

                pending = false;

                submit.disabled = false;

            }

        };

    }

    // ==========================================
    // TEACHER DIRECTORY AND ASSIGNMENTS
    // ==========================================

    async function teachers() {

        const first = await get(
            "/api/auth/school-admin/users/?role=TEACHER&page_size=100"
        );

        const users = [...first.users];

        for (
            let pageNumber = 2;
            pageNumber <= first.pagination.total_pages;
            pageNumber++
        ) {

            const data = await get(
                `/api/auth/school-admin/users/?role=TEACHER&page_size=100&page=${pageNumber}`
            );

            users.push(...data.users);

        }

        const [
            assignments,
            offerings,
            grades,
            sections,
            subjects
        ] = await Promise.all([

            records("teacher-assignments"),
            records("subject-offerings"),
            records("grade-levels"),
            records("sections"),
            records("subjects")

        ]);

        const active = user =>
            user.membership_status === "ACTIVE" &&
            user.is_active &&
            user.roles.includes("TEACHER");

        text(
            "teacherTotalCount",
            first.pagination.total_users
        );

        text(
            "teacherActiveCount",
            users.filter(active).length
        );

        text(
            "teacherInactiveCount",
            users.filter(user => !active(user)).length
        );

        text(
            "teacherAssignedOfferingCount",
            new Set(
                assignments
                    .filter(item => item.is_active)
                    .map(item => item.subject_offering_id)
            ).size
        );

        function render() {

            const teacherStatus =
                $("teacherStatusFilter").value;

            const assignmentStatus =
                $("assignmentStatusFilter").value;

            empty(

                "teacherTableBody",

                "teacherEmptyState",

                "teacherResultCount",

                users.filter(item =>

                    matches(
                        item,
                        $("teacherSearch").value
                    ) &&

                    (
                        teacherStatus === "all" ||
                        active(item) === (teacherStatus === "active")
                    )

                ),

                (table, item) => {

                    row(
                        table,
                        [
                            `${item.full_name || item.email} (${item.email})`,
                            item.membership_status,
                            item.roles.includes("TEACHER")
                                ? "Active teacher role"
                                : "Not active"
                        ]
                    );

                }

            );

            empty(

                "teacherAssignmentTableBody",

                "assignmentEmptyState",

                "assignmentResultCount",

                assignments.filter(item =>

                    matches(
                        item,
                        $("assignmentSearch").value
                    ) &&

                    (
                        assignmentStatus === "all" ||
                        item.is_active === (assignmentStatus === "active")
                    )

                ),

                (table, item) => {

                    row(

                        table,

                        [
                            item.teacher_name || item.email,
                            item.subject,
                            `${item.grade_level} — ${item.section}`,
                            item.is_active ? "Active" : "Archived"
                        ],

                        item.is_active

                            ? [
                                button(
                                    "Archive",
                                    () => changeAction(
                                        "teacher-assignments",
                                        item,
                                        "ARCHIVE"
                                    )
                                )
                            ]

                            : [
                                elem(
                                    "span",
                                    "Use authorized invitation workflow to reactivate"
                                )
                            ]

                    );

                }

            );

        }

        for (const id of [

            "teacherSearch",
            "teacherStatusFilter",
            "assignmentSearch",
            "assignmentStatusFilter"

        ]) {

            $(id).onchange = render;

            $(id).oninput = render;

        }

        render();

        const eligible = offerings.filter(offering =>

            offering.is_active &&

            subjects.some(subject =>
                subject.id === offering.subject_id &&
                subject.is_active
            ) &&

            sections.some(section =>
                section.id === offering.section_id &&
                section.is_active &&
                grades.some(grade =>
                    grade.id === section.grade_level_id &&
                    grade.is_active
                )
            )

        );

        const occupied = new Set(

            assignments
                .filter(item => item.is_active)
                .map(item => item.subject_offering_id)

        );

        const form = $("teacherAssignmentForm");

        const modal = $("teacherAssignmentModal");

        $("createTeacherAssignmentButton").onclick = () => {

            form.reset();

            setOptions(

                "assignmentTeacher",

                users
                    .filter(active)
                    .map(user => ({
                        ...user,
                        id: user.membership_id
                    })),

                user => user.full_name || user.email

            );

            setOptions(

                "assignmentOffering",

                eligible.filter(
                    offering => !occupied.has(offering.id)
                ),

                offering =>
                    `${offering.subject} — ${offering.grade_level} ${offering.section}`

            );

            text(
                "teacherAssignmentModalMessage",
                ""
            );

            form.querySelector(
                'button[type="submit"]'
            ).disabled = false;

            showModal(modal.id);

        };

        form.onsubmit = event => {

            event.preventDefault();

            if (!form.reportValidity()) return;

            run(async () => {

                await post(
                    academic("teacher-assignments"),
                    {
                        membership_id: Number(
                            $("assignmentTeacher").value
                        ),

                        subject_offering_id: Number(
                            $("assignmentOffering").value
                        )
                    }
                );

                closeModal(modal);

                await refresh();

                status("Teacher assigned successfully.");

            }, "teacherAssignmentModalMessage");

        };

    }

    // ==========================================
    // TEACHER INVITATIONS
    // ==========================================

    async function invitations() {

        const [
            data,
            offerings,
            grades,
            sections,
            subjects
        ] = await Promise.all([

            get("/api/auth/school-admin/teacher-invitations/"),

            records("subject-offerings"),

            records("grade-levels"),

            records("sections"),

            records("subjects")

        ]);

        const rows = data.invitations;

        const overview = await get(
            "/api/auth/school-admin/overview/"
        );

        text(
            "invitationTotalCount",
            data.total_invitations
        );

        text(
            "invitationPendingCount",
            overview.statistics.pending_teacher_invitations
        );

        text(
            "invitationAcceptedCount",

            data.total_invitations === rows.length

                ? rows.filter(item => item.status === "ACCEPTED").length

                : "Not available"

        );

        text(
            "invitationOtherCount",

            data.total_invitations === rows.length

                ? rows.filter(item =>
                    !["PENDING", "ACCEPTED"].includes(item.status)
                ).length

                : "Not available"

        );

        function render() {

            const selectedStatus =
                $("invitationStatusFilter").value;

            empty(

                "invitationTableBody",

                "invitationEmptyState",

                "invitationResultCount",

                rows.filter(item =>

                    lower(item.email).includes(
                        lower($("invitationSearch").value)
                    ) &&

                    (
                        selectedStatus === "all" ||
                        lower(item.status) === selectedStatus
                    )

                ),

                (table, item) => {

                    row(

                        table,

                        [
                            item.email,

                            item.offerings.map(offering =>
                                `${offering.subject} — ${offering.grade_level} ${offering.section}`
                            ).join("; "),

                            date(item.created_at),

                            date(item.expires_at),

                            item.status
                        ],

                        item.status === "PENDING"

                            ? [

                                button(
                                    "Revoke",
                                    () => run(async () => {

                                        const info = await reasonDialog(
                                            "Revoke invitation",
                                            item.email
                                        );

                                        if (!info) return;

                                        status("Saving changes...");

                                        await post(
                                            `/api/auth/school-admin/teacher-invitations/${item.id}/revoke/`,
                                            info
                                        );

                                        await refresh();

                                        status("Invitation revoked.");

                                    })
                                )

                            ]

                            : [
                                elem("span", "No action")
                            ]

                    );

                },

                data.total_invitations

            );

        }

        $("invitationSearch").oninput = render;

        $("invitationStatusFilter").onchange = render;

        render();

        const form = $("teacherInvitationForm");

        const modal = $("teacherInvitationModal");

        $("createTeacherInvitationButton").onclick = () => {

            form.reset();

            setOptions(

                "invitationOffering",

                offerings.filter(offering =>

                    offering.is_active &&

                    subjects.some(subject =>
                        subject.id === offering.subject_id &&
                        subject.is_active
                    ) &&

                    sections.some(section =>
                        section.id === offering.section_id &&
                        section.is_active &&
                        grades.some(grade =>
                            grade.id === section.grade_level_id &&
                            grade.is_active
                        )
                    )

                ),

                offering =>
                    `${offering.subject} — ${offering.grade_level} ${offering.section}`,

                null

            );

            text(
                "invitationModalMessage",
                ""
            );

            form.querySelector(
                'button[type="submit"]'
            ).disabled = false;

            showModal(modal.id);

        };

        form.onsubmit = event => {

            event.preventDefault();

            if (!form.reportValidity()) return;

            run(async () => {

                const ids = [
                    ...$("invitationOffering").selectedOptions
                ].map(option => Number(option.value));

                if (!ids.length) {

                    throw new Error(
                        "Select at least one subject offering."
                    );

                }

                const result = await post(

                    "/api/auth/school-admin/teacher-invitations/",

                    {
                        email: $("invitedTeacherEmail").value,

                        subject_offering_ids: ids,
                        send_email: $("sendInvitationEmail").checked
                    }

                );

                closeModal(modal);

                const message = {
                    submitted: "Invitation created. Email submitted to the configured mailer.",
                    queued: "Invitation created. Email queued.",
                    failed: "Invitation created. Email failed. Share the one-time code securely.",
                    manual: "Invitation created. Share its one-time code securely."
                }[result.email_delivery] || "Invitation created.";
                $("sendInvitationEmail").checked = false;
                revealToken(result.invitation_code);

                try {

                    await refresh();

                    status(
                        message
                    );

                } catch (error) {

                    status(
                        message + " The list could not be refreshed. " +
                        error.message,
                        true
                    );

                }

            }, "invitationModalMessage");

        };

    }

    // ==========================================
    // SCHOOL ACTIVITY HISTORY
    // REAL MANAGEMENT HISTORY API
    // ==========================================

    async function history() {

        const data = await get(
            "/api/academics/management/history/"
        );

        const rows = Array.isArray(data.history)
            ? data.history
            : [];

        text(
            "schoolActivityCount",
            data.total_records
        );

        setOptions(

            "schoolActivityCategory",

            [
                ...new Set(
                    rows.map(item => item.resource_type)
                )
            ].map(value => ({
                id: value,
                name: value
            })),

            item => item.name,

            "all",

            "All resource types"

        );

        function render() {

            const category =
                $("schoolActivityCategory").value;

            const day =
                $("schoolActivityDateFilter").value;

            const today = new Date().toDateString();

            const filtered = rows.filter(item => {

                const searchMatch = matches(
                    item,
                    $("schoolActivitySearch").value
                );

                const categoryMatch =
                    category === "all" ||
                    item.resource_type === category;

                const eventIsToday =
                    new Date(item.created_at).toDateString() === today;

                const dateMatch =
                    day === "all" ||
                    (
                        eventIsToday === (day === "today")
                    );

                return (
                    searchMatch &&
                    categoryMatch &&
                    dateMatch
                );

            });

            empty(

                "schoolActivityTableBody",

                "schoolActivityEmpty",

                "schoolActivityResultCount",

                filtered,

                (table, item) => {

                    row(

                        table,

                        [
                            item.actor,

                            `${item.action}: ${item.reason}`,

                            `#${item.resource_id}`,

                            item.resource_type,

                            date(item.created_at),

                            item.id
                        ]

                    );

                },

                data.total_records

            );

        }

        for (const id of [

            "schoolActivitySearch",
            "schoolActivityCategory",
            "schoolActivityDateFilter"

        ]) {

            const el = $(id);

            if (el) {

                el.oninput = render;

                el.onchange = render;

            }

        }

        render();

    }

    // ==========================================
    // SCHOOL ADMIN NOTIFICATIONS
    // REAL DATABASE API INTEGRATION
    // ==========================================

    async function notifications() {

        const notificationList = $("schoolNotificationList");

        if (!notificationList) {

            throw new Error(
                "School notification panel is missing."
            );

        }

        const notificationStatus = $("schoolNotificationStatus");

        const notificationCategory = $("schoolNotificationCategory");

        const notificationSearch = $("schoolNotificationSearch");

        const markAllButton = $("markAllNotificationsRead");

        const notificationEmpty = $("schoolNotificationEmpty");

        let rows = [];

        let totalNotifications = 0;

        let unreadCount = 0;

        let readCount = 0;

        // --------------------------------------
        // NOTIFICATION ICONS
        // --------------------------------------

        const icons = {

            guardian: "bi-person-check",

            teacher: "bi-person-workspace",

            academic: "bi-mortarboard",

            communication: "bi-megaphone",

            workspace: "bi-building",

            system: "bi-info-circle"

        };

        // --------------------------------------
        // TAB NAVIGATION
        // --------------------------------------

        const tabs = [
            ...document.querySelectorAll(
                "[data-school-activity-tab]"
            )
        ];

        const panels = [
            ...document.querySelectorAll(
                "[data-school-activity-panel]"
            )
        ];

        function activateTab(name, updateUrl = false) {

            tabs.forEach(tab => {

                const active =
                    tab.dataset.schoolActivityTab === name;

                tab.classList.toggle("active", active);

                tab.setAttribute(
                    "aria-selected",
                    String(active)
                );

            });

            panels.forEach(panel => {

                const active =
                    panel.dataset.schoolActivityPanel === name;

                panel.classList.toggle("active", active);

                panel.hidden = !active;

            });

            if (updateUrl) {

                const hash =
                    name === "notifications"
                        ? "#notifications"
                        : "";

                if (location.hash !== hash) {

                    window.history.replaceState(
                        null,
                        "",
                        location.pathname +
                        location.search +
                        hash
                    );

                }

            }

        }

        activityTabController = name => activateTab(name);

        tabs.forEach(tab => {

            tab.onclick = () => {

                activateTab(
                    tab.dataset.schoolActivityTab,
                    true
                );

            };

        });

        activateTab(
            location.hash === "#notifications"
                ? "notifications"
                : "activities"
        );

        // --------------------------------------
        // SUMMARY COUNTS
        // --------------------------------------

        function updateSummary() {

            text(
                "schoolNotificationCount",
                totalNotifications
            );

            text(
                "schoolUnreadCount",
                unreadCount
            );

            text(
                "schoolReadCount",
                readCount
            );

            if (markAllButton) {

                markAllButton.disabled =
                    unreadCount === 0;

            }

        }

        // --------------------------------------
        // LOCAL FILTERING
        // --------------------------------------

        function getFilteredNotifications() {

            const query =
                (notificationSearch?.value || "")
                    .trim()
                    .toLowerCase();

            const selectedStatus =
                notificationStatus?.value || "all";

            const selectedCategory =
                notificationCategory?.value || "all";

            return rows.filter(item => {

                const category =
                    String(item.category || "system").toLowerCase();

                const searchable = [

                    item.title,
                    item.message,
                    item.category,
                    item.related_type,
                    item.related_id

                ].join(" ").toLowerCase();

                const matchesSearch =
                    searchable.includes(query);

                const matchesStatus =
                    selectedStatus === "all" ||
                    (
                        selectedStatus === "unread" &&
                        item.is_read === false
                    ) ||
                    (
                        selectedStatus === "read" &&
                        item.is_read === true
                    );

                const matchesCategory =
                    selectedCategory === "all" ||
                    category === selectedCategory;

                return (
                    matchesSearch &&
                    matchesStatus &&
                    matchesCategory
                );

            });

        }

        // --------------------------------------
        // RENDER NOTIFICATIONS
        // --------------------------------------

        function renderNotifications() {

            const filtered = getFilteredNotifications();

            notificationList.replaceChildren();

            filtered.forEach(item => {

                const isRead = item.is_read === true;

                const category =
                    String(item.category || "system").toLowerCase();

                const card = elem(

                    "article",

                    null,

                    "sa-notification-item" +
                    (isRead ? "" : " unread")

                );

                // Icon

                const icon = elem(
                    "div",
                    null,
                    "sa-notification-icon"
                );

                const iconElement = elem("i");

                iconElement.className =
                    `bi ${icons[category] || "bi-bell"}`;

                icon.append(iconElement);

                // Content

                const content = elem(
                    "div",
                    null,
                    "sa-notification-content"
                );

                const title = elem(
                    "strong",
                    item.title || "Notification"
                );

                const body = elem(
                    "p",
                    item.message || ""
                );

                const metadata = elem(

                    "span",

                    `${date(item.created_at)} · ${category} · ${isRead ? "Read" : "Unread"}`

                );

                content.append(
                    title,
                    body,
                    metadata
                );

                // Related record reference

                if (item.related_type) {

                    const reference = elem(

                        "span",

                        `Reference: ${item.related_type}` +
                        (
                            item.related_id != null
                                ? ` #${item.related_id}`
                                : ""
                        ),

                        "d-block mt-1"

                    );

                    content.append(reference);

                }

                // Mark one notification as read

                if (!isRead) {

                    const actions = elem(
                        "div",
                        null,
                        "sa-notification-actions"
                    );

                    const markRead = button(

                        "Mark as Read",

                        buttonElement => run(async () => {

                            buttonElement.disabled = true;

                            await post(

                                `/api/communications/school-admin/notifications/${encodeURIComponent(item.id)}/read/`,

                                {}

                            );

                            await loadNotifications();

                            status(
                                "Notification marked as read."
                            );

                        }),

                        "sa-notification-action"

                    );

                    actions.append(markRead);

                    content.append(actions);

                }

                // Unread indicator

                if (!isRead) {

                    const dot = elem(
                        "span",
                        null,
                        "sa-notification-dot"
                    );

                    dot.setAttribute(
                        "aria-label",
                        "Unread notification"
                    );

                    card.append(
                        icon,
                        content,
                        dot
                    );

                } else {

                    card.append(
                        icon,
                        content
                    );

                }

                notificationList.append(card);

            });

            if (notificationEmpty) {

                notificationEmpty.hidden =
                    filtered.length !== 0;

            }

            text(

                "schoolNotificationResultCount",

                `${filtered.length} displayed / ${rows.length} loaded / ${totalNotifications} total`

            );

            updateSummary();

        }

        // --------------------------------------
        // LOAD REAL DATABASE NOTIFICATIONS
        // --------------------------------------

        async function loadNotifications() {

            const data = await api.notificationDirectory(
                "/api/communications/school-admin/notifications/", schoolId
            );

            if (!Array.isArray(data.notifications)) {

                throw new Error(
                    "Unexpected notification response from the server."
                );

            }

            rows = data.notifications;

            totalNotifications = Number.isFinite(
                Number(data.total_notifications)
            )
                ? Number(data.total_notifications)
                : rows.length;

            unreadCount = Number.isFinite(
                Number(data.unread_count)
            )
                ? Number(data.unread_count)
                : rows.filter(
                    item => item.is_read === false
                ).length;

            // Get authoritative unread count.

            try {

                const countData = await get(
                    "/api/communications/school-admin/notifications/unread-count/"
                );

                if (
                    Number.isFinite(Number(countData.unread_count))
                ) {

                    unreadCount = Number(
                        countData.unread_count
                    );

                }

            } catch (error) {

                // Preserve the notification-list count
                // if the separate count endpoint fails.

            }

            unreadCount = Math.max(
                0,
                Math.min(
                    unreadCount,
                    totalNotifications
                )
            );

            readCount = Math.max(
                0,
                totalNotifications - unreadCount
            );

            renderNotifications();

        }

        // --------------------------------------
        // SEARCH AND FILTER LISTENERS
        // --------------------------------------

        if (notificationSearch) {

            notificationSearch.oninput =
                renderNotifications;

        }

        if (notificationStatus) {

            notificationStatus.onchange =
                renderNotifications;

        }

        if (notificationCategory) {

            notificationCategory.onchange =
                renderNotifications;

        }

        // --------------------------------------
        // MARK ALL AS READ
        // --------------------------------------

        if (markAllButton) {

            markAllButton.onclick = () => run(async () => {

                if (unreadCount === 0) {

                    status(
                        "There are no unread notifications."
                    );

                    return;

                }

                markAllButton.disabled = true;

                try {

                    const result = await post(

                        "/api/communications/school-admin/notifications/read-all/",

                        {}

                    );

                    await loadNotifications();

                    const updatedCount =
                        Number.isFinite(Number(result.updated_count))
                            ? Number(result.updated_count)
                            : 0;

                    status(
                        `${updatedCount} notification(s) marked as read.`
                    );

                } finally {

                    updateSummary();

                }

            });

        }

        // Initial database load

        await loadNotifications();

    }

    // ==========================================
    // GUARDIAN REQUEST MANAGEMENT
    // ==========================================

    async function guardians() {

        const data = await get(
            "/api/guardians/admin/connection-requests/"
        );

        const rows = data.requests;

        text(
            "guardianRequestTotalCount",
            data.total_requests
        );

        text(
            "guardianRequestPendingCount",
            data.total_requests
        );

        text(
            "guardianRequestApprovedCount",
            "Not available"
        );

        text(
            "guardianRequestRejectedCount",
            "Not available"
        );

        setOptions(

            "guardianRequestGradeFilter",

            [
                ...new Set(
                    rows.map(item => item.grade_level)
                )
            ].map(value => ({
                id: value,
                name: value
            })),

            item => item.name,

            "all",

            "All grade levels"

        );

        function render() {

            const grade =
                $("guardianRequestGradeFilter").value;

            const filtered = rows.filter(item =>

                matches(
                    item,
                    $("guardianRequestSearch").value
                ) &&

                (
                    grade === "all" ||
                    item.grade_level === grade
                )

            );

            empty(

                "guardianRequestTableBody",

                "guardianRequestEmptyState",

                "guardianRequestResultCount",

                filtered,

                (table, item) => {

                    const actions = [

                        ...["APPROVE", "REJECT"].map(action =>

                            button(

                                action === "APPROVE"
                                    ? "Approve"
                                    : "Reject",

                                () => run(async () => {

                                    const info = await reasonDialog(

                                        action === "APPROVE"
                                            ? "Approve guardian request"
                                            : "Reject guardian request",

                                        `${item.guardian_name} → ${item.student_name}; exact placement #${item.section_enrollment_id}. ${item.referral_reason || ""}`,

                                        action === "APPROVE"

                                    );

                                    if (!info) return;

                                    status("Saving changes...");

                                    await post(

                                        `/api/guardians/admin/connection-requests/${item.id}/review/`,

                                        {
                                            decision: action,
                                            ...info
                                        }

                                    );

                                    await refresh();

                                    status(
                                        "Guardian request reviewed."
                                    );

                                })

                            )

                        )

                    ];

                    row(

                        table,

                        [

                            `${item.guardian_name} (${item.guardian_email}) — ${item.relationship}`,

                            item.student_name,

                            `${item.grade_level} — ${item.section} (placement ${item.section_enrollment_id})`,

                            `${date(item.created_at)} (request date)`,

                            `${item.status} — ${item.referral_reason || "No reason supplied"}`

                        ],

                        actions

                    );

                },

                data.total_requests

            );

        }

        for (const id of [

            "guardianRequestSearch",
            "guardianRequestGradeFilter"

        ]) {

            $(id).oninput = render;

            $(id).onchange = render;

        }

        render();

    }

    // ==========================================
    // REFRESH AUTHORIZED WORKSPACE
    // ==========================================

    async function refresh() {

        main.inert = true;

        main.hidden = true;

        status("Loading authorized records...");

        let pageWarning = null;

        try {

            const overview = await common();

            if (page === "dashboard.html") {

                await dashboard(overview);

            } else if (specs[page]) {

                await academicPage(specs[page]);

            } else if (page === "teachers.html") {

                await teachers();

            } else if (page === "teacher-invitations.html") {

                await invitations();

            } else if (page === "activity-history.html") {

                await history();

                // Notification failures must not prevent
                // Activity History from opening.

                try {

                    await notifications();

                } catch (error) {

                    pageWarning =
                        `Activity History loaded. Notifications unavailable: ${error.message}`;

                    const list = $("schoolNotificationList");

                    if (list) {

                        list.replaceChildren(
                            elem(
                                "p",
                                pageWarning,
                                "text-danger"
                            )
                        );

                    }

                    if ($("schoolNotificationEmpty")) {

                        $("schoolNotificationEmpty").hidden = true;

                    }

                }

            } else if (page === "guardian-requests.html") {

                await guardians();

            } else {

                throw new Error(
                    "This page has not been integrated."
                );

            }

            main.hidden = false;

            main.inert = false;

            main.setAttribute(
                "aria-busy",
                "false"
            );

            if (pageWarning) {

                status(pageWarning, true);

            } else {

                status(
                    "Live workspace — authorized backend records."
                );

            }

        } catch (error) {

            main.hidden = true;

            main.inert = true;

            throw error;

        }

    }

    // ==========================================
    // PAGE VISIBILITY AND SESSION REVALIDATION
    // ==========================================

    window.addEventListener("pageshow", event => {

        if (event.persisted) {
            location.reload();
        }

    });

    document.addEventListener(
        "visibilitychange",
        () => {

            if (
                document.visibilityState === "visible" &&
                schoolId !== null &&
                !pending
            ) {

                api.request("/api/auth/me/")

                    .then(me => {

                        if (me.active_school_id !== schoolId) {

                            showError(
                                new api.ApiError(
                                    409,
                                    "Workspace changed. Reload this page before continuing."
                                )
                            );

                        }

                    })

                    .catch(showError);

            }

        }
    );

    // ==========================================
    // INITIAL PAGE LOAD
    // ==========================================

    run(refresh);

});
