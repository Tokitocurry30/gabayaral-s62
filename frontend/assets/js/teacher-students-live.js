"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const api = window.GabayAPI;
    const $ = id => document.getElementById(id);

    const main = document.querySelector(".teacher-content");
    const liveStatus = $("teacherLiveStatus");

    if (!api || !main || !liveStatus) return;

    let schoolId = null;
    let busy = false;

    let allRows = [];
    let modalBackdrop = null;
    let activeTrigger = null;

    // ==========================================
    // UTILITIES
    // ==========================================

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

    const lower = value =>
        String(value ?? "").toLocaleLowerCase();

    const get = path =>
        api.request(path, { schoolId });

    const setText = (id, value) => {

        const node = $(id);

        if (node) {
            node.textContent =
                value == null ? "Not available" : String(value);
        }

    };

    // ==========================================
    // LIVE STATUS TOOLBAR
    // ==========================================

    const message = make(
        "span",
        "Loading authorized student records..."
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

    controls.append(refreshButton, signoutButton);

    liveStatus.replaceChildren(message, controls);

    function status(value, error = false) {

        message.textContent = value;

        liveStatus.classList.toggle(
            "ga-error",
            error
        );

    }

    function setLoading(value) {

        main.hidden = value;
        main.inert = value;

        main.setAttribute(
            "aria-busy",
            String(value)
        );

    }

    // ==========================================
    // AUTHENTICATION AND SCHOOL WORKSPACE
    // ==========================================

    function closeMenus() {

        const pairs = [
            ["teacherSchoolSelectButton", "teacherSchoolSelectMenu"],
            ["teacherProfileButton", "teacherProfileMenu"]
        ];

        for (const [buttonId, menuId] of pairs) {

            const button = $(buttonId);
            const menu = $(menuId);

            if (menu) menu.hidden = true;

            if (button) {
                button.setAttribute("aria-expanded", "false");
            }

        }

    }

    function toggleMenu(buttonId, menuId) {

        const button = $(buttonId);
        const menu = $(menuId);

        if (!button || !menu) return;

        button.addEventListener("click", event => {

            event.stopPropagation();

            const opening = menu.hidden;

            closeMenus();

            menu.hidden = !opening;

            button.setAttribute(
                "aria-expanded",
                String(opening)
            );

        });

    }

    toggleMenu(
        "teacherSchoolSelectButton",
        "teacherSchoolSelectMenu"
    );

    toggleMenu(
        "teacherProfileButton",
        "teacherProfileMenu"
    );

    document.addEventListener("click", event => {

        const schoolWrapper = $("teacherSchoolSelectorWrapper");
        const profileWrapper = $("teacherProfileWrapper");

        if (
            !schoolWrapper?.contains(event.target) &&
            !profileWrapper?.contains(event.target)
        ) {
            closeMenus();
        }

    });

    async function switchSchool(school) {

        if (busy) return;

        busy = true;

        try {

            status("Switching school workspace...");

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
                    "Teacher authorization for this school is unavailable."
                );
            }

            location.reload();

        } catch (error) {

            status(error.message, true);

            busy = false;

        }

    }

    function populateSchoolMenu(data) {

        const menu = $("teacherSchoolSelectMenu");

        if (!menu) return;

        menu.querySelectorAll("[data-school-id]").forEach(
            item => item.remove()
        );

        const schools = Array.isArray(data.schools)
            ? data.schools
            : [];

        const authorized = schools.filter(
            school =>
                Array.isArray(school.roles) &&
                school.roles.includes("TEACHER")
        );

        const footer = menu.querySelector(
            ".school-select-menu-footer"
        );

        for (const school of authorized) {

            const button = make(
                "button",
                school.name +
                    (
                        Number(school.id) === schoolId
                            ? " (current)"
                            : ""
                    ),
                "school-select-option"
            );

            button.type = "button";

            button.dataset.schoolId = String(school.id);

            button.setAttribute("role", "menuitemradio");

            button.setAttribute(
                "aria-checked",
                String(Number(school.id) === schoolId)
            );

            button.addEventListener(
                "click",
                () => switchSchool(school)
            );

            if (footer) {
                menu.insertBefore(button, footer);
            } else {
                menu.append(button);
            }

        }

    }

    async function signout() {

        if (busy) return;

        busy = true;

        try {

            await api.logout();

            location.replace("/pages/auth/login.html");

        } catch (error) {

            status(
                error.message || "Sign out failed.",
                true
            );

            busy = false;

        }

    }

    signoutButton.addEventListener("click", signout);

    $("teacherProfileMenu")
        ?.querySelector('[data-profile-action="signout"]')
        ?.addEventListener("click", signout);

    // ==========================================
    // FILTER OPTIONS
    // ==========================================

    function fillOptions(id, values, label) {

        const select = $(id);

        if (!select) return;

        const previous = select.value;

        const first = make("option", label);

        first.value = "all";

        select.replaceChildren(first);

        for (const item of values) {

            const option = make(
                "option",
                item.label
            );

            option.value = item.value;

            select.append(option);

        }

        if (
            [...select.options].some(
                option => option.value === previous
            )
        ) {
            select.value = previous;
        } else {
            select.value = "all";
        }

    }

    function sectionKey(record) {

        return (
            encodeURIComponent(record.grade_level) +
            "|" +
            encodeURIComponent(record.section)
        );

    }

    function populateFilters() {

        const grades = [
            ...new Set(
                allRows.map(item => item.grade_level)
            )
        ].sort();

        fillOptions(
            "teacherStudentGradeFilter",
            grades.map(value => ({
                value,
                label: value
            })),
            "All Grade Levels"
        );

        const sections = new Map();

        for (const item of allRows) {

            const key = sectionKey(item);

            sections.set(key, {
                value: key,
                label: `${item.grade_level} — ${item.section}`
            });

        }

        fillOptions(
            "teacherStudentSectionFilter",
            [...sections.values()].sort(
                (a, b) => a.label.localeCompare(b.label)
            ),
            "All Sections"
        );

        const statusFilter = $("teacherStudentStatusFilter");

        if (statusFilter) {

            const inactive = [...statusFilter.options].find(
                option => option.value === "inactive"
            );

            if (inactive) {

                inactive.disabled = true;

                inactive.textContent =
                    "Inactive (not available from current API)";

                inactive.title =
                    "The current teacher roster endpoint only returns active enrollments.";

            }

            if (statusFilter.value === "inactive") {
                statusFilter.value = "all";
            }

        }

    }

    // ==========================================
    // SUMMARY STATISTICS
    // ==========================================

    function renderStatistics() {

        const uniqueStudents = new Set(
            allRows.map(item => item.student_id)
        );

        const enrollmentIds = new Set(
            allRows.flatMap(item => item.enrollmentIds)
        );

        const grades = new Set(
            allRows.map(item => item.grade_level)
        );

        const sections = new Set(
            allRows.map(sectionKey)
        );

        setText(
            "teacherStudentTotal",
            uniqueStudents.size
        );

        setText(
            "teacherStudentActive",
            enrollmentIds.size
        );

        setText(
            "teacherStudentGrades",
            grades.size
        );

        setText(
            "teacherStudentSections",
            sections.size
        );

        const labels = [
            ["teacherStudentTotal", "Students", "Unique authorized students"],
            ["teacherStudentActive", "Active Enrollments", "Active subject enrollments"],
            ["teacherStudentGrades", "Grade Levels", "Grade levels represented"],
            ["teacherStudentSections", "Sections", "Sections represented"]
        ];

        for (const [id, title, caption] of labels) {

            const card = $(id)?.closest(".teacher-stat-card");

            if (!card) continue;

            const label = card.querySelector(".teacher-stat-label");
            const description = card.querySelector(".teacher-stat-caption");

            if (label) label.textContent = title;
            if (description) description.textContent = caption;

        }

    }

    // ==========================================
    // STUDENT DIRECTORY AGGREGATION
    // ==========================================

    function aggregateStudents(results) {

        const grouped = new Map();

        for (const result of results) {

            const offering = result.offering;
            const roster = result.roster;

            for (const student of roster.students) {

                const studentId = String(student.student_id);

                const grade = offering.grade_level || "Not available";
                const section = offering.section || roster.section || "Not available";

                const key = [
                    studentId,
                    grade,
                    section
                ].join("\u001f");

                if (!grouped.has(key)) {

                    grouped.set(key, {

                        student_id: studentId,

                        student_name:
                            student.student_name || "Student",

                        email: student.email || "",

                        grade_level: grade,

                        section,

                        offerings: [],

                        enrollmentIds: new Set()

                    });

                }

                const record = grouped.get(key);

                const offeringId = String(
                    offering.subject_offering_id
                );

                if (
                    !record.offerings.some(
                        item =>
                            String(item.subject_offering_id) === offeringId
                    )
                ) {

                    record.offerings.push({

                        subject_offering_id:
                            offering.subject_offering_id,

                        subject: offering.subject,

                        subject_code: offering.subject_code || "",

                        grade_level: grade,

                        section,

                        enrollment_id: student.enrollment_id

                    });

                }

                if (student.enrollment_id != null) {

                    record.enrollmentIds.add(
                        String(student.enrollment_id)
                    );

                }

            }

        }

        return [...grouped.values()].map(record => ({

            ...record,

            enrollmentIds: [...record.enrollmentIds]

        }));

    }

    // ==========================================
    // STUDENT DETAILS MODAL
    // ==========================================

    const detailsModal = $("teacherStudentDetailsModal");
    const detailsBody = $("teacherStudentDetailsBody");

    function closeDetails() {

        if (!detailsModal) return;

        detailsModal.classList.remove("show");

        detailsModal.style.display = "none";

        detailsModal.setAttribute("aria-hidden", "true");

        detailsModal.removeAttribute("aria-modal");

        document.body.classList.remove("modal-open");

        if (modalBackdrop) {
            modalBackdrop.remove();
            modalBackdrop = null;
        }

        activeTrigger?.focus();

        activeTrigger = null;

    }

    function addDetail(label, value) {

        const group = make(
            "div",
            null,
            "mb-3"
        );

        group.append(
            make("strong", label),
            make(
                "p",
                value || "Not available",
                "mb-0"
            )
        );

        detailsBody.append(group);

    }

    function showDetails(record, trigger) {

        if (!detailsModal || !detailsBody) return;

        activeTrigger = trigger;

        setText(
            "teacherStudentDetailsTitle",
            record.student_name
        );

        detailsBody.replaceChildren();

        addDetail("Student ID", record.student_id);

        addDetail("Student Name", record.student_name);

        addDetail("Email Address", record.email);

        addDetail(
            "Official Section",
            `${record.grade_level} — ${record.section}`
        );

        addDetail(
            "Enrollment Status",
            "Active"
        );

        const heading = make(
            "h6",
            "Assigned Subject Offerings",
            "mt-3 mb-2"
        );

        detailsBody.append(heading);

        const list = make(
            "ul",
            null,
            "list-group list-group-flush"
        );

        for (const offering of record.offerings) {

            const item = make(
                "li",
                null,
                "list-group-item"
            );

            item.append(
                make("strong", offering.subject),
                make(
                    "span",
                    `${offering.grade_level} — ${offering.section}`,
                    "d-block small text-secondary"
                ),
                make(
                    "small",
                    offering.subject_code
                        ? `Code: ${offering.subject_code}`
                        : "Subject offering",
                    "text-secondary"
                )
            );

            list.append(item);

        }

        detailsBody.append(list);

        detailsModal.hidden = false;

        detailsModal.style.display = "block";

        detailsModal.classList.add("show");

        detailsModal.setAttribute("aria-hidden", "false");

        detailsModal.setAttribute("aria-modal", "true");

        document.body.classList.add("modal-open");

        modalBackdrop = make(
            "div",
            null,
            "modal-backdrop fade show"
        );

        modalBackdrop.addEventListener(
            "click",
            closeDetails
        );

        document.body.append(modalBackdrop);

        detailsModal.querySelector(
            '[data-bs-dismiss="modal"], .teacher-modal-close'
        )?.focus();

    }

    if (detailsModal) {

        detailsModal.querySelectorAll(
            '[data-bs-dismiss="modal"], .teacher-modal-close'
        ).forEach(button => {

            button.addEventListener(
                "click",
                closeDetails
            );

        });

    }

    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape" &&
            detailsModal?.classList.contains("show")
        ) {
            closeDetails();
        }

    });

    // ==========================================
    // STUDENT DIRECTORY RENDERING
    // ==========================================

    function renderDirectory() {

        const table = $("teacherStudentTableBody");

        if (!table) return;

        const query = lower(
            $("teacherStudentSearch")?.value ||
            $("teacherStudentTopSearch")?.value ||
            ""
        );

        const selectedGrade =
            $("teacherStudentGradeFilter")?.value || "all";

        const selectedSection =
            $("teacherStudentSectionFilter")?.value || "all";

        const selectedStatus =
            $("teacherStudentStatusFilter")?.value || "all";

        const filtered = allRows.filter(record => {

            const searchFields = [

                record.student_name,

                record.student_id,

                record.email,

                record.grade_level,

                record.section,

                ...record.offerings.map(
                    offering =>
                        `${offering.subject} ${offering.subject_code}`
                )

            ];

            const searchMatch =
                !query ||
                searchFields.some(
                    value => lower(value).includes(query)
                );

            const gradeMatch =
                selectedGrade === "all" ||
                record.grade_level === selectedGrade;

            const sectionMatch =
                selectedSection === "all" ||
                sectionKey(record) === selectedSection;

            const statusMatch =
                selectedStatus === "all" ||
                selectedStatus === "active";

            return (
                searchMatch &&
                gradeMatch &&
                sectionMatch &&
                statusMatch
            );

        });

        table.replaceChildren();

        for (const record of filtered) {

            const tr = make("tr");

            const nameCell = make("td");

            nameCell.append(
                make("strong", record.student_name)
            );

            if (record.email) {

                nameCell.append(
                    make(
                        "small",
                        record.email,
                        "d-block text-secondary"
                    )
                );

            }

            const offeringNames = record.offerings.map(
                item => item.subject
            );

            const uniqueOfferingNames = [
                ...new Set(offeringNames)
            ];

            const offeringCell = make(
                "td",
                uniqueOfferingNames.join(", ")
            );

            const actionCell = make("td");

            const detailsButton = make(
                "button",
                "View Details",
                "btn-ga btn-ga-outline"
            );

            detailsButton.type = "button";

            detailsButton.addEventListener(
                "click",
                () => showDetails(record, detailsButton)
            );

            actionCell.append(detailsButton);

            tr.append(

                nameCell,

                make("td", record.student_id),

                make(
                    "td",
                    `${record.grade_level} — ${record.section}`
                ),

                offeringCell,

                make(
                    "td",
                    "Active",
                    "text-success"
                ),

                actionCell

            );

            table.append(tr);

        }

        const empty = $("teacherStudentEmpty");

        if (empty) {
            empty.hidden = filtered.length !== 0;
        }

        setText(
            "teacherStudentRecordCount",
            `${filtered.length} displayed / ${allRows.length} records`
        );

    }

    // ==========================================
    // SEARCH AND FILTER EVENTS
    // ==========================================

    const searchIds = [
        "teacherStudentSearch",
        "teacherStudentTopSearch"
    ];

    for (const id of searchIds) {

        const input = $(id);

        if (!input) continue;

        input.addEventListener("input", () => {

            for (const otherId of searchIds) {

                if (otherId !== id && $(otherId)) {
                    $(otherId).value = input.value;
                }

            }

            renderDirectory();

        });

    }

    for (const id of [

        "teacherStudentGradeFilter",

        "teacherStudentSectionFilter",

        "teacherStudentStatusFilter"

    ]) {

        $(id)?.addEventListener(
            "change",
            renderDirectory
        );

    }

    $("teacherStudentClearFilters")?.addEventListener(
        "click",
        () => {

            for (const id of searchIds) {
                if ($(id)) $(id).value = "";
            }

            for (const id of [
                "teacherStudentGradeFilter",
                "teacherStudentSectionFilter",
                "teacherStudentStatusFilter"
            ]) {

                if ($(id)) $(id).value = "all";

            }

            renderDirectory();

        }
    );

    // ==========================================
    // LOAD AUTHORIZED STUDENT RECORDS
    // ==========================================

    async function refresh() {

        if (busy) return;

        busy = true;

        refreshButton.disabled = true;

        setLoading(true);

        status("Verifying Teacher authorization...");

        try {

            const me = await api.request(
                "/api/auth/me/"
            );

            if (!Number.isInteger(me.active_school_id)) {

                throw new Error(
                    "Select an authorized Teacher school workspace first."
                );

            }

            schoolId = me.active_school_id;

            status("Loading authorized Teacher records...");

            const [
                dashboard,
                schoolsData,
                classData
            ] = await Promise.all([

                get("/api/dashboard/teacher/"),

                api.request("/api/auth/schools/"),

                get("/api/academics/teacher/my-classes/")

            ]);

            if (
                dashboard.role !== "TEACHER" ||
                Number(dashboard.user.school_id) !== schoolId
            ) {

                throw new Error(
                    "The active workspace does not match the authenticated Teacher account."
                );

            }

            if (
                Number(classData.teacher.id) !==
                Number(dashboard.user.id)
            ) {

                throw new Error(
                    "Teacher identity verification failed."
                );

            }

            setText(
                "teacherSchoolCurrentName",
                dashboard.user.school_name
            );

            setText(
                "teacherFooterYear",
                new Date().getFullYear()
            );

            populateSchoolMenu(schoolsData);

            const profileButton = $("teacherProfileButton");

            if (profileButton) {

                profileButton.setAttribute(
                    "aria-label",
                    `${dashboard.user.name} account menu`
                );

                const name = profileButton.querySelector(
                    "span:not(.avatar)"
                );

                if (name) {
                    name.textContent = dashboard.user.name;
                }

            }

            const profileName = $("teacherProfileMenu")
                ?.querySelector(".admin-profile-menu-header strong");

            if (profileName) {
                profileName.textContent = dashboard.user.name;
            }

            const classes = Array.isArray(classData.classes)
                ? classData.classes
                : [];

            status(
                `Loading student rosters from ${classes.length} assigned offering(s)...`
            );

            const results = await Promise.all(

                classes.map(async offering => {

                    const roster = await get(

                        `/api/academics/teacher/classes/${encodeURIComponent(offering.subject_offering_id)}/students/`

                    );

                    if (
                        Number(roster.subject_offering_id) !==
                        Number(offering.subject_offering_id)
                    ) {

                        throw new Error(
                            "A subject offering returned an unexpected roster."
                        );

                    }

                    if (!Array.isArray(roster.students)) {

                        throw new Error(
                            "The backend returned an invalid student roster."
                        );

                    }

                    return {
                        offering,
                        roster
                    };

                })

            );

            allRows = aggregateStudents(results);

            populateFilters();

            renderStatistics();

            renderDirectory();

            // Never present the original demonstration notice as live information.

            document.querySelector(
                ".teacher-demo-notice"
            )?.remove();

            const footerNote = document.querySelector(
                ".teacher-footer-note"
            );

            if (footerNote) {

                footerNote.textContent =
                    "Live student records are retrieved from your authorized teaching assignments. Only active enrollments are currently included.";

            }

            setLoading(false);

            status(
                `Live Teacher workspace — ${allRows.length} authorized student record(s).`
            );

        } catch (error) {

            setLoading(true);

            status(
                error.message || "Unable to load authorized student records.",
                true
            );

        } finally {

            busy = false;

            refreshButton.disabled = false;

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
                busy
            ) {
                return;
            }

            api.request("/api/auth/me/")

                .then(me => {

                    if (
                        Number(me.active_school_id) !== schoolId
                    ) {

                        setLoading(true);

                        status(
                            "School workspace changed. Reload and revalidate your session.",
                            true
                        );

                    }

                })

                .catch(error => {

                    setLoading(true);

                    status(
                        error.message || "Session verification failed.",
                        true
                    );

                });

        }
    );

    refreshButton.addEventListener("click", refresh);

    // INITIAL LOAD

    refresh();

});
