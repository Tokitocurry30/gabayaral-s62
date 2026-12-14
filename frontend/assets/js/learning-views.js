"use strict";

window.LearningViews = (() => {
    const role = document.body.dataset.parentPage ? "parent" : "student";

    function add(container, tag, className, text) {
        const child = document.createElement(tag);
        child.className = role + "-" + className;
        if (text != null) child.textContent = text;
        container.append(child);
        return child;
    }

    function summary(container, entries) {
        const grid = add(container, "section", "stats-grid");
        grid.setAttribute("aria-label", "Summary");
        const colors = ["blue", "amber", "teal", "purple"];
        entries.forEach(([label, value, icon], index) => {
            const card = add(grid, "div", "stat-card");
            const heading = add(card, "div", "stat-top");
            const badge = add(heading, "span", "stat-icon " + colors[index % colors.length]);
            badge.setAttribute("aria-hidden", "true");
            const glyph = document.createElement("i");
            glyph.className = "bi bi-" + icon;
            badge.append(glyph);
            add(heading, "span", "stat-label", label);
            add(card, "strong", "stat-number", value);
        });
        container.prepend(grid);
    }

    function calendar(container, month, events) {
        const [year, number] = month.split("-").map(Number);
        const first = new Date(year, number - 1, 1);
        const days = new Date(year, number, 0).getDate();
        const view = add(container, "div", "calendar-view-content");
        view.tabIndex = 0;
        view.setAttribute("role", "region");
        view.setAttribute("aria-label", first.toLocaleDateString("en-PH", {month:"long", year:"numeric"}));
        const grid = add(view, "div", "calendar-month-grid");
        for (const day of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]) {
            add(grid, "div", "calendar-weekday", day);
        }
        const today = new Date().toDateString();
        const cells = new Map();
        const start = 1 - first.getDay();
        for (let day = start; day <= days || (day - start) % 7; day++) {
            const date = new Date(year, number - 1, day);
            const cell = add(grid, "div", "calendar-day-cell");
            const prefix = role === "student" ? "is-" : "";
            if (day < 1 || day > days) cell.classList.add(prefix + "outside-month");
            else cells.set(date.toDateString(), cell);
            if (date.toDateString() === today) cell.classList.add(prefix + "today");
            add(cell, "span", "calendar-day-number", date.getDate());
        }
        for (const event of events) {
            const cell = cells.get(new Date(event.starts_at).toDateString());
            if (cell) add(cell, "span", "calendar-event-label", event.title);
        }
    }

    return {summary, calendar};
})();
