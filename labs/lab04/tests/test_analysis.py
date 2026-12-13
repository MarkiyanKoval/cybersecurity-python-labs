"""Модульні тести аналізу для варіанта 14.

Правило варіанта 14: baseScore >= 6.0 і availabilityImpact == "LOW".
Зміна лише baseScore у копії відповіді — тест логіки порівняння, а не
перерахунок CVSS.
"""

import copy

import pytest

from labs.lab04.analysis import build_report, extract_record
from labs.lab04.tests.conftest import CVE_ID

VARIANT = 14


def report_for(payload: dict) -> dict:
    """Повний ланцюжок: перевірка відповіді та звіт для варіанта 14."""
    return build_report(extract_record(payload, CVE_ID), CVE_ID, VARIANT)


def metric(source: str, kind: str, score: float, impact: str) -> dict:
    """Окрема оцінка CVSS v3.1 для тестів вибору."""
    return {
        "source": source,
        "type": kind,
        "cvssData": {
            "version": "3.1",
            "baseScore": score,
            "availabilityImpact": impact,
        },
    }


# ---------- Межа порога та ознака ----------


@pytest.mark.parametrize(
    ("score", "impact", "expected"),
    [
        (5.9, "LOW", "other"),  # нижче порога
        (6.0, "LOW", "review"),  # рівно поріг: >= а не >
        (6.1, "LOW", "review"),  # вище порога
        (10.0, "LOW", "review"),  # верхня межа шкали
        (9.8, "HIGH", "other"),  # висока оцінка, невідповідна ознака
        (9.8, "NONE", "other"),
        (0, "LOW", "other"),  # ціле число 0 — допустима оцінка
    ],
)
def test_threshold_and_field(cvss, payload, score, impact, expected):
    cvss["baseScore"] = score
    cvss["availabilityImpact"] = impact
    report = report_for(payload)
    assert report["decision"] == expected
    assert report["score"] == score
    assert report["observed"] == impact


def test_sample_file_gives_other_for_variant_14(payload):
    report = report_for(payload)
    assert report == {
        "cve_id": CVE_ID,
        "variant": 14,
        "description": "Synthetic vulnerability for offline API testing.",
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 9.8,
        "score_source": "nvd@nist.gov",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "rule": {
            "threshold": 6.0,
            "field": "availabilityImpact",
            "expected": "LOW",
        },
        "observed": "HIGH",
        "decision": "other",
    }


def test_sample_file_gives_review_for_variant_1(payload):
    record = extract_record(payload, CVE_ID)
    assert build_report(record, CVE_ID, 1)["decision"] == "review"


# ---------- not_found, rejected, insufficient_data ----------


def test_not_found_keeps_only_id_variant_rule():
    report = report_for({"vulnerabilities": []})
    assert report["decision"] == "not_found"
    assert report["cve_id"] == CVE_ID and report["variant"] == 14
    assert report["rule"]["field"] == "availabilityImpact"
    for key in (
        "description",
        "vuln_status",
        "cvss_version",
        "score",
        "score_source",
        "vector",
        "observed",
    ):
        assert report[key] is None


def test_rejected_ignores_high_score(cve, cvss, payload):
    cve["vulnStatus"] = "Rejected"
    cvss["availabilityImpact"] = "LOW"
    report = report_for(payload)
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] is not None
    assert report["score"] is None and report["observed"] is None


def test_rejected_does_not_validate_broken_metrics(cve, payload):
    cve["vulnStatus"] = "Rejected"
    cve["metrics"] = None
    assert report_for(payload)["decision"] == "rejected"


def test_missing_status_is_insufficient_data(cve, payload):
    del cve["vulnStatus"]
    report = report_for(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["score"] is None and report["observed"] is None


@pytest.mark.parametrize(
    "variant_of_absence", ["no_metrics", "no_v31", "empty"]
)
def test_missing_cvss_v31_is_insufficient_data(
    cve, payload, variant_of_absence
):
    if variant_of_absence == "no_metrics":
        del cve["metrics"]
    elif variant_of_absence == "no_v31":
        cve["metrics"] = {"cvssMetricV2": []}
    else:
        cve["metrics"]["cvssMetricV31"] = []
    report = report_for(payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None


def test_missing_variant_field_is_insufficient_data(cvss, payload):
    del cvss["availabilityImpact"]
    report = report_for(payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


# ---------- Помилки даних ----------


@pytest.mark.parametrize("bad_value", [None, "MEDIUM", "low", 1, True])
def test_invalid_variant_field_raises(cvss, payload, bad_value):
    cvss["availabilityImpact"] = bad_value
    with pytest.raises(ValueError):
        report_for(payload)


@pytest.mark.parametrize(
    "bad_score",
    ["9.8", True, None, float("nan"), float("inf"), -0.1, 10.1],
)
def test_invalid_base_score_raises(cvss, payload, bad_score):
    cvss["baseScore"] = bad_score
    with pytest.raises(ValueError):
        report_for(payload)


def test_missing_base_score_raises(cvss, payload):
    del cvss["baseScore"]
    with pytest.raises(ValueError):
        report_for(payload)


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        (("metrics",), None),
        (("metrics",), []),
        (("metrics", "cvssMetricV31"), None),
        (("metrics", "cvssMetricV31"), {"type": "Primary"}),
        (("metrics", "cvssMetricV31"), ["not a dict"]),
        (("descriptions",), "text"),
        (("descriptions",), [{"lang": "en"}]),
        (("vulnStatus",), ""),
        (("vulnStatus",), 5),
        (("id",), "CVE-2099-99999"),
    ],
)
def test_invalid_structure_raises(cve, payload, path, bad):
    target = cve
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = bad
    with pytest.raises(ValueError):
        report_for(payload)


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("version", "3.0"),
        ("version", ""),
        ("vectorString", ""),
        ("vectorString", 7),
    ],
)
def test_invalid_optional_cvss_fields_raise(cvss, payload, key, bad):
    cvss[key] = bad
    with pytest.raises(ValueError):
        report_for(payload)


def test_missing_optional_fields_are_null(cve, cvss, payload):
    del cvss["version"], cvss["vectorString"]
    del cve["metrics"]["cvssMetricV31"][0]["source"]
    del cve["descriptions"]
    report = report_for(payload)
    assert report["cvss_version"] is None
    assert report["vector"] is None
    assert report["score_source"] is None
    assert report["description"] is None
    assert report["decision"] == "other"


@pytest.mark.parametrize(
    "bad_payload",
    [
        [],
        {"vulnerabilities": None},
        {"vulnerabilities": [{}]},
        {"vulnerabilities": [{"cve": []}]},
        {
            "vulnerabilities": [
                {"cve": {"id": CVE_ID}},
                {"cve": {"id": CVE_ID}},
            ]
        },
    ],
)
def test_invalid_top_level_raises(bad_payload):
    with pytest.raises(ValueError):
        extract_record(bad_payload, CVE_ID)


# ---------- Опис ----------


def test_first_non_empty_english_description(cve, payload):
    cve["descriptions"] = [
        {"lang": "es", "value": "Descripción"},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "English text"},
    ]
    assert report_for(payload)["description"] == "English text"


def test_no_english_description_is_null(cve, payload):
    cve["descriptions"] = [{"lang": "es", "value": "Descripción"}]
    assert report_for(payload)["description"] is None


# ---------- Вибір оцінки ----------


def test_primary_has_priority_over_earlier_secondary(cve, payload):
    cve["metrics"]["cvssMetricV31"] = [
        metric("secondary@example.org", "Secondary", 9.0, "LOW"),
        metric("nvd@nist.gov", "Primary", 5.0, "LOW"),
    ]
    report = report_for(payload)
    assert report["score_source"] == "nvd@nist.gov"
    assert report["score"] == 5.0
    assert report["decision"] == "other"  # не review від Secondary 9.0


def test_first_metric_when_no_primary(cve, payload):
    cve["metrics"]["cvssMetricV31"] = [
        metric("first@example.org", "Secondary", 7.5, "LOW"),
        metric("second@example.org", "Secondary", 2.0, "HIGH"),
    ]
    report = report_for(payload)
    assert report["score_source"] == "first@example.org"
    assert report["decision"] == "review"


def test_score_and_field_from_same_metric(cve, payload):
    # Висока оцінка Primary, ознака LOW лише в Secondary — не поєднувати.
    cve["metrics"]["cvssMetricV31"] = [
        metric("secondary@example.org", "Secondary", 3.0, "LOW"),
        metric("nvd@nist.gov", "Primary", 9.0, "HIGH"),
    ]
    report = report_for(payload)
    assert report["observed"] == "HIGH"
    assert report["decision"] == "other"


# ---------- Чистота функцій і варіант ----------


def test_payload_is_not_modified(payload):
    before = copy.deepcopy(payload)
    report_for(payload)
    assert payload == before


@pytest.mark.parametrize("bad_variant", [0, 16, True, "14", 14.0, None])
def test_invalid_variant_raises(payload, bad_variant):
    record = extract_record(payload, CVE_ID)
    with pytest.raises(ValueError):
        build_report(record, CVE_ID, bad_variant)


def test_record_of_other_cve_raises(payload):
    record = extract_record(payload, CVE_ID)
    with pytest.raises(ValueError):
        build_report(record, "CVE-2099-10002", VARIANT)
