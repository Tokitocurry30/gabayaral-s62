"use strict";
(async () => {
    const page = document.body.dataset.parentPage;
    const main = document.querySelector("#guardianContent");
    const status = document.querySelector("#status");
    const accountMenu = document.querySelector("#parentProfile");
    document.addEventListener("click", event => {
        if (!accountMenu.contains(event.target)) accountMenu.open = false;
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && accountMenu.open) {
            accountMenu.open = false;
            accountMenu.querySelector("summary").focus();
        }
    });
    const search = document.querySelector("#parentSearch");
    function filterRecords() {
        const query = search.value.trim().toLowerCase();
        for (const record of main.querySelectorAll("article")) {
            record.hidden = !record.textContent.toLowerCase().includes(query);
        }
    }
    search?.addEventListener("input", filterRecords);
    const family = "/api/communications/parent/";
    const links = "/api/guardians/parent/";
    const profileUrl = "/api/auth/parent/profile/";
    const prefsUrl = "/api/accessibility/parent/preferences/";
    let schoolId, profile, prefs, children, selected;
    const api = (url, options = {}) => GabayAPI.request(url, {...options, schoolId});
    function node(parent, tag, text) {
        const el = document.createElement(tag);
        if (text != null) el.textContent = text;
        parent.append(el);
        return el;
    }
    function panel(title) {
        const section = node(main,"section");
        section.className = "parent-panel";
        const header = node(section, "header");
        header.className = "parent-panel-header";
        node(header,"h2",title);
        return section;
    }
    function list(title, records, display) {
        const section = panel(title);
        if (!records.length) node(section,"p","No records to display.");
        records.forEach(record => display(section,record));
        return section;
    }
    function item(section,title,fields) {
        const row = node(section,"article");
        node(row,"h3",title);
        for (const [key,value] of Object.entries(fields)) {
            if (value != null && value !== "") node(row,"p",key+": "+value);
        }
        return row;
    }
    function field(section,title,type,value="") {
        const wrap = node(section,"p");
        const label = node(wrap,"label",title+" ");
        const el = node(label,"input");
        el.type=type;
        el.value=value;
        return el;
    }
    function action(section,label,work,message) {
        const button=node(section,"button",label);
        button.type="button";
        button.onclick=async () => {
            button.disabled=true;
            try {
                await work();
                try { await render(); status.textContent=message; }
                catch (e) { status.textContent=message+" Refresh failed: "+e.message; }
            } catch (e) { status.textContent=e.message; }
            finally { button.disabled=false; }
        };
    }
    const post=(url,body={})=>api(url,{method:"POST",body});
    const date=value=>value ? new Date(value).toLocaleString() : "";
    const name=child=>child.student_name || "Student "+child.student_id;
    function showChildren() {
        list("Linked children",children,(p,c)=>{
            const row=item(p,name(c),{"Grade level":c.grade_level,Section:c.section,Relationship:c.relationship});
            const link=node(row,"a","View progress");
            link.href="child-progress.html?child="+c.guardian_link_id;
        });
    }
    function notices(data) {
        list("School announcements",data.announcements,(p,r)=>item(p,r.title,{Message:r.content,Published:date(r.published_at)}));
    }
    function inbox(data,interactive) {
        const section=list("Notifications · "+data.unread_count+" unread",data.notifications,(p,r)=>{
            const row=item(p,r.title,{Message:r.message,Received:date(r.created_at),Status:r.is_read?"Read":"Unread"});
            if (interactive && !r.is_read) action(row,"Mark read",()=>post(family+"notifications/"+r.id+"/read/"),"Marked as read.");
        });
        if (interactive && data.unread_count) action(section,"Mark all read",()=>post(family+"notifications/read-all/"),"All notifications marked as read.");
    }
    async function settings() {
        const p=panel("Profile");
        const first=field(p,"First name","text",profile.user.first_name);
        const last=field(p,"Last name","text",profile.user.last_name);
        node(p,"p",profile.user.email);
        action(p,"Save profile",async()=>{profile=await api(profileUrl,{method:"PATCH",body:{first_name:first.value,last_name:last.value}});},"Profile saved.");
        const access=panel("Accessibility preferences");
        const size=field(access,"Text size (%)","number",prefs.text_size);
        const lang=field(access,"Language code","text",prefs.preferred_language);
        const speech=field(access,"Speech rate","number",prefs.speech_rate);
        const aloud=field(access,"Read aloud enabled","checkbox");
        aloud.checked=prefs.read_aloud_enabled;
        action(access,"Save preferences",async()=>{
            const response=await api(prefsUrl,{method:"PATCH",body:{text_size:Number(size.value),preferred_language:lang.value,speech_rate:Number(speech.value),read_aloud_enabled:aloud.checked}});
            prefs=response.preferences;
            document.documentElement.style.fontSize=prefs.text_size+"%";
        },"Preferences saved.");
        const security=panel("Account security");
        const current=field(security,"Current password","password");
        const next=field(security,"New password","password");
        const confirm=field(security,"Confirm password","password");
        action(security,"Change password",()=>post("/api/auth/parent/change-password/",{current_password:current.value,new_password:next.value,confirm_password:confirm.value}),"Password changed.");
    }
    async function render() {
        await renderContent();
        if (search) filterRecords();
    }
    async function renderContent() {
        main.replaceChildren();
        const summary = document.querySelector("#guardianSummary");
        if (summary) summary.replaceChildren();
        const childUrl=selected && family+"children/"+selected.guardian_link_id+"/";
        if (page==="settings") return settings();
        if (page==="connections") {
            const data=await api(links+"connection-requests/");
            const p=panel("Request a connection");
            const code=field(p,"School-issued section code","text");
            const placement=field(p,"School-issued student placement reference","text");
            const relationship=field(p,"Relationship to student","text");
            action(p,"Submit request",()=>post("/api/academics/parent/section-code/",{access_code:code.value,section_enrollment_id:Number(placement.value),relationship:relationship.value}),"Connection request submitted for verification.");
            list("My requests",data.requests,(section,r)=>item(section,"Request "+r.id,{Status:r.status,Relationship:r.relationship,Requested:date(r.created_at)}));
            return;
        }
        if (page==="notifications" || page==="dashboard") {
            const [notifications, bulletins] = await Promise.all([
                GabayAPI.notificationDirectory(family+"notifications/", schoolId),
                api(family+"bulletins/")
            ]);
            inbox(notifications,page==="notifications");
            if (summary) {
                notices(bulletins);
                const stats = [
                    ["Linked children", children.length, "people", "blue"],
                    ["Unread notifications", notifications.unread_count, "bell", "amber"],
                    ["School announcements", bulletins.announcements.length, "megaphone", "teal"]
                ];
                for (const [label, count, symbol, color] of stats) {
                    const card = node(summary, "article");
                    card.className = "parent-stat-card";
                    const top = node(card, "div");
                    top.className = "parent-stat-top";
                    const icon = node(top, "span");
                    icon.className = "parent-stat-icon " + color;
                    icon.setAttribute("aria-hidden", "true");
                    node(icon, "i").className = "bi bi-" + symbol;
                    node(top, "span", label).className = "parent-stat-label";
                    node(card, "strong", count).className = "parent-stat-number";
                }
            }
            if (page==="notifications") { notices(bulletins); return; }
        }
        if (page==="announcements") notices(await api(family+"bulletins/"));
        if (page==="dashboard" || page==="children") showChildren();
        if (!selected) {node(main,"p","Academic records become available after the school verifies a connection.");return;}
        if (page==="children" || page==="child-progress") {
            const d=await api(childUrl+"offerings/");
            list("Subject offerings",d.offerings,(p,r)=>item(p,r.subject,{Section:r.section,Teacher:r.teacher?.name,Submitted:r.progress.submitted_activities,Pending:r.progress.pending_activities,Overdue:r.progress.overdue_activities}));
        }
        if (page==="dashboard" || page==="child-progress") {
            const [tasks,grades]=await Promise.all([api(childUrl+"activities/"),api(childUrl+"grades/")]);
            list("Academic activities",tasks.activities,(p,r)=>item(p,r.title,{Subject:r.subject,Status:r.status,Due:date(r.due_at)}));
            list("Released grades and feedback",grades.grades,(p,r)=>item(p,r.title,{Subject:r.subject,Grade:r.grade_released?r.score+" / "+r.max_score:null,Feedback:r.feedback_released?r.feedback:null}));
        }
        if (["announcements","dashboard","acknowledgments"].includes(page)) {
            const data=await api(childUrl+"announcements/");
            const rows=page==="acknowledgments"?data.announcements.filter(r=>r.requires_parent_acknowledgment):data.announcements;
            list("Child announcements",rows,(p,r)=>{
                const row=item(p,r.title,{Message:r.content,Published:date(r.published_at),Acknowledged:date(r.acknowledged_at)});
                if (r.acknowledgment_pending) action(row,"Acknowledge",()=>post(childUrl+"announcements/"+r.version_id+"/acknowledge/"),"Acknowledgment received.");
            });
            if (page==="acknowledgments") {
                const d=await api(childUrl+"acknowledgments/");
                list("Acknowledgment receipts",d.receipts,(p,r)=>item(p,"Announcement "+r.announcement_id,{Version:r.version_number,Acknowledged:date(r.acknowledged_at)}));
            }
        }
        if (page==="calendar") {
            const controls=panel("Calendar dates");
            const month=field(controls,"Month","month",new URLSearchParams(location.search).get("month")||new Date().toLocaleDateString("sv-SE").slice(0,7));
            const change=node(controls,"button","View month");
            change.onclick=()=>{if(month.value)location.search=new URLSearchParams({month:month.value,child:selected.guardian_link_id});};
            const [year,n]=month.value.split("-").map(Number);
            const end=new Date(year,n,0).getDate();
            const d=await api(childUrl+"calendar/?"+new URLSearchParams({start:month.value+"-01",end:month.value+"-"+end}));
            list("Academic calendar",d.events,(p,r)=>item(p,r.title,{Subject:r.subject,Type:r.type,Starts:date(r.starts_at)}));
        }
    }
    document.querySelector("#signOut").onclick=async()=>{
        try {await GabayAPI.logout();location.replace("/pages/auth/login.html");}
        catch(e){status.textContent=e.message;}
    };
    try {
        schoolId=(await api("/api/auth/me/")).active_school_id;
        if(!Number.isInteger(schoolId)) throw Error("Choose a school workspace.");
        const [account,access,roster]=await Promise.all([api(profileUrl),api(prefsUrl),api(links+"children/")]);
        profile=account; prefs=access.preferences; children=roster.children;
        document.documentElement.style.fontSize=prefs.text_size+"%";
        document.querySelector("#guardianSchool").textContent=profile.school.name;
        const wanted=new URLSearchParams(location.search).get("child");
        selected=wanted?children.find(c=>String(c.guardian_link_id)===wanted):children[0];
        if(wanted&&!selected) throw Error("This child connection is unavailable.");
        if(selected) {
            for (const link of document.querySelectorAll(".side-nav a[href]")) {
                const target=new URL(link.href);
                if (["connections.html","settings.html","notifications.html"].includes(target.pathname.split("/").pop())) continue;
                target.searchParams.set("child",selected.guardian_link_id);
                link.href=target.href;
            }
        }
        if(children.length && !["settings","connections","notifications"].includes(page)) {
            const label=node(document.querySelector("#childrenSelector"),"label","Child ");
            const select=node(label,"select");
            children.forEach(c=>select.add(new Option(name(c)+" · "+c.grade_level+" · "+c.section,c.guardian_link_id)));
            select.className = "form-select";
            select.value=selected.guardian_link_id;
            select.onchange=()=>{const params=new URLSearchParams(location.search);params.set("child",select.value);location.search=params;};
        }
        await render();
        status.textContent=selected&&!["settings","connections","notifications"].includes(page)?name(selected):profile.school.name;
    } catch(e){main.replaceChildren();status.textContent=e.message;}
})();
