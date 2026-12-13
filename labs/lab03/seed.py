"""Початкове заповнення бази з data/seed.json в одній транзакції.

Запуск з кореня репозиторію:
    python -m labs.lab03.seed
"""

import json
import sqlite3
import sys
from contextlib import closing

from pydantic import ValidationError

from labs.lab03.config import THRESHOLD, UNIT
from labs.lab03.database import BASE_DIR, get_connection, initialize_database
from labs.lab03.schemas import SeedData

SEED_PATH = BASE_DIR / "data" / "seed.json"


def load_seed() -> SeedData:
    """Прочитати й перевірити початкові дані."""
    raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    data = SeedData.model_validate(raw)
    category_ids = {category.id for category in data.categories}
    codes = [record.code for record in data.records]
    if len(codes) != len(set(codes)):
        raise ValueError("seed.json містить повторювані значення code")
    for record in data.records:
        if record.category_id not in category_ids:
            raise ValueError(
                f"{record.code}: категорії {record.category_id} немає в JSON"
            )
    return data


def seed_database(data: SeedData) -> bool:
    """Заповнити порожню базу; повертає False, якщо база вже має дані."""
    with closing(get_connection()) as connection:
        with connection:
            used = connection.execute(
                "SELECT (SELECT COUNT(*) FROM categories)"
                " + (SELECT COUNT(*) FROM records)"
            ).fetchone()[0]
            if used:
                return False
            connection.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                [(c.id, c.name) for c in data.categories],
            )
            connection.executemany(
                "INSERT INTO records (code, title, category_id, value, status)"
                " VALUES (?, ?, ?, ?, ?)",
                [
                    (r.code, r.title, r.category_id, r.value, r.status)
                    for r in data.records
                ],
            )
    return True


def print_summary() -> None:
    """Вивести вміст бази після заповнення."""
    with closing(get_connection()) as connection:
        categories = connection.execute(
            "SELECT id, name FROM categories ORDER BY id"
        ).fetchall()
        records = connection.execute(
            "SELECT r.code, r.title, c.name, r.value, r.status "
            "FROM records AS r JOIN categories AS c ON c.id = r.category_id "
            "ORDER BY r.id"
        ).fetchall()
    print(f"Категорії ({len(categories)}): {categories}")
    print(f"Записи ({len(records)}):")
    for code, title, category, value, status in records:
        mark = "  <-- >= порога" if value >= THRESHOLD else ""
        print(
            f"  {code} | {title} | {category:<8} | {value:>4} {UNIT} "
            f"| {status:<11}{mark}"
        )
    above = sum(1 for row in records if row[3] >= THRESHOLD)
    print(f"Знахідок з оцінкою >= {THRESHOLD}: {above}")


def main() -> int:
    """Точка входу."""
    try:
        initialize_database()
        data = load_seed()
        if not seed_database(data):
            print("База вже містить дані — повторне заповнення не виконано.")
            print_summary()
            return 0
    except (OSError, json.JSONDecodeError) as error:
        print(f"Помилка читання seed.json: {error}")
        return 1
    except (ValidationError, ValueError) as error:
        print(f"Некоректні початкові дані, зміни не внесено:\n{error}")
        return 1
    except sqlite3.IntegrityError as error:
        print(f"Порушення обмежень бази, транзакцію скасовано: {error}")
        return 1
    print("Базу заповнено: 3 категорії та 8 записів (одна транзакція).")
    print_summary()
    return 0


if __name__ == "__main__":
    sys.exit(main())
