"use strict";
TeacherPage.start(async ({id,button,editor,details,row,node,option,request,status})=>{
    const base="/api/assessments/teacher/";
    const review=!!id("teacherGradeReviewTableBody");
    const prefix=review?"teacherReview":"teacherGrade", f=s=>id(prefix+s);
    const search=id(review?"teacherGradeReviewSearch":"teacherGradeSearch"),top=id(review?"teacherGradeReviewTopSearch":"teacherGradeTopSearch");
    const state=f(review?"StatusFilter":"ReleaseFilter"),offering=f("OfferingFilter");
    const tbody=id(review?"teacherGradeReviewTableBody":"teacherGradeTableBody");
    let grades=[],cases=[];
    const date=t=>t?new Date(t).toLocaleString():"";
    const label=g=>g.subject+" / "+g.section;
    async function load(){
        const results=await Promise.all([request(base+"grade-records/"),review?request(base+"grade-reviews/"):null]);
        grades=results[0].grades; cases=results[1]?.reviews||[];
        const selected=offering.value;
        offering.replaceChildren(new Option("All offerings","all"));
        for(const [key,name] of new Map(grades.map(g=>[g.subject_offering_id,label(g)])))option(offering,key,name);
        if([...offering.options].some(o=>o.value===selected))offering.value=selected;
        render();
    }
    async function saved(){try{await load();}catch(e){status.textContent="Saved. Reload to refresh: "+e.message;}}
    async function correct(g){
        const answers=g.attempt_id?(await request(base+"quiz-attempts/"+g.attempt_id+"/")).answers:[];
        editor("Correct grade: "+g.title,({input,submit})=>{
            const score=g.submission_id?input("Score / "+g.max_score,"number",g.score,{min:0,max:g.max_score,required:true}):null;
            const points=answers.filter(a=>a.question_type==="SHORT_ANSWER").map(a=>[a,input(a.question_text+" / "+a.max_points,"number",a.awarded_points,{min:0,max:a.max_points,required:true})]);
            const feedback=input("Feedback","textarea",g.feedback,{maxLength:10000});
            const reason=input("Reason for correction","textarea","",{required:true,maxLength:4000});
            const holdGrade=input("Withhold grade","checkbox",false),holdFeedback=input("Withhold feedback","checkbox",false);
            submit("Save correction",async()=>{
                const body={feedback:feedback.value,reason:reason.value,withhold_grade:holdGrade.checked,withhold_feedback:holdFeedback.checked};
                if(score)body.score=Number(score.value);else body.answer_points=points.map(([a,e])=>({answer_id:a.answer_id,awarded_points:Number(e.value)}));
                await request(base+"grade-records/"+g.grade_record_id+"/correct/",{method:"POST",body});await saved();
            });
        });
    }
    function release(g){
        editor("Release results: "+g.title,({input,submit})=>{
            const score=input("Release grade","checkbox",false,{disabled:g.grade_released});
            const feedback=input("Release feedback","checkbox",false,{disabled:g.feedback_released});
            submit("Release selected results",async()=>{
                if(!score.checked&&!feedback.checked)throw Error("Choose a result to release.");
                const path=g.submission_id?"submissions/"+g.submission_id:"quiz-attempts/"+g.attempt_id;
                await request(base+path+"/release/",{method:"POST",body:{release_grade:score.checked,release_feedback:feedback.checked}});
                await saved();
            });
        });
    }
    function resolve(c){
        editor("Resolve grade review",({controls,input,submit})=>{
            controls.append(node("p",c.reason));
            const response=input("Decision and response to the student","textarea","",{required:true,maxLength:4000});
            submit("Record decision",async()=>{await request(base+"grade-reviews/"+c.id+"/resolve/",{method:"POST",body:{response:response.value}});await saved();});
        });
    }
    function render(){
        const term=search.value.toLowerCase().trim(),records=review?cases:grades;
        tbody.replaceChildren();
        f("Total").textContent=records.length;
        if(review){
            f("Pending").textContent=cases.filter(c=>c.status==="PENDING").length;
            f("Completed").textContent=cases.filter(c=>c.status==="RESOLVED").length;
        }else{
            f("Released").textContent=grades.filter(g=>g.grade_released).length;
            f("Unreleased").textContent=grades.filter(g=>!g.grade_released).length;
            f("FeedbackPending").textContent=grades.filter(g=>!g.feedback_released).length;
        }
        const byId=new Map(grades.map(g=>[g.grade_record_id,g]));
        for(const record of records){
            const g=review?byId.get(record.grade_record_id):record;
            if(!g||offering.value!=="all"&&offering.value!==String(g.subject_offering_id))continue;
            if(![g.student,g.title,label(g),record.reason].join(" ").toLowerCase().includes(term))continue;
            const st=review?(record.status==="PENDING"?"pending":"completed"):(g.grade_released?"released":"unreleased");
            if(state.value!=="all"&&st!==state.value)continue;
            const actions=node("div",null,"ga-live-actions");
            if(review){
                actions.append(button("Details",()=>details("Grade review",[["Student",g.student],["Reason",record.reason],["Decision",record.response],["Reviewed",date(record.reviewed_at)]])));
                if(record.status==="PENDING")actions.append(button("Record decision",()=>resolve(record)));
                row(tbody,[g.student,g.title,label(g),g.score+" / "+g.max_score,date(record.created_at),record.status,actions]);
            }else{
                actions.append(button("History",async()=>{try{
                    const data=await request(base+"grade-records/"+g.grade_record_id+"/history/");
                    details(g.title,[["Student",g.student],["Current feedback",g.feedback],...data.history.map(h=>[date(h.created_at),h.reason])]);
                }catch(e){status.textContent=e.message;}}),
                button("Correct",()=>correct(g).catch(e=>status.textContent=e.message)));
                if(!g.grade_released||!g.feedback_released)actions.append(button("Release",()=>release(g)));
                row(tbody,[g.student,g.title,label(g),g.score+" / "+g.max_score,st,g.feedback_released?"Released":"Not released",actions]);
            }
        }
        id(review?"teacherGradeReviewEmpty":"teacherGradeEmpty").hidden=tbody.rows.length>0;
        f("RecordCount").textContent=tbody.rows.length+" records";
    }
    for(const el of [search,top])el.oninput=()=>{search.value=top.value=el.value;render();};
    state.onchange=offering.onchange=render;
    f("ClearFilters").onclick=()=>{search.value=top.value="";state.value=offering.value="all";render();};
    if(review){
        f("Ongoing").closest("article").hidden=true;
        state.querySelector('[value="under-review"]').disabled=true;
        const follow=id("teacherAddFollowupButton").closest("section");
        if(follow&&!follow.classList.contains("teacher-content"))follow.hidden=true;
    }
    await load();
});
