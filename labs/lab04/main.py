"""CLI: перегляд запису CVE з NVD і застосування правила варіанта.

    python -m labs.lab04.main --cve CVE-2099-10001 \
        --input labs/lab04/data/nvd_sample.json
    python -m labs.lab04.main --cve CVE-2021-44228

Коди завершення: 0 — звіт сформовано; 1 — помилка отримання, читання чи
перевірки даних; 2 — неправильні аргументи або номер варіанта.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


def cve_id_type(value: str) -> str:
    """Тип argparse: повний збіг з CVE-[0-9]{4}-[0-9]{4,} (з регістром)."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"некоректний ідентифікатор {value!r}, очікується CVE-YYYY-NNNN"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    """Парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab04.main",
        description="Перегляд CVE з NVD і правило варіанта (ЛР №4)",
    )
    parser.add_argument(
        "--cve", required=True, type=cve_id_type, help="ідентифікатор CVE"
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="локальна відповідь NVD (JSON, UTF-8); без мережевих запитів",
    )
    return parser


def load_response(path: Path) -> Any:
    """Прочитати локальну відповідь NVD із UTF-8 JSON-файла."""
    return json.loads(path.read_text(encoding="utf-8"))


def error(message: str) -> int:
    """Вивести повідомлення у stderr і повернути код 1."""
    print(f"Помилка: {message}", file=sys.stderr)
    return 1


def _obtain(args: argparse.Namespace) -> tuple[Any, int]:
    """Отримати payload з файла або NVD; (payload, 0) або (None, код)."""
    if args.input is not None:
        try:
            return load_response(args.input), 0
        except FileNotFoundError:
            return None, error(f"файл не знайдено: {args.input}")
        except UnicodeDecodeError:
            return None, error("файл не є текстом у кодуванні UTF-8")
        except json.JSONDecodeError as exc:
            return None, error(
                f"файл містить некоректний JSON (рядок {exc.lineno})"
            )
        except OSError as exc:
            return None, error(f"не вдалося прочитати файл ({exc.strerror})")

    try:
        return api_client.fetch_response(args.cve), 0
    except requests.exceptions.Timeout:
        return None, error("перевищено час очікування відповіді NVD")
    except requests.exceptions.ConnectionError:
        return None, error("не вдалося з'єднатися з NVD")
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "?"
        return None, error(f"NVD повернув HTTP-помилку {status}")
    except requests.exceptions.JSONDecodeError:
        return None, error("відповідь NVD не є коректним JSON")
    except requests.exceptions.RequestException:
        return None, error("запит до NVD не виконано")
    except api_client.UnexpectedStatusError as exc:
        return None, error(str(exc))


def main(argv: list[str] | None = None) -> int:
    """Точка входу; повертає код завершення."""
    args = build_parser().parse_args(argv)
    if not analysis.is_valid_variant(VARIANT_NUMBER):
        print(
            "Помилка: VARIANT_NUMBER у shared/student.py має бути цілим "
            "числом від 1 до 15",
            file=sys.stderr,
        )
        return 2

    payload, code = _obtain(args)
    if code:
        return code
    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except ValueError as exc:
        return error(f"некоректна структура даних NVD: {exc}")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
