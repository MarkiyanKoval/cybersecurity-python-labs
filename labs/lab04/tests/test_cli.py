"""Інтеграційні тести CLI: файл -> аналіз -> JSON у stdout."""

import json
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import main as cli
from labs.lab04.tests.conftest import CVE_ID, SAMPLE_PATH


@pytest.fixture
def no_network(monkeypatch) -> Mock:
    """Будь-яке звернення до клієнта в локальному режимі — помилка тесту."""
    guard = Mock(side_effect=AssertionError("мережевий запит не очікувався"))
    monkeypatch.setattr(cli.api_client, "fetch_response", guard)
    return guard


def run(capsys, *argv: str) -> tuple[int, str, str]:
    """Запустити main і повернути (код, stdout, stderr)."""
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def write_json(tmp_path, data) -> str:
    """Записати JSON у тимчасовий файл і повернути шлях."""
    path = tmp_path / "response.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


# ---------- Локальний режим ----------


def test_local_run_prints_single_json_report(capsys, no_network):
    code, out, err = run(capsys, "--cve", CVE_ID, "--input", str(SAMPLE_PATH))
    assert code == 0
    assert err == ""
    report = json.loads(out)  # stdout — рівно один JSON-об'єкт
    assert report["variant"] == 14
    assert report["decision"] == "other"
    assert report["observed"] == "HIGH"
    no_network.assert_not_called()


def test_local_not_found_is_success(capsys, tmp_path, no_network):
    path = write_json(tmp_path, {"vulnerabilities": []})
    code, out, _ = run(capsys, "--cve", CVE_ID, "--input", path)
    assert code == 0
    assert json.loads(out)["decision"] == "not_found"


def test_local_review_after_changing_impact(capsys, tmp_path, payload):
    cvss = payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]
    cvss["cvssData"]["availabilityImpact"] = "LOW"
    code, out, _ = run(
        capsys, "--cve", CVE_ID, "--input", write_json(tmp_path, payload)
    )
    assert code == 0
    assert json.loads(out)["decision"] == "review"


def test_missing_file(capsys, tmp_path, no_network):
    missing = str(tmp_path / "absent.json")
    code, out, err = run(capsys, "--cve", CVE_ID, "--input", missing)
    assert code == 1
    assert out == ""
    assert "файл не знайдено" in err
    assert "Traceback" not in err


def test_invalid_json_file(capsys, tmp_path, no_network):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    code, out, err = run(capsys, "--cve", CVE_ID, "--input", str(path))
    assert code == 1
    assert out == ""
    assert "некоректний JSON" in err


def test_structure_error_is_code_1(capsys, tmp_path, payload):
    payload["vulnerabilities"][0]["cve"]["id"] = "CVE-2099-99999"
    code, out, err = run(
        capsys, "--cve", CVE_ID, "--input", write_json(tmp_path, payload)
    )
    assert code == 1
    assert out == ""
    assert "некоректна структура" in err


# ---------- Аргументи та варіант ----------


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--cve", "cve-2021-44228"],
        ["--cve", "CVE-21-44228"],
        ["--cve", "CVE-2021-123"],
        ["--cve", "CVE-2021-44228 "],
    ],
)
def test_bad_arguments_exit_2(capsys, argv):
    with pytest.raises(SystemExit) as caught:
        cli.main(argv)
    assert caught.value.code == 2
    assert capsys.readouterr().err


@pytest.mark.parametrize("bad_variant", [0, 16, True, "14"])
def test_bad_variant_returns_2(capsys, monkeypatch, no_network, bad_variant):
    monkeypatch.setattr(cli, "VARIANT_NUMBER", bad_variant)
    code, out, err = run(capsys, "--cve", CVE_ID, "--input", str(SAMPLE_PATH))
    assert code == 2
    assert out == ""
    assert "VARIANT_NUMBER" in err


# ---------- Мережевий режим (клієнт підмінено) ----------


def test_network_mode_calls_client(capsys, monkeypatch, payload):
    fetch = Mock(return_value=payload)
    monkeypatch.setattr(cli.api_client, "fetch_response", fetch)
    code, out, _ = run(capsys, "--cve", CVE_ID)
    assert code == 0
    fetch.assert_called_once_with(CVE_ID)
    assert json.loads(out)["decision"] == "other"


def http_error(status: int) -> requests.exceptions.HTTPError:
    """HTTPError з відповіддю, що має заданий статус."""
    response = Mock(spec=requests.Response)
    response.status_code = status
    return requests.exceptions.HTTPError("error", response=response)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (requests.exceptions.ReadTimeout("t"), "час очікування"),
        (requests.exceptions.ConnectionError("c"), "з'єднатися"),
        (http_error(404), "HTTP-помилку 404"),
        (http_error(503), "HTTP-помилку 503"),
        (requests.exceptions.JSONDecodeError("bad", "{", 1), "JSON"),
    ],
)
def test_network_errors_return_1(capsys, monkeypatch, error, message):
    monkeypatch.setenv("NVD_API_KEY", "fake-secret-key")
    monkeypatch.setattr(
        cli.api_client, "fetch_response", Mock(side_effect=error)
    )
    code, out, err = run(capsys, "--cve", CVE_ID)
    assert code == 1
    assert out == ""
    assert message in err
    assert "fake-secret-key" not in err  # ключ не потрапляє у вивід
    assert "Traceback" not in err
