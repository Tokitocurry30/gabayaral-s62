"use strict";
TeacherPage.start(async ({id,node,button,editor,details,request})=>{
    const f=n=>id("teacherCalendar"+n),base="/api/communications/teacher/calendar/";
    const [activities,quizzes]=await Promise.all([request("/api/assessments/teacher/activities/"),request("/api/assessments/teacher/quizzes/")]);
    const academic=activities.activities.filter(a=>a.due_at).map(a=>({title:a.title,starts_at:a.due_at,description:"Activity due",visibility:"SCHOOL"}));
    for(const q of quizzes.quizzes)for(const [time,label] of [[q.available_from,"Quiz opens"],[q.available_until,"Quiz closes"]])
        academic.push({title:q.title,starts_at:time,description:label,visibility:"SCHOOL"});
    let events=[],view="month",focus=new Date();
    const day=d=>d.toLocaleDateString("sv-SE");
    function openEvent(e){
        details(e.title,[["Event",e.description],["Start",new Date(e.starts_at).toLocaleString()],
            ["End",e.ends_at?new Date(e.ends_at).toLocaleString():""],["Visibility",e.visibility]]);
    }
    function render(){
        const term=f("Search").value.toLowerCase(),scope=f("VisibilityFilter").value;
        const month=view==="month",start=new Date(focus.getFullYear(),focus.getMonth(),month?1:focus.getDate());
        start.setDate(start.getDate()-start.getDay());
        const rows=events.filter(e=>(scope==="all"||scope===e.visibility)&&(e.title+" "+e.description).toLowerCase().includes(term));
        const counts={Total:events.length,Academic:academic.length,Personal:events.length-academic.length,Upcoming:events.filter(e=>Date.parse(e.starts_at)>=Date.now()).length};
        for(const [key,n] of Object.entries(counts))f(key).textContent=n;
        let visible=0;
        for(const [name,mode] of [["Month","month"],["Week","week"],["List","list"]]){const pane=f(name+"View");pane.hidden=view!==mode;pane.style.display=view===mode?"block":"none";}
        const grid=view==="list"?f("EventList"):f(month?"MonthGrid":"WeekGrid");grid.replaceChildren();
        const add=(parent,e)=>{const b=button(e.title,()=>openEvent(e));b.className="teacher-calendar-event-chip"+(e.visibility==="PRIVATE"?" personal":"");parent.append(b);visible++;};
        if(view==="list"){
            for(const e of rows.filter(e=>new Date(e.starts_at).getMonth()===focus.getMonth()&&new Date(e.starts_at).getFullYear()===focus.getFullYear())){
                const line=node("div",new Date(e.starts_at).toLocaleString()+" ");add(line,e);grid.append(line);
            }
        }else{
            for(let i=0;i<(month?42:7);i++){
                const d=new Date(start);d.setDate(start.getDate()+i);
                const cell=node("div",null,month?"teacher-calendar-day-cell":"teacher-calendar-week-day");
                cell.append(node("strong",month?d.getDate():d.toLocaleDateString(undefined,{weekday:"short",day:"numeric"}),"teacher-calendar-day-number"));
                if(d.getMonth()!==focus.getMonth())cell.classList.add("is-outside-month");
                if(day(d)===day(new Date()))cell.classList.add("is-today");
                for(const e of rows)if(day(new Date(e.starts_at))===day(d))add(cell,e);
                grid.append(cell);
            }
        }
        f("CurrentLabel").textContent=view==="week"?"Week of "+day(start):focus.toLocaleDateString(undefined,{month:"long",year:"numeric"});
        f("VisibleCount").textContent=visible+" events";f("Empty").hidden=visible>0;
    }
    async function load(){events=academic.concat((await request(base)).events).sort((a,b)=>Date.parse(a.starts_at)-Date.parse(b.starts_at));render();}
    for(const b of document.querySelectorAll("[data-calendar-view]"))b.onclick=()=>{
        view=b.dataset.calendarView;document.querySelectorAll("[data-calendar-view]").forEach(el=>el.classList.toggle("active",el===b));render();
    };
    for(const [key,dir] of [["Previous",-1],["Next",1]])f(key).onclick=()=>{
        if(view==="week")focus.setDate(focus.getDate()+7*dir);else focus=new Date(focus.getFullYear(),focus.getMonth()+dir,1);render();
    };
    f("JumpDate").onchange=e=>{if(e.target.value){focus=new Date(e.target.value+"T12:00");render();}};
    f("Today").onclick=()=>{focus=new Date();render();};
    for(const el of [f("Search"),f("TopbarSearch")])el.oninput=()=>{f("Search").value=f("TopbarSearch").value=el.value;render();};
    f("VisibilityFilter").onchange=render;f("ClearFilters").onclick=()=>{f("Search").value=f("TopbarSearch").value="";f("VisibilityFilter").value="all";render();};
    f("AddPersonalEvent").onclick=()=>editor("Add private event",({input,submit})=>{
        const title=input("Title","text","",{required:true,maxLength:255}),desc=input("Description","textarea","",{maxLength:4000});
        const start=input("Start","datetime-local","",{required:true}),end=input("End","datetime-local","");
        submit("Save private event",async()=>{
            const data=await request(base+"personal/",{method:"POST",body:{title:title.value,description:desc.value,starts_at:new Date(start.value).toISOString(),
                ends_at:end.value?new Date(end.value).toISOString():null}});
            events.push(data.event);events.sort((a,b)=>Date.parse(a.starts_at)-Date.parse(b.starts_at));focus=new Date(data.event.starts_at);render();
        });
    });
    await load();
});
