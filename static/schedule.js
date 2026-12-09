const byId = (id) => document.getElementById(id);
const algorithm = byId("algorithm");
const generateButton = byId("generateButton");
const result = byId("result");
const programFilter = byId("programFilter");
const courseFilter = byId("courseFilter");
const groupFilter = byId("groupFilter");
const teacherFilter = byId("teacherFilter");
const roomFilter = byId("roomFilter");
const searchFilter = byId("searchFilter");
const dayFilter = byId("dayFilter");
const scheduleView = byId("scheduleView");
const historyRows = byId("historyRows");
const historyMore = byId("historyMore");
const compareSelectedButton = byId("compareSelectedButton");
const compareResult = byId("compareResult");
const editModeButton = byId("editModeButton");
const editToolbar = byId("editToolbar");
const saveEditsButton = byId("saveEditsButton");
const cancelEditsButton = byId("cancelEditsButton");
const validationErrorsList = byId("validationErrors");
const exportXlsxButton = byId("exportXlsxButton");
const printScheduleButton = byId("printScheduleButton");
const paramDaysCount = byId("paramDaysCount");
const paramSlotsPerDay = byId("paramSlotsPerDay");
const paramTimeLimit = byId("paramTimeLimit");
const paramMaxLessonsPerDay = byId("paramMaxLessonsPerDay");
const paramMaxSameSubject = byId("paramMaxSameSubject");
const paramWeightGroupWindows = byId("paramWeightGroupWindows");
const paramWeightTeacherWindows = byId("paramWeightTeacherWindows");
const paramWeightDaysCount = byId("paramWeightDaysCount");
const paramWeightSingleLessonDay = byId("paramWeightSingleLessonDay");
const paramWeightLoadImbalance = byId("paramWeightLoadImbalance");
const paramWeightRoomWaste = byId("paramWeightRoomWaste");
const scheduleNameInput = byId("scheduleNameInput");
const scheduleCommentInput = byId("scheduleCommentInput");
const datasetSelect = byId("datasetSelect");
const datasetControls = byId("datasetControls");
const activateDatasetButton = byId("activateDatasetButton");
const datasetNameInput = byId("datasetNameInput");
const importPanel = byId("importPanel");
const openImportButton = byId("openImportButton");
const closeImportButton = byId("closeImportButton");
const loadTemplateButton = byId("loadTemplateButton");
const navImportLink = byId("navImportLink");
const prevStepButton = byId("prevStepButton");
const nextStepButton = byId("nextStepButton");
const importOnlyButton = byId("importOnlyButton");
const importAndGenerateButton = byId("importAndGenerateButton");
const groupsInput = byId("groupsInput");
const roomsInput = byId("roomsInput");
const teachersInput = byId("teachersInput");
const curriculumInput = byId("curriculumInput");
const stepTabs = [...document.querySelectorAll(".step-tab")];
const stepPanels = [...document.querySelectorAll("[data-step-panel]")];
const stepInputs = [groupsInput, roomsInput, teachersInput, curriculumInput];
let currentImportStep = 0;
const weekdays = [
    "Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"
];
const lessonTypes = {
    lecture: "Лекция",
    practice: "Практика"
};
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
let originalScheduleSnapshot = null;
let availableRooms = [];
let editMode = false;
let hasUnsavedEdits = false;
let lastValidationValid = true;
let daysCount = 5;
let slotsPerDay = 6;
let nextHistoryId = null;
let historyRequest = 0;
const selectedForCompare = new Set();

function collectOptimizationParams() {
    const parseIntOr = (input, fallback) => {
        const parsed = Number.parseInt(input.value, 10);
        return Number.isFinite(parsed) ? parsed : fallback;
    };
    const maxLessonsRaw = parseIntOr(paramMaxLessonsPerDay, 5);
    const maxSubjectRaw = parseIntOr(paramMaxSameSubject, 2);
    return {
        days_count: Math.max(1, Math.min(7, parseIntOr(paramDaysCount, daysCount))),
        slots_per_day: Math.max(1, Math.min(10, parseIntOr(paramSlotsPerDay, slotsPerDay))),
        max_time_in_seconds: Math.max(1, Math.min(300, Number.parseFloat(paramTimeLimit.value) || 60)),
        max_lessons_per_day: maxLessonsRaw > 0 ? maxLessonsRaw : null,
        max_same_subject_per_day: maxSubjectRaw > 0 ? maxSubjectRaw : null,
        weight_group_windows: Math.max(0, Math.min(20, parseIntOr(paramWeightGroupWindows, 3))),
        weight_teacher_windows: Math.max(0, Math.min(20, parseIntOr(paramWeightTeacherWindows, 2))),
        weight_days_count: Math.max(0, Math.min(20, parseIntOr(paramWeightDaysCount, 1))),
        weight_single_lesson_day: Math.max(0, Math.min(20, parseIntOr(paramWeightSingleLessonDay, 2))),
        weight_load_imbalance: Math.max(0, Math.min(20, parseIntOr(paramWeightLoadImbalance, 1))),
        weight_room_waste: Math.max(0, Math.min(20, parseIntOr(paramWeightRoomWaste, 1)))
    };
}

function showEditStatus(message, state = "") {
    const el = byId("editStatus");
    el.textContent = message;
    el.dataset.state = state;
}

function renderValidationErrors(errors) {
    validationErrorsList.replaceChildren();
    if (!errors || !errors.length) {
        validationErrorsList.hidden = true;
        return;
    }
    for (const err of errors) {
        const li = document.createElement("li");
        li.textContent = err;
        validationErrorsList.append(li);
    }
    validationErrorsList.hidden = false;
}

function updateMetricsDisplay(metrics, lessonCount) {
    byId("score").textContent = metrics.score ?? "—";
    byId("lessonCount").textContent = lessonCount;
    byId("groupWindows").textContent = metrics.group_windows ?? "—";
    byId("teacherWindows").textContent = metrics.teacher_windows ?? "—";
    byId("daysCount").textContent = metrics.days_count ?? "—";
    byId("singleLessonDays").textContent = metrics.single_lesson_days ?? "—";
    byId("loadImbalance").textContent = metrics.load_imbalance ?? "—";
    byId("roomWaste").textContent = metrics.room_waste ?? "—";
}

function setEditMode(enabled) {
    editMode = enabled;
    editToolbar.hidden = !enabled;
    editModeButton.textContent = enabled ? "Выйти из правки" : "Режим правки";
    if (enabled && scheduleView.value !== "week") {
        scheduleView.value = "week";
    }
    if (!enabled) {
        renderValidationErrors([]);
    }
    renderFilteredSchedule();
}

async function validateActiveEdits() {
    if (!activeSchedule) return;
    showEditStatus("Проверяем конфликты…", "pending");
    saveEditsButton.disabled = true;
    try {
        const payload = {
            items: activeSchedule.schedule.map((item) => ({
                lesson_id: item.lesson_id,
                day: item.day,
                time_slot: item.time_slot,
                room_id: item.room_id,
                teacher_id: item.teacher_id ?? null
            })),
            params: collectOptimizationParams()
        };
        const res = await requestJson("/validate", "Не удалось проверить расписание.", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.schedule && res.schedule.length) {
            activeSchedule.schedule = res.schedule;
        }
        if (res.metrics) {
            activeSchedule.metrics = res.metrics;
            updateMetricsDisplay(res.metrics, activeSchedule.schedule.length);
        }
        lastValidationValid = Boolean(res.valid);
        renderValidationErrors(res.errors || []);
        if (res.valid) {
            showEditStatus("Конфликтов нет. Можно сохранить изменения.", "success");
            saveEditsButton.disabled = !hasUnsavedEdits;
        } else {
            showEditStatus(`Найдено конфликтов: ${res.errors.length}`, "error");
            saveEditsButton.disabled = true;
        }
        renderFilteredSchedule();
    } catch (error) {
        lastValidationValid = false;
        showEditStatus(error.message, "error");
    }
}

async function moveLesson(lessonId, targetDay, targetSlot, targetRoomId = null) {
    if (!activeSchedule) return;
    const item = activeSchedule.schedule.find((entry) => entry.lesson_id === lessonId);
    if (!item) return;
    const changed =
        item.day !== targetDay
        || item.time_slot !== targetSlot
        || (targetRoomId !== null && item.room_id !== targetRoomId);
    if (!changed) return;

    item.day = targetDay;
    item.time_slot = targetSlot;
    if (targetRoomId !== null) {
        item.room_id = targetRoomId;
        const roomObj = availableRooms.find((r) => r.id === targetRoomId);
        if (roomObj) item.room = roomObj.name;
    }
    hasUnsavedEdits = true;
    await validateActiveEdits();
}

async function saveManualEdits() {
    if (!activeSchedule || !lastValidationValid) return;
    saveEditsButton.disabled = true;
    showEditStatus("Сохраняем изменения…", "pending");
    try {
        const updated = await requestJson(
            `/schedules/${activeSchedule.schedule_id}`,
            "Не удалось сохранить изменения.",
            {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    items: activeSchedule.schedule.map((item) => ({
                        lesson_id: item.lesson_id,
                        day: item.day,
                        time_slot: item.time_slot,
                        room_id: item.room_id,
                        teacher_id: item.teacher_id ?? null
                    })),
                    params: collectOptimizationParams()
                })
            }
        );
        hasUnsavedEdits = false;
        showSchedule(updated);
        showEditStatus("Изменения сохранены.", "success");
        loadHistory();
    } catch (error) {
        showEditStatus(error.message, "error");
        saveEditsButton.disabled = false;
    }
}

function cancelManualEdits() {
    if (!originalScheduleSnapshot) return;
    hasUnsavedEdits = false;
    lastValidationValid = true;
    showSchedule(JSON.parse(JSON.stringify(originalScheduleSnapshot)));
    setEditMode(false);
}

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

function lessonGroups(lesson) {
    if (Array.isArray(lesson.groups) && lesson.groups.length) {
        return lesson.groups.map((group) => ({
            key: String(group.id ?? group.name ?? ""),
            name: group.name ?? "",
            program: group.program ?? "",
            course: group.course
        }));
    }
    return [{
        key: String(lesson.group_id ?? lesson.group ?? ""),
        name: lesson.group ?? "",
        program: lesson.program ?? "",
        course: lesson.course
    }];
}

function teacherKey(lesson) {
    return String(lesson.teacher_id ?? lesson.teacher ?? "");
}

function roomKey(lesson) {
    return String(lesson.room_id ?? lesson.room ?? "");
}

function lessonTypeLabel(lesson) {
    if (!lesson.lesson_type) return "";
    return lessonTypes[lesson.lesson_type] ?? lesson.lesson_type;
}

function lessonSlot(lesson) {
    const duration = lesson.duration ?? 1;
    const last = lesson.time_slot + duration - 1;
    return duration > 1 ? `${lesson.time_slot}–${last}` : lesson.time_slot;
}

function activeDaysCount(scheduleItems) {
    const maxDay = scheduleItems.reduce((max, lesson) => Math.max(max, lesson.day || 0), 0);
    return Math.min(weekdays.length, Math.max(daysCount, maxDay, 5));
}

function updateDayFilterOptions(scheduleItems) {
    const current = dayFilter.value;
    const count = activeDaysCount(scheduleItems);
    const options = [new Option("Вся неделя", "")];
    for (let day = 1; day <= count; day++) {
        options.push(new Option(weekdays[day - 1], String(day)));
    }
    dayFilter.replaceChildren(...options);
    if (current && Number(current) <= count) {
        dayFilter.value = current;
    } else {
        dayFilter.value = "";
    }
}

function updateGroupFilterOptions() {
    if (!activeSchedule) return;
    const selectedProgram = programFilter.value;
    const selectedCourse = courseFilter.value;
    const previousGroup = groupFilter.value;

    const groups = new Map();
    for (const lesson of activeSchedule.schedule) {
        for (const group of lessonGroups(lesson)) {
            const matchesProgram = !selectedProgram || (group.program || "") === selectedProgram;
            const matchesCourse = !selectedCourse || String(group.course ?? "") === selectedCourse;
            if (matchesProgram && matchesCourse) {
                groups.set(group.key, group.name);
            }
        }
    }

    const orderedGroups = [...groups].sort(
        (a, b) => a[1].localeCompare(b[1], "ru", { numeric: true })
    );
    groupFilter.replaceChildren(
        new Option("Все группы", ""),
        ...orderedGroups.map(([key, name]) => new Option(name, key))
    );
    if (previousGroup && groups.has(previousGroup)) {
        groupFilter.value = previousGroup;
    } else {
        groupFilter.value = "";
    }
}

function renderList(lessons) {
    const rows = document.createDocumentFragment();
    for (const lesson of lessons) {
        const row = document.createElement("tr");
        const dayName = weekdays[(lesson.day || 1) - 1] ?? `День ${lesson.day}`;
        for (const value of [
            dayName,
            lessonSlot(lesson),
            lesson.subject,
            lessonTypeLabel(lesson) || "—",
            lesson.teacher,
            lesson.group,
            lesson.room
        ]) {
            row.insertCell().textContent = value;
        }
        rows.append(row);
    }
    byId("scheduleTable").replaceChildren(rows);
}

function renderWeek(lessons, dayFilterValue) {
    const totalDays = activeDaysCount(activeSchedule.schedule);
    const days = dayFilterValue
        ? [dayFilterValue]
        : Array.from({ length: totalDays }, (_, index) => index + 1);
    byId("weekBody").closest("table").classList.toggle("single-day", days.length === 1);
    const dayHeader = document.createElement("tr");
    for (const title of ["Пара", ...days.map((day) => weekdays[day - 1] ?? `День ${day}`)]) {
        const header = document.createElement("th");
        header.scope = "col";
        header.textContent = title;
        dayHeader.append(header);
    }
    byId("weekHead").replaceChildren(dayHeader);

    const lessonsBySlot = new Map();
    const slotCount = activeSchedule.schedule.reduce(
        (max, lesson) => Math.max(max, lesson.time_slot + (lesson.duration ?? 1) - 1),
        slotsPerDay
    );
    for (const lesson of lessons) {
        const duration = lesson.duration ?? 1;
        for (let slot = lesson.time_slot; slot < lesson.time_slot + duration; slot++) {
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
            if (editMode) {
                cell.dataset.day = String(day);
                cell.dataset.slot = String(slot);
                cell.addEventListener("dragover", (event) => {
                    event.preventDefault();
                    cell.classList.add("drop-target");
                });
                cell.addEventListener("dragleave", () => {
                    cell.classList.remove("drop-target");
                });
                cell.addEventListener("drop", (event) => {
                    event.preventDefault();
                    cell.classList.remove("drop-target");
                    const draggedId = Number(event.dataTransfer.getData("text/plain"));
                    if (Number.isFinite(draggedId)) {
                        moveLesson(draggedId, day, slot);
                    }
                });
            }
            const assignments = lessonsBySlot.get(`${day}:${slot}`) || [];
            if (!assignments.length) cell.textContent = "—";
            for (const lesson of assignments) {
                const card = document.createElement("div");
                const typeClass = lesson.lesson_type === "lecture"
                    ? " lesson-lecture"
                    : lesson.lesson_type === "practice"
                        ? " lesson-practice"
                        : "";
                card.className = `lesson-card${typeClass}${editMode && slot === lesson.time_slot ? " draggable" : ""}`;

                if (editMode && slot === lesson.time_slot) {
                    card.draggable = true;
                    card.addEventListener("dragstart", (event) => {
                        event.dataTransfer.setData("text/plain", String(lesson.lesson_id));
                        event.dataTransfer.effectAllowed = "move";
                    });
                }

                const typeText = lessonTypeLabel(lesson);
                if (typeText) {
                    const badge = document.createElement("span");
                    badge.className = "lesson-type";
                    badge.textContent = typeText;
                    card.append(badge);
                }

                const subject = document.createElement("strong");
                subject.textContent = lesson.subject;
                const details = document.createElement("span");
                details.textContent = `${lesson.group} · ${lesson.room}`;
                const teacher = document.createElement("span");
                teacher.textContent = lesson.teacher;
                card.append(subject, details, teacher);
                if (editMode && slot === lesson.time_slot && availableRooms.length) {
                    const roomSelect = document.createElement("select");
                    roomSelect.className = "lesson-room-select";
                    roomSelect.setAttribute("aria-label", `Аудитория для ${lesson.subject}`);
                    for (const room of availableRooms) {
                        const opt = new Option(`${room.name} (${room.capacity})`, String(room.id));
                        if (room.id === lesson.room_id) opt.selected = true;
                        roomSelect.append(opt);
                    }
                    roomSelect.addEventListener("change", () => {
                        moveLesson(lesson.lesson_id, lesson.day, lesson.time_slot, Number(roomSelect.value));
                    });
                    card.append(roomSelect);
                }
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
    if (!activeSchedule) return;
    const program = programFilter.value;
    const course = courseFilter.value;
    const group = groupFilter.value;
    const teacher = teacherFilter.value;
    const room = roomFilter.value;
    const query = searchFilter.value.trim().toLowerCase();
    const day = Number(dayFilter.value);

    const lessons = activeSchedule.schedule.filter((lesson) => {
        const groups = lessonGroups(lesson);
        const matchesGroupCriteria = groups.some(
            (item) =>
                (!program || (item.program || "") === program)
                && (!course || String(item.course ?? "") === course)
                && (!group || item.key === group)
        );
        const matchesQuery = !query || [
            lesson.subject,
            lesson.teacher,
            lesson.group,
            lesson.room,
            lessonTypeLabel(lesson)
        ].join(" ").toLowerCase().includes(query);
        return (
            matchesGroupCriteria
            && (!teacher || teacherKey(lesson) === teacher)
            && (!room || roomKey(lesson) === room)
            && (!day || lesson.day === day)
            && matchesQuery
        );
    });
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
    originalScheduleSnapshot = JSON.parse(JSON.stringify(data));
    hasUnsavedEdits = false;
    lastValidationValid = true;
    saveEditsButton.disabled = true;
    renderValidationErrors([]);

    const programs = [...new Set(
        data.schedule
            .flatMap((lesson) => lessonGroups(lesson).map((group) => group.program))
            .filter(Boolean)
    )].sort((a, b) => a.localeCompare(b, "ru", { numeric: true }));
    programFilter.replaceChildren(
        new Option("Все направления", ""),
        ...programs.map((name) => new Option(name, name))
    );

    const courses = [...new Set(
        data.schedule
            .flatMap((lesson) => lessonGroups(lesson).map((group) => group.course))
            .filter((value) => value !== undefined && value !== null && value !== "")
    )].sort((a, b) => Number(a) - Number(b));
    courseFilter.replaceChildren(
        new Option("Все курсы", ""),
        ...courses.map((course) => new Option(`${course} курс`, String(course)))
    );

    const teachers = new Map(
        data.schedule.map((lesson) => [teacherKey(lesson), lesson.teacher])
    );
    const orderedTeachers = [...teachers].sort(
        (a, b) => a[1].localeCompare(b[1], "ru")
    );
    teacherFilter.replaceChildren(
        new Option("Все преподаватели", ""),
        ...orderedTeachers.map(([key, name]) => new Option(name, key))
    );

    const rooms = new Map(
        data.schedule.map((lesson) => [roomKey(lesson), lesson.room])
    );
    const orderedRooms = [...rooms].sort(
        (a, b) => a[1].localeCompare(b[1], "ru", { numeric: true })
    );
    roomFilter.replaceChildren(
        new Option("Все аудитории", ""),
        ...orderedRooms.map(([key, name]) => new Option(name, key))
    );

    updateGroupFilterOptions();
    updateDayFilterOptions(data.schedule);

    const titlePart = data.name ? `${data.name} (№ ${data.schedule_id})` : `№ ${data.schedule_id}`;
    byId("resultDetails").textContent = `${titlePart} · ${algorithms[data.algorithm] ?? data.algorithm}`;
    const commentEl = byId("resultComment");
    if (data.comment) {
        commentEl.textContent = data.comment;
        commentEl.hidden = false;
    } else {
        commentEl.textContent = "";
        commentEl.hidden = true;
    }
    updateMetricsDisplay(data.metrics, data.schedule.length);
    renderFilteredSchedule();
    result.hidden = false;
}

function buildExportUrl(format) {
    if (!activeSchedule) return null;
    const params = new URLSearchParams();
    if (programFilter.value) params.set("program", programFilter.value);
    if (courseFilter.value) params.set("course", courseFilter.value);
    if (groupFilter.value && /^\d+$/.test(groupFilter.value)) {
        params.set("group_id", groupFilter.value);
    }
    if (teacherFilter.value && /^\d+$/.test(teacherFilter.value)) {
        params.set("teacher_id", teacherFilter.value);
    }
    if (roomFilter.value && /^\d+$/.test(roomFilter.value)) {
        params.set("room_id", roomFilter.value);
    }
    if (dayFilter.value) params.set("day", dayFilter.value);
    if (searchFilter.value.trim()) params.set("q", searchFilter.value.trim());
    const qs = params.toString();
    return `/schedules/${activeSchedule.schedule_id}/export.${format}${qs ? `?${qs}` : ""}`;
}

function updateCompareButton() {
    const count = selectedForCompare.size;
    compareSelectedButton.textContent = `Сравнить выбранные (${count}/2)`;
    compareSelectedButton.disabled = count !== 2;
}

async function compareSelectedSchedules() {
    const ids = [...selectedForCompare];
    if (ids.length !== 2) return;
    compareSelectedButton.disabled = true;
    try {
        const data = await requestJson(
            `/schedules/compare?first_id=${ids[0]}&second_id=${ids[1]}`,
            "Не удалось сравнить расписания."
        );
        const firstLabel = data.first.name
            ? `${data.first.name} (№ ${data.first.schedule_id})`
            : `№ ${data.first.schedule_id}`;
        const secondLabel = data.second.name
            ? `${data.second.name} (№ ${data.second.schedule_id})`
            : `№ ${data.second.schedule_id}`;
        const rows = [
            ["Общая оценка", "score"],
            ["Окон у групп", "group_windows"],
            ["Окон у преподавателей", "teacher_windows"],
            ["Учебных дней", "days_count"],
            ["Дней с 1 парой", "single_lesson_days"],
            ["Неравномерность дней", "load_imbalance"],
            ["Избыток вместимости", "room_waste"]
        ];
        const heading = document.createElement("h3");
        heading.textContent = "Сравнение расписаний";
        const wrapper = document.createElement("div");
        wrapper.className = "table-wrapper";
        const table = document.createElement("table");
        const thead = document.createElement("thead");
        const headRow = thead.insertRow();
        for (const text of ["Метрика", firstLabel, secondLabel, "Разница (2 − 1)"]) {
            const th = document.createElement("th");
            th.textContent = text;
            headRow.append(th);
        }
        const tbody = document.createElement("tbody");
        for (const [label, key] of rows) {
            const tr = tbody.insertRow();
            const v1 = data.first.metrics?.[key] ?? "—";
            const v2 = data.second.metrics?.[key] ?? "—";
            const delta = data.deltas?.[key];
            tr.insertCell().textContent = label;
            tr.insertCell().textContent = String(v1);
            tr.insertCell().textContent = String(v2);
            const deltaCell = tr.insertCell();
            const span = document.createElement("span");
            if (typeof delta === "number") {
                span.className = delta < 0 ? "delta-better" : delta > 0 ? "delta-worse" : "delta-neutral";
                span.textContent = `${delta > 0 ? "+" : ""}${delta}`;
            } else {
                span.className = "delta-neutral";
                span.textContent = "—";
            }
            deltaCell.append(span);
        }
        table.append(thead, tbody);
        wrapper.append(table);
        compareResult.replaceChildren(heading, wrapper);
        compareResult.hidden = false;
    } catch (error) {
        byId("historyStatus").textContent = error.message;
    } finally {
        updateCompareButton();
    }
}

async function renameScheduleItem(item) {
    const newName = window.prompt("Название расписания:", item.name || "");
    if (newName === null) return;
    const newComment = window.prompt("Комментарий к расписанию:", item.comment || "");
    if (newComment === null) return;
    try {
        const updated = await requestJson(
            `/schedules/${item.schedule_id}`,
            "Не удалось обновить расписание.",
            {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ name: newName, comment: newComment })
            }
        );
        if (activeSchedule && activeSchedule.schedule_id === item.schedule_id) {
            showSchedule(updated);
        }
        loadHistory();
    } catch (error) {
        byId("historyStatus").textContent = error.message;
    }
}

async function deleteScheduleItem(scheduleId) {
    if (!window.confirm(`Удалить расписание № ${scheduleId}?`)) return;
    try {
        await requestJson(
            `/schedules/${scheduleId}`,
            "Не удалось удалить расписание.",
            { method: "DELETE" }
        );
        selectedForCompare.delete(scheduleId);
        updateCompareButton();
        if (activeSchedule && activeSchedule.schedule_id === scheduleId) {
            activeSchedule = null;
            result.hidden = true;
        }
        loadHistory();
    } catch (error) {
        byId("historyStatus").textContent = error.message;
    }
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
            const checkCell = row.insertCell();
            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.checked = selectedForCompare.has(item.schedule_id);
            checkbox.setAttribute("aria-label", `Выбрать расписание № ${item.schedule_id} для сравнения`);
            checkbox.addEventListener("change", () => {
                if (checkbox.checked) {
                    if (selectedForCompare.size >= 2) {
                        checkbox.checked = false;
                        return;
                    }
                    selectedForCompare.add(item.schedule_id);
                } else {
                    selectedForCompare.delete(item.schedule_id);
                }
                updateCompareButton();
            });
            checkCell.append(checkbox);

            const titleCell = row.insertCell();
            const link = document.createElement("a");
            link.href = `/?schedule=${item.schedule_id}#result`;
            link.textContent = item.name
                ? `${item.name} (№ ${item.schedule_id})`
                : `Открыть № ${item.schedule_id}`;
            titleCell.append(link);
            if (item.dataset_name) {
                const dsSpan = document.createElement("span");
                dsSpan.className = "history-comment";
                dsSpan.textContent = `Сценарий: ${item.dataset_name}`;
                titleCell.append(dsSpan);
            }
            if (item.comment) {
                const commentSpan = document.createElement("span");
                commentSpan.className = "history-comment";
                commentSpan.textContent = item.comment;
                titleCell.append(commentSpan);
            }

            for (const value of [
                formatDate.format(new Date(item.created_at)),
                algorithms[item.algorithm] ?? item.algorithm,
                item.lesson_count,
                item.score
            ]) {
                row.insertCell().textContent = value;
            }

            const actionsCell = row.insertCell();
            const actionsWrap = document.createElement("div");
            actionsWrap.className = "history-actions";

            const renameBtn = document.createElement("button");
            renameBtn.type = "button";
            renameBtn.className = "secondary inline-action btn-sm";
            renameBtn.textContent = "Переименовать";
            renameBtn.addEventListener("click", () => renameScheduleItem(item));

            const deleteBtn = document.createElement("button");
            deleteBtn.type = "button";
            deleteBtn.className = "inline-action btn-sm btn-danger";
            deleteBtn.textContent = "Удалить";
            deleteBtn.addEventListener("click", () => deleteScheduleItem(item.schedule_id));

            actionsWrap.append(renameBtn, deleteBtn);
            actionsCell.append(actionsWrap);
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
        daysCount = data.days_count || 5;
        slotsPerDay = data.slots_per_day || 6;
        availableRooms = data.rooms || [];
        paramDaysCount.value = String(daysCount);
        paramSlotsPerDay.value = String(slotsPerDay);
        if (activeSchedule) {
            updateDayFilterOptions(activeSchedule.schedule);
            renderFilteredSchedule();
        }
        const counts = byId("sourceCounts");
        counts.replaceChildren();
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

async function loadDatasets() {
    try {
        const data = await requestJson("/datasets", "Не удалось загрузить сценарии.");
        const items = data.items || [];
        if (!items.length) {
            datasetControls.hidden = true;
            return;
        }
        datasetSelect.replaceChildren(
            ...items.map((ds) => {
                const label = ds.is_active ? `${ds.name} (активен)` : ds.name;
                const opt = new Option(label, String(ds.dataset_id));
                if (ds.is_active) opt.selected = true;
                return opt;
            })
        );
        datasetControls.hidden = false;
    } catch {
        datasetControls.hidden = true;
    }
}

async function activateSelectedDataset() {
    const id = datasetSelect.value;
    if (!id) return;
    activateDatasetButton.disabled = true;
    showStatus("Переключаем сценарий входных данных…", "pending");
    try {
        const res = await requestJson(
            `/datasets/${encodeURIComponent(id)}/activate`,
            "Не удалось переключить сценарий.",
            { method: "POST" }
        );
        await loadSources();
        await loadDatasets();
        showStatus(`Активен сценарий «${res.dataset.name}».`, "success");
    } catch (error) {
        showStatus(error.message, "error");
    } finally {
        activateDatasetButton.disabled = false;
    }
}

async function waitForJob(jobId, onProgress = null) {
    while (true) {
        const job = await requestJson(`/jobs/${encodeURIComponent(jobId)}`, "Ошибка проверки статуса задачи.");
        if (job.status === "completed") {
            return job.result;
        }
        if (job.status === "failed") {
            throw new Error(job.error || job.message || "Не удалось составить расписание.");
        }
        showStatus(`${job.message} (${job.progress}%)`, "pending");
        if (onProgress) onProgress(job);
        await new Promise((resolve) => setTimeout(resolve, 400));
    }
}

byId("generator").addEventListener("submit", async (event) => {
    event.preventDefault();
    generateButton.disabled = true;
    showStatus("Запускаем фоновую оптимизацию…", "pending");
    try {
        const payload = {
            algorithm: algorithm.value,
            name: scheduleNameInput.value.trim() || null,
            comment: scheduleCommentInput.value.trim() || null,
            params: collectOptimizationParams()
        };
        const created = await requestJson("/jobs", "Не удалось запустить задачу оптимизации.", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await waitForJob(created.job_id);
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

function showImportStatus(message, state) {
    byId("importStatus").textContent = message;
    byId("importStatus").dataset.state = state;
}

function updateStepBadges() {
    stepTabs.forEach((tab, index) => {
        const filled = Boolean(stepInputs[index].value.trim());
        tab.classList.toggle("filled", filled);
        const badge = tab.querySelector(".step-badge");
        if (badge) badge.textContent = filled ? "✓" : String(index + 1);
    });
}

function setImportStep(stepIndex) {
    currentImportStep = Math.max(0, Math.min(stepPanels.length - 1, stepIndex));
    stepTabs.forEach((tab, index) => {
        const isActive = index === currentImportStep;
        tab.classList.toggle("active", isActive);
        tab.setAttribute("aria-selected", String(isActive));
    });
    stepPanels.forEach((panel, index) => {
        panel.hidden = index !== currentImportStep;
    });
    prevStepButton.hidden = currentImportStep === 0;
    nextStepButton.hidden = currentImportStep === stepPanels.length - 1;
}

function openImportPanel() {
    importPanel.hidden = false;
    setImportStep(currentImportStep);
    updateStepBadges();
    importPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    byId("import-title").focus();
}

function closeImportPanel() {
    importPanel.hidden = true;
}

async function fillImportTemplate() {
    loadTemplateButton.disabled = true;
    showImportStatus("Загружаем пример входных данных…", "pending");
    try {
        const template = await requestJson(
            "/data/template",
            "Не удалось загрузить пример входных данных."
        );
        groupsInput.value = template.groups_csv;
        roomsInput.value = template.rooms_csv;
        teachersInput.value = template.teachers_csv;
        curriculumInput.value = template.curriculum_txt;
        for (const label of document.querySelectorAll("[data-file-name]")) {
            label.textContent = "Заполнено из примера";
        }
        updateStepBadges();
        showImportStatus("Пример загружен во все 4 шага. Вы можете отредактировать данные или сразу составить расписание.", "success");
    } catch (error) {
        showImportStatus(error.message, "error");
    } finally {
        loadTemplateButton.disabled = false;
    }
}

function focusErrorStep(errorMessage) {
    const fileToStep = [
        ["groups.csv", 0],
        ["rooms.csv", 1],
        ["teachers.csv", 2],
        ["curriculum.txt", 3]
    ];
    for (const [filename, step] of fileToStep) {
        if (errorMessage.includes(filename)) {
            setImportStep(step);
            return;
        }
    }
}

async function submitImportData(runGeneration) {
    const missingStep = stepInputs.findIndex((input) => !input.value.trim());
    if (missingStep !== -1) {
        const names = ["Группы", "Аудитории", "Преподаватели", "Учебный план"];
        setImportStep(missingStep);
        showImportStatus(
            `Заполните шаг ${missingStep + 1} («${names[missingStep]}») или нажмите «Заполнить примером».`,
            "error"
        );
        return;
    }

    importOnlyButton.disabled = true;
    importAndGenerateButton.disabled = true;
    generateButton.disabled = true;
    showImportStatus(
        runGeneration
            ? "Проверяем данные, сохраняем в базу и составляем расписание…"
            : "Проверяем и сохраняем данные в базу…",
        "pending"
    );

    try {
        const payload = {
            groups_csv: groupsInput.value,
            rooms_csv: roomsInput.value,
            teachers_csv: teachersInput.value,
            curriculum_txt: curriculumInput.value,
            dataset_name: datasetNameInput.value.trim() || null,
            params: collectOptimizationParams()
        };
        const data = await requestJson(
            "/data/import",
            "Не удалось загрузить входные данные.",
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            }
        );

        await loadSources();
        await loadDatasets();
        const stats = data.imported;
        const summary = `Загружено: групп — ${stats.groups}, аудиторий — ${stats.rooms}, преподавателей — ${stats.teachers}, предметов — ${stats.subjects}, занятий — ${stats.lessons}.`;

        if (runGeneration) {
            showImportStatus(`${summary} Запускаем фоновую оптимизацию…`, "pending");
            const jobPayload = {
                algorithm: algorithm.value,
                name: scheduleNameInput.value.trim() || null,
                comment: scheduleCommentInput.value.trim() || null,
                params: collectOptimizationParams()
            };
            const created = await requestJson("/jobs", "Не удалось запустить задачу оптимизации.", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(jobPayload)
            });
            const scheduleData = await waitForJob(created.job_id, (job) => {
                showImportStatus(`${summary} ${job.message} (${job.progress}%)`, "pending");
            });
            showSchedule(scheduleData);
            showStatus("Новые данные загружены, расписание сформировано и сохранено.", "success");
            showImportStatus(`${summary} Расписание готово.`, "success");
            const url = new URL(location.href);
            url.searchParams.set("schedule", scheduleData.schedule_id);
            url.hash = "result";
            window.history.replaceState(null, "", url);
            byId("result-title").focus();
            loadHistory();
        } else {
            showImportStatus(`${summary} Теперь можно нажать «Сгенерировать расписание».`, "success");
        }
    } catch (error) {
        focusErrorStep(error.message);
        showImportStatus(error.message, "error");
    } finally {
        importOnlyButton.disabled = false;
        importAndGenerateButton.disabled = false;
        generateButton.disabled = false;
    }
}

openImportButton.addEventListener("click", openImportPanel);
navImportLink.addEventListener("click", (event) => {
    event.preventDefault();
    openImportPanel();
});
closeImportButton.addEventListener("click", closeImportPanel);
loadTemplateButton.addEventListener("click", fillImportTemplate);
prevStepButton.addEventListener("click", () => setImportStep(currentImportStep - 1));
nextStepButton.addEventListener("click", () => setImportStep(currentImportStep + 1));
importOnlyButton.addEventListener("click", () => submitImportData(false));
importAndGenerateButton.addEventListener("click", () => submitImportData(true));

stepTabs.forEach((tab) => {
    tab.addEventListener("click", () => setImportStep(Number(tab.dataset.step)));
});
stepInputs.forEach((input) => {
    input.addEventListener("input", updateStepBadges);
});
for (const fileInput of document.querySelectorAll("input[type='file'][data-file-target]")) {
    fileInput.addEventListener("change", async () => {
        const file = fileInput.files?.[0];
        if (!file) return;
        const targetId = fileInput.dataset.fileTarget;
        const target = byId(targetId);
        const nameLabel = document.querySelector(`[data-file-name='${targetId}']`);
        try {
            target.value = await file.text();
            if (nameLabel) nameLabel.textContent = `Файл: ${file.name}`;
            updateStepBadges();
            showImportStatus(`Файл «${file.name}» загружен.`, "success");
        } catch {
            showImportStatus(`Не удалось прочитать файл «${file.name}».`, "error");
        } finally {
            fileInput.value = "";
        }
    });
}

programFilter.addEventListener("change", () => {
    updateGroupFilterOptions();
    renderFilteredSchedule();
});
courseFilter.addEventListener("change", () => {
    updateGroupFilterOptions();
    renderFilteredSchedule();
});
groupFilter.addEventListener("change", renderFilteredSchedule);
teacherFilter.addEventListener("change", renderFilteredSchedule);
roomFilter.addEventListener("change", renderFilteredSchedule);
searchFilter.addEventListener("input", renderFilteredSchedule);
dayFilter.addEventListener("change", renderFilteredSchedule);
scheduleView.addEventListener("change", renderFilteredSchedule);
historyMore.addEventListener("click", () => loadHistory(true));
compareSelectedButton.addEventListener("click", compareSelectedSchedules);
editModeButton.addEventListener("click", () => setEditMode(!editMode));
saveEditsButton.addEventListener("click", saveManualEdits);
cancelEditsButton.addEventListener("click", cancelManualEdits);
activateDatasetButton.addEventListener("click", activateSelectedDataset);
exportXlsxButton.addEventListener("click", () => {
    const url = buildExportUrl("xlsx");
    if (url) window.location.href = url;
});
printScheduleButton.addEventListener("click", () => window.print());
for (const image of document.querySelectorAll(".graphs img")) {
    const showGraphError = () => {
        image.parentElement.hidden = true;
        image.closest("figure").querySelector(".graph-error").hidden = false;
    };
    image.addEventListener("error", showGraphError);
    if (image.complete && !image.naturalWidth) showGraphError();
}

loadSources();
loadDatasets();
loadHistory();
const savedId = new URLSearchParams(location.search).get("schedule");
if (savedId) openSavedSchedule(savedId);
