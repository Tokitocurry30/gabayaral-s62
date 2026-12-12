"use strict";
(async () => {
    const url = "/api/communications/school-admin/bulletins/";
    const status = document.querySelector("#schoolAnnouncementMessage");
    const form = document.querySelector("#schoolAnnouncementForm");
    const publish = form.querySelector("button");
    const list = document.querySelector("#bulletins");
    let schoolId;
    async function refresh() {
        const data = await GabayAPI.request(url, {schoolId});
        list.replaceChildren();
        if (!data.announcements.length) list.textContent = "No published school announcements.";
        for (const bulletin of data.announcements) {
            const article = document.createElement("article");
            const audience = document.createElement("p");
            audience.textContent = bulletin.include_guardians ? "Audience: Students and guardians" : "Audience: Students";
            for (const [tag, value] of [["h3", bulletin.title], ["p", bulletin.content], ["small", new Date(bulletin.published_at).toLocaleString()]]) {
                const node = document.createElement(tag);
                node.textContent = value;
                article.append(node);
            }
            article.append(audience);
            list.append(article);
        }
    }
    form.addEventListener("submit", async event => {
        event.preventDefault();
        if (publish.disabled) return;
        publish.disabled = true;
        try {
            await GabayAPI.request(url, {method: "POST", schoolId,
                body: {title: form.elements.title.value, content: form.elements.content.value, include_guardians: form.elements.includeGuardians.checked}});
            form.reset();
            status.textContent = "Announcement published.";
            try { await refresh(); }
            catch (error) { status.textContent += " Reload to refresh the list. " + error.message; }
        } catch (error) { status.textContent = error.message; }
        finally { publish.disabled = false; }
    });
    try {
        const me = await GabayAPI.request("/api/auth/me/");
        schoolId = me.active_school_id;
        if (!Number.isInteger(schoolId)) throw Error("Select a school workspace.");
        const accessibility = await GabayAPI.request("/api/accessibility/school-admin/preferences/", {schoolId});
        document.documentElement.style.fontSize = accessibility.preferences.text_size + "%";
        await refresh();
        publish.disabled = false;
        status.textContent = "";
    } catch (error) { status.textContent = error.message; }
})();
