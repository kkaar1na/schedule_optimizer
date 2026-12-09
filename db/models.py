
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, JSON, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import Base


class TeacherDB(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    available_slots: Mapped[list] = mapped_column(JSON, default=list)
    subject_ids: Mapped[list] = mapped_column(JSON, default=list)


class GroupDB(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    students_count: Mapped[int] = mapped_column(Integer, nullable=False)
    program: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    course: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class RoomDB(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    equipment: Mapped[list] = mapped_column(JSON, default=list)


class SubjectDB(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    required_equipment: Mapped[list] = mapped_column(JSON, default=list)


class LessonDB(Base):
    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id"),
        nullable=False
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id"),
        nullable=False
    )

    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teachers.id"),
        nullable=False
    )

    duration: Mapped[int] = mapped_column(Integer, default=1)
    lesson_type: Mapped[str] = mapped_column(String(20), default="practice", nullable=False)
    required_equipment: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    group_ids: Mapped[list | None] = mapped_column(JSON, default=None, nullable=True)
    allowed_teacher_ids: Mapped[list | None] = mapped_column(JSON, default=None, nullable=True)

    subject = relationship("SubjectDB")
    group = relationship("GroupDB")
    teacher = relationship("TeacherDB")


class DatasetDB(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    groups_csv: Mapped[str] = mapped_column(Text, nullable=False)
    rooms_csv: Mapped[str] = mapped_column(Text, nullable=False)
    teachers_csv: Mapped[str] = mapped_column(Text, nullable=False)
    curriculum_txt: Mapped[str] = mapped_column(Text, nullable=False)
    days_count: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    slots_per_day: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ScheduleDB(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int | None] = mapped_column(
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True
    )
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    algorithm: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    schedule: Mapped[list] = mapped_column(JSONB)
    metrics: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    dataset = relationship("DatasetDB")
