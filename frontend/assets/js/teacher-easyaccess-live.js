"use strict";
TeacherPage.start(async ({id,option,request,me})=>{
    const f=n=>id("teacherEa"+n),base="/api/accessibility/teacher/preferences/";
    const preview=f("Preview"),size=()=>document.querySelector('input[name="teacherEaTextSize"]:checked').value;
    const sizes={normal:100,large:125,"extra-large":150};
    const key="gabayaral.easyaccess.display."+me.user.id;
    let local={};
    try{local=JSON.parse(localStorage.getItem(key)||"{}")||{};}catch{}
    function display(){
        preview.style.fontFamily=f("FontFamily").value+", sans-serif";
        preview.style.fontSize=sizes[size()]+"%";
        preview.style.filter=f("HighContrast").checked?"contrast(1.6)":"";
        preview.style.boxShadow=f("Simplified").checked?"none":"";
        preview.style.transition=f("ReduceMotion").checked?"none":"";
        f("SpeechSpeedValue").textContent=f("SpeechSpeed").value+"x";
    }
    function fill(p){
        const text=p.text_size>=150?"extra-large":p.text_size>=125?"large":"normal";
        document.querySelector('input[name="teacherEaTextSize"][value="'+text+'"]').checked=true;
        const language=f("Language");
        if(![...language.options].some(o=>o.value===p.preferred_language))option(language,p.preferred_language,p.preferred_language);
        language.value=p.preferred_language;f("SpeechEnabled").checked=p.read_aloud_enabled;f("SpeechSpeed").value=p.speech_rate;
        for(const name of ["HighContrast","Simplified","ReduceMotion"])f(name).checked=local[name]===true;
        f("FontFamily").value=local.FontFamily||"inter";display();
    }
    fill((await request(base)).preferences);
    for(const el of document.querySelectorAll(".teacher-content input,.teacher-content select"))el.addEventListener("input",display);
    const speech=window.speechSynthesis;
    function voices(){
        const select=f("TtsVoice");select.replaceChildren(new Option("System default",""));
        for(const v of speech?.getVoices()||[])option(select,v.voiceURI,v.name);
        select.value=local.voice||"";
    }
    voices();speech?.addEventListener("voiceschanged",voices);
    f("ReadPreview").disabled=!speech;f("StopPreview").disabled=!speech;
    f("ReadPreview").onclick=()=>{
        if(!f("SpeechEnabled").checked){f("SpeechStatus").textContent="Enable read-aloud first.";return;}
        speech.cancel();const msg=new SpeechSynthesisUtterance(preview.innerText);
        msg.lang=f("Language").value;msg.rate=Number(f("SpeechSpeed").value);
        msg.voice=speech.getVoices().find(v=>v.voiceURI===f("TtsVoice").value)||null;speech.speak(msg);
    };
    f("StopPreview").onclick=()=>speech.cancel();
    async function persist(reset){
        f("ResetButton").disabled=f("SaveButton").disabled=true;
        try {
            const result=reset?await request(base+"reset/",{method:"POST"}):await request(base,{method:"PATCH",body:{
                text_size:sizes[size()],preferred_language:f("Language").value,read_aloud_enabled:f("SpeechEnabled").checked,speech_rate:Number(f("SpeechSpeed").value)}});
            local=reset?{}:{FontFamily:f("FontFamily").value,HighContrast:f("HighContrast").checked,Simplified:f("Simplified").checked,
                ReduceMotion:f("ReduceMotion").checked,voice:f("TtsVoice").value};
            localStorage.setItem(key,JSON.stringify(local));fill(result.preferences);voices();f("SaveMessage").textContent=reset?"Defaults restored.":"Preferences saved.";
        }catch(e){f("SaveMessage").textContent=e.message;}finally{f("SaveMessage").hidden=false;f("ResetButton").disabled=f("SaveButton").disabled=false;}
    }
    f("SaveButton").onclick=()=>persist(false);f("ResetButton").onclick=()=>persist(true);
    id("teacherEasyAccessTopbarSearch").oninput=e=>{
        const term=e.target.value.trim().toLowerCase();
        document.querySelectorAll("[data-ea-searchable]").forEach(el=>el.hidden=!el.innerText.toLowerCase().includes(term)&&!el.dataset.eaSearchable.includes(term));
    };
});
