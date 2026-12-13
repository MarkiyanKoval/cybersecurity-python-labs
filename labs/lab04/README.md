# ЛР №4 — Інтеграція із зовнішніми Web API та автоматизоване тестування

**Студент:** Коваль Маркіян Андрійович, група КБ-204
**Варіант 14:** низький вплив на доступність

| Поріг T | Поле `cvssData` | Очікуване значення |
|---------|-----------------|--------------------|
| 6.0     | `availabilityImpact` | `LOW` |

Правило: `baseScore >= 6.0` **і** `availabilityImpact == "LOW"` в одній і тій
самій вибраній оцінці CVSS v3.1 → `review`, інакше `other`.

`availabilityImpact` (CVSS v3.1) описує вплив успішної атаки на доступність
уразливого компонента: `NONE` — немає, `LOW` — часткове погіршення
продуктивності або переривання, `HIGH` — повна втрата доступності.

## Встановлення

З кореня репозиторію, в активованому середовищі (Python 3.12+):

```bash
pip install -r requirements.txt
```

## Структура

```
labs/lab04/
├── main.py          # аргументи CLI, виклик функцій, повідомлення, коди виходу
├── api_client.py    # build_headers(), fetch_response(): один GET до NVD
├── analysis.py      # extract_record(), build_report(): перевірка і правило
├── data/
│   └── nvd_sample.json   # синтетична відповідь для CVE-2099-10001
└── tests/
    ├── conftest.py       # заборона мережі, видалення NVD_API_KEY, фікстури
    ├── test_analysis.py  # правило, межа порога, вибір оцінки, помилки даних
    ├── test_api_client.py# заголовки, параметри, таймаут, HTTP-помилки
    └── test_cli.py       # локальний режим, коди виходу, stderr
```

## Запуск

Локальний режим (без мережі):

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

Очікувано для варіанта 14: `"observed": "HIGH"`, `"decision": "other"`.

Один ручний запит до NVD CVE API 2.0:

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

Ключ API необов'язковий. Якщо він є, задайте змінну середовища (не у файлі):

```powershell
$env:NVD_API_KEY = "ваш-ключ"      # Windows PowerShell
```
```bash
export NVD_API_KEY="ваш-ключ"      # Linux / macOS
```

Ключ передається лише в заголовку `apiKey` і ніде не виводиться.

### Аргументи

| Аргумент  | Опис |
|-----------|------|
| `--cve`   | обов'язковий; повний збіг з `CVE-[0-9]{4}-[0-9]{4,}`, регістр важливий |
| `--input` | необов'язковий шлях до UTF-8 JSON-відповіді NVD; мережа не використовується |

Номер варіанта береться з `shared/student.py` (`VARIANT_NUMBER`, ціле 1–15).

### Коди завершення

| Код | Значення |
|-----|----------|
| 0 | звіт сформовано (у т. ч. `not_found`, `insufficient_data`) |
| 1 | помилка мережі, HTTP, JSON, читання файла або структури даних |
| 2 | неправильні аргументи або номер варіанта |

## Формат звіту

У stdout виводиться один JSON-об'єкт:

```json
{
  "cve_id": "CVE-2099-10001",
  "variant": 14,
  "description": "Synthetic vulnerability for offline API testing.",
  "vuln_status": "Analyzed",
  "cvss_version": "3.1",
  "score": 9.8,
  "score_source": "nvd@nist.gov",
  "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
  "rule": {"threshold": 6.0, "field": "availabilityImpact", "expected": "LOW"},
  "observed": "HIGH",
  "decision": "other"
}
```

`decision` (у порядку перевірки): `not_found` → `rejected` →
`insufficient_data` → `review` → `other`. Стани `other` і
`insufficient_data` не означають, що вразливість безпечна.

## Перевірка

```bash
python -m pytest labs/lab04/tests -q
ruff check labs/lab04
ruff format --check labs/lab04
```

Тести не звертаються до мережі: `conftest.py` прибирає
`requests.sessions.Session.request` і змінну `NVD_API_KEY` перед кожним тестом.
