"use strict";
TeacherPage.start(async ({id,node,button,option,row,editor,details,request,status})=>{
    const base="/api/assessments/teacher/", f=n=>id("teacherQuiz"+n);
    const classes=(await request("/api/academics/teacher/my-classes/")).classes;
    const offerName=c=>[c.subject,c.grade_level,c.section].filter(Boolean).join(" / ");
    for(const c of classes)option(f("OfferingFilter"),c.subject_offering_id,offerName(c));
    let quizzes=[];
    const local=t=>{if(!t)return "";const d=new Date(t);return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,16);};
    async function load(){quizzes=(await request(base+"quizzes/")).quizzes;render();}
    async function refreshSaved(){try{await load();}catch(e){status.textContent="Saved. Reload to refresh. "+e.message;}}
    function edit(q){
        editor(q?"Edit draft quiz":"Create quiz",({input,controls,submit})=>{
            const title=input("Title","text",q?.title,{required:true,maxLength:255});
            const subject=input("Offering","select",null,{required:true,disabled:!!q});
            option(subject,"","Select offering");
            for(const c of classes)option(subject,c.subject_offering_id,offerName(c));
            if(q)subject.value=String(q.subject_offering_id);
            const instructions=input("Instructions","textarea",q?.instructions,{maxLength:20000});
            const duration=input("Minutes","number",q?.duration_minutes||30,{min:1,max:1440,required:true});
            const attempts=input("Attempt limit","number",q?.max_attempts||1,{min:1,max:100,required:true});
            const start=input("Available from","datetime-local",local(q?.available_from),{required:true});
            const end=input("Available until","datetime-local",local(q?.available_until),{required:true});
            const list=node("div");controls.append(list);
            const readers=new Map();
            function question(initial){
                const group=node("fieldset"),text=node("textarea"),points=node("input"),type=node("select"),options=node("div");
                group.append(node("legend","Question"));list.append(group);
                function labelled(container,label,el){const wrap=node("label",label+" ");wrap.append(el);container.append(wrap);}
                text.required=true;text.maxLength=10000;text.value=initial?.question_text||"";
                points.type="number";points.min=1;points.max=1000;points.required=true;points.value=initial?.points||1;
                for(const [value,label] of [["MULTIPLE_CHOICE","Multiple choice"],["MULTIPLE_SELECT","Multiple select"],["TRUE_FALSE","True/false"],["SHORT_ANSWER","Short answer"]])option(type,value,label);
                type.value=initial?.question_type||"MULTIPLE_CHOICE";
                labelled(group,"Question text",text);labelled(group,"Points",points);labelled(group,"Type",type);
                group.append(options);
                const choiceReaders=new Map();
                function choice(value="",correct=false){
                    const line=node("div"),caption=node("input"),check=node("input");
                    caption.required=true;caption.maxLength=1000;caption.value=value;caption.readOnly=type.value==="TRUE_FALSE";
                    check.type="checkbox";check.checked=correct;
                    labelled(line,"Choice",caption);labelled(line,"Correct",check);
                    if(type.value!=="TRUE_FALSE")line.append(button("Remove choice",()=>{line.remove();choiceReaders.delete(line);}));
                    options.append(line);choiceReaders.set(line,()=>({text:caption.value,is_correct:check.checked}));
                }
                const add=button("Add choice",()=>choice());group.append(add);
                function resetChoices(saved){
                    options.replaceChildren();choiceReaders.clear();
                    add.hidden=["TRUE_FALSE","SHORT_ANSWER"].includes(type.value);
                    if(type.value==="SHORT_ANSWER")return;
                    if(saved?.length){for(const o of saved)choice(o.text,o.is_correct);}
                    else if(type.value==="TRUE_FALSE"){choice("True");choice("False");}else{choice();choice();}
                }
                type.onchange=()=>resetChoices();resetChoices(initial?.options);
                group.append(button("Remove question",()=>{group.remove();readers.delete(group);}));
                readers.set(group,()=>({question_text:text.value,question_type:type.value,points:Number(points.value),options:[...choiceReaders.values()].map(get=>get())}));
            }
            if(q){for(const item of q.questions)question(item);}else question();
            controls.append(button("Add question",()=>question()));
            submit("Save draft",async()=>{
                const body={title:title.value,instructions:instructions.value,subject_offering_id:Number(subject.value),duration_minutes:Number(duration.value),
                    max_attempts:Number(attempts.value),available_from:new Date(start.value).toISOString(),available_until:new Date(end.value).toISOString(),
                    questions:[...readers.values()].map(get=>get())};
                if(q)body.version_id=q.version_id;
                await request(base+"quizzes/"+(q?q.quiz_id+"/":""),{method:q?"PUT":"POST",body});await refreshSaved();
            });
        });
    }
    function safe(fn){return async()=>{try{await fn();}catch(e){status.textContent=e.message;}};}
    async function results(q){
        const {results}=await request(base+"quizzes/"+q.quiz_id+"/results/");
        editor("Quiz results: "+q.title,({controls})=>{
            if(!results.length)controls.append(node("p","No attempts yet."));
            for(const a of results){
                const line=node("div",a.student_name+" · Attempt "+a.attempt_number+" · "+a.status+" ");
                if(a.status==="SUBMITTED")line.append(button("Review attempt",safe(()=>attempt(a))));
                controls.append(line);
            }
        });
    }
    async function attempt(a){
        const path=base+"quiz-attempts/"+a.attempt_id+"/";
        const data=await request(path);
        editor(a.student_name+" · "+a.title,({controls,input,submit,message})=>{
            for(const ans of data.answers){
                const response=ans.answer_value||ans.selected_options.map(o=>o.text).join(", ")||"No answer";
                controls.append(node("p",ans.question_text+" — "+response));
                if(ans.question_type==="SHORT_ANSWER"&&!data.attempt.grade_released){
                    const points=input("Points / "+ans.max_points,"number",ans.awarded_points,{min:0,max:ans.max_points});
                    const award=button("Save points",async()=>{
                        if(!points.value||!points.reportValidity())return;
                        award.disabled=true;
                        try{await request(base+"quiz-answers/"+ans.answer_id+"/grade/",{method:"POST",body:{awarded_points:Number(points.value)}});message.textContent="Points saved.";}
                        catch(e){message.textContent=e.message;}finally{award.disabled=false;}
                    });controls.append(award);
                }else controls.append(node("small",(ans.awarded_points??"Ungraded")+" / "+ans.max_points));
            }
            const grade=input("Release grade","checkbox",false),feedback=input("Release feedback","checkbox",false);
            const text=input("Feedback","textarea",data.attempt.feedback||"",{maxLength:10000});
            submit("Release selected results",async()=>{
                if(!grade.checked&&!feedback.checked)throw Error("Select a result to release.");
                await request(path+"release/",{method:"POST",body:{release_grade:grade.checked,release_feedback:feedback.checked,feedback:text.value}});
            });
        });
    }
    function render(){
        const body=f("TableBody"),term=f("Search").value.toLowerCase().trim(),state=f("StatusFilter").value,offering=f("OfferingFilter").value;
        body.replaceChildren();
        for(const [name,count] of Object.entries({Total:quizzes.length,Drafts:quizzes.filter(q=>q.status==="DRAFT").length,
            Published:quizzes.filter(q=>q.status==="PUBLISHED").length,Closed:quizzes.filter(q=>q.availability==="CLOSED").length}))f(name).textContent=count;
        for(const q of quizzes){
            if(offering!=="all"&&String(q.subject_offering_id)!==offering)continue;
            if(state!=="all"&&(state==="closed"?q.availability!=="CLOSED":q.status.toLowerCase()!==state))continue;
            if(![q.title,q.subject,q.section].join(" ").toLowerCase().includes(term))continue;
            const actions=node("div",null,"ga-live-actions");
            actions.append(button("Details",safe(async()=>{
                const {quiz}=await request(base+"quizzes/"+q.quiz_id+"/");
                details(q.title,[["Instructions",quiz.instructions],["Opens",new Date(quiz.available_from).toLocaleString()],["Closes",new Date(quiz.available_until).toLocaleString()],
                    ...quiz.questions.map((item,i)=>["Question "+(i+1),item.question_text+" · "+item.points+" points"])]);
            })));
            if(q.status==="DRAFT"){
                actions.append(button("Edit",safe(async()=>{
                    const {quiz}=await request(base+"quizzes/"+q.quiz_id+"/");
                    edit(quiz);
                })));
                const publish=button("Publish",safe(async()=>{
                    publish.disabled=true;
                    try{await request(base+"quizzes/"+q.quiz_id+"/publish/",{method:"POST"});await refreshSaved();}
                    catch(e){publish.disabled=false;throw e;}
                }));publish.disabled=Date.parse(q.available_until)<=Date.now();actions.append(publish);
            }else actions.append(button("Results",safe(()=>results(q))));
            row(body,[q.title,q.subject+" / "+q.section,q.version_number,q.total_questions,q.max_attempts,q.availability,actions]);
        }
        f("Empty").hidden=body.rows.length>0;f("RecordCount").textContent=body.rows.length+" quizzes";
    }
    for(const el of [f("Search"),f("TopSearch")])el.oninput=()=>{f("Search").value=f("TopSearch").value=el.value;render();};
    f("OfferingFilter").onchange=f("StatusFilter").onchange=render;
    f("ClearFilters").onclick=()=>{f("Search").value=f("TopSearch").value="";f("OfferingFilter").value=f("StatusFilter").value="all";render();};
    id("teacherCreateQuizButton").onclick=()=>edit();await load();
});
