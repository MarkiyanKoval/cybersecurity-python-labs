"""Шар доступу до даних: параметризовані SQL-запити до SQLite.

Модуль не залежить від FastAPI: помилки повертаються як власні винятки,
які шар API перетворює на HTTP-відповіді.
"""

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from typing import Any

from labs.lab03.database import get_connection

RECORD_SELECT = """
    SELECT r.id, r.code, r.title, r.category_id, r.value, r.status,
           c.name AS category_name
    FROM records AS r
    JOIN categories AS c ON c.id = r.category_id
"""
RECORD_FIELDS = ("code", "title", "category_id", "value", "status")


class RepositoryError(Exception):
    """Базовий виняток шару доступу до даних."""


class NotFoundError(RepositoryError):
    """Запис або категорію не знайдено."""


class ConflictError(RepositoryError):
    """Порушення унікальності або спроба видалити непорожню категорію."""


def _connect() -> sqlite3.Connection:
    """Відкрити з'єднання, у якому рядки доступні за назвами полів."""
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    return connection


def _category_exists(connection: sqlite3.Connection, category_id: int) -> bool:
    """Перевірити існування категорії."""
    row = connection.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    return row is not None


def _fetch_record(
    connection: sqlite3.Connection, record_id: int
) -> dict[str, Any] | None:
    """Отримати запис разом із назвою категорії (JOIN)."""
    row = connection.execute(
        RECORD_SELECT + " WHERE r.id = ?", (record_id,)
    ).fetchone()
    return dict(row) if row else None


def _values(data: dict[str, Any]) -> tuple[Any, ...]:
    """Значення змінюваних полів у порядку RECORD_FIELDS."""
    return tuple(data[field] for field in RECORD_FIELDS)


# ---------- Категорії ----------


def list_categories() -> list[dict[str, Any]]:
    """Список категорій за зростанням id."""
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def create_category(name: str) -> dict[str, Any]:
    """Створити категорію; дублікат назви — ConflictError."""
    with closing(_connect()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name) VALUES (?)", (name,)
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError("Категорія з такою назвою вже існує") from (
                error
            )
        return {"id": cursor.lastrowid, "name": name}


def delete_category(category_id: int) -> None:
    """Видалити порожню категорію."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if not _category_exists(connection, category_id):
                    raise NotFoundError("Категорію не знайдено")
                used = connection.execute(
                    "SELECT 1 FROM records WHERE category_id = ? LIMIT 1",
                    (category_id,),
                ).fetchone()
                if used:
                    raise ConflictError("Категорія містить записи")
                connection.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
        except sqlite3.IntegrityError as error:
            # ON DELETE RESTRICT спрацює, якщо запис додали паралельно.
            raise ConflictError("Категорія містить записи") from error


# ---------- Записи ----------


def get_record(record_id: int) -> dict[str, Any] | None:
    """Отримати запис за id або None."""
    with closing(_connect()) as connection:
        return _fetch_record(connection, record_id)


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Список записів із фільтрами (AND), сортуванням за id і сторінками.

    SQL-фрагменти беруться лише з рядків у коді, значення — параметри.
    """
    conditions: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        conditions.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        conditions.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        conditions.append("instr(r.title, ?) > 0")
        params.append(q)

    sql = RECORD_SELECT
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY r.id LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with closing(_connect()) as connection:
        rows = connection.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    """Додати запис; неіснуюча категорія — NotFoundError."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if not _category_exists(connection, data["category_id"]):
                    raise NotFoundError("Категорію не знайдено")
                cursor = connection.execute(
                    "INSERT INTO records "
                    "(code, title, category_id, value, status) "
                    "VALUES (?, ?, ?, ?, ?)",
                    _values(data),
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError("Запис із таким code вже існує") from error
        return _fetch_record(connection, cursor.lastrowid)


def replace_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Повністю замінити змінювані поля запису; id не змінюється."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if _fetch_record(connection, record_id) is None:
                    raise NotFoundError("Запис не знайдено")
                if not _category_exists(connection, data["category_id"]):
                    raise NotFoundError("Категорію не знайдено")
                connection.execute(
                    "UPDATE records SET code = ?, title = ?, "
                    "category_id = ?, value = ?, status = ? WHERE id = ?",
                    (*_values(data), record_id),
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError("Запис із таким code вже існує") from error
        return _fetch_record(connection, record_id)


def delete_record(record_id: int) -> None:
    """Видалити запис; відсутній id — NotFoundError."""
    with closing(_connect()) as connection:
        with connection:
            cursor = connection.execute(
                "DELETE FROM records WHERE id = ?", (record_id,)
            )
        if cursor.rowcount == 0:
            raise NotFoundError("Запис не знайдено")


def create_records_bulk(
    items: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Додати пакет записів атомарно: в одній транзакції або нічого."""
    items = list(items)
    codes = [item["code"] for item in items]
    if len(codes) != len(set(codes)):
        raise ConflictError("Пакет містить повторювані значення code")

    with closing(_connect()) as connection:
        created_ids: list[int] = []
        try:
            with connection:  # один commit або rollback для всього пакета
                for item in items:
                    if not _category_exists(connection, item["category_id"]):
                        raise NotFoundError(
                            f"Категорію {item['category_id']} не знайдено"
                        )
                    cursor = connection.execute(
                        "INSERT INTO records "
                        "(code, title, category_id, value, status) "
                        "VALUES (?, ?, ?, ?, ?)",
                        _values(item),
                    )
                    created_ids.append(cursor.lastrowid)
        except sqlite3.IntegrityError as error:
            raise ConflictError(
                "Запис із таким code вже існує; пакет скасовано"
            ) from error
        return [_fetch_record(connection, rid) for rid in created_ids]


def count_records() -> int:
    """Кількість записів у базі."""
    with closing(_connect()) as connection:
        return connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]
