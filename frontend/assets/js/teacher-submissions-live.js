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
        "Loading authorized submissions..."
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
        $("teacherSubmissionDetailsModal")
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


    const search = $("teacherSubmissionSearch");
    const topSearch = $("teacherSubmissionTopSearch");
    const offeringFilter = $("teacherSubmissionOfferingFilter");
    const statusFilter = $("teacherSubmissionStatusFilter");
    const modal = $("teacherSubmissionDetailsModal");
    const detailsBody = $("teacherSubmissionDetailsBody");
    let records = [];

    // Keep the number of simultaneous roster or history requests bounded.
    async function mapLimited(items, visit) {
        const results = new Array(items.length);
        let next = 0;
        async function worker() {
            while (next < items.length) {
                const index = next++;
                results[index] = await visit(items[index]);
            }
        }
        await Promise.all(Array.from({length: Math.min(items.length, 4)}, worker));
        return results;
    }

    function loadHistory(id) {
        return get("/api/assessments/teacher/submissions/" + id + "/history/").then(history => {
            if (history.submission_id !== id || !Array.isArray(history.versions) || !Array.isArray(history.revisions)) {
                throw new Error("Unexpected submission history. Refresh and retry.");
            }
            return history;
        });
    }

    function statuses(submission, history) {
        const tags = new Map([["submitted", "Submitted"]]);
        if (submission.is_late) tags.set("late", "Late");
        if (history.revisions.some(r => r.status === "PENDING")) tags.set("revision-requested", "Revision requested");
        if (history.revisions.some(r => r.status === "EXPIRED")) tags.set("expired", "Revision expired");
        if (history.revisions.some(r => r.status === "ANSWERED")) tags.set("resubmitted", "Resubmitted");
        if (submission.status === "GRADED") tags.set("graded", "Graded");
        return tags;
    }

    function offeringName(activity) {
        const item = offerings.find(o => o.subject_offering_id === activity.subject_offering_id);
        return item ? [item.subject, item.grade_level, item.section].filter(Boolean).join(" - ") :
            [activity.subject, activity.section].filter(Boolean).join(" - ");
    }

    function renderDirectory() {
        const query = search.value.trim().toLowerCase();
        const visible = records.filter(({activity, student, submission, tags}) => {
            const text = [student, activity.title, offeringName(activity), submission.id].join(" ").toLowerCase();
            return text.includes(query) &&
                (offeringFilter.value === "all" || Number(offeringFilter.value) === activity.subject_offering_id) &&
                (statusFilter.value === "all" || tags.has(statusFilter.value));
        });
        const body = $("teacherSubmissionTableBody");
        body.replaceChildren();
        for (const record of visible) {
            const {activity, student, submission, tags} = record;
            const row = make("tr");
            const name = make("div", null, "teacher-student-info");
            name.append(make("strong", student), make("small", "Submission #" + submission.id));
            const title = make("div", null, "teacher-submission-activity");
            title.append(make("strong", activity.title), make("small", submission.version?.method || "Legacy submission"));
            const badges = make("div");
            const classes = {"submitted":"submitted","late":"late","revision-requested":"revision-requested",
                "resubmitted":"resubmitted","graded":"reviewed","expired":"late"};
            for (const [key, label] of tags) {
                if (key === "submitted" && tags.size > 1) continue;
                badges.append(make("span", label, "teacher-submission-status " + classes[key]), " ");
            }
            const actions = make("div", null, "teacher-submission-actions");
            const view = make("button", "View", "teacher-submission-action secondary");
            view.type = "button";
            view.addEventListener("click", () => showDetails(record, view));
            const review = make("button", "Mark Reviewed", "teacher-submission-action");
            review.type = "button";
            review.disabled = true;
            actions.append(view, review);
            for (const node of [name, title, make("span", offeringName(activity), "teacher-submission-offering"),
                make("span", formatDate(submission.submitted_at), "teacher-submission-date"), badges, actions]) {
                const cell = make("td");
                cell.append(node);
                row.append(cell);
            }
            body.append(row);
        }
        setText("teacherSubmissionRecordCount", visible.length + (visible.length === 1 ? " record" : " records"));
        $("teacherSubmissionEmpty").hidden = visible.length > 0;
    }

    function addVersion(container, version) {
        const block = make("div", null, "teacher-submission-history-item");
        block.append(make("strong", "Version " + version.version_number + " - " + version.method),
            make("small", formatDate(version.submitted_at)));
        if (version.legacy_answer) block.append(make("p", version.legacy_answer));
        if (version.external_url) {
            let url;
            try { url = new URL(version.external_url); } catch { /* Invalid stored link. */ }
            if (url?.protocol === "https:" && !url.username && !url.password) {
                const link = make("a", "Open submitted link");
                link.href = url.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                block.append(link);
            }
        }
        for (const file of version.attachments) {
            if (!Number.isSafeInteger(file.id) || file.id <= 0) continue;
            const link = make("a", file.original_filename);
            link.href = "/api/assessments/attachments/" + file.id + "/download/";
            link.download = "";
            block.append(link);
        }
        container.append(block);
    }

    async function showDetails(record, opener) {
        const {activity, submission, student} = record;
        const request = ++detailsRequestNumber;
        const current = () => activeModal === modal && request === detailsRequestNumber;
        setText("teacherSubmissionDetailsTitle", student);
        detailsBody.replaceChildren(make("p", "Loading submission history..."));
        const revisionButton = $("teacherSubmissionRequestFromDetails");
        revisionButton.disabled = true;
        revisionButton.onclick = null;
        openModal(modal, opener);
        try {
            const history = await loadHistory(submission.id);
            if (!current()) return;
            const grid = make("div", null, "teacher-submission-details-grid");
            for (const [label, value] of [
                ["Submission ID", submission.id], ["Student", student], ["Activity", activity.title],
                ["Subject Offering", offeringName(activity)], ["Submitted", formatDate(submission.submitted_at)],
                ["Status", Array.from(statuses(submission, history).values()).join(", ")],
                ["Score", submission.score ?? "Ungraded"], ["Latest feedback", submission.feedback || "No feedback recorded"]
            ]) {
                const field = make("div", null, "teacher-submission-detail-item");
                field.append(make("span", label), make("strong", value));
                grid.append(field);
            }
            const versions = make("div", null, "teacher-submission-history");
            versions.append(make("h6", "Submission versions"));
            if (!history.versions.length) versions.append(make("p", submission.answer || "No version history recorded."));
            for (const version of history.versions) addVersion(versions, version);
            const revisions = make("div", null, "teacher-submission-history");
            revisions.append(make("h6", "Revision history"));
            if (!history.revisions.length) revisions.append(make("p", "No revision requests recorded."));
            const numbers = new Map(history.versions.map(v => [v.id, v.version_number]));
            for (const revision of history.revisions) {
                const item = make("div", null, "teacher-submission-history-item");
                item.append(make("strong", revision.status + " - " + formatDate(revision.created_at)),
                    make("p", revision.instructions), make("small", "Due " + formatDate(revision.due_at)));
                for (const [label,id] of [["Reviewed version",revision.reviewed_version_id],["Response version",revision.response_version_id]]) {
                    if (numbers.has(id)) item.append(make("small", label + " " + numbers.get(id)));
                }
                revisions.append(item);
            }
            detailsBody.replaceChildren(grid, versions, revisions);
            if (submission.status !== "GRADED") {
                const addForm = (kind, reviewedVersion) => {
                    detailsBody.querySelector("form")?.remove();
                    const form = make("form");
                    form.className = "teacher-submission-history-item";
                    function input(label, type) {
                        const wrapper = make("label", label + " ");
                        const el = document.createElement(type === "textarea" ? "textarea" : "input");
                        if (el.tagName === "INPUT") el.type = type;
                        wrapper.append(el); form.append(wrapper); return el;
                    }
                    const revision = kind === "revision";
                    const value = input(revision ? "Revision deadline" : "Score", revision ? "datetime-local" : "number");
                    value.required = true;
                    value.min = revision ? "" : "0";
                    const notes = input(revision ? "Revision instructions" : "Feedback", "textarea");
                    notes.required = revision;
                    notes.maxLength = revision ? 20000 : 10000;
                    const saveButton = make("button", revision ? "Send revision request" : "Save grade", "btn-ga btn-ga-outline");
                    saveButton.type = "submit";
                    const message = make("p");
                    message.setAttribute("role","status");
                    form.append(saveButton, message);
                    form.onsubmit = async event => {
                        event.preventDefault();
                        if (saveButton.disabled || !current()) return;
                        saveButton.disabled = true;
                        try {
                            const body = revision ? {reviewed_version_id:reviewedVersion.id,
                                instructions:notes.value, due_at:new Date(value.value).toISOString()} :
                                {score:Number(value.value), feedback:notes.value};
                            await api.request("/api/assessments/teacher/submissions/" + submission.id +
                                (revision ? "/revisions/" : "/grade/"), {method:"POST", schoolId, body});
                            if (current()) { closeModal(modal); await loadWorkspace(); }
                        } catch(error) {
                            message.textContent = error.message;
                            saveButton.disabled = false;
                        }
                    };
                    detailsBody.append(form); value.focus();
                };
                const gradeButton = make("button", "Grade submission", "btn-ga btn-ga-outline");
                gradeButton.type = "button";
                gradeButton.onclick = () => addForm("grade");
                detailsBody.append(gradeButton);
                const latest = history.versions.reduce((v,item)=>!v || item.version_number>v.version_number ? item : v,null);
                if (latest && !history.revisions.some(r=>!r.response_version_id)) {
                    revisionButton.disabled=false;
                    revisionButton.onclick=()=>addForm("revision",latest);
                }
            }
        } catch (error) {
            if (current()) detailsBody.replaceChildren(make("p", error.message, "ga-error"));
        }
    }

    for (const input of [search, topSearch]) {
        input.addEventListener("input", () => {
            search.value = topSearch.value = input.value;
            renderDirectory();
        });
    }
    offeringFilter.addEventListener("change", renderDirectory);
    statusFilter.addEventListener("change", renderDirectory);
    $("teacherSubmissionClearFilters").addEventListener("click", () => {
        search.value = topSearch.value = "";
        offeringFilter.value = statusFilter.value = "all";
        renderDirectory();
    });

    async function loadWorkspace() {
        if (loading) return;
        loading = true;
        setMainVisible(false);
        resetSchoolSelector();
        if (activeModal) closeModal(activeModal);
        detailsBody.replaceChildren();
        records = [];
        status("Loading authorized submissions...");
        try {
            const me = await api.request("/api/auth/me/");
            if (!Number.isInteger(me.active_school_id)) throw new Error("Select a Teacher workspace first.");
            schoolId = me.active_school_id;
            const [dashboard, classes, schools, list] = await Promise.all([
                get("/api/dashboard/teacher/"), get("/api/academics/teacher/my-classes/"),
                api.request("/api/auth/schools/"), get("/api/assessments/teacher/activities/")
            ]);
            if (dashboard.role !== "TEACHER" || dashboard.user.school_id !== schoolId ||
                !Array.isArray(classes.classes) || !Array.isArray(list.activities)) throw new Error("Unexpected Teacher workspace response.");
            offerings = classes.classes;
            const rosters = await mapLimited(list.activities, async activity => {
                const roster = await get("/api/assessments/teacher/activities/" + activity.id + "/submissions/");
                if (!Array.isArray(roster.students)) throw new Error("Unexpected activity roster.");
                return roster.students.filter(s => s.submission).map(s => ({
                    activity, student:s.student_name || "Student", submission:s.submission
                }));
            });
            records = await mapLimited(rosters.flat(), async record => {
                const history = await loadHistory(record.submission.id);
                return {...record, tags:statuses(record.submission, history)};
            });
            records.sort((a,b) => Date.parse(b.submission.submitted_at) - Date.parse(a.submission.submitted_at));
            offeringFilter.replaceChildren(new Option("All Offerings","all"));
            for (const o of offerings) offeringFilter.add(new Option(offeringName(o), String(o.subject_offering_id)));
            setText("teacherSubmissionTotal", records.length);
            setText("teacherSubmissionPending", records.filter(r => !r.tags.has("graded") && !r.tags.has("revision-requested")).length);
            setText("teacherSubmissionRevision", records.filter(r => r.tags.has("revision-requested")).length);
            setText("teacherSubmissionReviewed", records.filter(r => r.tags.has("graded")).length);
            renderDirectory();
            populateSchools(schools, dashboard.user.school_name);
            schoolButton.disabled = !schoolMenu.querySelector("[data-school-id]");
            document.querySelectorAll("#teacherProfileButton > span:not(.avatar), #teacherProfileMenu .admin-profile-menu-header strong")
                .forEach(n => { n.textContent = dashboard.user.name; });
            setText("teacherFooterYear", new Date().getFullYear());
            setMainVisible(true);
            status("Submissions loaded for " + dashboard.user.school_name + ".");
        } catch (error) {
            resetSchoolSelector();
            setMainVisible(false);
            status(error.message, true);
        } finally {
            loading = false;
        }
    }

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