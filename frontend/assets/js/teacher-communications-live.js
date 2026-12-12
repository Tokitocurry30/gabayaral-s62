"use strict";
TeacherPage.start(async ({id,node,button,details,row,option,request,status})=>{
    const base="/api/communications/teacher/announcements/";
    const date=v=>v?new Date(v).toLocaleString():"Awaiting";
    const required=a=>a.requires_parent_acknowledgment?"Required":"Optional";
    const audiences=a=>a.audiences.map(x=>x.subject+" / "+x.section).join(", ");
    function filters(prefix,clear,render) {
        const search=id(prefix+"Search"),top=id(prefix+"TopbarSearch");
        for(const input of [search,top]) input.oninput=()=>{search.value=top.value=input.value;render();};
        id(clear).onclick=()=>{
            search.value=top.value="";
            document.querySelectorAll("select[id$='Filter']").forEach(s=>s.selectedIndex=0);
            render();
        };
        document.querySelectorAll("select[id$='Filter']").forEach(el=>el.onchange=render);
    }
    if(id("teacherClearPostForm")) {
        const form=id("teacherClearPostForm"),title=id("teacherClearPostTitle"),content=id("teacherClearPostContent");
        const audience=id("liveAudience"),ack=id("liveRequireAck"),publish=id("livePublish");
        const result=id("teacherClearPostResults");
        for(const c of (await request("/api/academics/teacher/my-classes/")).classes)
            option(audience,c.subject_offering_id,[c.subject,c.grade_level,c.section].join(" / "));
        function validate() {
            const missing=[];
            if(!title.value.trim()) missing.push("Enter an announcement title.");
            if(!content.value.trim()) missing.push("Enter announcement content.");
            if(!audience.selectedOptions.length) missing.push("Select an assigned offering.");
            result.textContent=missing.join(" ")||"Ready for Teacher review and publication.";
            return !missing.length;
        }
        form.onsubmit=e=>{e.preventDefault();validate();};
        id("teacherClearPostRunCheck").onclick=e=>{e.preventDefault();validate();};
        content.oninput=()=>id("teacherClearPostCharacterCount").textContent=content.value.length+" characters";
        id("teacherClearPostReset").onclick=e=>{e.preventDefault();form.reset();content.oninput();result.textContent="Draft cleared.";};
        publish.onclick=async()=>{
            if(publish.disabled||!validate())return;
            publish.disabled=true;
            try {
                await request(base,{method:"POST",body:{title:title.value.trim(),content:content.value,
                    subject_offering_ids:Array.from(audience.selectedOptions,o=>Number(o.value)),requires_parent_acknowledgment:ack.checked}});
                form.reset();content.oninput();result.textContent="Announcement published.";
                const link=node("a","View published announcements");link.href="announcements.html";result.append(" ",link);
            } catch(e){result.textContent=e.message;} finally{publish.disabled=false;}
        };
        return;
    }
    const announcements=(await request(base)).announcements;
    if(id("teacherAnnouncementTableBody")) {
        const prefix="teacherAnnouncement",f=s=>id(prefix+s);
        const targets=new Map(announcements.flatMap(a=>a.audiences.map(x=>[x.id,x.subject+" / "+x.section])));
        for(const [key,label] of targets) option(f("AudienceFilter"),key,label);
        f("Total").textContent=announcements.length;
        f("Read").textContent=announcements.filter(a=>a.requires_parent_acknowledgment).length;
        f("Unread").textContent=announcements.filter(a=>!a.requires_parent_acknowledgment).length;
        f("Scopes").textContent=targets.size;
        function render(){
            const term=f("Search").value.trim().toLowerCase(),aud=f("AudienceFilter").value,state=f("ReadFilter").value;
            const body=f("TableBody");body.replaceChildren();
            for(const a of announcements){
                if(aud!=="all"&&!a.audiences.some(x=>String(x.id)===aud))continue;
                if(state!=="all"&&(state==="read")!==a.requires_parent_acknowledgment)continue;
                if(![a.title,a.content,audiences(a)].join(" ").toLowerCase().includes(term))continue;
                row(body,[a.title,audiences(a),a.version_number,date(a.published_at),required(a),button("Details",()=>details(a.title,
                    [["Content",a.content],["Audience",audiences(a)],["Version",a.version_number],["Published",date(a.published_at)],["Acknowledgment",required(a)]]))]);
            }
            f("Empty").hidden=body.rows.length>0;f("RecordCount").textContent=body.rows.length+" announcements";
        }
        filters(prefix,prefix+"Clear",render);render();return;
    }
    const prefix="teacherParentAck",f=s=>id(prefix+s),select=id("liveAckVersion");
    const versions=announcements.filter(a=>a.requires_parent_acknowledgment);
    for(const a of versions)option(select,a.version_id,a.title+" (v"+a.version_number+")");
    let roster=[],version=null,serial=0;
    function render(){
        const body=f("TableBody");body.replaceChildren();
        const term=f("Search").value.toLowerCase().trim(),state=f("StatusFilter").value;
        for(const r of roster){
            const label=r.is_acknowledged?"ACKNOWLEDGED":"AWAITING";
            if(state!=="all"&&state!==label)continue;
            if(![r.guardian_name,r.student_name,r.section,version.title].join(" ").toLowerCase().includes(term))continue;
            row(body,[version.title,version.version_number,r.guardian_name,r.student_name,r.section,label,date(r.acknowledged_at),
                button("Details",()=>details(version.title,[["Guardian",r.guardian_name],["Linked student",r.student_name],["Section",r.section],["Acknowledgment",label],["Version",version.version_number]]))]);
        }
        f("Total").textContent=roster.length;f("Acknowledged").textContent=roster.filter(r=>r.is_acknowledged).length;
        f("Awaiting").textContent=roster.filter(r=>!r.is_acknowledged).length;f("Announcements").textContent=versions.length;
        f("Empty").hidden=body.rows.length>0;f("RecordCount").textContent=body.rows.length+" records";
    }
    async function load(){
        const token=++serial;version=versions.find(a=>String(a.version_id)===select.value);
        roster=[];render();if(!version)return;
        try{const data=await request(base+version.version_id+"/acknowledgments/");if(token===serial){roster=data.guardians;render();}}
        catch(e){if(token===serial)status.textContent=e.message;}
    }
    filters(prefix,prefix+"ClearFilters",render);select.onchange=load;await load();
});
