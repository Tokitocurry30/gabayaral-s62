"use strict";
(async () => {
    const main=document.querySelector("#adminWorkspace");
    const status=document.querySelector("#adminPageStatus");
    const page=document.body.dataset.gaPage.replace(".html","");
    const academic="/api/academics/";
    const admin="/api/auth/school-admin/";
    const resources=["grade-levels","sections","subjects","subject-offerings","teacher-assignments","section-enrollments","subject-enrollments"];
    let schoolId;
    const api=(path,options={})=>GabayAPI.request(path,{...options,schoolId});
    const post=(path,body)=>api(path,{method:"POST",body});
    const records=async(kind,state="ACTIVE")=>(await api(academic+"management/"+kind+"/?status="+state)).records;
    function el(parent,tag,text) {
        const node=document.createElement(tag);
        if(text!=null)node.textContent=text;
        parent.append(node);
        return node;
    }
    function summary(kind, values) {
        const grid = el(main, "div");
        grid.className = "sa-" + kind + "-summary";
        for (const [label, count] of Object.entries(values)) {
            const card = el(grid, "div");
            card.className = grid.className + "-card";
            el(card, "span", label);
            el(card, "strong", count);
        }
    }
    const surfaces = {
        "school-profile": "sa-profile-card",
        "school-setup": "sa-wizard-card",
        "copy-subjects": "sa-copy-card",
        "teacher-replacement": "sa-replacement-section",
        "student-enrollments": "sa-enrollment-section",
        "parent-codes": "sa-parent-code-section",
        "student-codes": "sa-student-code-section",
        "archives": "sa-archive-section",
        "easy-access": "ea-card",
        "deactivation-request": "sa-deactivation-card"
    };
    function panel(title) {
        const box=el(main,"section");
        box.className = surfaces[page] || "sa-panel";
        const header = el(box, "div");
        header.className = "sa-panel-header";
        el(header, "h2", title);
        return box;
    }
    function input(box,title,type="text",value="") {
        const label=el(el(box,"p"),"label",title+" ");
        const node=el(label,"input");
        node.type=type;node.value=value;
        return node;
    }
    function select(box,title,rows,describe,id=r=>r.id) {
        const label=el(el(box,"p"),"label",title+" ");
        const node=el(label,"select");
        for(const row of rows)node.add(new Option(describe(row),id(row)));
        return node;
    }
    function button(box,label,work) {
        const node=el(box,"button",label);
        node.type="button";
        node.onclick=async()=>{
            node.disabled=true;
            try {await work();} catch(e){status.textContent=e.message;}
            finally{node.disabled=false;}
        };
    }
    async function saved(work,message) {
        await work();
        try {await render();status.textContent=message;}
        catch(e){status.textContent=message+" Refresh failed: "+e.message;}
    }
    function directory(title,rows,describe) {
        const box=panel(title);
        if(!rows.length)el(box,"p","No records.");
        for(const r of rows)el(box,"p",describe(r));
        return box;
    }
    async function users(role) {
        const rows=[];
        for(let page=1;;page++){
            const result=await api(admin+"users/?role="+role+"&page_size=100&page="+page);
            rows.push(...result.users);
            if(!result.pagination.has_next)return rows;
        }
    }
    const username=r=>r.full_name||r.email;
    const lookup=(rows,id)=>rows.find(r=>r.id===id);
    async function catalogue() {
        const [grades,sections,subjects,offers]=await Promise.all(resources.slice(0,4).map(k=>records(k)));
        const sectionName=r=>(lookup(grades,r.grade_level_id)?.name||"Grade")+" · "+r.name;
        const offeringName=r=>(lookup(subjects,r.subject_id)?.name||"Subject")+" · "+(lookup(sections,r.section_id)?sectionName(lookup(sections,r.section_id)):"Section "+r.section_id);
        return {grades,sections,subjects,offers,sectionName,offeringName};
    }
    async function enrollments() {
        const [c,students,places,enrolled]=await Promise.all([catalogue(),users("STUDENT"),records("section-enrollments","ALL"),records("subject-enrollments","ALL")]);
        const studentName=id=>{const r=students.find(x=>x.membership_id===id);return r?username(r):"Membership "+id;};
        const placeName=r=>studentName(r.membership_id)+" · "+(lookup(c.sections,r.section_id)?.name||"Section "+r.section_id);
        const offerName=id=>lookup(c.offers,id)?c.offeringName(lookup(c.offers,id)):"Offering "+id;
        summary("enrollment", {
            Students: students.length,
            "Active placements": places.filter(row => row.is_active).length,
            "Active enrollments": enrolled.filter(row => row.is_active).length,
            "Subject offerings": c.offers.length
        });
        directory("Students",students,r=>username(r)+" · "+r.membership_status);
        const add=panel("Place student in a section");
        const student=select(add,"Student",students.filter(r=>r.membership_status==="ACTIVE"&&r.is_active),username,r=>r.membership_id);
        const section=select(add,"Section",c.sections,c.sectionName);
        button(add,"Create placement",()=>saved(()=>post(academic+"section-enrollments/",{membership_id:Number(student.value),section_id:Number(section.value)}),"Placement created."));
        const join=panel("Enroll in a subject");
        const place=select(join,"Placement",places.filter(r=>r.is_active),placeName);
        const offer=select(join,"Offering",[],c.offeringName);
        function options() {
            offer.replaceChildren();
            const p=lookup(places,Number(place.value));
            if(p)for(const o of c.offers.filter(o=>o.section_id===p.section_id))offer.add(new Option(c.offeringName(o),o.id));
        }
        place.onchange=options;options();
        button(join,"Enroll student",()=>saved(()=>post(academic+"subject-enrollments/",{section_enrollment_id:Number(place.value),subject_offering_id:Number(offer.value)}),"Student enrolled."));
        for(const [kind,rows,describe] of [["section-enrollments",places,placeName],["subject-enrollments",enrolled,r=>(lookup(places,r.section_enrollment_id)?placeName(lookup(places,r.section_enrollment_id)):"Placement "+r.section_enrollment_id)+" · "+offerName(r.subject_offering_id)]]) {
            const p=panel(kind==="section-enrollments"?"Section placements":"Subject enrollments");
            const reason=input(p,"Reason for status change");
            for(const row of rows){
                const entry=el(p,"article");
                el(entry,"p",describe(row)+" · "+(row.is_active?"Active":"Archived"));
                const act=row.is_active?"ARCHIVE":"RESTORE";
                button(entry,act==="ARCHIVE"?"Archive":"Restore",()=>saved(()=>post(academic+"management/"+kind+"/"+row.id+"/",{action:act,reason:reason.value}),"Status updated."));
            }
        }
    }
    async function codes() {
        const student=page==="student-codes",type=student?"STUDENT":"PARENT";
        const [c,data]=await Promise.all([catalogue(),api(academic+"access-codes/")]);
        const codesForPage = data.codes.filter(row => row.code_type === type);
        const active = codesForPage.filter(row => row.is_active).length;
        summary(student ? "student-code" : "parent-code", {
            [student ? "Subject offerings" : "Sections"]: student ? c.offers.length : c.sections.length,
            "Issued codes": codesForPage.length,
            "Active codes": active,
            "Inactive codes": codesForPage.length - active
        });
        const box=panel("Generate access code");
        const target=select(box,student?"Subject offering":"Section",student?c.offers:c.sections,student?c.offeringName:c.sectionName);
        async function generate(work) {
            const r=await work();
            await render();
            const output=panel("New code");
            el(output,"code",r.access_code);
            status.textContent="Code generated. Share it with the intended recipient.";
        }
        button(box,"Generate code",()=>generate(()=>post(academic+"access-codes/",{code_type:type,target_id:Number(target.value)})));
        const list=panel("Issued codes");
        const reason=input(list,"Reason for change");
        for(const r of codesForPage){
            const row=el(list,"article");
            el(row,"p",[r.subject,r.section,r.status,r.expires_at].filter(Boolean).join(" · "));
            if(r.is_active){
                const change=action=>post(academic+"access-codes/"+r.id+"/change/",{action,reason:reason.value});
                button(row,"Revoke",()=>saved(()=>change("REVOKE"),"Code revoked."));
                button(row,"Regenerate",()=>generate(()=>change("REGENERATE")));
            }
        }
    }
    async function copySubjects() {
        const c=await catalogue();
        const p=panel("Copy offerings between sections");
        const source=select(p,"Source section",c.sections,c.sectionName);
        const dest=select(p,"Destination section",c.sections,c.sectionName);
        const choices=select(p,"Offerings",[],c.offeringName);
        choices.multiple=true;
        function fill(){choices.replaceChildren();for(const r of c.offers.filter(o=>o.section_id===Number(source.value)))choices.add(new Option(c.offeringName(r),r.id));}
        fill();source.onchange=fill;
        const preview=el(p,"div");
        button(p,"Preview copy",async()=>{
            preview.replaceChildren();
            const body={source_section_id:Number(source.value),destination_section_id:Number(dest.value),subject_offering_ids:Array.from(choices.selectedOptions,o=>Number(o.value))};
            const result=await post(academic+"copy-subjects/",{...body,preview:true});
            el(preview,"p",result.ready_to_copy+" offerings ready to copy from "+result.source_section+" to "+result.destination_section+".");
            if(result.ready_to_copy)button(preview,"Confirm previewed copy",()=>saved(()=>post(academic+"copy-subjects/",{...body,preview:false}),"Offerings copied."));
        });
    }
    async function assignments() {
        const [c,teachers,assignments]=await Promise.all([catalogue(),users("TEACHER"),records("teacher-assignments")]);
        summary("replacement", {
            Teachers: teachers.length,
            "Current assignments": assignments.length,
            "Subject offerings": c.offers.length,
            Sections: c.sections.length
        });
        const p=panel("Replace assigned teacher");
        const assignment=select(p,"Current assignment",assignments,r=>{
            const t=teachers.find(x=>x.membership_id===r.membership_id),o=lookup(c.offers,r.subject_offering_id);
            return (t?username(t):"Teacher "+r.membership_id)+" · "+(o?c.offeringName(o):r.subject_offering_id);
        });
        const teacher=select(p,"Replacement teacher",teachers.filter(r=>r.is_active&&r.membership_status==="ACTIVE"),username,r=>r.membership_id);
        const reason=input(p,"Reason");
        button(p,"Replace teacher",()=>saved(()=>post(admin+"replace-teacher/",{id:Number(assignment.value),membership_id:Number(teacher.value),reason:reason.value}),"Teacher replaced."));
    }
    async function setup() {
        const c=await catalogue(),p=panel("Academic setup");
        const actions = el(p, "div");
        actions.className = "sa-quick-actions";
        for (const [label, path, icon] of [
            ["Grade levels", "grade-levels", "layers"],
            ["Sections", "sections", "grid"],
            ["Subjects", "subject-library", "book"],
            ["Offerings", "subject-offerings", "journal-check"]
        ]) {
            const link = el(actions, "a");
            link.href = path + ".html";
            link.className = "sa-quick-action";
            el(link, "i").className = "bi bi-" + icon;
            el(link, "span", label);
        }
        const change=panel("Edit an unused offering");
        const offer=select(change,"Offering",c.offers,c.offeringName);
        const subject=select(change,"Subject",c.subjects,r=>r.name);
        const section=select(change,"Section",c.sections,c.sectionName);
        function current(){const row=lookup(c.offers,Number(offer.value));if(row){subject.value=row.subject_id;section.value=row.section_id;}}
        current();offer.onchange=current;
        const reason=input(change,"Reason");
        button(change,"Update offering",()=>saved(()=>post(admin+"edit-offering/",{id:Number(offer.value),subject_id:Number(subject.value),section_id:Number(section.value),reason:reason.value}),"Offering updated."));
    }
    async function render() {
        main.replaceChildren();
        if(page==="student-enrollments")return enrollments();
        if(page==="student-codes"||page==="parent-codes")return codes();
        if(page==="copy-subjects")return copySubjects();
        if(page==="teacher-replacement")return assignments();
        if(page==="school-setup")return setup();
        if(page==="school-profile"){
            const r=await api(admin+"profile/"),p=panel("School information");
            const preview = el(main, "aside");
            preview.className = "sa-school-preview";
            const logo = el(preview, "div");
            logo.className = "sa-logo-preview";
            el(logo, "i").className = "bi bi-building";
            const heading = el(preview, "h2", r.name);
            for (const [label, value] of [["School code", r.code], ["Status", r.is_active ? "Active" : "Inactive"]]) {
                const detail = el(preview, "div");
                detail.className = "sa-profile-detail";
                el(detail, "span", label);
                el(detail, "strong", value);
            }
            const name=input(p,"School name","text",r.name);
            name.oninput = () => { heading.textContent = name.value.trim() || r.name; };
            button(p,"Save school name",()=>saved(()=>api(admin+"profile/",{method:"PATCH",body:{name:name.value}}),"School profile saved."));
        } else if(page==="archives"){
            const groups=await Promise.all(resources.map(kind=>records(kind,"ARCHIVED")));
            const resourceLabel = kind => kind.replaceAll("-", " ").replace(/^./, char => char.toUpperCase());
            summary("archive", Object.fromEntries(resources.map((kind, i) => [resourceLabel(kind), groups[i].length])));
            resources.forEach((kind,i)=>{
                const p=panel(resourceLabel(kind));
                if(!groups[i].length){el(p,"p","No archived records.");return;}
                const reason=input(p,"Restore reason");
                for(const row of groups[i]){
                    const box=el(p,"article");el(box,"p",row.name||kind+" #"+row.id);
                    button(box,"Restore",()=>saved(()=>post(academic+"management/"+kind+"/"+row.id+"/",{action:"RESTORE",reason:reason.value}),"Record restored."));
                }
            });
        } else if(page==="deactivation-request"){
            const url="/api/platform/school/workspace-requests/",data=await api(url);
            summary("deactivation", {
                Requests: data.requests.length,
                Pending: data.requests.filter(r => r.status === "PENDING").length,
                Approved: data.requests.filter(r => r.status === "APPROVED").length
            });
            directory("Request history",data.requests,r=>[r.status,r.reason,r.created_at].filter(Boolean).join(" · "));
            const box=panel("Request platform review"),reason=input(box,"Reason for deactivation");
            button(box,"Submit for review",()=>saved(()=>post(url,{reason:reason.value}),"Request submitted for review."));
        } else if(page==="easy-access"){
            const url="/api/accessibility/school-admin/preferences/",r=(await api(url)).preferences,p=panel("Accessibility preferences");
            const size=input(p,"Text size (%)","number",r.text_size),lang=input(p,"Preferred language code","text",r.preferred_language);
            const rate=input(p,"Speech rate","number",r.speech_rate),aloud=input(p,"Enable read aloud","checkbox");aloud.checked=r.read_aloud_enabled;
            button(p,"Save preferences",()=>saved(async()=>{
                const result=await api(url,{method:"PATCH",body:{text_size:Number(size.value),preferred_language:lang.value,speech_rate:Number(rate.value),read_aloud_enabled:aloud.checked}});
                document.documentElement.style.fontSize=result.preferences.text_size+"%";
            },"Preferences saved."));
        }
    }
    try{
        schoolId=(await api("/api/auth/me/")).active_school_id;
        if(!Number.isInteger(schoolId))throw Error("Select a school workspace.");
        const [prefs] = await Promise.all([
            api("/api/accessibility/school-admin/preferences/"),
            initializeSchoolTools(schoolId, status)
        ]);
        document.documentElement.style.fontSize=prefs.preferences.text_size+"%";
        await render();status.textContent="";
    }catch(e){main.replaceChildren();status.textContent=e.message;}
})();
