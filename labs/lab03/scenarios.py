"""Завдання 3: відтворювані перевірки API (сценарії 2–14).

Потрібен запущений сервер (uvicorn) і заповнена база. Використовує лише
стандартну бібліотеку (urllib), тому працює однаково у Windows і Linux.

    python -m labs.lab03.scenarios                  # сценарії 2-14
    python -m labs.lab03.scenarios --check-persist  # 14 після перезапуску
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
SETTINGS = {"base_url": DEFAULT_BASE_URL}
TEST_CODES = ("V14-TEST", "V14-B1", "V14-B2", "V14-ROLLBACK", "V14-PERSIST")
TEMP_CATEGORY = "temp_category"
MAX_BODY = 200


def short(text: str) -> str:
    """Обрізати довгий текст для виводу."""
    return text if len(text) <= MAX_BODY else text[:MAX_BODY] + " ..."


def call(
    method: str, path: str, body: Any = None, show: bool = True
) -> tuple[int, Any]:
    """Виконати HTTP-запит і (за потреби) вивести запит та відповідь."""
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        SETTINGS["base_url"] + path, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            code, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        code, raw = error.code, error.read()
    payload = json.loads(raw) if raw else None
    if show:
        text = json.dumps(payload, ensure_ascii=False) if raw else "(порожнє)"
        line = f"  {method} {urllib.parse.unquote(path)}"
        if body is not None:
            line += f"  body={json.dumps(body, ensure_ascii=False)}"
        print(short(line))
        print(f"  -> {code}  {short(text)}")
    return code, payload


def all_records() -> list[dict]:
    """Усі записи, з урахуванням поділу на сторінки (limit/offset)."""
    result: list[dict] = []
    offset = 0
    while True:
        _, page = call(
            "GET", f"/records?limit=100&offset={offset}", show=False
        )
        result.extend(page)
        if len(page) < 100:
            return result
        offset += 100


def codes() -> set[str]:
    """Множина code усіх записів."""
    return {record["code"] for record in all_records()}


def title(number: int, text: str) -> None:
    """Заголовок сценарію."""
    print(f"\n=== Сценарій {number}. {text} ===")


def check(condition: bool, message: str) -> bool:
    """Вивести результат перевірки."""
    print(f"  [{'OK' if condition else 'FAIL'}] {message}")
    return condition


def cleanup() -> None:
    """Прибрати тестові записи попереднього запуску (повторюваність)."""
    for record in all_records():
        if record["code"] in TEST_CODES:
            call("DELETE", f"/records/{record['id']}", show=False)
    _, categories = call("GET", "/categories", show=False)
    for category in categories:
        if category["name"] == TEMP_CATEGORY:
            call("DELETE", f"/categories/{category['id']}", show=False)


def record(code: str, **overrides: Any) -> dict:
    """Тіло коректного запису з можливістю перевизначити поля."""
    body = {
        "code": code,
        "title": "Контейнер запущено з правами root",
        "category_id": 2,
        "value": 7.5,
        "status": "new",
    }
    body.update(overrides)
    return body


def run() -> bool:
    """Сценарії 2-14 (частина 1)."""
    ok = True
    cleanup()
    start = len(all_records())
    print(f"Початковий стан: {start} записів")

    title(2, "GET /ping, /student, /categories")
    ok &= check(call("GET", "/ping")[0] == 200, "ping -> 200")
    ok &= check(call("GET", "/student")[0] == 200, "student -> 200")
    code, cats = call("GET", "/categories")
    ok &= check(code == 200 and len(cats) == 3, "3 категорії -> 200")

    title(3, "CRUD окремого запису")
    code, created = call("POST", "/records", record("V14-TEST"))
    ok &= check(code == 201, "POST -> 201")
    rid = created["id"]
    ok &= check(call("GET", f"/records/{rid}")[0] == 200, "GET -> 200")
    replaced = record(
        "V14-TEST",
        title="Секрет у змінній оточення",
        category_id=3,
        value=9.0,
        status="in_progress",
    )
    code, body = call("PUT", f"/records/{rid}", replaced)
    ok &= check(
        code == 200
        and body["id"] == rid
        and body["category_name"] == "secrets",
        "PUT -> 200, id не змінився, category_name=secrets",
    )
    ok &= check(call("DELETE", f"/records/{rid}")[0] == 204, "DELETE -> 204")
    ok &= check(call("GET", f"/records/{rid}")[0] == 404, "GET після -> 404")

    title(4, "Фільтри, два фільтри, limit і offset")
    _, rows = call("GET", "/records?category_id=1")
    ok &= check(all(r["category_id"] == 1 for r in rows), "лише категорія 1")
    _, rows = call("GET", "/records?category_id=2&status=new")
    ok &= check(
        all(r["category_id"] == 2 and r["status"] == "new" for r in rows),
        "category_id=2 AND status=new",
    )
    _, rows = call("GET", "/records?min_value=6.0")
    ok &= check(all(r["value"] >= 6.0 for r in rows), "value >= 6.0 (поріг)")
    _, page1 = call("GET", "/records?limit=3&offset=0")
    _, page2 = call("GET", "/records?limit=3&offset=3")
    ids = [r["id"] for r in page1 + page2]
    ok &= check(
        ids == sorted(ids) and len(ids) == 6, "сторінки за зростанням id"
    )
    _, rows = call("GET", "/records?category_id=99")
    ok &= check(rows == [], "неіснуюча категорія у фільтрі -> []")

    title(5, "Некоректні дані -> 422, база не змінюється")
    before = len(all_records())
    for body in (
        record("V14-BAD1", value=-1),
        record("V14-BAD2", title="   "),
        record("V14-BAD3", status="open"),
    ):
        ok &= check(call("POST", "/records", body)[0] == 422, "POST -> 422")
    ok &= check(call("GET", "/records?limit=0")[0] == 422, "limit=0 -> 422")
    ok &= check(len(all_records()) == before, f"записів і далі {before}")

    title(6, "Значення за межами діапазону та неправильний тип -> 422")
    ok &= check(
        call("POST", "/records", record("V14-BAD4", value=10.5))[0] == 422,
        "value=10.5 -> 422",
    )
    ok &= check(
        call("POST", "/records", record("V14-BAD5", value="7"))[0] == 422,
        "value='7' (рядок) -> 422",
    )

    title(7, "Неіснуючий record_id та category_id -> 404")
    ok &= check(call("GET", "/records/9999")[0] == 404, "GET /records/9999")
    ok &= check(
        call("POST", "/records", record("V14-BAD6", category_id=99))[0] == 404,
        "POST з category_id=99",
    )

    title(8, "Повторний code і назва категорії -> 409")
    ok &= check(
        call("POST", "/records", record("V14-01"))[0] == 409, "code V14-01"
    )
    ok &= check(
        call("POST", "/categories", {"name": "image"})[0] == 409, "назва image"
    )
    ok &= check(len(all_records()) == before, "попередні дані збережено")

    title(9, "Видалення непорожньої та порожньої категорій")
    ok &= check(
        call("DELETE", "/categories/1")[0] == 409, "категорія 1 -> 409"
    )
    code, cat = call("POST", "/categories", {"name": TEMP_CATEGORY})
    ok &= check(code == 201, "нова порожня категорія -> 201")
    ok &= check(
        call("DELETE", f"/categories/{cat['id']}")[0] == 204,
        "видалення порожньої -> 204",
    )

    title(10, "Коректний пакет із двох записів -> 201")
    code, rows = call(
        "POST",
        "/records/bulk",
        [
            record("V14-B1", category_id=1, value=6.5),
            record("V14-B2", category_id=3, value=2.0, status="done"),
        ],
    )
    ok &= check(code == 201 and len(rows) == 2, "обидва записи створено")
    ok &= check({"V14-B1", "V14-B2"} <= codes(), "обидва є в базі")

    for number, second, expected in (
        (11, record("V14-01", category_id=2), 409),
        (12, record("V14-NEWCAT", category_id=99), 404),
    ):
        what = "code із бази" if expected == 409 else "неіснуюча категорія"
        title(number, f"Пакет: перший новий, другий — {what}")
        before = len(all_records())
        print(f"  Записів до запиту: {before}")
        code, _ = call(
            "POST", "/records/bulk", [record("V14-ROLLBACK"), second]
        )
        after = len(all_records())
        print(f"  Записів після запиту: {after}")
        ok &= check(code == expected, f"-> {expected}")
        ok &= check(after == before, "кількість не змінилась")
        ok &= check("V14-ROLLBACK" not in codes(), "V14-ROLLBACK відсутній")

    title(13, "SQL-ін'єкція в пошуку q")
    before = len(all_records())
    query = urllib.parse.quote("' OR 1=1 --")
    code, rows = call("GET", f"/records?q={query}")
    ok &= check(code == 200 and rows == [], "рядок оброблено як дані -> []")
    ok &= check(len(all_records()) == before, "записи не змінилися")
    ok &= check(call("GET", "/ping")[0] == 200, "API працює")

    title(14, "Створення запису перед перезапуском сервера")
    code, _ = call("POST", "/records", record("V14-PERSIST", value=8.5))
    ok &= check(code == 201, "V14-PERSIST створено")
    print(
        "  Зупиніть сервер (Ctrl+C), запустіть знову і виконайте:\n"
        "  python -m labs.lab03.scenarios --check-persist"
    )
    return ok


def check_persist() -> bool:
    """Сценарій 14, частина 2: запис доступний після перезапуску."""
    title(14, "Перевірка після перезапуску сервера")
    found = [r for r in all_records() if r["code"] == "V14-PERSIST"]
    if found:
        call("GET", f"/records/{found[0]['id']}")
    return check(bool(found), "V14-PERSIST доступний після перезапуску")


def main() -> int:
    """Точка входу."""
    parser = argparse.ArgumentParser(description="Перевірки API ЛР №3")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--check-persist", action="store_true")
    args = parser.parse_args()
    SETTINGS["base_url"] = args.base_url.rstrip("/")
    try:
        ok = check_persist() if args.check_persist else run()
    except urllib.error.URLError as error:
        print(f"Сервер недоступний ({error.reason}). Запустіть uvicorn.")
        return 1
    print("\nПІДСУМОК:", "усі перевірки пройдено" if ok else "є помилки")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
