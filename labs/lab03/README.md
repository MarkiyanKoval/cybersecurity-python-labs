# ЛР №3 — Прикладні бібліотеки Python для побудови вебзастосунків

**Студент:** Коваль Маркіян Андрійович, група КБ-204
**Варіант 14:** Реєстр ризиків контейнерної конфігурації

## Предметна область

Сервіс обліку результатів перевірки конфігурації контейнерного середовища.

| Поле          | Значення                                                       |
|---------------|----------------------------------------------------------------|
| категорія     | напрям перевірки: `image`, `runtime`, `secrets`               |
| `code`        | унікальний код знахідки, формат `V14-NN`                       |
| `title`       | назва знахідки (`Знахідка контейнерного аудиту NN`)            |
| `value`       | навчальна оцінка ризику, `float` від 0 до 10 включно, одиниця **score** |
| `status`      | стан опрацювання: `new`, `in_progress`, `done`                 |
| поріг         | **6.0** — знахідки з оцінкою ≥ 6.0 опрацьовуються першочергово |

Таблиці `categories` і `records` пов'язані «один до багатьох»
(`records.category_id → categories.id`, `ON DELETE RESTRICT`).

## Встановлення

З кореня репозиторію, в активованому середовищі з ЛР №1 (Python 3.10+):

```bash
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Структура

```
labs/lab03/
├── main.py          # FastAPI-застосунок, /ping, /student, lifespan
├── config.py        # предметна область, одиниця, поріг, обмеження
├── database.py      # шлях до бази, get_connection(), initialize_database()
├── schema.sql       # готова схема (варіанти 13–15: оцінка 0–10)
├── repository.py    # параметризовані SQL-запити, транзакції
├── schemas.py       # Pydantic-моделі запитів і відповідей
├── seed.py          # початкове заповнення з data/seed.json
├── scenarios.py     # перевірки завдання 3 (urllib)
├── routers/
│   ├── categories.py
│   └── records.py
└── data/
    ├── seed.json        # 3 категорії, 8 записів (у Git)
    └── lab3.sqlite3     # створюється програмою (не в Git)
```

## Запуск

```bash
python -m labs.lab03.database   # створити таблиці (необов'язково)
python -m labs.lab03.seed       # заповнити порожню базу
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```

* Swagger UI: <http://127.0.0.1:8000/docs>
* OpenAPI-схема: <http://127.0.0.1:8000/openapi.json>

Повторний запуск `seed` не змінює непорожню базу. Щоб почати з нуля,
зупиніть сервер і видаліть `labs/lab03/data/lab3.sqlite3`.

## Маршрути

| Метод і маршрут                | Призначення                         | Успіх |
|--------------------------------|-------------------------------------|-------|
| `GET /ping`                    | перевірка доступності               | 200 |
| `GET /student`                 | ПІБ, група, варіант                 | 200 |
| `GET /categories`              | список категорій                    | 200 |
| `POST /categories`             | створити категорію                  | 201 |
| `DELETE /categories/{id}`      | видалити порожню категорію          | 204 |
| `GET /records`                 | список із фільтрами                 | 200 |
| `GET /records/{id}`            | один запис                          | 200 |
| `POST /records`                | створити запис                      | 201 |
| `PUT /records/{id}`            | повна заміна змінюваних полів       | 200 |
| `DELETE /records/{id}`         | видалити запис                      | 204 |
| `POST /records/bulk`           | атомарне створення 1–100 записів    | 201 |

Параметри `GET /records`: `category_id` (>0), `status`, `min_value` (0–10),
`q` (підрядок у `title`, 1–120 символів), `limit` (1–100, типово 20),
`offset` (≥0). Фільтри об'єднуються через AND, сортування — за `id`.

Помилки: `404` — немає запису/категорії, `409` — дублікат `code` чи назви
категорії або видалення непорожньої категорії, `422` — некоректні дані.

## Приклади запитів

Bash / curl:

```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/records?category_id=2&status=new&limit=5&offset=0"
curl -i -X POST "http://127.0.0.1:8000/records" \
  -H "Content-Type: application/json" \
  -d '{"code":"V14-TEST","title":"Контейнер запущено з правами root","category_id":2,"value":7.5,"status":"new"}'
```

Windows PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/records?min_value=6
```

## Перевірки завдання 3

Сервер має бути запущений в іншому терміналі:

```bash
python -m labs.lab03.scenarios                  # сценарії 2–14
# зупинити сервер (Ctrl+C), запустити знову, потім:
python -m labs.lab03.scenarios --check-persist  # сценарій 14
```

Скрипт прибирає власні тестові записи попереднього запуску, тому його можна
запускати повторно.

## Перевірка коду

```bash
ruff check labs/lab03
ruff format --check labs/lab03
ruff check .
ruff format --check .
```
