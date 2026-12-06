const byId = (id) => document.getElementById(id);
const algorithm = byId("algorithm");
const generateButton = byId("generateButton");
const result = byId("result");
const groupFilter = byId("groupFilter");
const dayFilter = byId("dayFilter");
const scheduleView = byId("scheduleView");
const historyRows = byId("historyRows");
const historyMore = byId("historyMore");
const weekdays = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница"];
const algorithms = {
    cp_sat: "CP-SAT (OR-Tools)",
    greedy: "Жадный алгоритм",
    genetic: "Генетический алгоритм"
};
const formatDate = new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "short",
    timeStyle: "short"
});
let activeSchedule = null;
let slotsPerDay = 6;
let nextHistoryId = null;
let historyRequest = 0;

function showStatus(message, state) {
    byId("status").textContent = message;
    byId("status").dataset.state = state;
}

async function requestJson(url, fallback, options) {
    const response = await fetch(url, options).catch(() => {
        throw new Error(fallback);
    });
    const data = await response.json().catch(() => null);
    if (!response.ok || !data) {
        const detail = data?.detail;
        throw new Error((typeof detail === "string" ? detail : detail?.message) || fallback);
    }
    return data;
}

function groupKey(lesson) {
    return String(lesson.group_id ?? lesson.group);
}

function lessonSlot(lesson) {
    const last = lesson.time_slot + lesson.duration - 1;
    return lesson.duration > 1 ? `${lesson.time_slot}–${last}` : lesson.time_slot;
}

function renderList(lessons) {
    const rows = document.createDocumentFragment();
    for (const lesson of lessons) {
        const row = document.createElement("tr");
        for (const value of [
            weekdays[lesson.day - 1], lessonSlot(lesson), lesson.subject,
            lesson.teacher, lesson.group, lesson.room
        ]) {
            row.insertCell().textContent = value;
        }
        rows.append(row);
    }
    byId("scheduleTable").replaceChildren(rows);
}

function renderWeek(lessons, dayFilterValue) {
    const days = dayFilterValue
        ? [dayFilterValue]
        : weekdays.map((name, index) => index + 1);
    byId("weekBody").closest("table").classList.toggle("single-day", days.length === 1);
    const dayHeader = document.createElement("tr");
    for (const title of ["Пара", ...days.map((day) => weekdays[day - 1])]) {
        const header = document.createElement("th");
        header.scope = "col";
        header.textContent = title;
        dayHeader.append(header);
    }
    byId("weekHead").replaceChildren(dayHeader);

    const lessonsBySlot = new Map();
    const slotCount = activeSchedule.schedule.reduce(
        (max, lesson) => Math.max(max, lesson.time_slot + lesson.duration - 1),
        slotsPerDay
    );
    for (const lesson of lessons) {
        for (let slot = lesson.time_slot; slot < lesson.time_slot + lesson.duration; slot++) {
            const key = `${lesson.day}:${slot}`;
            if (!lessonsBySlot.has(key)) lessonsBySlot.set(key, []);
            lessonsBySlot.get(key).push(lesson);
        }
    }

    const rows = document.createDocumentFragment();
    for (let slot = 1; slot <= slotCount; slot++) {
        const row = document.createElement("tr");
        const header = document.createElement("th");
        header.scope = "row";
        header.textContent = slot;
        row.append(header);
        for (const day of days) {
            const cell = row.insertCell();
            const assignments = lessonsBySlot.get(`${day}:${slot}`) || [];
            if (!assignments.length) cell.textContent = "—";
            for (const lesson of assignments) {
                const card = document.createElement("div");
                card.className = "lesson-card";
                const subject = document.createElement("strong");
                subject.textContent = lesson.subject;
                const details = document.createElement("span");
                details.textContent = `${lesson.group} · ${lesson.room}`;
                const teacher = document.createElement("span");
                teacher.textContent = lesson.teacher;
                card.append(subject, details, teacher);
                if (slot > lesson.time_slot) {
                    const continuation = document.createElement("span");
                    continuation.textContent = "Продолжение занятия";
                    card.append(continuation);
                }
                cell.append(card);
            }
        }
        rows.append(row);
    }
    byId("weekBody").replaceChildren(rows);
}

function renderFilteredSchedule() {
    const group = groupFilter.value;
    const day = Number(dayFilter.value);
    const lessons = activeSchedule.schedule.filter(
        (lesson) => (!group || groupKey(lesson) === group) && (!day || lesson.day === day)
    );
    const showWeek = scheduleView.value === "week";
    byId("weekView").hidden = !showWeek;
    byId("listView").hidden = showWeek;
    byId("weekHint").hidden = !showWeek || Boolean(day);
    byId("filterStatus").textContent = lessons.length
        ? `Показано занятий: ${lessons.length}`
        : "По выбранным фильтрам занятий нет.";
    if (showWeek) renderWeek(lessons, day);
    else renderList(lessons);
}

function showSchedule(data) {
    activeSchedule = data;
    const groups = new Map(data.schedule.map((lesson) => [groupKey(lesson), lesson.group]));
    const orderedGroups = [...groups].sort((a, b) => a[1].localeCompare(b[1], "ru", { numeric: true }));
    groupFilter.replaceChildren(
        new Option("Все группы", ""),
        ...orderedGroups.map(([key, name]) => new Option(name, key))
    );
    dayFilter.value = "";
    byId("resultDetails").textContent = `№ ${data.schedule_id} · ${algorithms[data.algorithm] ?? data.algorithm}`;
    byId("score").textContent = data.metrics.score;
    byId("lessonCount").textContent = data.schedule.length;
    byId("groupWindows").textContent = data.metrics.group_windows;
    byId("teacherWindows").textContent = data.metrics.teacher_windows;
    byId("daysCount").textContent = data.metrics.days_count;
    renderFilteredSchedule();
    result.hidden = false;
}

async function loadHistory(append = false) {
    const request = ++historyRequest;
    historyMore.disabled = true;
    const url = append ? `/schedules?before_id=${nextHistoryId}` : "/schedules";
    try {
        const data = await requestJson(url, "Не удалось загрузить историю.");
        if (request !== historyRequest) return;
        if (!append) historyRows.replaceChildren();
        for (const item of data.items) {
            const row = historyRows.insertRow();
            const link = document.createElement("a");
            link.href = `/?schedule=${item.schedule_id}#result`;
            link.textContent = `Открыть № ${item.schedule_id}`;
            row.insertCell().append(link);
            for (const value of [
                formatDate.format(new Date(item.created_at)),
                algorithms[item.algorithm] ?? item.algorithm,
                item.lesson_count,
                item.score
            ]) {
                row.insertCell().textContent = value;
            }
        }
        const empty = historyRows.rows.length === 0;
        byId("historyView").hidden = empty;
        byId("historyStatus").textContent = empty ? "Сохранённых расписаний пока нет." : "";
        nextHistoryId = data.next_before_id;
        historyMore.hidden = nextHistoryId === null;
    } catch (error) {
        if (request === historyRequest) byId("historyStatus").textContent = error.message;
    } finally {
        if (request === historyRequest) historyMore.disabled = false;
    }
}

async function loadSources() {
    try {
        const data = await requestJson("/data", "Не удалось загрузить исходные данные.");
        slotsPerDay = data.slots_per_day;
        const counts = byId("sourceCounts");
        for (const [title, key] of [
            ["Группы", "groups"], ["Преподаватели", "teachers"], ["Аудитории", "rooms"],
            ["Предметы", "subjects"], ["Занятия", "lessons"]
        ]) {
            const metric = document.createElement("div");
            const term = document.createElement("dt");
            const value = document.createElement("dd");
            term.textContent = title;
            value.textContent = data[key].length;
            metric.append(term, value);
            counts.append(metric);
        }
        counts.hidden = false;
        byId("sourceStatus").textContent = "";
    } catch (error) {
        byId("sourceStatus").textContent = error.message;
    }
}

byId("generator").addEventListener("submit", async (event) => {
    event.preventDefault();
    generateButton.disabled = true;
    showStatus("Составляем расписание…", "pending");
    try {
        const data = await requestJson("/generate", "Не удалось составить расписание.", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ algorithm: algorithm.value })
        });
        showSchedule(data);
        showStatus("Расписание сформировано и сохранено.", "success");
        const url = new URL(location.href);
        url.searchParams.set("schedule", data.schedule_id);
        url.hash = "result";
        window.history.replaceState(null, "", url);
        byId("result-title").focus();
        loadHistory();
    } catch (error) {
        showStatus(error.message, "error");
    } finally {
        generateButton.disabled = false;
    }
});

async function openSavedSchedule(id) {
    generateButton.disabled = true;
    showStatus("Открываем сохранённое расписание…", "pending");
    try {
        const data = await requestJson(
            `/schedules/${encodeURIComponent(id)}`, "Не удалось открыть расписание."
        );
        showSchedule(data);
        algorithm.value = data.algorithm;
        showStatus("", "");
        if (location.hash === "#result") byId("result-title").focus();
    } catch (error) {
        showStatus(error.message, "error");
    } finally {
        generateButton.disabled = false;
    }
}

groupFilter.addEventListener("change", renderFilteredSchedule);
dayFilter.addEventListener("change", renderFilteredSchedule);
scheduleView.addEventListener("change", renderFilteredSchedule);
historyMore.addEventListener("click", () => loadHistory(true));
for (const image of document.querySelectorAll(".graphs img")) {
    const showGraphError = () => {
        image.parentElement.hidden = true;
        image.closest("figure").querySelector(".graph-error").hidden = false;
    };
    image.addEventListener("error", showGraphError);
    if (image.complete && !image.naturalWidth) showGraphError();
}

loadSources();
loadHistory();
const savedId = new URLSearchParams(location.search).get("schedule");
if (savedId) openSavedSchedule(savedId);
