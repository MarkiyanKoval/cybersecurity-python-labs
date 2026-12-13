# Лабораторна робота №2 — Консольні утиліти для задач кібербезпеки

**Студент:** Коваль Маркіян Андрійович, група КБ-204
**Варіант 14:** Агрегатор інцидентів та сповіщень EDR / Антивіруса

## Встановлення

Усі команди виконуються з кореня репозиторію `cybersecurity-python-labs`
в активованому віртуальному середовищі з ЛР №1.

```bash
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Утиліта використовує лише стандартну бібліотеку Python (3.10+);
`ruff` потрібен для перевірки коду.

## Структура

```
labs/lab02/
├── __init__.py
├── main.py          # команди demo та analyze (argparse)
├── task1.py         # Завдання 1: User, Admin, Session, AuditLog, UserAccount
├── task2.py         # Завдання 2: агрегатор інцидентів EDR
├── README.md
└── data/
    └── data_v14/
        └── edr_events.json   # вхідний журнал EDR (324 записи)
```

### Вхідні дані

`data/data_v14/edr_events.json` — JSON-масив подій антивірусної системи.
Кожна подія має поля:

| Поле          | Приклад                     | Перевірка                         |
|---------------|-----------------------------|-----------------------------------|
| `AlertID`     | `EDR-00245`                 | літери, цифри, `-`                |
| `Timestamp`   | `2026-12-11T11:03:40`       | ISO 8601 (`datetime.fromisoformat`) |
| `Hostname`    | `SERVER-FILE-02`            | regex `^[A-Za-z0-9][A-Za-z0-9-]{0,62}$` |
| `ThreatName`  | `Ransom.LockBit`            | не порожнє                        |
| `Severity`    | `Critical`                  | `Low`, `Medium`, `High`, `Critical` |
| `ActionTaken` | `Pending Reboot`            | не порожнє                        |

Також приймається об'єкт виду `{"events": [...]}`.
Файл містить 4 навмисно некоректні записи (неправильний час, ім'я хоста,
рівень критичності та відсутні поля) — утиліта пропускає їх із
попередженням у лог.

Загроза вважається **неліквідованою**, якщо `ActionTaken` не дорівнює
`Quarantined` або `Deleted`.

## Запуск

### Завдання 1 — демонстрація ООП

```bash
python -m labs.lab02.main demo
```

Показує: успішний і невдалий вхід, зміну email із валідацією, права
адміністратора, `__getitem__`/`__setitem__`, завершення сеансу за
тайм-аутом (900 с), вихід із системи та записи `AuditLog`.

### Завдання 2 — агрегатор EDR

```bash
# усі події (типово журнал data/data_v14/edr_events.json)
python -m labs.lab02.main analyze

# лише High і Critical, свій CSV та лог, топ-3
python -m labs.lab02.main analyze --edr-log labs/lab02/data/data_v14/edr_events.json --min-severity High --out-csv labs/lab02/data/data_v14/edr_high_summary.csv --log-file labs/lab02/data/data_v14/edr_audit.log --top 3

# довідка
python -m labs.lab02.main analyze --help
```

### Параметри CLI

| Параметр         | Опис                                                     | Типово |
|------------------|----------------------------------------------------------|--------|
| `--edr-log`      | шлях до JSON-журналу EDR                                 | `labs/lab02/data/data_v14/edr_events.json` |
| `--min-severity` | мінімальний рівень: `Low`, `Medium`, `High`, `Critical` (регістр не важливий) | `Low` |
| `--out-csv`      | шлях до агрегованого CSV-звіту                           | `edr_summary.csv` поруч із журналом |
| `--log-file`     | файл журналу роботи утиліти                              | `edr_audit.log` поруч із журналом |
| `--top`          | кількість хостів і типів загроз у топі                   | `5` |

### Результати

* консоль — розподіл за критичністю, неліквідовані загрози, топ хостів і
  типів загроз;
* `edr_summary.csv` — матриця `Hostname, ThreatName, MaxSeverity,
  Incidents, Unresolved`;
* `edr_audit.log` — журнал роботи; кожна неліквідована загроза
  записується через `logging.error`.

Файли результатів (`*_summary.csv`, `*.log`) додано до `.gitignore`.

## Поведінка при помилках

| Ситуація                              | Реакція                                  | Код виходу |
|---------------------------------------|------------------------------------------|------------|
| файл журналу не існує                 | `[ERROR] EDR log not found: ...`         | 1 |
| немає прав на читання                 | `[ERROR] No permission to read: ...`     | 1 |
| файл не є коректним JSON / не список  | `[ERROR] Invalid EDR log format: ...`    | 1 |
| у файлі немає жодної коректної події  | `[ERROR] No valid events found ...`      | 1 |
| окремий запис некоректний             | `[WARNING] Record #N skipped: ...`, аналіз триває | 0 |
| невідомий `--min-severity`            | помилка `argparse` із переліком рівнів   | 2 |
| `--top` ≤ 0                           | `[ERROR] --top must be a positive number` | 1 |
| не вдалося записати CSV               | `[ERROR] Cannot write report ...`        | 1 |

## Перевірка коду

```bash
ruff check .
ruff format --check .
```
