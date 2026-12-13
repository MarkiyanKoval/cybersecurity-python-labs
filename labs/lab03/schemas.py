"""Pydantic-моделі запитів і відповідей API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from labs.lab03.config import VALUE_MAX, VALUE_MIN

Status = Literal["new", "in_progress", "done"]


class CategoryCreate(BaseModel):
    """Дані для створення категорії (id створює база)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(
        min_length=2,
        max_length=40,
        description="Назва напряму перевірки",
        examples=["network_policy"],
    )


class CategoryRead(BaseModel):
    """Категорія у відповіді API."""

    id: int = Field(gt=0)
    name: str


class RecordCreate(BaseModel):
    """Дані для створення знахідки; id клієнт не передає."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    code: str = Field(
        min_length=3,
        max_length=40,
        description="Унікальний код знахідки",
        examples=["V14-TEST"],
    )
    title: str = Field(
        min_length=3,
        max_length=120,
        description="Назва знахідки",
        examples=["Контейнер запущено з правами root"],
    )
    category_id: int = Field(gt=0, description="Ідентифікатор категорії")
    value: float = Field(
        ge=VALUE_MIN,
        le=VALUE_MAX,
        strict=True,
        allow_inf_nan=False,
        description="Оцінка ризику від 0 до 10 (score)",
        examples=[7.5],
    )
    status: Status = Field(description="Стан опрацювання")


class RecordReplace(RecordCreate):
    """Повна заміна змінюваних полів (PUT): усі поля обов'язкові."""


class RecordRead(RecordCreate):
    """Знахідка у відповіді API разом з id та назвою категорії."""

    model_config = ConfigDict(extra="ignore")

    id: int = Field(gt=0)
    category_name: str


class StudentRead(BaseModel):
    """Дані студента з shared/student.py."""

    student_name: str
    group_name: str
    variant_number: int


class ErrorResponse(BaseModel):
    """Опис помилки, що повертається клієнту."""

    detail: str


class SeedCategory(BaseModel):
    """Категорія з початкового JSON (з явним id)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=40)


class SeedData(BaseModel):
    """Структура файлу data/seed.json."""

    model_config = ConfigDict(extra="forbid")

    categories: list[SeedCategory] = Field(min_length=3, max_length=3)
    records: list[RecordCreate] = Field(min_length=8, max_length=8)
