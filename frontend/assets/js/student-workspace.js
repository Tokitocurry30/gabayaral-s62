"use strict";
(async () => {
    const content = document.querySelector("[data-page]");
    const page = content.dataset.page;
    const workspace = document.querySelector("#studentWorkspace");
    const status = document.querySelector("#studentStatus");
    const search = document.querySelector("#studentPageSearch");
    const academic = "/api/assessments/student/";
    const communications = "/api/communications/";
    const profile = "/api/auth/student/profile/";
    let schoolId;
    let privateUploadsAvailable = true;
    const request = (url, options = {}) => GabayAPI.request(url, {...options, schoolId});
    const post = (url, body = {}) => request(url, {method: "POST", body});
    function element(tag, text, parent) {
        const el = document.createElement(tag);
        if (text != null) el.textContent = text;
        parent.append(el);
        return el;
    }
    function panel(title) {
        const el = element("section", null, workspace);
        el.className = "student-panel";
        const header = element("header", null, el);
        header.className = "student-panel-header";
        element("h2", title, header);
        return el;
    }
    function card(parent, title, fields = {}) {
        const el = element("article", null, parent);
        el.className = "student-offering-item";
        const body = element("div", null, el);
        element("h3", title, body);
        for (const [label, value] of Object.entries(fields)) {
            if (value != null && value !== "") element("p", label + ": " + value, body);
        }
        return body;
    }
    function button(parent, label, action) {
        const b = element("button", label, parent);
        b.type = "button";
        b.className = "btn btn-outline-primary";
        b.onclick = async () => {
            b.disabled = true;
            try { await action(); }
            catch (error) { status.textContent = error.message; }
            finally { b.disabled = false; }
        };
        return b;
    }
    function input(parent, caption, type = "text", value = "") {
        const label = element("label", caption + " ", parent);
        const field = element("input", null, label);
        field.type = type;
        field.value = value;
        return field;
    }
    function filter() {
        for (const item of workspace.querySelectorAll("article:not(details article), tr[data-record]")) {
            const selectors = item.closest("section")?.querySelectorAll("select[data-filter]") || [];
            const matchesFilters = Array.from(selectors).every(select =>
                !select.value || select.value === item.dataset[select.dataset.filter]);
            item.hidden = !matchesFilters || !item.textContent.toLowerCase().includes(search.value.trim().toLowerCase());
            item.style.display = item.hidden ? "none" : "";
        }
    }
    search.oninput = filter;
    async function refreshAfter(action, message) {
        await action();
        try { await render(); status.textContent = message; }
        catch (e) { status.textContent = message + " Refresh failed: " + e.message; }
    }
    function recordTable(panel, rows, display) {
        const grades = page === "grades";
        const wrap = element("div", null, panel);
        wrap.className = "student-table-wrap";
        const table = element("table", null, wrap);
        table.className = "student-data-table";
        const header = element("tr", null, element("thead", null, table));
        for (const title of ["Activity", "Subject", grades ? "Score" : "Status", grades ? "Released" : "Due", "Details"]) {
            element("th", title, header).scope = "col";
        }
        const body = element("tbody", null, table);
        for (const record of rows) {
            const row = element("tr", null, body);
            row.dataset.record = "";
            for (const key of ["subject", "category", "status", "type"]) row.dataset[key] = record[key] || "";
            element("td", record.title, row);
            element("td", record.subject, row);
            const score = record.grade_released ? record.score + " / " + record.max_score : "Feedback only";
            element("td", grades ? score : record.status, row);
            element("td", dates(grades ? record.grade_released_at || record.feedback_released_at : record.due_at), row);
            const details = element("details", null, element("td", null, row));
            element("summary", grades ? "Grade details" : "Submission details", details);
            display(details, record);
        }
    }
    function list(title, rows, display) {
        const p = panel(title);
        if (!rows.length) element("p", "No records to display.", p);
        const fields = [["subject","Subject"],["category","Category"],["status","Status"],["type","Type"]];
        for (const [key,label] of fields) {
            const values = [...new Set(rows.map(row => row[key]).filter(value => typeof value === "string" && value))].sort();
            if (!values.length) continue;
            const wrapper = element("label",label+" ",p);
            const select = element("select",null,wrapper);
            select.dataset.filter=key;
            select.add(new Option("All",""));
            values.forEach(value => select.add(new Option(value,value)));
            select.onchange=filter;
        }
        if (rows.length && ((page === "grades" && display === review) || (page === "submissions" && display === activity))) {
            recordTable(p, rows, display);
            return p;
        }
        rows.forEach(row => {
            display(p,row);
            const article=p.lastElementChild;
            if (article?.tagName==="ARTICLE") {
                for (const [key] of fields) article.dataset[key]=row[key] || "";
            }
        });
        return p;
    }
    function subjects(rows) {
        return list("My Subject Offerings", rows, (p,r) => card(p,r.subject,{"Grade level":r.grade_level,Section:r.section,Teacher:r.teacher_name}));
    }
    function dates(value) { return value ? new Date(value).toLocaleString() : ""; }
    function review(p,r) {
        const body = card(p,r.title,{Subject:r.subject,Score:r.grade_released ? r.score + " / " + r.max_score : null,Feedback:r.feedback,"Grade released":dates(r.grade_released_at),"Feedback released":dates(r.feedback_released_at)});
        const history = element("div",null,body);
        button(body,"Released corrections",async () => {
            history.replaceChildren();
            const result = await request(academic+"my-grades/"+r.grade_record_id+"/changes/");
            if (!result.changes.length) element("p","No released corrections.",history);
            for (const change of result.changes) {
                const label = change.field === "score" ? "Score" : "Feedback";
                element("p",dates(change.released_at)+" · "+label+": "+change.previous+" → "+change.value,history);
            }
        });
        if (r.grade_released) {
            const reason = input(body,"Reason for review");
            button(body,"Request grade review",() => refreshAfter(() => post(academic+"grade-reviews/",{grade_record_id:r.grade_record_id,reason:reason.value}),"Review requested."));
        }
    }
    function submissionForm(body,r,url,version,revision = false) {
        const send = (method, extras) => refreshAfter(() => post(url,{method,activity_version_id:version,...extras}),"Submission received.");
        if (r.is_legacy && !revision) {
            const answer=input(body,"Written answer");
            button(body,"Submit answer",() => send("LEGACY_TEXT",{answer:answer.value}));
        }
        if (r.allow_link) {
            const link=input(body,"Submission link","url");
            button(body,"Submit link",() => send("LINK",{external_url:link.value}));
        }
        if (r.allow_file && !privateUploadsAvailable) element("p","File uploads are unavailable on this host.",body);
        if (r.allow_file && privateUploadsAvailable) {
            const files=input(body,"Submission files","file");
            files.multiple=true;
            button(body,"Submit files",() => refreshAfter(async () => {
                if (!files.files.length) throw Error("Choose a file first.");
                const data=new FormData();
                data.append("method","FILE");
                data.append("activity_version_id",version);
                for (const file of files.files) data.append("files",file);
                const csrf=await request("/api/auth/csrf/");
                const res=await fetch(url,{method:"POST",body:data,credentials:"same-origin",redirect:"error",headers:{"X-CSRFToken":csrf.csrfToken,"X-GabayAral-School":String(schoolId)}});
                if (!res.ok) throw Error((await res.json()).error || "Upload failed.");
            },"Files received."));
        }
    }
    function activity(p,r) {
        const body=card(p,r.title,{Subject:r.subject,Category:r.category,Instructions:r.instructions,Requirements:r.submission_requirements,Due:dates(r.due_at),"Maximum score":r.max_score,Status:r.status,"Accepts files":r.allow_file && privateUploadsAvailable,"Accepts links":r.allow_link});
        if (page !== "submissions") {
            const a=element("a","Open submissions",body); a.href="submissions.html"; return;
        }
        if (!r.submission) {
            if (!r.is_overdue) submissionForm(body,r,academic+"activities/"+r.id+"/submit/",r.activity_version_id);
            return;
        }
        const url=academic+"submissions/"+r.submission.id+"/";
        const history=element("div",null,body);
        button(body,"Submission history",async () => {
            const data=await request(url+"history/");
            history.replaceChildren();
            element("p","Submitted "+dates(r.submission.submitted_at),history);
            for (const v of data.versions) {
                element("p","Version "+v.version_number+" · "+v.method+" · "+dates(v.submitted_at),history);
                element("p",v.external_url || v.legacy_answer || "",history);
                for (const f of v.attachments) {
                    const download=element("a",f.original_filename,history);
                    download.href="/api/assessments/attachments/"+f.id+"/download/";
                    download.download=f.original_filename;
                }
            }
            for (const rev of data.revisions) {
                element("p",rev.status+" · "+rev.instructions+" · "+dates(rev.due_at),history);
                const version=data.versions.find(v=>v.id===rev.reviewed_version_id);
                if (version && rev.status==="PENDING") submissionForm(history,r,url+"revisions/"+rev.id+"/respond/",version.activity_version_id,true);
            }
        });
    }
    async function quizzes() {
        const [available,history,enrolled]=await Promise.all([request(academic+"quizzes/"),request(academic+"quiz-attempts/"),request("/api/academics/student/my-subjects/")]);
        const now = Date.now();
        LearningViews.summary(workspace, [
            ["Published quizzes", available.quizzes.length, "journal-check"],
            ["Upcoming", available.quizzes.filter(q => Date.parse(q.available_from) > now).length, "calendar-event"],
            ["Attempts", history.attempts.length, "clock-history"]
        ]);
        list("Quizzes",available.quizzes,(p,r)=>{
            const body=card(p,r.title,{Subject:r.subject,Instructions:r.instructions,Availability:r.availability,Opens:dates(r.available_from),Closes:dates(r.available_until),"Minutes":r.duration_minutes,"Attempt limit":r.max_attempts});
            const enrollment=enrolled.subjects.find(s=>s.subject_offering_id===r.subject_offering_id);
            if (enrollment && Date.parse(r.available_from)<=Date.now() && Date.now()<Date.parse(r.available_until)) button(body,"Start or resume",async ()=>{
                const result=await post(academic+"quizzes/"+r.version_id+"/start/",{enrollment_id:enrollment.enrollment_id});
                const attempt=result.attempt;
                workspace.replaceChildren();
                const exam=panel(r.title);
                element("p","Attempt closes "+dates(attempt.expires_at),exam);
                const answers=attempt.questions.map(q=>{
                    const group=element("fieldset",null,exam);
                    element("legend",q.question_text,group);
                    const saved=(attempt.saved_answers||[]).find(a=>a.question_id===q.id);
                    if (!q.options.length) {
                        const field=input(group,"Answer","text",saved?.answer_value||"");
                        return ()=>({question_id:q.id,answer_value:field.value});
                    }
                    const options=q.options.map(o=>{
                        const box=input(group,o.text,q.question_type==="MULTIPLE_SELECT"?"checkbox":"radio");
                        box.name="q"+q.id; box.checked=Boolean(saved?.selected_option_ids.includes(o.id));
                        return {box,id:o.id};
                    });
                    return ()=>({question_id:q.id,selected_option_ids:options.filter(o=>o.box.checked).map(o=>o.id)});
                });
                const url=academic+"quiz-attempts/"+attempt.attempt_id+"/";
                const body=()=>({answers:answers.map(read=>read())});
                button(exam,"Save answers",async ()=>{await post(url+"save/",body());status.textContent="Answers saved.";});
                button(exam,"Submit attempt",()=>refreshAfter(()=>post(url+"submit/",body()),"Attempt submitted."));
            });
        });
        list("Attempt history",history.attempts,(p,r)=>card(p,r.title||r.quiz_title,{Attempt:r.attempt_number,Status:r.status,Submitted:dates(r.submitted_at),Score:r.score}));
    }
    function dashboardData() {
        return Promise.all([request("/api/dashboard/student/"), request(communications+"student/bulletins/")]);
    }
    async function render(initialDashboard) {
        workspace.replaceChildren();
        if (page==="dashboard") {
            const [d,school] = initialDashboard || await dashboardData();
            d.recent_announcements = [...school.announcements,...d.recent_announcements]
                .sort((a,b)=>Date.parse(b.published_at)-Date.parse(a.published_at)).slice(0,5);
            content.querySelector("h1").textContent="Good day, "+(d.user.name || "Student")+"!";
            LearningViews.summary(workspace, [
                ["Subjects", d.statistics.total_subjects, "book"],
                ["Pending activities", d.statistics.pending_activities, "clock"],
                ["Overdue", d.statistics.overdue_activities, "exclamation-circle"],
                ["Available quizzes", d.total_available_quizzes, "journal-check"],
                ["Upcoming quizzes", d.total_upcoming_quizzes, "calendar-event"],
                ["Unread notifications", d.unread_notification_count, "bell"]
            ]);
            subjects(d.subjects);
            for (const [title,rows] of [["Upcoming deadlines",d.upcoming_deadlines],["Upcoming quizzes",d.upcoming_quizzes],["Available quizzes",d.available_quizzes],["Revision requests",d.upcoming_revisions],["Released grades",d.recent_grades],["Announcements",d.recent_announcements],["Notifications",d.recent_notifications]]) {
                list(title,rows,(p,r)=>card(p,r.title,{Subject:r.subject,Due:dates(r.due_at),Opens:dates(r.available_from),Score:r.score,Message:r.message}));
            }
        } else if (page==="my-offerings") {
            const d=await request("/api/academics/student/my-subjects/");
            LearningViews.summary(workspace, [
                ["Enrolled offerings", d.subjects.length, "book"],
                ["Sections", new Set(d.subjects.map(r => r.section).filter(Boolean)).size, "grid"],
                ["Teachers", new Set(d.subjects.map(r => r.teacher_name).filter(Boolean)).size, "people"]
            ]);
            subjects(d.subjects);
            const p=panel("Join an offering"), code=input(p,"Access code");
            button(p,"Join",()=>refreshAfter(()=>post("/api/academics/student/join-code/",{access_code:code.value}),"Offering joined."));
        } else if (page==="activities" || page==="submissions") {
            const rows = (await request(academic+"activities/")).activities;
            LearningViews.summary(workspace, [
                ["Published activities", rows.length, "journal-text"],
                ["Awaiting submission", rows.filter(r => !r.submission && !r.is_overdue).length, "calendar-event"],
                ["Submitted", rows.filter(r => r.submission).length, "check2-circle"],
                ["Overdue", rows.filter(r => !r.submission && r.is_overdue).length, "clock"]
            ]);
            list("Published activities", rows, activity);
        } else if (page==="my-tasks") {
            const tasks = (await request(academic+"my-tasks/")).tasks;
            const checked = tasks.filter(r => r.is_checked).length;
            LearningViews.summary(workspace, [
                ["My tasks", tasks.length, "list-task"],
                ["Unchecked", tasks.length - checked, "square"],
                ["Checked", checked, "check2-square"]
            ]);
            list("My tasks",tasks,(p,r)=>{
                const b=card(p,r.title,{Subject:r.subject,Due:dates(r.due_at),Status:r.submission_status});
                button(b,r.is_checked?"Uncheck task":"Check task",()=>refreshAfter(()=>post(academic+"my-tasks/"+r.activity_id+"/checklist/",{is_checked:!r.is_checked}),"Checklist updated."));
            });
        } else if (page==="quizzes") await quizzes();
        else if (page==="grades" || page==="grade-reviews") {
            const grades=(await request(academic+"my-grades/")).grades;
            LearningViews.summary(workspace, [
                ["Records", grades.length, "journal-text"],
                ["Released grades", grades.filter(r => r.grade_released).length, "award"],
                ["Released feedback", grades.filter(r => r.feedback_released).length, "chat-left-text"]
            ]);
            list("Released grades and feedback",grades,review);
            if (page==="grades") {
                const releases=[];
                for (const grade of grades) {
                    if (grade.grade_released) releases.push({at:grade.grade_released_at,grade,kind:"Grade released"});
                    if (grade.feedback_released) releases.push({at:grade.feedback_released_at,grade,kind:"Feedback released"});
                }
                releases.sort((a,b)=>Date.parse(b.at)-Date.parse(a.at));
                list("Release history",releases,(p,r)=>card(p,r.grade.title,{Subject:r.grade.subject,Event:r.kind,Released:dates(r.at)}));
            }
            if (page==="grade-reviews") list("Review history",(await request(academic+"grade-reviews/")).reviews,(p,r)=>card(p,r.status,{Reason:r.reason,Response:r.response,Requested:dates(r.created_at)}));
        } else if (page==="calendar") {
            const url=communications+"student/calendar/";
            const period=panel("Calendar dates");
            const month=input(period,"Month","month",new URLSearchParams(location.search).get("month")||new Date().toLocaleDateString("sv-SE").slice(0,7));
            button(period,"View month",()=>{
                if (!month.value) throw Error("Choose a month.");
                location.search=new URLSearchParams({month:month.value}).toString();
            });
            const [year,n]=month.value.split("-").map(Number);
            const end=new Date(year,n,0).getDate();
            const data=await request(url+"?"+new URLSearchParams({start:month.value+"-01",end:month.value+"-"+end}));
            LearningViews.calendar(period, month.value, data.events);
            list("Academic calendar",data.events,(p,r)=>card(p,r.title,{Subject:r.subject,Type:r.type,Starts:dates(r.starts_at),Ends:dates(r.ends_at),Description:r.description}));
            const p=panel("Personal event"), title=input(p,"Event title"), start=input(p,"Starts at","datetime-local");
            button(p,"Add personal event",()=>refreshAfter(()=>{
                if (!start.value) throw Error("Choose a start date and time.");
                return post(url+"personal/",{title:title.value,starts_at:new Date(start.value).toISOString()});
            },"Personal event added."));
        } else if (page==="notifications" || page==="announcements") {
            if (page==="announcements") {
                const url=communications+"student/bulletins/";
                const school=await request(url);
                list("School announcements · "+school.unread_count+" unread",school.announcements,(p,r)=>{
                    const body=card(p,r.title,{Message:r.content,Published:dates(r.published_at),Status:r.is_read?"Read":"Unread"});
                    if (!r.is_read) button(body,"Mark read",()=>refreshAfter(()=>post(url+r.id+"/read/"),"Marked as read."));
                });
            }
            const url=communications+(page==="notifications"?"notifications/":"student/announcements/");
            const d=page==="notifications" ? await GabayAPI.notificationDirectory(url, schoolId) : await request(url);
            LearningViews.summary(workspace, [
                [page === "notifications" ? "Notifications" : "Class announcements", d[page].length, "bell"],
                ["Unread", d.unread_count, "envelope"],
                ["Read", d[page].filter(r => r.is_read).length, "envelope-open"]
            ]);
            const p=list("Unread: "+d.unread_count,d[page],(p,r)=>{
                const b=card(p,r.title,{Message:r.message||r.content,Published:dates(r.published_at||r.created_at),Status:r.is_read?"Read":"Unread"});
                if (!r.is_read) button(b,"Mark read",()=>refreshAfter(()=>post(url+(r.version_id||r.id)+"/read/"),"Marked as read."));
            });
            if (page==="notifications" && d.unread_count) button(p,"Mark all as read",()=>refreshAfter(()=>post(url+"read-all/"),"All notifications marked as read."));
        } else if (page==="settings") {
            const d=await request(profile), p=panel("Profile");
            const first=input(p,"First name","text",d.user.first_name), last=input(p,"Last name","text",d.user.last_name);
            button(p,"Save profile",()=>refreshAfter(()=>request(profile,{method:"PATCH",body:{first_name:first.value,last_name:last.value}}),"Profile saved."));
            const preferencesUrl="/api/accessibility/student/preferences/";
            const prefs=(await request(preferencesUrl)).preferences;
            const access=panel("Accessibility preferences");
            const size=input(access,"Text size (%)","number",prefs.text_size);
            size.min=100; size.max=200;
            const language=input(access,"Preferred language code","text",prefs.preferred_language);
            const aloud=input(access,"Enable read-aloud","checkbox");
            aloud.checked=prefs.read_aloud_enabled;
            const rate=input(access,"Speech rate","number",prefs.speech_rate);
            rate.min=0.5; rate.max=2; rate.step=0.01;
            button(access,"Save preferences",()=>refreshAfter(async ()=>{
                const saved=await request(preferencesUrl,{method:"PATCH",body:{text_size:Number(size.value),preferred_language:language.value,read_aloud_enabled:aloud.checked,speech_rate:Number(rate.value)}});
                document.documentElement.style.fontSize=saved.preferences.text_size+"%";
            },"Preferences saved."));
            const security=panel("Change password");
            security.id="studentSecurityPanel";
            const current=input(security,"Current password","password"), next=input(security,"New password","password"), confirm=input(security,"Confirm password","password");
            button(security,"Change password",()=>refreshAfter(()=>post("/api/auth/student/change-password/",{current_password:current.value,new_password:next.value,confirm_password:confirm.value}),"Password changed."));
        }
        filter();
    }
    try {
        const me=await request("/api/auth/me/");
        schoolId=me.active_school_id;
        privateUploadsAvailable=me.private_uploads_available !== false;
        if (!Number.isInteger(schoolId)) throw Error("Select your school workspace first.");
        const [d, access, dashboard] = await Promise.all([
            request(profile),
            request("/api/accessibility/student/preferences/"),
            page === "dashboard" ? dashboardData() : null
        ]);
        document.documentElement.style.fontSize=access.preferences.text_size+"%";
        document.querySelector(".student-school-label span").textContent=d.school.name;
        document.querySelector(".student-profile-menu-header strong").textContent=d.user.full_name||d.user.email;
        const toggle=document.querySelector("#studentProfileButton"), menu=document.querySelector("#studentProfileMenu");
        const chooser=element("a","Switch workspace",menu);
        chooser.href="/pages/auth/login.html";
        chooser.className="student-profile-menu-item";
        const close=()=>{menu.hidden=true;toggle.setAttribute("aria-expanded","false");};
        toggle.onclick=()=>{menu.hidden=!menu.hidden;toggle.setAttribute("aria-expanded",String(!menu.hidden));};
        document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){close();toggle.focus();}});
        document.addEventListener("click",e=>{if(!e.target.closest("#studentProfileWrapper"))close();});
        document.querySelector("#studentLogout").onclick=async ()=>{try { await GabayAPI.logout();location.replace("/pages/auth/login.html"); } catch(e){status.textContent=e.message;}};
        await render(dashboard); status.textContent=d.school.name;
    } catch(error) { status.textContent=error.message; }
})();
