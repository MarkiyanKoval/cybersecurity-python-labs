"""Клієнт NVD CVE API 2.0: заголовки та один GET-запит.

Модуль лише отримує дані; їх перевірку та аналіз виконує analysis.py.
Мережеві винятки Requests не перехоплюються тут, а обробляються в main.py.
"""

import os
from typing import Any

import requests

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
TIMEOUT = (3.05, 10)  # (встановлення з'єднання, очікування даних), секунди
API_KEY_ENV = "NVD_API_KEY"


class UnexpectedStatusError(Exception):
    """Відповідь без HTTP-помилки, але зі статусом, відмінним від 200."""

    def __init__(self, status_code: int) -> None:
        """Зберегти код статусу."""
        super().__init__(f"Неочікуваний HTTP-статус {status_code}")
        self.status_code = status_code


def build_headers() -> dict[str, str]:
    """Заголовки запиту; ключ з NVD_API_KEY додається лише якщо заданий.

    Ключ читається під час виклику, а не під час імпорту модуля.
    """
    headers = {"Accept": "application/json"}
    api_key = (os.getenv(API_KEY_ENV) or "").strip()
    if api_key:
        headers["apiKey"] = api_key
    return headers


def fetch_response(cve_id: str) -> Any:
    """Виконати один GET-запит до NVD і повернути декодований JSON.

    Raises:
        requests.exceptions.RequestException: мережева або HTTP-помилка.
        requests.exceptions.JSONDecodeError: тіло не є JSON.
        UnexpectedStatusError: статус не 200 (наприклад, перенаправлення).
    """
    response = requests.get(
        NVD_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
