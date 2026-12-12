"use strict";
TeacherPage.start(async ({id,button,details,row,request})=>{
    const f=name=>id("teacherActivity"+name);
    const records=(await request("/api/academics/teacher/activity-history/")).records;
    const day=value=>new Date(value).toLocaleDateString("sv-SE");
    const today=day(Date.now()), week=new Date();week.setDate(week.getDate()-6);
    f("Total").textContent=records.length;
    f("Today").textContent=records.filter(r=>day(r.created_at)===today).length;
    f("Last7Days").textContent=records.filter(r=>day(r.created_at)>=day(week)).length;
    f("Targets").textContent=new Set(records.map(r=>r.resource_type+":"+r.resource_id)).size;
    function render(){
        const body=f("TableBody"),term=f("Search").value.toLowerCase().trim(),from=f("DateFrom").value,to=f("DateTo").value;
        body.replaceChildren();
        for(const r of records){
            const d=day(r.created_at);
            if((from&&d<from)||(to&&d>to)||![r.action,r.resource_type,r.resource_id,r.reason].join(" ").toLowerCase().includes(term))continue;
            const when=new Date(r.created_at).toLocaleString();
            row(body,[when,r.action,r.resource_type,r.resource_id,r.reason,button("Details",()=>details(r.action,
                [["Date",when],["Target",r.resource_type+" "+r.resource_id],["Reason",r.reason]]))]);
        }
        f("Empty").hidden=body.rows.length>0; f("RecordCount").textContent=body.rows.length+" records";
    }
    for(const el of [f("Search"),f("TopbarSearch")])el.oninput=()=>{f("TopbarSearch").value=f("Search").value=el.value;render();};
    f("DateFrom").onchange=f("DateTo").onchange=render;
    f("ClearFilters").onclick=()=>{for(const k of ["Search","TopbarSearch","DateFrom","DateTo"])f(k).value="";render();};
    render();
});
