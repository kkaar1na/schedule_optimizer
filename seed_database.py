import argparse
from pathlib import Path

from config import settings
from db.repository import create_dataset, replace_input_data
from data.institute_loader import load_institute_data


DEFAULT_INSTITUTE_DIR = settings.institute_data_dir


def get_schedule_settings() -> tuple[int, int]:
    return settings.days_count, settings.slots_per_day


def seed_database(data_dir: str | Path | None = None):
    days_count, slots_per_day = get_schedule_settings()
    target_dir = Path(data_dir) if data_dir is not None else DEFAULT_INSTITUTE_DIR
    teachers, groups, rooms, subjects, lessons = load_institute_data(
        target_dir,
        days_count=days_count,
        slots_per_day=slots_per_day
    )

    replace_input_data(teachers, groups, rooms, subjects, lessons)
    create_dataset(
        name=f"Начальный сценарий ({target_dir.name})",
        groups_csv=(target_dir / "groups.csv").read_text(encoding="utf-8"),
        rooms_csv=(target_dir / "rooms.csv").read_text(encoding="utf-8"),
        teachers_csv=(target_dir / "teachers.csv").read_text(encoding="utf-8"),
        curriculum_txt=(target_dir / "curriculum.txt").read_text(encoding="utf-8"),
        days_count=days_count,
        slots_per_day=slots_per_day,
        activate=True
    )

    print(
        f"Данные из {target_dir} успешно загружены в PostgreSQL: "
        f"групп={len(groups)}, преподавателей={len(teachers)}, "
        f"аудиторий={len(rooms)}, предметов={len(subjects)}, "
        f"занятий={len(lessons)}"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Загрузка исходных данных расписания в PostgreSQL"
    )
    parser.add_argument(
        "--dir",
        dest="data_dir",
        default=None,
        help="Директория с файлами groups.csv, rooms.csv, teachers.csv, curriculum.txt "
             "(по умолчанию data/institute)"
    )
    args = parser.parse_args()
    seed_database(data_dir=args.data_dir)


if __name__ == "__main__":
    main()
