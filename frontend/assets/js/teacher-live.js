"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const api = window.GabayAPI;
    const $ = id => document.getElementById(id);

    const main = document.querySelector(".teacher-content");

    if (!api || !main) return;

    let schoolId = null;
    let pending = false;

    const make = (tag, value = null, cls = "") => {
        const el = document.createElement(tag);

        if (value !== null) {
            el.textContent = String(value);
        }

        if (cls) el.className = cls;

        return el;
    };

    const banner = make("div", null, "ga-live-toolbar");

    banner.setAttribute("role", "status");
    banner.setAttribute("aria-live", "polite");

    const message = make("span", "Loading authorized Teacher workspace...");

    const refreshButton = make("button", "Refresh", "btn-ga btn-ga-outline");
    refreshButton.type = "button";

    const signoutButton = make("button", "Sign out", "btn-ga btn-ga-outline");
    signoutButton.type = "button";

    banner.append(message, refreshButton, signoutButton);

    main.hidden = true;
    main.inert = true;
    main.setAttribute("aria-busy", "true");

    const initialStatus = $("teacherLiveStatus");
    if (initialStatus) initialStatus.replaceWith(banner);
    else main.parentNode.insertBefore(banner, main);

    function status(value, error = false) {
        message.textContent = value;
        message.classList.toggle("ga-error", error);
    }

    function get(path) {
        return api.request(path, { schoolId });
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

    function renderStatistics(stats) {

        const values = [
            stats.total_classes,
            stats.total_students,
            stats.ungraded_submissions,
            stats.total_activities
        ];

        document.querySelectorAll(".teacher-stat-number")
            .forEach((el, index) => {
                if (index < values.length) {
                    el.textContent = values[index] ?? 0;
                }
            });

    }

    function renderClasses(classes) {

        const list = document.querySelector(".teacher-offering-list");

        if (!list) return;

        list.replaceChildren();

        for (const item of classes) {

            const article = make("article", null, "teacher-offering-item");

            const subject = String(item.subject || "").toLowerCase();

            let icon = "bi-journal-bookmark-fill";
            let color = "blue";

            if (subject.includes("math")) {
                icon = "bi-calculator-fill";
            } else if (subject.includes("science")) {
                icon = "bi-flask-fill";
                color = "purple";
            } else if (subject.includes("english")) {
                icon = "bi-book-fill";
                color = "teal";
            }

            const iconBox = make("div", null, `teacher-subject-icon ${color}`);

            const iconElement = make("i");
            iconElement.className = `bi ${icon}`;

            iconBox.append(iconElement);

            const details = make("div", null, "teacher-offering-details");

            details.append(
                make("strong", item.subject),
                make("span", `${item.grade_level} · ${item.section}`),
                make("small", `${item.total_students} enrolled students`)
            );

            article.append(
                iconBox,
                details,
                make("span", "Assigned", "teacher-status active")
            );

            list.append(article);

        }

        if (!classes.length) {
            list.append(make("p", "No active subject offerings assigned."));
        }

    }

    function renderTasks(stats) {

        const list = document.querySelector(".teacher-task-list");

        if (!list) return;

        list.replaceChildren();

        const tasks = [];

        if (Number(stats.ungraded_submissions) > 0) {
            tasks.push({
                title: "Review Submissions",
                description: `${stats.ungraded_submissions} submissions awaiting review`,
                icon: "bi-file-earmark-text",
                color: "amber"
            });
        }

        if (Number(stats.upcoming_activities) > 0) {
            tasks.push({
                title: "Upcoming Activities",
                description: `${stats.upcoming_activities} scheduled activities`,
                icon: "bi-calendar-event",
                color: "blue"
            });
        }

        if (!tasks.length) {
            tasks.push({
                title: "No pending tasks",
                description: "You are all caught up.",
                icon: "bi-check-circle",
                color: "teal"
            });
        }

        for (const task of tasks) {

            const article = make("article", null, "teacher-task-item");

            const iconBox = make(
                "span",
                null,
                `teacher-task-icon ${task.color}`
            );

            const icon = make("i");
            icon.className = `bi ${task.icon}`;

            iconBox.append(icon);

            const details = make("div");

            details.append(
                make("strong", task.title),
                make("span", task.description)
            );

            article.append(
                iconBox,
                details,
                make("i", null, "bi bi-chevron-right")
            );

            list.append(article);

        }

        const count = document.querySelector(".teacher-panel-count");

        if (count) count.textContent = tasks.length;

    }

    function renderUpcoming(items) {

        const list = document.querySelector(".teacher-activity-list");

        if (!list) return;

        list.replaceChildren();

        for (const item of items) {

            const article = make("article", null, "teacher-activity-item");

            const due = item.due_at ? new Date(item.due_at) : null;

            const validDate = due && !Number.isNaN(due.getTime());

            const dateBox = make("div", null, "teacher-date-box");

            dateBox.append(
                make("strong", validDate ? due.getDate() : "--"),
                make(
                    "span",
                    validDate
                        ? due.toLocaleString("en-PH", { month: "short" }).toUpperCase()
                        : "TBD"
                )
            );

            const details = make("div");

            details.append(
                make("strong", item.title || "Learning activity"),
                make("span", formatDate(item.due_at)),
                make("small", "Upcoming activity")
            );

            article.append(dateBox, details);

            list.append(article);

        }

        if (!items.length) {
            list.append(
                make("p", "There are currently no upcoming activities.")
            );
        }

    }

    function renderAnnouncements(items) {

        const list = document.querySelector(".teacher-announcement-list");

        if (!list) return;

        list.replaceChildren();

        for (const item of items) {

            const article = make("article", null, "teacher-announcement");

            const iconBox = make(
                "span",
                null,
                "teacher-announcement-icon"
            );

            const icon = make("i");
            icon.className = "bi bi-megaphone-fill";

            iconBox.append(icon);

            const details = make("div");

            details.append(
                make("strong", item.title || "Announcement"),
                make("p", item.content || ""),
                make(
                    "small",
                    `${item.author || "School"} · ${formatDate(item.published_at)}`
                )
            );

            article.append(iconBox, details);

            list.append(article);

        }

        if (!items.length) {
            list.append(make("p", "No published announcements available."));
        }

    }

    function populateSchoolMenu(schools, activeSchool) {

        const menu = $("teacherSchoolSelectMenu");
        const currentName = $("teacherSchoolCurrentName");

        if (currentName) {
            currentName.textContent = activeSchool.name;
        }

        if (!menu) return;

        for (const node of menu.querySelectorAll("[data-school-id]")) {
            const owner = node.closest("button, a, [role='menuitem']") || node;
            owner.remove();
        }

        let container = menu.querySelector(".teacher-live-school-options");

        if (!container) {

            container = make("div", null, "teacher-live-school-options");

            const footer = menu.querySelector(
                ".teacher-school-select-footer, .school-select-menu-footer"
            );

            if (footer) {
                menu.insertBefore(container, footer);
            } else {
                menu.append(container);
            }

        }

        container.replaceChildren();

        const eligible = schools.filter(
            school => Array.isArray(school.roles) &&
                school.roles.includes("TEACHER")
        );

        for (const school of eligible) {

            const choice = make(
                "button",
                school.name + (
                    Number(school.id) === schoolId ? " (current)" : ""
                ),
                "teacher-school-option"
            );

            choice.type = "button";

            choice.setAttribute("role", "menuitemradio");

            choice.setAttribute(
                "aria-checked",
                String(Number(school.id) === schoolId)
            );

            choice.addEventListener("click", async () => {

                if (pending) return;

                choice.disabled = true;

                try {

                    const result = await api.request(
                        "/api/auth/select-school/",
                        {
                            method: "POST",
                            body: { school_id: school.id }
                        }
                    );

                    if (
                        Number(result.school_id) !== Number(school.id) ||
                        !result.roles.includes("TEACHER")
                    ) {
                        throw new Error("Teacher workspace authorization changed.");
                    }

                    location.reload();

                } catch (error) {

                    status(error.message, true);
                    choice.disabled = false;

                }

            });

            container.append(choice);

        }

        if (!eligible.length) {
            container.append(make("p", "No authorized Teacher workspaces."));
        }

    }

    function setupMenus() {

        const schoolButton = $("teacherSchoolSelectButton");
        const schoolMenu = $("teacherSchoolSelectMenu");

        const profileButton = $("teacherProfileButton");
        const profileMenu = $("teacherProfileMenu");

        function toggle(button, menu) {

            if (!button || !menu) return;

            button.addEventListener("click", () => {

                menu.hidden = !menu.hidden;

                button.setAttribute(
                    "aria-expanded",
                    String(!menu.hidden)
                );

            });

        }

        toggle(schoolButton, schoolMenu);
        toggle(profileButton, profileMenu);

        document.addEventListener("click", event => {

            if (
                schoolMenu &&
                !event.target.closest("#teacherSchoolSelectorWrapper")
            ) {
                schoolMenu.hidden = true;
                schoolButton?.setAttribute("aria-expanded", "false");
            }

            if (
                profileMenu &&
                !event.target.closest("#teacherProfileWrapper")
            ) {
                profileMenu.hidden = true;
                profileButton?.setAttribute("aria-expanded", "false");
            }

        });

    }

    function setupSearch() {

        const search = $("dashboardSearch");

        if (!search) return;

        search.addEventListener("input", () => {

            const query = search.value.trim().toLowerCase();

            const sections = [
                ...document.querySelectorAll(".teacher-content .sa-searchable")
            ];

            let visible = 0;

            for (const section of sections) {

                const matches = section.textContent.toLowerCase().includes(query);

                section.hidden = !matches;

                if (matches) visible++;

            }

            const empty = $("teacherSearchEmpty");

            if (empty) empty.hidden = visible !== 0;

        });

    }

    async function signout() {

        try {

            await api.logout();

            location.replace("/pages/auth/login.html");

        } catch (error) {

            status(error.message, true);

        }

    }

    signoutButton.addEventListener("click", signout);

    const profileSignout = document.querySelector(
        '#teacherProfileMenu [data-profile-action="signout"]'
    );

    profileSignout?.addEventListener("click", event => {
        event.preventDefault();
        signout();
    });

    async function load() {

        if (pending) return;

        pending = true;

        refreshButton.disabled = true;

        status("Loading live Teacher records...");

        try {

            const me = await api.request("/api/auth/me/");

            if (!Number.isInteger(me.active_school_id)) {
                throw new Error("Select an authorized school workspace first.");
            }

            schoolId = me.active_school_id;

            const [schoolData, dashboard] = await Promise.all([

                api.request("/api/auth/schools/"),

                get("/api/dashboard/teacher/")

            ]);

            const schools = Array.isArray(schoolData.schools)
                ? schoolData.schools
                : [];

            const activeSchool = schools.find(
                school =>
                    Number(school.id) === schoolId &&
                    Array.isArray(school.roles) &&
                    school.roles.includes("TEACHER")
            );

            if (!activeSchool) {
                throw new Error("Teacher workspace authorization could not be verified.");
            }

            if (
                dashboard.role !== "TEACHER" ||
                Number(dashboard.user.school_id) !== schoolId
            ) {
                throw new Error("Dashboard workspace does not match the authenticated school.");
            }

            populateSchoolMenu(schools, activeSchool);
            const displayName = dashboard.user.name;
            document.querySelectorAll("#teacherProfileButton > span:not(.avatar), #teacherProfileMenu .admin-profile-menu-header strong")
                .forEach(el => { el.textContent = displayName; });
            const profileMenu = $("teacherProfileMenu");
            const profileAction = profileMenu.querySelector('[data-profile-action="profile"]');
            profileAction.onclick = () => {
                const dialog = make("dialog");
                dialog.setAttribute("aria-label", "Teacher profile");
                dialog.append(make("h2", displayName), make("p", me.user.email), make("p", activeSchool.name));
                const close = make("button", "Close", "btn-ga btn-ga-outline");
                close.type = "button";
                close.onclick = () => dialog.close();
                dialog.append(close);
                document.body.append(dialog);
                dialog.addEventListener("close", () => dialog.remove(), {once:true});
                dialog.showModal();
            };
            profileMenu.querySelector('[data-profile-action="security"]').disabled = true;
            profileMenu.querySelector('[data-profile-action="accessibility"]').onclick = () => location.assign("easyaccess.html");


            const greeting = document.querySelector(".teacher-welcome h1");

            if (greeting) {
                greeting.textContent = `Good day, ${dashboard.user.name}!`;
            }

            const dateElement = $("teacherCurrentDate");

            if (dateElement) {
                dateElement.textContent = new Date().toLocaleDateString(
                    "en-PH",
                    {
                        weekday: "long",
                        year: "numeric",
                        month: "long",
                        day: "numeric"
                    }
                );
            }

            const year = $("teacherFooterYear");

            if (year) year.textContent = new Date().getFullYear();

            renderStatistics(dashboard.statistics);
            renderClasses(dashboard.classes || []);
            renderTasks(dashboard.statistics);
            renderUpcoming(dashboard.upcoming_deadlines || []);
            renderAnnouncements(dashboard.recent_announcements || []);

            const demoNotice = document.querySelector(".teacher-demo-notice");

            if (demoNotice) demoNotice.hidden = true;

            const footerNote = document.querySelector(".teacher-footer-note");

            if (footerNote) {
                footerNote.textContent =
                    "Live data from the authenticated GabayAral backend.";
            }


            setupSearch();

            main.hidden = false;
            main.inert = false;

            main.setAttribute("aria-busy", "false");

            status("Live Teacher Workspace — authorized backend records.");

        } catch (error) {

            main.hidden = true;
            main.inert = true;

            status(
                error.message || "Unable to load Teacher workspace.",
                true
            );

        } finally {

            pending = false;
            refreshButton.disabled = false;

        }

    }

    refreshButton.addEventListener("click", load);

    setupMenus();

    window.addEventListener("pageshow", event => {

        if (event.persisted) location.reload();

    });

    document.addEventListener("visibilitychange", () => {

        if (
            document.visibilityState !== "visible" ||
            schoolId === null ||
            pending
        ) {
            return;
        }

        api.request("/api/auth/me/")

            .then(me => {

                if (Number(me.active_school_id) !== schoolId) {

                    main.hidden = true;
                    main.inert = true;

                    status(
                        "Workspace changed. Reload to revalidate access.",
                        true
                    );

                }

            })

            .catch(error => {

                main.hidden = true;
                main.inert = true;

                status(error.message, true);

            });

    });

    load();

});