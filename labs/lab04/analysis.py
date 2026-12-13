"""Перевірка відповіді NVD і правило відбору за варіантом.

Функції працюють лише з переданими аргументами: не читають файлів, змінних
середовища чи часу, не виконують HTTP-запитів, нічого не друкують і не
змінюють отриманий payload. Порушення контракту даних — ValueError.
"""

import math
from typing import Any

ALLOWED_VALUES: dict[str, frozenset[str]] = {
    "attackVector": frozenset(
        {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"}
    ),
    "attackComplexity": frozenset({"LOW", "HIGH"}),
    "privilegesRequired": frozenset({"NONE", "LOW", "HIGH"}),
    "userInteraction": frozenset({"NONE", "REQUIRED"}),
    "scope": frozenset({"UNCHANGED", "CHANGED"}),
    "confidentialityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "integrityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "availabilityImpact": frozenset({"NONE", "LOW", "HIGH"}),
}

# варіант: (поріг T, поле cvssData, очікуване значення)
RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}

NOT_FOUND = "not_found"
REJECTED = "rejected"
INSUFFICIENT_DATA = "insufficient_data"
REVIEW = "review"
OTHER = "other"


def is_valid_variant(variant: object) -> bool:
    """Ціле число 1-15, яке не є bool."""
    return type(variant) is int and variant in RULES


def _optional_str(container: dict, key: str, where: str) -> str | None:
    """Відсутнє поле — None; наявне має бути непорожнім рядком."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}.{key} має бути непорожнім рядком")
    return value


def _english_description(cve: dict) -> str | None:
    """Перший непорожній опис англійською або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise ValueError("cve.descriptions має бути списком")
    for item in descriptions:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("lang"), str)
            or not isinstance(item.get("value"), str)
        ):
            raise ValueError(
                "елементи cve.descriptions мають містити рядки lang і value"
            )
    for item in descriptions:
        if item["lang"] == "en" and item["value"].strip():
            return item["value"]
    return None


def _is_score(value: object) -> bool:
    """Скінченне число 0-10, не bool."""
    return (
        type(value) in (int, float)
        and math.isfinite(value)
        and 0 <= value <= 10
    )


def _select_metric(cve: dict) -> dict | None:
    """Вибрати оцінку CVSS v3.1: перша Primary, інакше перша в списку."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise ValueError("cve.metrics має бути словником")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    if not isinstance(items, list):
        raise ValueError("metrics.cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("елементи cvssMetricV31 мають бути словниками")
    selected = next(
        (item for item in items if item.get("type") == "Primary"), items[0]
    )

    cvss_data = selected.get("cvssData")
    if not isinstance(cvss_data, dict):
        raise ValueError("cvssData має бути словником")
    score = cvss_data.get("baseScore")
    if not _is_score(score):
        raise ValueError("baseScore має бути скінченним числом від 0 до 10")
    version = _optional_str(cvss_data, "version", "cvssData")
    if version is not None and version != "3.1":
        raise ValueError("cvssData.version має дорівнювати '3.1'")
    return {
        "score": score,
        "source": _optional_str(selected, "source", "cvssMetricV31"),
        "version": version,
        "vector": _optional_str(cvss_data, "vectorString", "cvssData"),
        "cvss_data": dict(cvss_data),  # копія, payload не змінюється
    }


def extract_record(payload: Any, cve_id: str) -> dict | None:
    """Перевірити відповідь NVD і повернути внутрішній запис або None.

    Формат запису::

        {
            "cve_id": str,               # cve.id, збігається з запитаним
            "vuln_status": str | None,   # vulnStatus або None
            "description": str | None,   # перший непорожній опис "en"
            "metric": None | {           # вибрана оцінка CVSS v3.1
                "score": int | float,    # baseScore, 0-10
                "source": str | None,
                "version": str | None,   # "3.1" або None
                "vector": str | None,
                "cvss_data": dict,       # копія cvssData для правила
            },
        }

    Для статусу Rejected або відсутнього статусу оцінки не аналізуються,
    і metric дорівнює None. None замість запису — CVE не знайдено.
    """
    if not isinstance(payload, dict):
        raise ValueError("відповідь має бути JSON-об'єктом")
    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, list):
        raise ValueError("vulnerabilities має бути списком")
    if not vulnerabilities:
        return None
    if len(vulnerabilities) > 1:
        raise ValueError("очікувався не більше ніж один запис CVE")

    item = vulnerabilities[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise ValueError("елемент vulnerabilities має містити словник cve")
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise ValueError("cve.id не збігається з запитаним ідентифікатором")

    status = _optional_str(cve, "vulnStatus", "cve")
    record = {
        "cve_id": cve_id,
        "vuln_status": status,
        "description": _english_description(cve),
        "metric": None,
    }
    if status is not None and status != "Rejected":
        record["metric"] = _select_metric(cve)
    return record


def build_report(record: dict | None, cve_id: str, variant: int) -> dict:
    """Застосувати правило варіанта і сформувати словник звіту."""
    if not is_valid_variant(variant):
        raise ValueError("варіант має бути цілим числом від 1 до 15")
    threshold, field, expected = RULES[variant]
    report = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": NOT_FOUND,
    }
    if record is None:
        return report
    if record.get("cve_id") != cve_id:
        raise ValueError("запис належить іншому CVE")

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    if record["vuln_status"] == "Rejected":
        report["decision"] = REJECTED
        return report
    metric = record["metric"]
    if record["vuln_status"] is None or metric is None:
        report["decision"] = INSUFFICIENT_DATA
        return report

    report["cvss_version"] = metric["version"]
    report["score"] = metric["score"]
    report["score_source"] = metric["source"]
    report["vector"] = metric["vector"]

    cvss_data = metric["cvss_data"]
    if field not in cvss_data:
        report["decision"] = INSUFFICIENT_DATA
        return report
    observed = cvss_data[field]
    if not isinstance(observed, str) or observed not in ALLOWED_VALUES[field]:
        raise ValueError(f"недопустиме значення cvssData.{field}")
    report["observed"] = observed

    if metric["score"] >= threshold and observed == expected:
        report["decision"] = REVIEW
    else:
        report["decision"] = OTHER
    return report
