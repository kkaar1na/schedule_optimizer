import csv
import io
import re
from collections import Counter
from pathlib import Path

from models.group import Group
from models.lesson import (
    Lesson,
    get_lesson_allowed_teacher_ids,
    get_lesson_group_ids,
    get_lesson_students_count
)
from models.room import Room
from models.subject import Subject
from models.teacher import Teacher


ROOM_TYPE_MAPPING = {
    "лекция": "lecture",
    "лекционная": "lecture",
    "лекционный": "lecture",
    "lecture": "lecture",
    "комп": "computer",
    "пк": "computer",
    "компьютер": "computer",
    "компьютерная": "computer",
    "компьютерный": "computer",
    "computer": "computer",
    "проектор": "projector",
    "projector": "projector",
    "обычная": None,
    "обычный": None,
    "стандартная": None,
    "стандартный": None,
    "none": None,
    "": None
}

LECTURE_FORMATS = {"лекция", "lecture"}
PRACTICE_FORMATS = {"практика", "practice"}
COMPUTER_REQUIRED_FLAGS = {"пк", "комп", "да", "computer", "pc", "yes"}
NO_COMPUTER_FLAGS = {"без пк", "обычная", "нет", "none", "no", ""}


class InstituteDataError(ValueError):
    """Ошибка парсинга или валидации входных данных института."""


def _normalize_key(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).casefold()


def _parse_int(value: str, field_name: str, source_name: str, line_no: int) -> int:
    try:
        return int(value.strip())
    except ValueError as error:
        raise InstituteDataError(
            f"{source_name}:{line_no}: поле '{field_name}' должно быть целым числом "
            f"(получено '{value}')"
        ) from error


def _parse_groups_text(text: str, source_name: str = "groups.csv") -> list[Group]:
    groups: list[Group] = []
    seen_names: set[str] = set()

    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
    required_cols = {"group", "program", "course", "students_count"}
    if not reader.fieldnames or not required_cols.issubset(
        {name.strip() for name in reader.fieldnames if name}
    ):
        raise InstituteDataError(
            f"{source_name}: ожидаются колонки group;program;course;students_count"
        )

    for line_no, raw_row in enumerate(reader, start=2):
        row = {
            (k.strip() if k else ""): (v.strip() if v else "")
            for k, v in raw_row.items()
        }
        if not any(row.values()):
            continue

        name = row.get("group", "")
        if not name:
            raise InstituteDataError(
                f"{source_name}:{line_no}: не указано название группы"
            )

        norm_name = _normalize_key(name)
        if norm_name in seen_names:
            raise InstituteDataError(
                f"{source_name}:{line_no}: дублирующаяся группа '{name}'"
            )
        seen_names.add(norm_name)

        program = row.get("program", "")
        course = _parse_int(row.get("course", ""), "course", source_name, line_no)
        if course < 1 or course > 6:
            raise InstituteDataError(
                f"{source_name}:{line_no}: курс должен быть от 1 до 6 (получено {course})"
            )

        students_count = _parse_int(
            row.get("students_count", ""), "students_count", source_name, line_no
        )
        if students_count <= 0:
            raise InstituteDataError(
                f"{source_name}:{line_no}: количество студентов должно быть > 0"
            )

        groups.append(
            Group(
                id=len(groups) + 1,
                name=name,
                students_count=students_count,
                program=program,
                course=course
            )
        )

    if not groups:
        raise InstituteDataError(f"{source_name}: список групп пуст")

    return groups


def _load_groups(file_path: Path) -> list[Group]:
    if not file_path.is_file():
        raise InstituteDataError(f"Не найден файл групп: {file_path}")
    return _parse_groups_text(file_path.read_text(encoding="utf-8-sig"), file_path.name)


def _parse_room_equipment(raw_type: str) -> set[str]:
    equipment: set[str] = set()
    for token in raw_type.split(","):
        cleaned = _normalize_key(token)
        if not cleaned:
            continue
        if cleaned in ROOM_TYPE_MAPPING:
            mapped = ROOM_TYPE_MAPPING[cleaned]
            if mapped is not None:
                equipment.add(mapped)
        else:
            equipment.add(cleaned)
    return equipment


def _parse_rooms_text(text: str, source_name: str = "rooms.csv") -> list[Room]:
    rooms: list[Room] = []
    seen_names: set[str] = set()

    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
    required_cols = {"room", "capacity", "type"}
    if not reader.fieldnames or not required_cols.issubset(
        {name.strip() for name in reader.fieldnames if name}
    ):
        raise InstituteDataError(
            f"{source_name}: ожидаются колонки room;capacity;type"
        )

    for line_no, raw_row in enumerate(reader, start=2):
        row = {
            (k.strip() if k else ""): (v.strip() if v else "")
            for k, v in raw_row.items()
        }
        if not any(row.values()):
            continue

        name = row.get("room", "")
        if not name:
            raise InstituteDataError(
                f"{source_name}:{line_no}: не указано название аудитории"
            )

        norm_name = _normalize_key(name)
        if norm_name in seen_names:
            raise InstituteDataError(
                f"{source_name}:{line_no}: дублирующаяся аудитория '{name}'"
            )
        seen_names.add(norm_name)

        capacity = _parse_int(row.get("capacity", ""), "capacity", source_name, line_no)
        if capacity <= 0:
            raise InstituteDataError(
                f"{source_name}:{line_no}: вместимость аудитории должна быть > 0"
            )

        equipment = _parse_room_equipment(row.get("type", ""))
        rooms.append(
            Room(
                id=len(rooms) + 1,
                name=name,
                capacity=capacity,
                equipment=equipment
            )
        )

    if not rooms:
        raise InstituteDataError(f"{source_name}: список аудиторий пуст")

    return rooms


def _load_rooms(file_path: Path) -> list[Room]:
    if not file_path.is_file():
        raise InstituteDataError(f"Не найден файл аудиторий: {file_path}")
    return _parse_rooms_text(file_path.read_text(encoding="utf-8-sig"), file_path.name)


def _parse_raw_teachers_text(
    text: str,
    days_count: int,
    slots_per_day: int,
    source_name: str = "teachers.csv"
) -> list[tuple[str, list[str], set[tuple[int, int]]]]:
    all_slots = {
        (day, slot)
        for day in range(days_count)
        for slot in range(slots_per_day)
    }

    raw_teachers: list[tuple[str, list[str], set[tuple[int, int]]]] = []
    seen_names: set[str] = set()

    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), delimiter=";")
    required_cols = {"teacher", "subjects"}
    if not reader.fieldnames or not required_cols.issubset(
        {name.strip() for name in reader.fieldnames if name}
    ):
        raise InstituteDataError(
            f"{source_name}: ожидаются колонки teacher;subjects[;unavailable_days]"
        )

    for line_no, raw_row in enumerate(reader, start=2):
        row = {
            (k.strip() if k else ""): (v.strip() if v else "")
            for k, v in raw_row.items()
            if k is not None
        }
        if not any(row.values()):
            continue

        name = row.get("teacher", "")
        if not name:
            raise InstituteDataError(
                f"{source_name}:{line_no}: не указано имя преподавателя"
            )

        norm_name = _normalize_key(name)
        if norm_name in seen_names:
            raise InstituteDataError(
                f"{source_name}:{line_no}: дублирующийся преподаватель '{name}'"
            )
        seen_names.add(norm_name)

        subject_names = [
            part.strip()
            for part in row.get("subjects", "").split(",")
            if part.strip()
        ]
        if not subject_names:
            raise InstituteDataError(
                f"{source_name}:{line_no}: у преподавателя '{name}' не указаны предметы"
            )

        unavailable_days: set[int] = set()
        raw_unavailable = row.get("unavailable_days", "")
        if raw_unavailable:
            for token in raw_unavailable.split(","):
                token = token.strip()
                if not token:
                    continue
                day_num = _parse_int(token, "unavailable_days", source_name, line_no)
                if day_num < 1 or day_num > 7:
                    raise InstituteDataError(
                        f"{source_name}:{line_no}: некорректный номер дня "
                        f"в unavailable_days: {day_num}"
                    )
                unavailable_days.add(day_num - 1)

        available_slots = {
            (day, slot)
            for day, slot in all_slots
            if day not in unavailable_days
        }
        if not available_slots:
            raise InstituteDataError(
                f"{source_name}:{line_no}: у преподавателя '{name}' не осталось доступных слотов"
            )

        raw_teachers.append((name, subject_names, available_slots))

    if not raw_teachers:
        raise InstituteDataError(f"{source_name}: список преподавателей пуст")

    return raw_teachers


def _load_raw_teachers(
    file_path: Path,
    days_count: int,
    slots_per_day: int
) -> list[tuple[str, list[str], set[tuple[int, int]]]]:
    if not file_path.is_file():
        raise InstituteDataError(f"Не найден файл преподавателей: {file_path}")
    return _parse_raw_teachers_text(
        file_path.read_text(encoding="utf-8-sig"),
        days_count,
        slots_per_day,
        file_path.name
    )


def _parse_duration_token(
    token: str,
    source_name: str,
    line_no: int
) -> int | None:
    cleaned = _normalize_key(token)
    match = re.fullmatch(
        r"(?:duration\s*=\s*)?(\d+)(?:\s*(?:слот|слота|слотов|пар|пара|пары))?",
        cleaned
    )
    if not match:
        return None
    duration = int(match.group(1))
    if duration <= 0:
        raise InstituteDataError(
            f"{source_name}:{line_no}: продолжительность занятия должна быть > 0"
        )
    return duration


def _parse_curriculum_line(
    line: str,
    source_name: str,
    line_no: int
) -> tuple[str, int, str, set[str], int]:
    parts = [part.strip() for part in re.split(r"\s+-\s+", line)]
    if len(parts) < 3:
        parts = [part.strip() for part in line.split("-")]

    if len(parts) not in (3, 4, 5):
        raise InstituteDataError(
            f"{source_name}:{line_no}: неверный формат строки '{line}'. "
            "Ожидается: <Предмет> - <кол-во пар> - <лекция|практика> "
            "[- <пк|без пк>] [- <длительность>]"
        )

    subject_name = parts[0]
    if not subject_name:
        raise InstituteDataError(
            f"{source_name}:{line_no}: не указано название предмета"
        )

    pairs_per_week = _parse_int(parts[1], "кол-во пар", source_name, line_no)
    if pairs_per_week <= 0:
        raise InstituteDataError(
            f"{source_name}:{line_no}: количество пар в неделю должно быть > 0"
        )

    raw_format = _normalize_key(parts[2])
    duration = 1

    if raw_format in LECTURE_FORMATS:
        if len(parts) == 5:
            raise InstituteDataError(
                f"{source_name}:{line_no}: лишние параметры для лекции '{line}'"
            )
        if len(parts) == 4:
            parsed_duration = _parse_duration_token(parts[3], source_name, line_no)
            if parsed_duration is None:
                raise InstituteDataError(
                    f"{source_name}:{line_no}: некорректная длительность '{parts[3]}'. "
                    "Укажите целое число, например 2 или duration=2"
                )
            duration = parsed_duration
        return subject_name, pairs_per_week, "lecture", {"lecture"}, duration

    if raw_format in PRACTICE_FORMATS:
        required_equipment: set[str] = set()
        if len(parts) == 4:
            raw_flag = _normalize_key(parts[3])
            if raw_flag in COMPUTER_REQUIRED_FLAGS:
                required_equipment = {"computer"}
            elif raw_flag in NO_COMPUTER_FLAGS:
                required_equipment = set()
            else:
                parsed_duration = _parse_duration_token(parts[3], source_name, line_no)
                if parsed_duration is None:
                    raise InstituteDataError(
                        f"{source_name}:{line_no}: неизвестный параметр '{parts[3]}'. "
                        "Используйте 'пк', 'без пк' или длительность (например 2)"
                    )
                duration = parsed_duration
        elif len(parts) == 5:
            raw_flag = _normalize_key(parts[3])
            if raw_flag in COMPUTER_REQUIRED_FLAGS:
                required_equipment = {"computer"}
            elif raw_flag in NO_COMPUTER_FLAGS:
                required_equipment = set()
            else:
                raise InstituteDataError(
                    f"{source_name}:{line_no}: неизвестный параметр оборудования '{parts[3]}'. "
                    "Используйте 'пк' или 'без пк'"
                )
            parsed_duration = _parse_duration_token(parts[4], source_name, line_no)
            if parsed_duration is None:
                raise InstituteDataError(
                    f"{source_name}:{line_no}: некорректная длительность '{parts[4]}'. "
                    "Укажите целое число, например 2 или duration=2"
                )
            duration = parsed_duration

        return subject_name, pairs_per_week, "practice", required_equipment, duration

    raise InstituteDataError(
        f"{source_name}:{line_no}: неизвестный формат занятия '{parts[2]}'. "
        "Используйте 'лекция' или 'практика'"
    )


def _parse_curriculum_text(
    text: str,
    groups: list[Group],
    source_name: str = "curriculum.txt"
) -> list[tuple[tuple[Group, ...], str, int, str, set[str], int, int]]:
    groups_by_norm = {_normalize_key(group.name): group for group in groups}
    current_groups: list[Group] = []
    entries: list[tuple[tuple[Group, ...], str, int, str, set[str], int, int]] = []

    for line_no, raw_line in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("[") and line.endswith("]"):
            raw_names = [
                name.strip()
                for name in line[1:-1].split(",")
                if name.strip()
            ]
            if not raw_names:
                raise InstituteDataError(
                    f"{source_name}:{line_no}: пустой список групп в заголовке '{line}'"
                )

            current_groups = []
            seen_group_ids: set[int] = set()
            for group_name in raw_names:
                group = groups_by_norm.get(_normalize_key(group_name))
                if group is None:
                    raise InstituteDataError(
                        f"{source_name}:{line_no}: неизвестная группа '{group_name}' "
                        "(отсутствует в groups.csv)"
                    )
                if group.id not in seen_group_ids:
                    seen_group_ids.add(group.id)
                    current_groups.append(group)
            continue

        if not current_groups:
            raise InstituteDataError(
                f"{source_name}:{line_no}: строка учебного плана указана до блока [Группа]"
            )

        subject_name, pairs_per_week, lesson_type, required_equipment, duration = (
            _parse_curriculum_line(line, source_name, line_no)
        )
        if lesson_type == "lecture" and len(current_groups) > 1:
            entries.append((
                tuple(current_groups),
                subject_name,
                pairs_per_week,
                lesson_type,
                required_equipment,
                duration,
                line_no
            ))
        else:
            for group in current_groups:
                entries.append((
                    (group,),
                    subject_name,
                    pairs_per_week,
                    lesson_type,
                    required_equipment,
                    duration,
                    line_no
                ))

    if not entries:
        raise InstituteDataError(f"{source_name}: учебный план пуст")

    return entries


def _load_curriculum(
    file_path: Path,
    groups: list[Group]
) -> list[tuple[tuple[Group, ...], str, int, str, set[str], int, int]]:
    if not file_path.is_file():
        raise InstituteDataError(f"Не найден файл учебного плана: {file_path}")
    return _parse_curriculum_text(
        file_path.read_text(encoding="utf-8-sig"),
        groups,
        file_path.name
    )


def _validate_feasibility(
    teachers: list[Teacher],
    groups: list[Group],
    rooms: list[Room],
    subjects: list[Subject],
    lessons: list[Lesson],
    days_count: int,
    slots_per_day: int
) -> None:
    total_week_slots = days_count * slots_per_day
    teachers_by_id = {teacher.id: teacher for teacher in teachers}
    groups_by_id = {group.id: group for group in groups}
    subjects_by_id = {subject.id: subject for subject in subjects}

    group_load: Counter[int] = Counter()
    mandatory_teacher_load: Counter[int] = Counter()
    teacher_pool_demand: Counter[frozenset[int]] = Counter()
    for lesson in lessons:
        for group_id in get_lesson_group_ids(lesson):
            group_load[group_id] += lesson.duration
        allowed_teachers = get_lesson_allowed_teacher_ids(lesson)
        if len(allowed_teachers) == 1:
            mandatory_teacher_load[allowed_teachers[0]] += lesson.duration
        teacher_pool_demand[frozenset(allowed_teachers)] += lesson.duration

    for group_id, load in group_load.items():
        if load > total_week_slots:
            group = groups_by_id[group_id]
            raise InstituteDataError(
                f"У группы '{group.name}' запланировано {load} слотов в неделю, "
                f"что превышает доступные {total_week_slots} слотов"
            )

    for teacher_id, load in mandatory_teacher_load.items():
        teacher = teachers_by_id[teacher_id]
        if load > len(teacher.available_slots):
            raise InstituteDataError(
                f"У преподавателя '{teacher.name}' назначено {load} слотов в неделю, "
                f"но доступно только {len(teacher.available_slots)} слотов"
            )

    for teacher_pool, demand in teacher_pool_demand.items():
        if len(teacher_pool) <= 1:
            continue
        pool_capacity = sum(
            len(teachers_by_id[tid].available_slots) for tid in teacher_pool
        )
        if demand > pool_capacity:
            names = ", ".join(teachers_by_id[tid].name for tid in sorted(teacher_pool))
            raise InstituteDataError(
                f"Суммарная нагрузка ({demand} слотов) превышает доступные слоты "
                f"преподавателей ({names}: {pool_capacity} слотов)"
            )

    lesson_requirements: list[tuple[frozenset[str], int, int]] = []
    requirement_thresholds: set[tuple[frozenset[str], int]] = set()
    for lesson in lessons:
        lesson_groups = [
            groups_by_id[group_id]
            for group_id in get_lesson_group_ids(lesson)
        ]
        students_count = get_lesson_students_count(lesson, groups_by_id)
        subject = subjects_by_id[lesson.subject_id]
        required = frozenset(
            lesson.required_equipment
            if lesson.required_equipment is not None
            else subject.required_equipment
        )

        suitable_rooms = [
            room
            for room in rooms
            if room.capacity >= students_count
            and required.issubset(room.equipment)
        ]
        if not suitable_rooms:
            req_desc = ", ".join(sorted(required)) if required else "обычная"
            group_names = ", ".join(group.name for group in lesson_groups)
            raise InstituteDataError(
                f"Нет подходящей аудитории для предмета '{subject.name}' "
                f"(группы '{group_names}', {students_count} студ., тип: {req_desc})"
            )

        lesson_requirements.append((required, students_count, lesson.duration))
        requirement_thresholds.add((required, students_count))
        if required:
            requirement_thresholds.add((required, 0))
        requirement_thresholds.add((frozenset(), students_count))

    total_required_slots = sum(lesson.duration for lesson in lessons)
    total_room_capacity_slots = len(rooms) * total_week_slots
    if total_required_slots > total_room_capacity_slots:
        raise InstituteDataError(
            f"Суммарная нагрузка ({total_required_slots} слотов) превышает общий фонд "
            f"аудиторий ({total_room_capacity_slots} слотов)"
        )

    for req_set, min_capacity in sorted(
        requirement_thresholds,
        key=lambda item: (len(item[0]), item[1])
    ):
        if not req_set and min_capacity == 0:
            continue

        demand = sum(
            duration
            for lesson_req, students_count, duration in lesson_requirements
            if req_set.issubset(lesson_req) and students_count >= min_capacity
        )
        matching_rooms = [
            room
            for room in rooms
            if req_set.issubset(room.equipment) and room.capacity >= min_capacity
        ]
        max_slots = len(matching_rooms) * total_week_slots
        if demand > max_slots:
            details = []
            if req_set:
                details.append(f"оборудование: {', '.join(sorted(req_set))}")
            if min_capacity > 0:
                details.append(f"вместимость >= {min_capacity}")
            raise InstituteDataError(
                f"Недостаточно подходящих аудиторий ({'; '.join(details)}): "
                f"требуется {demand} слотов, доступно {max_slots}"
            )


def _build_institute_models(
    groups: list[Group],
    rooms: list[Room],
    raw_teachers: list[tuple[str, list[str], set[tuple[int, int]]]],
    curriculum_entries: list[tuple[tuple[Group, ...], str, int, str, set[str], int, int]],
    days_count: int,
    slots_per_day: int
) -> tuple[list[Teacher], list[Group], list[Room], list[Subject], list[Lesson]]:
    subjects: list[Subject] = []
    subjects_by_norm: dict[str, Subject] = {}

    def get_or_create_subject(name: str) -> Subject:
        norm = _normalize_key(name)
        subject = subjects_by_norm.get(norm)
        if subject is None:
            subject = Subject(id=len(subjects) + 1, name=name.strip(), required_equipment=set())
            subjects.append(subject)
            subjects_by_norm[norm] = subject
        return subject

    for _, subject_name, _, _, _, _, _ in curriculum_entries:
        get_or_create_subject(subject_name)

    teachers: list[Teacher] = []
    teachers_by_subject: dict[int, list[Teacher]] = {}

    for name, subject_names, available_slots in raw_teachers:
        subject_ids: set[int] = set()
        for subj_name in subject_names:
            subject = get_or_create_subject(subj_name)
            subject_ids.add(subject.id)

        teacher = Teacher(
            id=len(teachers) + 1,
            name=name,
            available_slots=available_slots,
            subject_ids=subject_ids
        )
        teachers.append(teacher)

        for subject_id in subject_ids:
            teachers_by_subject.setdefault(subject_id, []).append(teacher)

    teacher_load: dict[int, int] = {teacher.id: 0 for teacher in teachers}
    lessons: list[Lesson] = []

    for entry_groups, subject_name, pairs_per_week, lesson_type, required_equipment, duration, line_no in curriculum_entries:
        if duration > slots_per_day:
            raise InstituteDataError(
                f"curriculum.txt:{line_no}: длительность занятия ({duration}) "
                f"превышает число пар в день ({slots_per_day})"
            )
        subject = subjects_by_norm[_normalize_key(subject_name)]
        candidates = teachers_by_subject.get(subject.id, [])
        if not candidates:
            raise InstituteDataError(
                f"curriculum.txt:{line_no}: для предмета '{subject.name}' не найден "
                "ни один преподаватель в teachers.csv"
            )

        selected_teacher = min(
            candidates,
            key=lambda t: (
                teacher_load[t.id],
                -len(t.available_slots),
                t.id
            )
        )
        teacher_load[selected_teacher.id] += pairs_per_week * duration
        group_ids = [group.id for group in entry_groups]
        allowed_teacher_ids = [teacher.id for teacher in candidates]

        for _ in range(pairs_per_week):
            lessons.append(
                Lesson(
                    id=len(lessons) + 1,
                    subject_id=subject.id,
                    group_id=group_ids[0],
                    group_ids=group_ids.copy(),
                    teacher_id=selected_teacher.id,
                    allowed_teacher_ids=allowed_teacher_ids.copy(),
                    duration=duration,
                    lesson_type=lesson_type,
                    required_equipment=required_equipment.copy()
                )
            )

    _validate_feasibility(
        teachers,
        groups,
        rooms,
        subjects,
        lessons,
        days_count,
        slots_per_day
    )

    return teachers, groups, rooms, subjects, lessons


def load_institute_data_from_texts(
    groups_csv: str,
    rooms_csv: str,
    teachers_csv: str,
    curriculum_txt: str,
    days_count: int = 5,
    slots_per_day: int = 6
) -> tuple[list[Teacher], list[Group], list[Room], list[Subject], list[Lesson]]:
    groups = _parse_groups_text(groups_csv, "groups.csv")
    rooms = _parse_rooms_text(rooms_csv, "rooms.csv")
    raw_teachers = _parse_raw_teachers_text(
        teachers_csv, days_count, slots_per_day, "teachers.csv"
    )
    curriculum_entries = _parse_curriculum_text(
        curriculum_txt, groups, "curriculum.txt"
    )
    return _build_institute_models(
        groups, rooms, raw_teachers, curriculum_entries, days_count, slots_per_day
    )


def load_institute_data(
    directory: str | Path,
    days_count: int = 5,
    slots_per_day: int = 6
) -> tuple[list[Teacher], list[Group], list[Room], list[Subject], list[Lesson]]:
    base_dir = Path(directory)
    if not base_dir.is_dir():
        raise InstituteDataError(f"Директория с данными не найдена: {base_dir}")

    groups = _load_groups(base_dir / "groups.csv")
    rooms = _load_rooms(base_dir / "rooms.csv")
    raw_teachers = _load_raw_teachers(base_dir / "teachers.csv", days_count, slots_per_day)
    curriculum_entries = _load_curriculum(base_dir / "curriculum.txt", groups)

    return _build_institute_models(
        groups, rooms, raw_teachers, curriculum_entries, days_count, slots_per_day
    )
