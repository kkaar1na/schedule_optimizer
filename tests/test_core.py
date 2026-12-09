import io
import unittest
import zipfile

from config import settings
from data.institute_loader import load_institute_data
from models.schedule import ScheduleItem
from optimizer.base import create_optimizer
from optimizer.evaluator import evaluate_schedule
from optimizer.validator import validate_schedule
from services.export_service import export_schedule_xlsx
from services.schedule_service import build_schedule_result, filter_schedule_items


class CoreScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (
            cls.teachers,
            cls.groups,
            cls.rooms,
            cls.subjects,
            cls.lessons
        ) = load_institute_data(
            settings.institute_data_dir,
            days_count=5,
            slots_per_day=6
        )

    def test_institute_loader_loads_data(self):
        self.assertGreater(len(self.groups), 0)
        self.assertGreater(len(self.teachers), 0)
        self.assertGreater(len(self.rooms), 0)
        self.assertGreater(len(self.subjects), 0)
        self.assertGreater(len(self.lessons), 0)

    def test_optimizers_produce_valid_schedules_with_progress(self):
        for algorithm in ("greedy", "genetic", "cp_sat"):
            with self.subTest(algorithm=algorithm):
                progress_events = []
                optimizer = create_optimizer(
                    algorithm,
                    self.teachers,
                    self.groups,
                    self.rooms,
                    self.subjects,
                    self.lessons,
                    days_count=5,
                    slots_per_day=6,
                    max_time_in_seconds=3.0,
                    population_size=12,
                    generations=10,
                    progress_callback=lambda frac, msg=None: progress_events.append(frac)
                )
                result = optimizer.run()
                self.assertTrue(result.success, f"{algorithm} failed: {result.status}")
                self.assertGreaterEqual(len(progress_events), 2)
                self.assertEqual(progress_events, sorted(progress_events))

                errors = validate_schedule(
                    result.schedule,
                    self.lessons,
                    self.teachers,
                    self.groups,
                    self.rooms,
                    self.subjects,
                    days_count=5,
                    slots_per_day=6
                )
                self.assertEqual(errors, [])

                metrics = evaluate_schedule(
                    result.schedule,
                    self.lessons,
                    rooms=self.rooms,
                    groups=self.groups
                )
                self.assertIn("score", metrics)
                self.assertGreaterEqual(metrics["score"], 0)

    def test_validator_detects_room_conflict(self):
        first, second = self.lessons[0], self.lessons[1]
        room_id = self.rooms[0].id
        conflicting = [
            ScheduleItem(lesson_id=first.id, day=0, time_slot=0, room_id=room_id, teacher_id=first.teacher_id),
            ScheduleItem(lesson_id=second.id, day=0, time_slot=0, room_id=room_id, teacher_id=second.teacher_id)
        ]
        errors = validate_schedule(
            conflicting,
            self.lessons,
            self.teachers,
            self.groups,
            self.rooms,
            self.subjects,
            days_count=5,
            slots_per_day=6
        )
        self.assertTrue(len(errors) > 0)

    def test_export_xlsx_and_filtering(self):
        optimizer = create_optimizer(
            "greedy",
            self.teachers,
            self.groups,
            self.rooms,
            self.subjects,
            self.lessons,
            days_count=5,
            slots_per_day=6
        )
        result = optimizer.run()
        self.assertTrue(result.success)

        items = build_schedule_result(
            result.schedule,
            self.teachers,
            self.groups,
            self.rooms,
            self.subjects,
            self.lessons
        )
        self.assertEqual(len(items), len(self.lessons))

        day1 = filter_schedule_items(items, day=1)
        self.assertTrue(all(item["day"] == 1 for item in day1))

        payload = export_schedule_xlsx(items, title="Тестовое расписание")
        with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
            names = set(archive.namelist())
            self.assertIn("xl/workbook.xml", names)
            self.assertIn("xl/worksheets/sheet1.xml", names)


if __name__ == "__main__":
    unittest.main()
