"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const api = window.GabayAPI;
    const $ = id => document.getElementById(id);

    const main = document.querySelector(".teacher-content");
    const liveStatus = $("teacherLiveStatus");

    if (!main || !liveStatus) return;

    if (!api) {
        liveStatus.textContent =
            "Shared authentication client unavailable.";
        liveStatus.classList.add("ga-error");
        return;
    }

    let schoolId = null;
    let loading = false;
    let saving = false;

    let activities = [];
    let offerings = [];

    let activeModal = null;
    let modalOpener = null;
    let detailsRequestNumber = 0;
    let modalBackdrop = null;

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
        "Loading authorized Teacher Activities..."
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

    main.hidden = true;
    main.inert = true;
    main.setAttribute("aria-busy", "true");

    function status(value, error = false) {

        message.textContent = value;

        liveStatus.classList.toggle(
            "ga-error",
            error
        );

    }

    function setMainVisible(visible) {

        main.hidden = !visible;
        main.inert = !visible;

        main.setAttribute(
            "aria-busy",
            String(!visible)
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

    // ==========================================
    // DATE AND ACTIVITY HELPERS
    // ==========================================

    function formatDate(value) {

        if (!value || Number.isNaN(Date.parse(value))) {
            return "Not available";
        }

        return new Date(value).toLocaleString(
            "en-PH",
            {
                year: "numeric",
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit"
            }
        );

    }

    function categoryLabel(value) {

        const labels = {
            ASSIGNMENT: "Assignment",
            WRITTEN_ACTIVITY: "Written Activity",
            PROJECT: "Project",
            PERFORMANCE_TASK: "Performance Task",
            OTHER: "Other"
        };

        return labels[value] || "Other";

    }

    function activityState(item) {

        const publication = String(
            item.publication_status || ""
        ).toUpperCase();

        if (
            publication === "DRAFT" ||
            publication === "UNPUBLISHED"
        ) {
            return "draft";
        }

        const due = Date.parse(item.due_at || "");

        if (
            Number.isFinite(due) &&
            due <= Date.now()
        ) {
            return "closed";
        }

        return "published";

    }

    function draftHasExpired(item) {
        return Date.parse(item.due_at) <= Date.now();
    }

    function stateLabel(value) {

        const labels = {
            draft: "Draft",
            published: "Published",
            closed: "Closed"
        };

        return labels[value] || "Unknown";

    }

    function offeringLabel(id) {

        const item = offerings.find(
            offering =>
                Number(offering.subject_offering_id) === Number(id)
        );

        if (!item) {
            return "Unknown offering";
        }

        return [
            item.subject,
            item.grade_level,
            item.section
        ].filter(Boolean).join(" - ");

    }

    // ==========================================
    // MODAL HANDLING
    // Bootstrap JavaScript is intentionally not
    // loaded by the guarded Teacher response.
    // ==========================================

    function closeModal(modal) {

        if (!modal) return;

        if (activeModal && activeModal !== modal) {
            return;
        }

        modal.style.display = "none";
        modal.classList.remove("show");

        modal.setAttribute("aria-hidden", "true");
        modal.removeAttribute("aria-modal");

        document.body.classList.remove("modal-open");

        if (modalBackdrop) {
            modalBackdrop.remove();
            modalBackdrop = null;
        }

        activeModal = null;
        if (modalOpener && modalOpener.isConnected) modalOpener.focus();
        modalOpener = null;

    }

    function modalTabStops(modal) {
        const controls = modal.querySelectorAll(
            'button, a[href], input:not([type="hidden"]), select, textarea, [tabindex]'
        );
        return Array.from(controls).filter(control =>
            control.tabIndex >= 0 && !control.matches(":disabled") &&
            !control.closest("[hidden], [inert]") && control.getClientRects().length > 0 &&
            getComputedStyle(control).visibility === "visible"
        );
    }

    function openModal(modal, opener) {

        if (!modal) return;

        if (activeModal) {
            closeModal(activeModal);
        }

        activeModal = modal;
        modalOpener = opener;

        modal.style.display = "block";
        modal.classList.add("show");

        modal.setAttribute("aria-hidden", "false");
        modal.setAttribute("aria-modal", "true");
        modal.setAttribute("role", "dialog");

        document.body.classList.add("modal-open");

        modalBackdrop = make(
            "div",
            null,
            "modal-backdrop fade show"
        );

        document.body.append(modalBackdrop);

        modalBackdrop.addEventListener(
            "click",
            () => closeModal(modal)
        );

        (modalTabStops(modal)[0] || modal).focus();

    }

    [
        $("teacherActivityFormModal"),
        $("teacherActivityDetailsModal")
    ].filter(Boolean).forEach(modal => {

        modal.querySelectorAll(
            '[data-bs-dismiss="modal"]'
        ).forEach(button => {

            button.addEventListener(
                "click",
                () => closeModal(modal)
            );

        });

        modal.addEventListener("click", event => {

            if (event.target === modal) {
                closeModal(modal);
            }

        });

    });

    document.addEventListener("keydown", event => {

        if (!activeModal) return;

        if (event.key === "Tab") {
            const stops = modalTabStops(activeModal);
            const first = stops[0];
            const last = stops[stops.length - 1];
            const current = document.activeElement;

            if (!first || !stops.includes(current) ||
                (event.shiftKey ? current === first : current === last)) {
                event.preventDefault();
                const target = event.shiftKey ? last : first;
                (target || activeModal).focus();
            }
            return;
        }

        if (event.key === "Escape") {
            closeModal(activeModal);
        }

    });

    // ==========================================
    // SCHOOL WORKSPACE SELECTION
    // ==========================================

    const schoolButton = $("teacherSchoolSelectButton");
    const schoolMenu = $("teacherSchoolSelectMenu");
    const schoolWrapper = $("teacherSchoolSelectorWrapper");

    function closeSchoolMenu() {

        if (!schoolMenu || !schoolButton) return;

        schoolMenu.hidden = true;

        schoolButton.setAttribute(
            "aria-expanded",
            "false"
        );

    }

    if (schoolButton && schoolMenu) {

        schoolButton.addEventListener("click", () => {

            const opening = schoolMenu.hidden;

            schoolMenu.hidden = !opening;

            schoolButton.setAttribute(
                "aria-expanded",
                String(opening)
            );

        });

    }

    document.addEventListener("click", event => {

        if (
            schoolWrapper &&
            !schoolWrapper.contains(event.target)
        ) {
            closeSchoolMenu();
        }

    });

    function resetSchoolSelector() {
        closeSchoolMenu();
        schoolButton.disabled = true;
        schoolMenu.querySelectorAll("[data-school-id]").forEach(node => node.remove());
        setText("teacherSchoolCurrentName", "School workspace");
    }

    const profileButton = $("teacherProfileButton");
    const profileMenu = $("teacherProfileMenu");
    const profileWrapper = $("teacherProfileWrapper");

    function setProfileOpen(open) {
        profileMenu.hidden = !open;
        profileButton.setAttribute("aria-expanded", String(open));
        if (open) closeSchoolMenu();
    }

    profileButton.addEventListener("click", () => setProfileOpen(profileMenu.hidden));
    document.addEventListener("click", event => {
        if (!profileWrapper.contains(event.target)) setProfileOpen(false);
    });
    profileWrapper.addEventListener("focusout", event => {
        if (!profileWrapper.contains(event.relatedTarget)) setProfileOpen(false);
    });
    profileWrapper.addEventListener("keydown", event => {
        if (event.key === "Escape" && !profileMenu.hidden) {
            setProfileOpen(false);
            profileButton.focus();
        }
    });
    profileMenu.querySelector('[data-profile-action="signout"]').addEventListener("click", () => {
        setProfileOpen(false);
        profileButton.focus();
        signoutButton.click();
    });

    function populateSchools(data, currentName) {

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
                    closeSchoolMenu();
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

            schoolMenu.append(button);

        }

        setText(
            "teacherSchoolCurrentName",
            currentName || "Teacher Workspace"
        );

    }

    // ==========================================
    // OFFERING SELECTORS
    // ==========================================

    function populateOfferings() {

        const filter = $("teacherActivitySubjectFilter");
        const formSelect = $("teacherActivityOffering");

        if (filter) {

            filter.replaceChildren();

            const all = make(
                "option",
                "All Offerings"
            );

            all.value = "all";

            filter.append(all);

        }

        if (formSelect) {

            formSelect.replaceChildren();

            const placeholder = make(
                "option",
                "Select Offering"
            );

            placeholder.value = "";

            formSelect.append(placeholder);

        }

        for (const item of offerings) {

            const id = String(item.subject_offering_id);

            const label = offeringLabel(id);

            if (filter) {

                const option = make(
                    "option",
                    label
                );

                option.value = id;

                filter.append(option);

            }

            if (formSelect) {

                const option = make(
                    "option",
                    label
                );

                option.value = id;

                formSelect.append(option);

            }

        }

    }

    // ==========================================
    // ACTIVITY STATISTICS
    // ==========================================

    function renderStatistics() {

        const counts = {
            total: activities.length,
            published: 0,
            draft: 0,
            closed: 0
        };

        for (const item of activities) {

            const state = activityState(item);

            counts[state]++;

        }

        setText("teacherActivityTotal", counts.total);
        setText("teacherActivityPublished", counts.published);
        setText("teacherActivityDrafts", counts.draft);
        setText("teacherActivityClosed", counts.closed);

    }

    // ==========================================
    // ACTIVITY DIRECTORY
    // ==========================================

    function renderActivities() {

        const body = $("teacherActivityTableBody");

        if (!body) return;

        renderStatistics();

        const search = String(
            $("teacherActivitySearch")?.value || ""
        ).trim().toLowerCase();

        const subjectFilter =
            $("teacherActivitySubjectFilter")?.value || "all";

        const statusFilter =
            $("teacherActivityStatusFilter")?.value || "all";

        const filtered = activities.filter(item => {

            const state = activityState(item);

            if (
                statusFilter !== "all" &&
                state !== statusFilter
            ) {
                return false;
            }

            if (
                subjectFilter !== "all" &&
                Number(item.subject_offering_id) !== Number(subjectFilter)
            ) {
                return false;
            }

            const searchable = [
                item.title,
                item.subject,
                item.section,
                categoryLabel(item.category)
            ].join(" ").toLowerCase();

            return searchable.includes(search);

        });

        body.replaceChildren();

        for (const item of filtered) {

            const row = make("tr");

            const titleCell = make("td");

            titleCell.append(
                make(
                    "strong",
                    item.title || "Untitled Activity"
                )
            );

            const subjectCell = make(
                "td",
                offeringLabel(item.subject_offering_id)
            );

            const typeCell = make(
                "td",
                categoryLabel(item.category)
            );

            const dueCell = make(
                "td",
                formatDate(item.due_at)
            );

            const state = activityState(item);

            const statusCell = make("td");

            statusCell.append(
                make(
                    "span",
                    stateLabel(state),
                    "teacher-status " +
                    (state === "published" ? "active" : "inactive")
                )
            );

            const actionCell = make("td");

            const viewButton = make(
                "button",
                "View",
                "teacher-secondary-button"
            );

            viewButton.type = "button";

            viewButton.addEventListener("click", () => {
                openDetails(item.id, viewButton);
            });

            actionCell.append(viewButton);

            if (state === "draft") {

                const publishButton = make(
                    "button",
                    "Publish",
                    "teacher-primary-button"
                );

                publishButton.type = "button";
                if (draftHasExpired(item)) {
                    publishButton.disabled = true;
                    publishButton.title = "The activity deadline has passed.";
                }

                publishButton.addEventListener("click", () => {
                    publishExisting(item, publishButton);
                });

                actionCell.append(publishButton);

            }

            row.append(
                titleCell,
                subjectCell,
                typeCell,
                dueCell,
                statusCell,
                actionCell
            );

            body.append(row);

        }

        setText(
            "teacherActivityRecordCount",
            `${filtered.length} records`
        );

        const empty = $("teacherActivityEmpty");
        const wrapper = $("teacherActivityTableWrapper");

        if (empty) {
            empty.hidden = filtered.length !== 0;
        }

        if (wrapper) {
            wrapper.hidden = filtered.length === 0;
        }

    }

    // ==========================================
    // SEARCH AND FILTER EVENTS
    // ==========================================

    const topSearch = $("teacherActivityTopSearch");
    const tableSearch = $("teacherActivitySearch");

    if (topSearch) {

        topSearch.addEventListener("input", () => {

            if (tableSearch) {
                tableSearch.value = topSearch.value;
            }

            renderActivities();

        });

    }

    if (tableSearch) {

        tableSearch.addEventListener("input", () => {

            if (topSearch) {
                topSearch.value = tableSearch.value;
            }

            renderActivities();

        });

    }

    $("teacherActivitySubjectFilter")?.addEventListener(
        "change",
        renderActivities
    );

    $("teacherActivityStatusFilter")?.addEventListener(
        "change",
        renderActivities
    );

    $("teacherActivityClearFilters")?.addEventListener(
        "click",
        () => {

            if (topSearch) topSearch.value = "";
            if (tableSearch) tableSearch.value = "";

            const subject = $("teacherActivitySubjectFilter");
            const state = $("teacherActivityStatusFilter");

            if (subject) subject.value = "all";
            if (state) state.value = "all";

            renderActivities();

        }
    );

    // ==========================================
    // ACTIVITY DETAILS AND SUBMISSION DIRECTORY
    // ==========================================

    function renderActivityDetails(data, activity) {

        const body = $("teacherActivityDetailsBody");

        if (!body) return;

        setText("teacherActivityDetailsTitle", activity.title || "Activity Details");

        body.replaceChildren();

        const summary = make(
            "div",
            null,
            "teacher-activity-detail-summary"
        );

        summary.append(
            make("p", `Subject Offering: ${offeringLabel(activity.subject_offering_id)}`),
            make("p", `Activity Type: ${categoryLabel(activity.category)}`),
            make("p", `Due Date: ${formatDate(activity.due_at)}`),
            make("p", `Maximum Score: ${activity.max_score ?? "Not available"}`),
            make("p", `Submission Methods: ${
                [
                    activity.allow_file ? "File Upload" : null,
                    activity.allow_link ? "Link Submission" : null
                ].filter(Boolean).join(", ") || "Not available"
            }`)
        );

        body.append(summary);

        if (activity.submission_requirements) {
            body.append(make("p", "Submission requirements: " + activity.submission_requirements));
        }

        if (activity.instructions) {

            body.append(
                make(
                    "div",
                    activity.instructions,
                    "teacher-activity-detail-instructions"
                )
            );

        }

        body.append(
            make(
                "p",
                `Submitted: ${data.submitted_count ?? 0} | Missing: ${data.missing_count ?? 0}`
            )
        );

        const students = Array.isArray(data.students)
            ? data.students
            : [];

        if (!students.length) {

            body.append(
                make("p", "No active students are enrolled in this offering.")
            );

            return;

        }

        const table = make(
            "table",
            null,
            "table table-sm align-middle"
        );

        const thead = make("thead");
        const header = make("tr");

        [
            "Student",
            "Submission Status",
            "Submitted At",
            "Score"
        ].forEach(label => {
            header.append(make("th", label));
        });

        thead.append(header);

        const tbody = make("tbody");

        for (const student of students) {

            const submission = student.submission || {};

            const row = make("tr");

            row.append(
                make("td", student.student_name || "Student"),
                make("td", student.status || "PENDING"),
                make(
                    "td",
                    submission.submitted_at
                        ? formatDate(submission.submitted_at)
                        : "Not submitted"
                ),
                make(
                    "td",
                    submission.score == null
                        ? "Not graded"
                        : submission.score
                )
            );

            tbody.append(row);

        }

        table.append(thead, tbody);

        body.append(table);

    }

    async function openDetails(id, opener) {

        const modal = $("teacherActivityDetailsModal");
        const body = $("teacherActivityDetailsBody");

        if (!modal || !body) return;

        const item = activities.find(
            activity => Number(activity.id) === Number(id)
        );

        if (!item) return;

        const requestNumber = ++detailsRequestNumber;
        const isCurrent = () => activeModal === modal && requestNumber === detailsRequestNumber;

        setText("teacherActivityDetailsTitle", item.title || "Activity Details");
        body.replaceChildren(
            make("p", "Loading authorized student submissions...")
        );

        openModal(modal, opener);

        try {

            const data = await get(
                `/api/assessments/teacher/activities/${encodeURIComponent(id)}/submissions/`
            );

            if (isCurrent()) renderActivityDetails(data, item);

        } catch (error) {

            if (!isCurrent()) return;
            body.replaceChildren(
                make("p", error.message, "ga-error")
            );

        }

    }

    // ==========================================
    // CREATE ACTIVITY MODAL
    // ==========================================

    function setFormError(value) {

        const error = $("teacherActivityFormError");

        if (!error) return;

        error.textContent = value || "";
        error.hidden = !value;

    }

    function openCreateActivity(event) {

        const form = $("teacherActivityForm");
        const modal = $("teacherActivityFormModal");

        if (!form || !modal) return;

        form.reset();

        setFormError(null);

        setText(
            "teacherActivityFormTitle",
            "Create Activity"
        );

        const editId = $("teacherActivityEditId");

        if (editId) editId.value = "";

        openModal(modal, event.currentTarget);

    }

    $("teacherCreateActivityButton")?.addEventListener(
        "click",
        openCreateActivity
    );

    // ==========================================
    // SAVE DRAFT OR PUBLISH NEW ACTIVITY
    // ==========================================

    async function saveActivity(action) {

        if (saving) return;

        const form = $("teacherActivityForm");

        if (!form || !form.reportValidity()) return;

        const title = $("teacherActivityTitle")?.value.trim() || "";

        const instructions =
            $("teacherActivityInstructions")?.value.trim() || "";

        const offeringId = Number(
            $("teacherActivityOffering")?.value
        );

        const category =
            $("teacherActivityType")?.value || "";

        const dueDate =
            $("teacherActivityDueDate")?.value || "";

        const maxScore = Number(
            $("teacherActivityMaxScore")?.value
        );

        const allowFile =
            $("teacherActivityAllowFile")?.checked === true;

        const allowLink =
            $("teacherActivityAllowLink")?.checked === true;

        const requirements =
            $("teacherActivityRequirements")?.value || "";

        if (!Number.isInteger(offeringId) || offeringId <= 0) {
            setFormError("Select a valid assigned Subject Offering.");
            return;
        }

        if (!title || !instructions) {
            setFormError("Activity title and instructions are required.");
            return;
        }

        if (
            !Number.isInteger(maxScore) ||
            maxScore < 1 ||
            maxScore > 10000
        ) {
            setFormError("Maximum score must be between 1 and 10000.");
            return;
        }

        if (!allowFile && !allowLink) {
            setFormError("Enable at least one submission method.");
            return;
        }

        if (!dueDate) {
            setFormError("Select an activity Due Date.");
            return;
        }

        // Date-only form input becomes a timezone-aware deadline.
        // The deadline is 11:59 PM in the browser's local timezone.

        const deadline = new Date(
            `${dueDate}T23:59:00`
        );

        if (
            Number.isNaN(deadline.getTime()) ||
            deadline.getTime() <= Date.now()
        ) {
            setFormError("The activity deadline must be in the future.");
            return;
        }

        const payload = {

            action,

            title,

            instructions,

            subject_offering_id: offeringId,

            due_at: deadline.toISOString(),

            max_score: maxScore,

            category,

            allow_file: allowFile,

            allow_link: allowLink,

            submission_requirements: requirements

        };

        saving = true;

        const draftButton = $("teacherSaveDraftButton");
        const publishButton = $("teacherPublishActivityButton");

        if (draftButton) draftButton.disabled = true;
        if (publishButton) publishButton.disabled = true;

        setFormError(null);

        try {

            const result = await api.request(
                "/api/assessments/teacher/activities/",
                {
                    method: "POST",
                    body: payload,
                    schoolId
                }
            );

            closeModal($("teacherActivityFormModal"));

            form.reset();

            const successMessage =
                result.message || "Activity saved successfully.";

            status(successMessage);

            try {

                await refreshActivities();

                status(successMessage);

            } catch (refreshError) {

                status(
                    `${successMessage} However, the directory could not refresh: ${refreshError.message}`,
                    true
                );

            }

        } catch (error) {

            setFormError(error.message);
            status(error.message, true);

        } finally {

            saving = false;

            if (draftButton) draftButton.disabled = false;
            if (publishButton) publishButton.disabled = false;

        }

    }

    $("teacherActivityForm")?.addEventListener(
        "submit",
        event => {

            event.preventDefault();

            saveActivity("DRAFT");

        }
    );

    $("teacherPublishActivityButton")?.addEventListener(
        "click",
        () => saveActivity("PUBLISH")
    );

    // ==========================================
    // PUBLISH AN EXISTING DRAFT
    // ==========================================

    async function publishExisting(item, button) {
        if (button.disabled) return;
        if (draftHasExpired(item)) {
            button.disabled = true;
            button.title = "The activity deadline has passed.";
            status(button.title, true);
            return;
        }

        if (
            activityState(item) !== "draft" ||
            !window.confirm(
                `Publish "${item.title}" to its authorized Students?`
            )
        ) {
            return;
        }

        button.disabled = true;

        try {

            const result = await api.request(
                `/api/assessments/teacher/activities/${encodeURIComponent(item.id)}/publish/`,
                {
                    method: "POST",
                    body: {},
                    schoolId
                }
            );

            item.publication_status = "PUBLISHED";
            const successMessage = result.message || "Activity published successfully.";
            renderActivities();
            try {
                await refreshActivities();
                status(successMessage);
            } catch (refreshError) {
                status(successMessage + " The directory could not refresh: " + refreshError.message, true);
            }

        } catch (error) {

            button.disabled = draftHasExpired(item);
            if (button.disabled) button.title = "The activity deadline has passed.";
            status(error.message, true);

        }

    }

    // ==========================================
    // REFRESH ACTIVITIES
    // ==========================================

    async function refreshActivities() {

        const data = await get(
            "/api/assessments/teacher/activities/"
        );

        if (!Array.isArray(data.activities)) {
            throw new Error(
                "Unexpected Teacher Activities API response."
            );
        }

        activities = data.activities;

        renderActivities();

    }

    // ==========================================
    // LOAD AUTHORIZED TEACHER WORKSPACE
    // ==========================================

    async function loadWorkspace() {

        if (loading) return;

        loading = true;
        resetSchoolSelector();
        setMainVisible(false);

        status(
            "Loading authorized Teacher Activities..."
        );

        try {

            const me = await api.request(
                "/api/auth/me/"
            );

            const fileOption = $("teacherActivityAllowFile");
            if (fileOption && me.private_uploads_available === false) {
                fileOption.checked = false;
                fileOption.disabled = true;
                fileOption.closest("label").append(" (unavailable on this host)");
            }
            if (!Number.isInteger(me.active_school_id)) {
                throw new Error(
                    "Select an authorized Teacher workspace first."
                );
            }

            schoolId = me.active_school_id;

            const [
                dashboard,
                classData,
                schoolData,
                activityData
            ] = await Promise.all([

                get("/api/dashboard/teacher/"),

                get("/api/academics/teacher/my-classes/"),

                api.request("/api/auth/schools/"),

                get("/api/assessments/teacher/activities/")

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

            if (!Array.isArray(activityData.activities)) {
                throw new Error(
                    "Unexpected Teacher Activities response."
                );
            }

            offerings = classData.classes;

            activities = activityData.activities;

            populateOfferings();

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

            renderActivities();

            schoolButton.disabled = !schoolMenu.querySelector("[data-school-id]");
            setMainVisible(true);

            status(
                `Live Activities loaded for ${dashboard.user.school_name || "your authorized school"}.`
            );

        } catch (error) {

            resetSchoolSelector();
            setMainVisible(false);
            status(error.message, true);

        } finally {

            loading = false;

        }

    }

    // ==========================================
    // REFRESH AND SIGN OUT
    // ==========================================

    refreshButton.addEventListener(
        "click",
        loadWorkspace
    );

    signoutButton.addEventListener(
        "click",
        async () => {

            signoutButton.disabled = true;

            try {

                await api.logout();

                location.assign(
                    "/pages/auth/login.html"
                );

            } catch (error) {

                signoutButton.disabled = false;

                status(error.message, true);

            }

        }
    );

    // ==========================================
    // INITIALIZATION
    // ==========================================

    loadWorkspace();

});