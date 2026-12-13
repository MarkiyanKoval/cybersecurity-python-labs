"""ЛР №5: HTML-сторінки → очищена таблиця → зведення та кореляція.

    python -m labs.lab05.main --input-dir labs/lab05/data/variant_14 \
        --output-dir labs/lab05/results/run_01
"""

import argparse
import json
import sys
from pathlib import Path

from labs.lab05 import analysis, parsing
from labs.lab05.config import VARIANTS
from shared.student import VARIANT_NUMBER

FLOAT_FORMAT = "%.10g"


def build_parser() -> argparse.ArgumentParser:
    """Аргументи командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab05.main",
        description="Аналіз HTML-сторінок варіанта (ЛР №5)",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        required=True,
        help="каталог з page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="новий або порожній каталог для результатів",
    )
    return parser


def fail(message: str) -> int:
    """Вивести помилку у stderr і повернути код 1."""
    print(f"Помилка: {message}", file=sys.stderr)
    return 1


def output_dir_problem(path: Path) -> str | None:
    """Чому каталог результатів не можна використати (або None)."""
    if path.exists() and not path.is_dir():
        return f"{path} існує і не є каталогом"
    if path.is_dir() and any(path.iterdir()):
        return f"каталог {path} не порожній; оберіть новий (наприклад, run_02)"
    return None


def prepare_outputs(input_dir: Path, settings) -> tuple[dict[str, str], list]:
    """Прочитати, перевірити та проаналізувати дані; файли не записуються."""
    raw = parsing.load_raw_table(input_dir)
    result = analysis.clean_table(raw)
    if result.clean.empty:
        raise analysis.NoValidRowsError(
            "після очищення немає придатних рядків"
        )

    groups = analysis.group_summary(result.clean, settings.threshold)
    numbers = analysis.numpy_summary(result.clean)
    corr = analysis.correlations(result.clean)
    summary = analysis.build_summary(
        settings.number, settings.threshold, result.quality, numbers, corr
    )

    clean_csv = result.clean.assign(
        observed_at=result.clean["observed_at"].dt.strftime("%Y-%m-%d")
    )
    contents = {
        "clean.csv": clean_csv.to_csv(index=False, float_format=FLOAT_FORMAT),
        "rejected.csv": result.rejected.to_csv(index=False),
        "group_summary.csv": groups.to_csv(
            index=False, float_format=FLOAT_FORMAT
        ),
        "summary.json": json.dumps(
            summary, ensure_ascii=False, indent=2, allow_nan=False
        )
        + "\n",
    }
    lines = analysis.conclusion(groups, corr, settings.threshold)
    return contents, [result.quality, *lines]


def write_outputs(output_dir: Path, contents: dict[str, str]) -> None:
    """Записати всі вихідні файли (UTF-8)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, text in contents.items():
        (output_dir / name).write_text(text, encoding="utf-8", newline="")


def main(argv: list[str] | None = None) -> int:
    """Точка входу; повертає код завершення."""
    args = build_parser().parse_args(argv)
    settings = VARIANTS.get(VARIANT_NUMBER)
    if settings is None:
        return fail(f"налаштувань для варіанта {VARIANT_NUMBER!r} немає")

    problem = output_dir_problem(args.output_dir)
    if problem:
        return fail(problem)

    try:
        contents, report = prepare_outputs(args.input_dir, settings)
    except FileNotFoundError as error:
        return fail(f"файл не знайдено: {error.filename}")
    except UnicodeDecodeError:
        return fail(f"файл у {args.input_dir} не у кодуванні UTF-8")
    except parsing.PageStructureError as error:
        return fail(f"неправильна структура сторінки: {error}")
    except analysis.NoValidRowsError as error:
        return fail(str(error))
    except analysis.CalculationError as error:
        return fail(f"помилка обчислення: {error}")
    except OSError as error:
        return fail(f"не вдалося прочитати {error.filename}: {error.strerror}")

    try:
        write_outputs(args.output_dir, contents)
    except OSError as error:
        return fail(
            f"не вдалося записати {error.filename} ({error.strerror}); "
            "результат неповний"
        )

    quality, *lines = report
    print(f"Варіант {settings.number}: {settings.domain}")
    print(f"Якість даних: {quality}")
    for line in lines:
        print(line)
    print(f"Готово: 4 файли записано до {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
