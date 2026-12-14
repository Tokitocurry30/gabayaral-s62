
/* ==========================================
   GABAYARAL - SHARED LAYOUT INTERACTIONS
   ========================================== */

"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const menuToggle = document.getElementById("menuToggle");

    if (!sidebar || !backdrop || !menuToggle) {
        return;
    }

    function openSidebar() {
        sidebar.classList.add("open");
        backdrop.classList.add("show");
        menuToggle.setAttribute("aria-expanded", "true");
    }

    function closeSidebar() {
        sidebar.classList.remove("open");
        backdrop.classList.remove("show");
        menuToggle.setAttribute("aria-expanded", "false");
    }

    menuToggle.addEventListener("click", () => {
        const isOpen = sidebar.classList.contains("open");

        if (isOpen) {
            closeSidebar();
        } else {
            openSidebar();
        }
    });

    backdrop.addEventListener("click", closeSidebar);

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeSidebar();
        }
    });

    const navigationLinks = sidebar.querySelectorAll(".side-link");

    navigationLinks.forEach((link) => {

        link.addEventListener("click", () => {

            navigationLinks.forEach((item) => {
                item.classList.remove("active");
                item.removeAttribute("aria-current");
            });

            link.classList.add("active");
            link.setAttribute("aria-current", "page");

            closeSidebar();

        });

    });

    console.log("GabayAral shared layout initialized.");

});

// The extended school pages share the dashboard's account and school controls.
window.initializeSchoolTools = async function (schoolId, status) {
    const tools = document.querySelector("[data-school-tools]");
    if (!tools) return;
    const menus = tools.querySelectorAll("button[aria-controls]");
    function closeMenus() {
        for (const toggle of menus) {
            toggle.setAttribute("aria-expanded", "false");
            document.getElementById(toggle.getAttribute("aria-controls")).hidden = true;
        }
    }
    for (const toggle of menus) {
        const menu = document.getElementById(toggle.getAttribute("aria-controls"));
        toggle.onclick = () => {
            const open = menu.hidden;
            closeMenus();
            menu.hidden = !open;
            toggle.setAttribute("aria-expanded", String(open));
        };
    }
    document.addEventListener("click", event => {
        if (!tools.contains(event.target)) closeMenus();
    });
    document.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;
        tools.querySelector('[aria-expanded="true"]')?.focus();
        closeMenus();
    });
    tools.querySelector("#adminSignOutButton").onclick = async () => {
        try {
            await GabayAPI.logout();
            location.replace("/pages/auth/login.html");
        } catch (error) {
            closeMenus();
            status.textContent = error.message;
        }
    };
    const data = await GabayAPI.request("/api/auth/schools/", {schoolId});
    const schools = data.schools.filter(school => school.roles.includes("SCHOOL_ADMIN"));
    const current = schools.find(school => school.id === schoolId);
    if (!current) throw Error("Choose an authorized school workspace.");
    tools.querySelector("#schoolSelectCurrentName").textContent = current.name;
    const footer = tools.querySelector(".school-select-menu-footer");
    let switching = false;
    for (const school of schools) {
        const option = document.createElement("button");
        option.type = "button";
        option.className = "school-select-option";
        option.textContent = school.name;
        option.disabled = school.id === schoolId;
        option.classList.toggle("active", option.disabled);
        option.onclick = async () => {
            if (switching) return;
            switching = true;
            try {
                await GabayAPI.request("/api/auth/select-school/", {
                    method: "POST", body: {school_id: school.id}
                });
                location.reload();
            } catch (error) {
                switching = false;
                closeMenus();
                status.textContent = error.message;
            }
        };
        footer.before(option);
    }
};
