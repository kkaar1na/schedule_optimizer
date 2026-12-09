import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel


load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parent


class Settings(BaseModel):
    db_user: str | None = os.getenv("DB_USER") or None
    db_password: str | None = os.getenv("DB_PASSWORD") or None
    db_host: str = os.getenv("DB_HOST") or "localhost"
    db_port: int = int(os.getenv("DB_PORT") or "5432")
    db_name: str | None = os.getenv("DB_NAME") or None
    days_count: int = int(os.getenv("DAYS_COUNT") or "5")
    slots_per_day: int = int(os.getenv("SLOTS_PER_DAY") or "6")
    job_workers: int = int(os.getenv("JOB_WORKERS") or "2")
    project_dir: Path = PROJECT_DIR
    static_dir: Path = PROJECT_DIR / "static"
    institute_data_dir: Path = PROJECT_DIR / "data" / "institute"
    experiments_dir: Path = PROJECT_DIR / "experiments"


settings = Settings()
