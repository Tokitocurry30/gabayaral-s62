"use strict";
window.TeacherPage = (() => {
    const id = name => document.getElementById(name);
    function node(tag, text, className) {
        const el = document.createElement(tag);
        if (text != null) el.textContent = text;
        if (className) el.className = className;
        return el;
    }
    function button(text, action) {
        const el = node("button", text, "btn-ga btn-ga-outline");
        el.type = "button";
        el.addEventListener("click", action);
        return el;
    }
    function option(select, value, label) { select.add(new Option(label, value)); }
    function details(title, fields) {
        const dialog = node("dialog");
        dialog.style.cssText = "border:0;border-radius:12px;padding:1.5rem;width:min(92vw,38rem);max-height:85vh;overflow:auto";
        dialog.setAttribute("aria-label", title);
        const list = node("dl");
        for (const [label, value] of fields) list.append(node("dt",label),node("dd",value ?? "Unavailable"));
        dialog.append(node("h2",title),list,button("Close",()=>dialog.close()));
        document.body.append(dialog);
        dialog.addEventListener("close",()=>dialog.remove(),{once:true});
        dialog.showModal();
    }
    function row(body, cells) {
        const tr = body.insertRow();
        for (const value of cells) {
            const td = tr.insertCell();
            if (value instanceof Node) td.append(value);
            else td.textContent = value ?? "Unavailable";
        }
    }
    function editor(title, build) {
        const dialog = node("dialog");
        dialog.setAttribute("aria-label",title);
        dialog.style.cssText="border:0;border-radius:12px;padding:1.5rem;width:min(94vw,48rem);max-height:90vh;overflow:auto";
        const form=node("form"), message=node("p");
        message.setAttribute("role","status");
        const actions=node("div",null,"ga-live-actions");
        const controls=node("div");
        controls.style.cssText="display:grid;gap:.75rem";
        function input(label,type,value,attrs={}) {
            const wrapper=node("label",label+" ");
            const el=node(type==="textarea"?"textarea":type==="select"?"select":"input");
            if(el.tagName==="INPUT") el.type=type;
            if(type==="checkbox")el.checked=Boolean(value);else if(value!=null) el.value=value;
            Object.assign(el,attrs);
            wrapper.append(el);controls.append(wrapper);return el;
        }
        let saving=false;
        function submit(label,action) {
            const save=node("button",label,"btn-ga btn-ga-outline");
            save.type="submit";actions.append(save);
            form.onsubmit=async e=>{
                e.preventDefault();if(saving)return;
                saving=true;save.disabled=true;
                try{await action();dialog.close();}
                catch(err){message.textContent=err.message;}
                finally{saving=false;save.disabled=false;}
            };
        }
        form.append(node("h2",title),controls,message,actions);
        dialog.append(form);document.body.append(dialog);
        actions.append(button("Close",()=>{if(!saving)dialog.close();}));
        dialog.addEventListener("cancel",e=>{if(saving)e.preventDefault();});
        dialog.addEventListener("close",()=>dialog.remove(),{once:true});
        try {build({input,controls,submit,message,dialog});dialog.showModal();}
        catch(e){dialog.remove();throw e;}
    }
    function menu(trigger, panel) {
        function open(show) {
            panel.hidden = !show;
            trigger.setAttribute("aria-expanded",String(show));
        }
        trigger.onclick = () => open(panel.hidden);
        document.addEventListener("click",e=>{
            if (!trigger.contains(e.target) && !panel.contains(e.target)) open(false);
        });
        document.addEventListener("keydown",e=>{
            if (e.key === "Escape" && !panel.hidden) { open(false); trigger.focus(); }
        });
    }
    async function start(init) {
        const status = id("teacherLiveStatus");
        const main = document.querySelector(".teacher-content");
        const api = window.GabayAPI;
        const fail = error => { status.textContent = error.message; status.append(" ",button("Reload",()=>location.reload())); };
        try {
            const me = await api.request("/api/auth/me/");
            const schoolId = me.active_school_id;
            if (!Number.isInteger(schoolId)) throw Error("Select a Teacher workspace.");
            const request = (path,options={}) => api.request(path,{...options,schoolId});
            const data = await request("/api/auth/schools/");
            const schools = data.schools.filter(s=>s.roles.includes("TEACHER"));
            const current = schools.find(s=>Number(s.id) === schoolId);
            if (!current) throw Error("Teacher membership unavailable.");
            const schoolMenu = id("teacherSchoolSelectMenu");
            schoolMenu.replaceChildren();
            id("teacherSchoolCurrentName").textContent = current.name;
            for (const s of schools) {
                const el = button(s.name,async()=>{
                    if (document.body.inert) return;
                    document.body.inert = true;
                    main.hidden = true;
                    try {
                        const result = await request("/api/auth/select-school/",{method:"POST",body:{school_id:s.id}});
                        if (Number(result.school_id)!==Number(s.id)||!result.roles.includes("TEACHER")) throw Error("School selection failed.");
                        location.reload();
                    } catch(e) { document.body.inert=false; fail(e); }
                });
                el.className = "school-select-option";
                el.disabled = s===current;
                schoolMenu.append(el);
            }
            menu(id("teacherSchoolSelectButton"),schoolMenu);
            menu(id("teacherProfileButton"),id("teacherProfileMenu"));
            document.querySelectorAll("#teacherProfileButton > span:not(.avatar), #teacherProfileMenu .admin-profile-menu-header strong").forEach(el=>{
                el.textContent=[me.user.first_name,me.user.last_name].filter(Boolean).join(" ")||me.user.email;
            });
            for (const el of document.querySelectorAll("[data-profile-action]")) {
                const action = el.dataset.profileAction;
                if (action==="signout") el.onclick=async()=>{try{await api.logout();location.assign("/pages/auth/login.html");}catch(e){fail(e);}};
                else if(action==="profile") el.onclick=()=>details("Teacher profile",[["Email",me.user.email],["School",current.name]]);
                else if(action==="accessibility") el.onclick=()=>location.assign("easyaccess.html");
                else el.disabled=true;
            }
            if (id("teacherNotificationButton")) id("teacherNotificationButton").onclick=()=>location.assign("notifications.html");
            status.textContent = current.name;
            await init({id,node,button,details,editor,row,option,request,status,schoolId,me});
            main.hidden=main.inert=false;
            main.setAttribute("aria-busy","false");
        } catch(e) { fail(e); }
    }
    return {start:init=>document.addEventListener("DOMContentLoaded",()=>start(init),{once:true})};
})();
