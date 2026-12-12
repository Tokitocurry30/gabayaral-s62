"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const api = window.GabayAPI;
    const $ = id => document.getElementById(id);

    const main = document.querySelector(".teacher-content");
    const liveStatus = $("teacherLiveStatus");

    if (!api || !main || !liveStatus) return;

    let schoolId = null;
    let loading = false;

    let offerings = [];
    let rosterCache = new Map();

    const make = (tag, value = null, cls = "") => {

        const node = document.createElement(tag);

        if (value !== null) {
            node.textContent = String(value);
        }

        if (cls) {
            node.className = cls;
        }

        return node;

    };

    // ==========================================
    // LIVE STATUS TOOLBAR
    // ==========================================

    const message = make(
        "span",
        "Loading authorized Teacher workspace..."
    );

    const controls = make(
        "div",
        null,
        "ga-live-actions"
    );

    const refreshButton = make(
        "button",
        "Refresh",
        "btn-ga btn-ga-outline"
    );

    refreshButton.type = "button";

    const signoutButton = make(
        "button",
        "Sign out",
        "btn-ga btn-ga-outline"
    );

    signoutButton.type = "button";

    controls.append(
        refreshButton,
        signoutButton
    );

    liveStatus.replaceChildren(
        message,
        controls
    );

    function status(value, error = false) {

        message.textContent = value;

        liveStatus.classList.toggle(
            "ga-error",
            error
        );

    }

    function setText(id, value) {

        const node = $(id);

        if (node) {
            node.textContent =
                value == null ? "Not available" : String(value);
        }

    }

    function get(path) {

        return api.request(
            path,
            { schoolId }
        );

    }

    function formatDate(value) {

        if (!value || Number.isNaN(Date.parse(value))) {
            return "Not available";
        }

        return new Date(value).toLocaleString("en-PH", {
            year: "numeric",
            month: "short",
            day: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        });

    }

    const lower = value =>
        String(value ?? "").toLocaleLowerCase();

    // ==========================================
    // SCHOOL SELECTOR
    // ==========================================

    function bindMenu(buttonId, menuId) {

        const button = $(buttonId);
        const menu = $(menuId);

        if (!button || !menu) return;

        button.addEventListener("click", event => {

            event.stopPropagation();

            menu.hidden = !menu.hidden;

            button.setAttribute(
                "aria-expanded",
                String(!menu.hidden)
            );

        });

        document.addEventListener("click", event => {

            if (
                !menu.contains(event.target) &&
                !button.contains(event.target)
            ) {

                menu.hidden = true;

                button.setAttribute(
                    "aria-expanded",
                    "false"
                );

            }

        });

    }

    bindMenu(
        "teacherSchoolSelectButton",
        "teacherSchoolSelectMenu"
    );

    bindMenu(
        "teacherProfileButton",
        "teacherProfileMenu"
    );

    function populateSchools(data, currentName) {

        const menu = $("teacherSchoolSelectMenu");
        const current = $("teacherSchoolCurrentName");

        if (current) {
            current.textContent = currentName;
        }

        if (!menu) return;

        menu.querySelectorAll("[data-school-id]").forEach(node => {
            node.remove();
        });

        const footer = menu.querySelector(
            ".school-select-menu-footer"
        );

        const schools = Array.isArray(data.schools)
            ? data.schools
            : [];

        for (const school of schools) {

            if (
                !Array.isArray(school.roles) ||
                !school.roles.includes("TEACHER")
            ) {
                continue;
            }

            const selected =
                Number(school.id) === schoolId;

            const button = make(
                "button",
                school.name + (selected ? " (current)" : ""),
                "school-select-option"
            );

            button.type = "button";

            button.dataset.schoolId = String(school.id);

            button.setAttribute(
                "role",
                "menuitemradio"
            );

            button.setAttribute(
                "aria-checked",
                String(selected)
            );

            button.addEventListener("click", async () => {

                if (selected) {
                    menu.hidden = true;
                    return;
                }

                button.disabled = true;

                try {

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
                        Number(result.school_id) !== Number(school.id) ||
                        !Array.isArray(result.roles) ||
                        !result.roles.includes("TEACHER")
                    ) {

                        throw new Error(
                            "Teacher workspace authorization failed."
                        );

                    }

                    location.reload();

                } catch (error) {

                    button.disabled = false;

                    status(error.message, true);

                }

            });

            menu.insertBefore(
                button,
                footer || null
            );

        }

    }

    // ==========================================
    // STATISTICS
    // ==========================================

    function renderStatistics(stats) {

        const gradeLevels = new Set(
            offerings
                .map(item => item.grade_level)
                .filter(Boolean)
        );

        setText(
            "totalOfferingsCount",
            offerings.length
        );

        setText(
            "activeOfferingsCount",
            offerings.length
        );

        setText(
            "gradeLevelsCount",
            gradeLevels.size
        );

        setText(
            "offeringStudentsCount",
            stats.total_students ?? 0
        );

    }

    // ==========================================
    // STATUS FILTER
    // ==========================================

    function configureStatusFilter() {

        const select = $("offeringStatusFilter");

        if (!select) return;

        select.replaceChildren();

        for (const [value, label] of [
            ["all", "All Statuses"],
            ["assigned", "Assigned"]
        ]) {

            const option = make("option", label);

            option.value = value;

            select.append(option);

        }

        select.value = "all";

    }

    // ==========================================
    // OFFERINGS TABLE
    // ==========================================

    function renderOfferings() {

        const table = $("teacherOfferingsTableBody");

        if (!table) return;

        const search = lower(
            $("offeringTableSearch")?.value ||
            $("offeringSearch")?.value ||
            ""
        );

        const selectedStatus =
            $("offeringStatusFilter")?.value || "all";

        const filtered = offerings.filter(item => {

            const searchable = [
                item.subject,
                item.subject_code,
                item.grade_level,
                item.section
            ].join(" ");

            const searchMatch =
                lower(searchable).includes(search);

            const statusMatch =
                selectedStatus === "all" ||
                selectedStatus === "assigned";

            return searchMatch && statusMatch;

        });

        table.replaceChildren();

        for (const item of filtered) {

            const tr = make("tr");

            tr.append(
                make(
                    "td",
                    item.subject_code
                        ? `${item.subject} (${item.subject_code})`
                        : item.subject
                ),

                make("td", item.grade_level),

                make("td", item.section),

                make("td", item.total_students ?? 0)
            );

            const statusCell = make("td");

            statusCell.append(
                make(
                    "span",
                    "Assigned",
                    "teacher-status active"
                )
            );

            const actionCell = make("td");

            const action = make(
                "button",
                "View Students",
                "teacher-modal-close"
            );

            action.type = "button";

            action.addEventListener("click", () => {
                openDetails(item);
            });

            actionCell.append(action);

            tr.append(
                statusCell,
                actionCell
            );

            table.append(tr);

        }

        const empty = $("teacherOfferingsEmpty");

        if (empty) {
            empty.hidden = filtered.length !== 0;
        }

        setText(
            "offeringRecordCount",
            `${filtered.length} record(s) displayed`
        );

    }

    // ==========================================
    // OFFERING DETAILS AND STUDENT ROSTER
    // ==========================================

    const modal = $("teacherOfferingDetailsModal");

    let backdrop = null;

    function closeDetails() {

        if (!modal) return;

        modal.classList.remove("show");

        modal.style.display = "none";

        modal.setAttribute(
            "aria-hidden",
            "true"
        );

        modal.removeAttribute("aria-modal");

        document.body.classList.remove("modal-open");

        if (backdrop) {

            backdrop.remove();

            backdrop = null;

        }

    }

    function renderRoster(data) {

        const body = $("teacherOfferingDetailsBody");

        if (!body) return;

        body.replaceChildren();

        const students = Array.isArray(data.students)
            ? data.students
            : [];

        body.append(
            make(
                "p",
                `${data.total_students ?? students.length} student(s) enrolled.`,
                "text-secondary"
            )
        );

        if (!students.length) {

            body.append(
                make(
                    "p",
                    "No active students are enrolled in this offering."
                )
            );

            return;

        }

        const table = make(
            "table",
            null,
            "table table-striped table-sm align-middle"
        );

        const thead = make("thead");
        const header = make("tr");

        header.append(
            make("th", "Student"),
            make("th", "Email")
        );

        thead.append(header);

        const tbody = make("tbody");

        for (const student of students) {

            const tr = make("tr");

            tr.append(
                make(
                    "td",
                    student.student_name || "Student"
                ),

                make(
                    "td",
                    student.email || "Not available"
                )
            );

            tbody.append(tr);

        }

        table.append(thead, tbody);

        body.append(table);

    }

    async function openDetails(item) {

        const title = $("teacherOfferingDetailsTitle");
        const body = $("teacherOfferingDetailsBody");

        if (!modal || !body) {

            status(
                "Offering details modal is unavailable.",
                true
            );

            return;

        }

        closeDetails();

        if (title) {

            title.textContent =
                `${item.subject} - ${item.grade_level} ${item.section}`;

        }

        body.replaceChildren(
            make("p", "Loading authorized student roster...")
        );

        modal.style.display = "block";

        modal.classList.add("show");

        modal.setAttribute(
            "aria-hidden",
            "false"
        );

        modal.setAttribute(
            "aria-modal",
            "true"
        );

        document.body.classList.add("modal-open");

        backdrop = make(
            "div",
            null,
            "modal-backdrop fade show"
        );

        document.body.append(backdrop);

        backdrop.addEventListener(
            "click",
            closeDetails
        );

        try {

            const key = String(item.subject_offering_id);

            let data = rosterCache.get(key);

            if (!data) {

                data = await get(
                    `/api/academics/teacher/classes/${encodeURIComponent(key)}/students/`
                );

                rosterCache.set(key, data);

            }

            renderRoster(data);

        } catch (error) {

            body.replaceChildren(
                make("p", error.message, "text-danger")
            );

        }

        modal.querySelector(".btn-close")?.focus();

    }

    if (modal) {

        modal.querySelectorAll(
            '[data-bs-dismiss="modal"], .btn-close'
        ).forEach(button => {

            button.addEventListener(
                "click",
                closeDetails
            );

        });

        modal.addEventListener("click", event => {

            if (event.target === modal) {
                closeDetails();
            }

        });

    }

    document.addEventListener("keydown", event => {

        if (event.key === "Escape") {
            closeDetails();
        }

    });

    // ==========================================
    // SEARCH AND FILTERS
    // ==========================================

    const topSearch = $("offeringSearch");
    const tableSearch = $("offeringTableSearch");

    if (topSearch) {

        topSearch.addEventListener("input", () => {

            if (tableSearch) {
                tableSearch.value = topSearch.value;
            }

            renderOfferings();

        });

    }

    if (tableSearch) {

        tableSearch.addEventListener("input", () => {

            if (topSearch) {
                topSearch.value = tableSearch.value;
            }

            renderOfferings();

        });

    }

    $("offeringStatusFilter")?.addEventListener(
        "change",
        renderOfferings
    );

    $("clearOfferingFilters")?.addEventListener("click", () => {

        if (topSearch) {
            topSearch.value = "";
        }

        if (tableSearch) {
            tableSearch.value = "";
        }

        if ($("offeringStatusFilter")) {
            $("offeringStatusFilter").value = "all";
        }

        renderOfferings();

    });

    // ==========================================
    // SIGN OUT
    // ==========================================

    async function signout() {

        signoutButton.disabled = true;

        try {

            await api.logout();

            location.replace("/pages/auth/login.html");

        } catch (error) {

            signoutButton.disabled = false;

            status(error.message, true);

        }

    }

    signoutButton.addEventListener(
        "click",
        signout
    );

    document.querySelectorAll(
        '[data-profile-action="signout"]'
    ).forEach(button => {

        button.addEventListener(
            "click",
            signout
        );

    });

    refreshButton.addEventListener(
        "click",
        load
    );

    // ==========================================
    // LOAD LIVE AUTHORIZED DATABASE DATA
    // ==========================================

    async function load() {

        if (loading) return;

        loading = true;

        main.hidden = true;

        main.inert = true;

        main.setAttribute(
            "aria-busy",
            "true"
        );

        status(
            "Loading authorized Teacher records..."
        );

        try {

            const me = await api.request(
                "/api/auth/me/"
            );

            if (!Number.isInteger(me.active_school_id)) {

                throw new Error(
                    "Select an authorized Teacher workspace first."
                );

            }

            schoolId = me.active_school_id;

            const [
                dashboard,
                classData,
                schoolData
            ] = await Promise.all([

                get("/api/dashboard/teacher/"),

                get("/api/academics/teacher/my-classes/"),

                api.request("/api/auth/schools/")

            ]);

            if (
                dashboard.role !== "TEACHER" ||
                Number(dashboard.user.school_id) !== schoolId
            ) {

                throw new Error(
                    "Teacher workspace authorization could not be verified."
                );

            }

            if (!Array.isArray(classData.classes)) {

                throw new Error(
                    "Unexpected Teacher offerings response."
                );

            }

            const studentCounts = new Map(
                (dashboard.classes || []).map(item => [
                    Number(item.subject_offering_id),
                    Number(item.total_students || 0)
                ])
            );

            offerings = classData.classes.map(item => ({

                ...item,

                total_students:
                    studentCounts.get(
                        Number(item.subject_offering_id)
                    ) ?? 0

            }));

            rosterCache.clear();

            populateSchools(
                schoolData,
                dashboard.user.school_name
            );

            document.querySelectorAll(
                "#teacherProfileButton > span:not(.avatar), #teacherProfileMenu .admin-profile-menu-header strong"
            ).forEach(node => {

                node.textContent = dashboard.user.name;

            });

            setText(
                "teacherFooterYear",
                new Date().getFullYear()
            );

            configureStatusFilter();

            renderStatistics(
                dashboard.statistics || {}
            );

            renderOfferings();

            main.hidden = false;

            main.inert = false;

            main.setAttribute(
                "aria-busy",
                "false"
            );

            status(
                "Live Teacher workspace - authorized PostgreSQL records."
            );

        } catch (error) {

            main.hidden = true;

            main.inert = true;

            main.setAttribute(
                "aria-busy",
                "false"
            );

            status(
                error.message || "Unable to load Teacher workspace.",
                true
            );

            if (error.status === 401) {

                location.replace(
                    "/pages/auth/login.html"
                );

            }

        } finally {

            loading = false;

        }

    }

    // ==========================================
    // SESSION REVALIDATION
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
                document.visibilityState !== "visible" ||
                schoolId === null ||
                loading
            ) {
                return;
            }

            api.request("/api/auth/me/")

                .then(me => {

                    if (
                        Number(me.active_school_id) !== schoolId
                    ) {

                        location.reload();

                    }

                })

                .catch(error => {

                    if (error.status === 401) {

                        location.replace(
                            "/pages/auth/login.html"
                        );

                    } else {

                        status(error.message, true);

                    }

                });

        }
    );

    load();

});