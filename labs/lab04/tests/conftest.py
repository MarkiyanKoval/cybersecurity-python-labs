"""Спільні фікстури: ізоляція від мережі та синтетична відповідь NVD."""

import copy
import json
from pathlib import Path

import pytest

SAMPLE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "nvd_sample.json"
)
CVE_ID = "CVE-2099-10001"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    """Без успадкованого ключа і без справжніх запитів Requests."""
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture(scope="session")
def _sample_data() -> dict:
    """Синтетична відповідь, прочитана один раз."""
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def payload(_sample_data) -> dict:
    """Нова глибока копія синтетичної відповіді для кожного тесту."""
    return copy.deepcopy(_sample_data)


@pytest.fixture
def cve(payload) -> dict:
    """Словник cve всередині payload (для зміни полів у тесті)."""
    return payload["vulnerabilities"][0]["cve"]


@pytest.fixture
def cvss(cve) -> dict:
    """cvssData єдиної оцінки v3.1 у payload."""
    return cve["metrics"]["cvssMetricV31"][0]["cvssData"]
