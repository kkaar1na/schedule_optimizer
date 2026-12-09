from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from routers.data import router as data_router
from routers.jobs import router as jobs_router
from routers.schedules import router as schedules_router


app = FastAPI(
    title="University Schedule Optimizer",
    description="Система автоматического составления расписания",
    version="2.0.0"
)
app.mount("/static", StaticFiles(directory=settings.static_dir), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(settings.static_dir / "index.html", media_type="text/html")


@app.get("/experiment-graphs/{metric}.png", include_in_schema=False)
def experiment_graph(metric: Literal["quality", "time"]):
    path = settings.experiments_dir / f"{metric}_comparison.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="График ещё не построен")
    return FileResponse(path, media_type="image/png")


app.include_router(data_router)
app.include_router(schedules_router)
app.include_router(jobs_router)
