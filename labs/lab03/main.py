"""FastAPI-застосунок ЛР №3 (варіант 14) і підключення маршрутів.

Запуск з кореня репозиторію:
    uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
"""

import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from labs.lab03.config import DESCRIPTION, SUBJECT, THRESHOLD, UNIT
from labs.lab03.database import initialize_database
from labs.lab03.routers import categories, records
from labs.lab03.schemas import StudentRead
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("lab03")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Створити відсутні таблиці під час запуску (без заповнення)."""
    initialize_database()
    logger.info("Database schema checked")
    yield


app = FastAPI(
    title=f"ЛР №3 — {SUBJECT} (варіант 14)",
    description=(
        f"{DESCRIPTION}\n\nОдиниця: **{UNIT}**, поріг: **{THRESHOLD}**."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(categories.router)
app.include_router(records.router)


@app.exception_handler(sqlite3.Error)
async def sqlite_error_handler(
    _request: Request, error: sqlite3.Error
) -> JSONResponse:
    """Технічні деталі — у лог; клієнту — коротке повідомлення без SQL."""
    logger.exception("Database error: %s", error)
    return JSONResponse(
        status_code=500, content={"detail": "Внутрішня помилка бази даних"}
    )


@app.get("/ping", tags=["Сервіс"], summary="Перевірка доступності API")
def ping() -> dict[str, str]:
    """Перевірка доступності."""
    return {"status": "ok"}


@app.get(
    "/student",
    response_model=StudentRead,
    tags=["Сервіс"],
    summary="Дані студента",
)
def student() -> StudentRead:
    """ПІБ, група та варіант із shared/student.py."""
    return StudentRead(
        student_name=STUDENT_NAME,
        group_name=GROUP_NAME,
        variant_number=VARIANT_NUMBER,
    )
