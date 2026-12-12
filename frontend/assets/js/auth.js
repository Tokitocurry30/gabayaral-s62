"use strict";
/* Account registration is intentionally separate from role provisioning. */
document.addEventListener("DOMContentLoaded", () => {
    const $ = id => document.getElementById(id);
    const api = window.GabayAPI;
    if (!api) return;
    const schoolRoles = ["SCHOOL_ADMIN","TEACHER","STUDENT","PARENT"];
    const platformRoles = ["PLATFORM_ADMIN","PLATFORM_DEVELOPER"];
    const label = role => role.toLowerCase().split("_").map(x=>x[0].toUpperCase()+x.slice(1)).join(" ");
    const status = (message, error=false) => { const target=$("liveAuthMessage") || $("verificationResult"); if(target){target.textContent=message;target.classList.toggle("ga-error",error);} };
    function node(tag,text,cls) { const e=document.createElement(tag); if(text!=null)e.textContent=text; if(cls)e.className=cls; return e; }
    async function busy(button, fn) { if(button.disabled)return;button.disabled=true;try{await fn();}catch(e){status(e.message,true);}finally{button.disabled=false;} }
    function formHandler(form, fn) { if(!form)return; const b=form.querySelector('button[type="submit"]');b.disabled=false;form.addEventListener("submit", e=>{e.preventDefault(); if(form.reportValidity())busy(b,fn);}); }
    function button(text,fn,cls="btn-ga btn-ga-outline") {const b=node("button",text,cls);b.type="button";b.addEventListener("click",()=>busy(b,fn));return b;}
    function field(form,id,text,type="text",max=200) {const wrap=node("div",null,"mb-2");const l=node("label",text);l.htmlFor=id;const input=node(type==="textarea"?"textarea":"input",null,"form-control");if(type!=="textarea")input.type=type;input.id=id;input.required=true;input.maxLength=max;if(type==="number"){input.min="1";input.step="1";}wrap.append(l,input);form.append(wrap);return input;}
    function accountSettings(box, user) {
        const group = node("details", null, "ga-onboarding");
        group.append(node("summary", "Manage account"));
        function settingsForm(title, action, inputs) {
            const form = node("form");
            form.method = "post";
            form.append(node("h3", title));
            const controls = {};
            for (const [key,caption,type,initial] of inputs) {
                const input = field(form,action+"-"+key,caption,type,type==="password"?1024:2048);
                input.autocomplete = key==="current_password" ? "current-password" : type==="password" ? "new-password" : key==="token" ? "one-time-code" : "off";
                input.value = initial || "";
                controls[key] = input;
            }
            const submit = node("button",title,"btn-ga btn-ga-primary");
            submit.type = "submit";
            form.append(submit);
            group.append(form);
            formHandler(form,async () => {
                const body = Object.fromEntries(Object.entries(controls).map(([key,input])=>[key,input.value]));
                const result = await api.request("/api/auth/account/"+action+"/",{method:"POST",body});
                form.reset();
                if (action==="profile" || action==="confirm-email") await chooser();
                status(result.message);
            });
        }
        const current = ["current_password","Current password","password"];
        settingsForm("Save name","profile",[["first_name","First name","text",user.first_name],["last_name","Last name","text",user.last_name]]);
        settingsForm("Change password","password",[current,["password","New password","password"],["confirm_password","Confirm new password","password"]]);
        settingsForm("Verify a new address","request-email",[current,["email","New email address","email"]]);
        settingsForm("Confirm email change","confirm-email",[current,["token","Code sent to the new address","text"]]);
        box.append(group);
    }
    if ($("forgotPasswordForm")) formHandler($("forgotPasswordForm"),async () => {
        const result=await api.request("/api/auth/forgot-password/",{method:"POST",body:{email:$("recoveryEmail").value}});
        status(result.message);
    });
    if ($("resetPasswordForm")) formHandler($("resetPasswordForm"),async () => {
        const result=await api.request("/api/auth/reset-password/",{method:"POST",body:{
            email:$("resetEmail").value,token:$("resetCode").value.trim(),password:$("newPassword").value,confirm_password:$("newConfirmPassword").value
        }});
        $("resetPasswordForm").reset();
        status(result.message);
    });
    function onboarding(box) {
        const section=node("details",null,"ga-onboarding");section.append(node("summary","Request or join a school workspace"));
        const f=node("form");f.method="post";
        const type=node("select",null,"form-select");type.setAttribute("aria-label","Onboarding type");
        [["teacher","Teacher invitation"],["student","Student subject code"],["parent","Parent section code"],["school","Register a school"]].forEach(([v,t])=>{let o=node("option",t);o.value=v;type.append(o);});
        f.append(type);const fields=node("div");f.append(fields);const submit=node("button","Submit request","btn-ga btn-ga-primary");submit.type="submit";f.append(submit);
        let read;
        function render(){fields.replaceChildren();if(type.value==="school"){const n=field(fields,"joinSchool","School name","text",255),c=field(fields,"joinSchoolCode","School code","text",50),d=field(fields,"joinDetails","Registration details","textarea",5000);read=()=>["/api/schools/registration/",{school_name:n.value,school_code:c.value,registration_details:d.value}];}else{const c=field(fields,"joinCode",type.value==="teacher"?"Invitation code":"Access code");c.autocomplete="off";if(type.value==="teacher")read=()=>["/api/auth/teacher-invitations/accept/",{invitation_code:c.value}];else if(type.value==="student")read=()=>["/api/academics/student/join-code/",{access_code:c.value}];else{const p=field(fields,"joinPlacement","Student section enrollment reference (provided by school)","number"),r=field(fields,"joinRelationship","Relationship","text",50);read=()=>["/api/academics/parent/section-code/",{access_code:c.value,section_enrollment_id:Number(p.value),relationship:r.value}];}}}
        type.addEventListener("change",render);render();formHandler(f,async()=>{const [path,body]=read();const data=await api.request(path,{method:"POST",body});await chooser();status(data.message || "Request received.");});section.append(f);box.append(section);
        const registrationStatus=node("div");box.append(button("My school registration requests",async()=>{const d=await api.request("/api/schools/registration/me/");registrationStatus.replaceChildren();if(!d.registrations.length)registrationStatus.append(node("p","No registration requests."));for(const row of d.registrations)registrationStatus.append(node("p",`${row.school_name || "School request"}: ${row.status || "Unknown"}`));}));box.append(registrationStatus);
    }
    async function chooser(){
        const form=$("loginForm"),box=$("liveWorkspaceChooser");if(!box)return;
        const me=await api.request("/api/auth/me/");const [schools,platform]=await Promise.all([api.request("/api/auth/schools/"),api.request("/api/platform/me/")]);
        form.hidden=true;box.hidden=false;box.replaceChildren();box.append(node("h2","Choose an authorized workspace"),node("p",`Signed in as ${[me.user.first_name,me.user.last_name].filter(Boolean).join(" ") || me.user.email}`));
        let count=0;
        for(const school of schools.schools){for(const role of school.roles.filter(r=>schoolRoles.includes(r))){count++;box.append(button(`${school.name} — ${label(role)}`,async()=>{const selected=await api.request("/api/auth/select-school/",{method:"POST",body:{school_id:school.id}});if(selected.school_id!==school.id || !selected.roles.includes(role))throw new Error("Workspace is no longer authorized.");const verified=await api.request("/api/auth/me/");if(verified.active_school_id!==school.id)throw new Error("School selection changed. Try again.");location.assign(`/pages/${role.toLowerCase().replace("_", "-")}/dashboard.html`);},"btn-ga btn-ga-outline ga-workspace-choice"));}}
        for(const role of platform.platform_roles.filter(r=>platformRoles.includes(r))){count++;box.append(button(label(role),async()=>{const fresh=await api.request("/api/platform/me/");if(!fresh.platform_roles.includes(role))throw new Error("Role is no longer authorized.");location.assign(`/pages/${role.toLowerCase().replace("_", "-")}/dashboard.html`);},"btn-ga btn-ga-outline ga-workspace-choice"));}
        if(!count)box.append(node("p","No authorized workspaces yet. Use the appropriate onboarding workflow below."));
        accountSettings(box,me.user);
        onboarding(box);box.append(button("Sign out",async()=>{await api.logout();location.replace("/pages/auth/login.html");}));
    }
    for(const b of document.querySelectorAll("[data-password-toggle]"))b.addEventListener("click",()=>{const x=$(b.dataset.passwordToggle);if(!x)return;const show=x.type==="password";x.type=show?"text":"password";b.setAttribute("aria-label",show?"Hide password":"Show password");});
    if($("currentYear"))$("currentYear").textContent=new Date().getFullYear();
    if($("loginForm")){
        formHandler($("loginForm"),async()=>{const code=$("loginVerificationCode");
            const body={email:$("loginEmail").value,password:$("loginPassword").value};
            if (!code.disabled && code.value.trim()) body.verification_code=code.value.trim();
            const result=await api.request("/api/auth/login/",{method:"POST",body});
            if(result.verification_required){$("loginVerification").hidden=false;code.disabled=false;status(result.message);code.focus();return;}
            code.value="";code.disabled=true;$("loginVerification").hidden=true;$("loginPassword").value="";status("");await chooser();});
        chooser().catch(e=>{if(e.status!==401)status(e.message,true);});
    }
    if($("signupForm"))formHandler($("signupForm"),async()=>{await api.request("/api/auth/register/",{method:"POST",body:{first_name:$("firstName").value,last_name:$("lastName").value,email:$("signupEmail").value}});location.assign("email-verification.html");});
    if($("liveVerifyForm"))formHandler($("liveVerifyForm"),async()=>{const p=$("verifyPassword"),c=$("verifyConfirm"),t=$("verifyToken");if(p.value!==c.value)throw new Error("Passwords do not match.");const result=await api.request("/api/auth/verify-email/",{method:"POST",body:{token:t.value,password:p.value,confirm_password:c.value}});p.value=c.value=t.value="";$("liveVerifyForm").hidden=true;status(result.message);});
    if($("resendVerification")){const b=$("resendVerification");b.disabled=false;b.addEventListener("click",()=>busy(b,async()=>{const email=$("resendEmail");if(!email.value.trim()||!email.reportValidity())throw new Error("Enter your registration email.");const d=await api.request("/api/auth/resend-verification/",{method:"POST",body:{email:email.value}});status(d.message);}));}
});
