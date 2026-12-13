"""Розбір HTML-сторінок у первинні записи (без аналізу чисел).

Записи шукаються лише всередині контейнера main#measurements; поля
кожного запису читаються в межах однієї картки article.measurement.
"""

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
PAGE_FILES = ("page_1.html", "page_2.html")
RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


class PageStructureError(ValueError):
    """На сторінці немає контейнера або карток."""


def _field_text(card: Tag, selector: str) -> str:
    """Текст поля картки без крайніх пробілів; відсутнє поле — ''."""
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Перетворити текст HTML на список первинних записів.

    x та y залишаються рядками (з десятковою комою та позначками
    пропусків). Функція не читає файлів і не перетворює числа.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток {CARD_SELECTOR}"
        )

    records = []
    for index, card in enumerate(cards, start=1):
        time_element = card.select_one("time")
        observed_at = ""
        if time_element is not None:
            observed_at = str(time_element.get("datetime") or "").strip()
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": str(card.get("data-id") or "").strip(),
                "observed_at": observed_at,
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records


def load_raw_table(input_dir: Path) -> pd.DataFrame:
    """Прочитати page_1.html і page_2.html (UTF-8) та скласти таблицю.

    Raises:
        FileNotFoundError: немає файла сторінки.
        UnicodeDecodeError: файл не у кодуванні UTF-8.
        PageStructureError: неправильна структура сторінки.
    """
    records: list[dict[str, object]] = []
    for name in PAGE_FILES:
        html = (input_dir / name).read_text(encoding="utf-8")
        records.extend(parse_page(html, name))
    return pd.DataFrame(records, columns=RAW_COLUMNS)
