"""Тести HTTP-клієнта: підміняється requests.get, код клієнта справжній."""

from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client
from labs.lab04.tests.conftest import CVE_ID

EXPECTED_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def fake_response(status: int = 200, payload=None) -> Mock:
    """Двійник requests.Response з потрібним статусом і JSON."""
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload
    return response


def install_get(monkeypatch, response=None, error=None) -> Mock:
    """Підмінити requests.get у модулі клієнта."""
    fake_get = Mock(return_value=response, side_effect=error)
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    return fake_get


# ---------- Заголовки ----------


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key_are_stripped(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-key-123  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-key-123",
    }


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_blank_key_means_no_key(monkeypatch, blank):
    monkeypatch.setenv("NVD_API_KEY", blank)
    assert "apiKey" not in api_client.build_headers()


# ---------- Успішний запит ----------


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = fake_response(200, payload)
    fake_get = install_get(monkeypatch, response)

    assert api_client.fetch_response(CVE_ID) == payload
    fake_get.assert_called_once_with(
        EXPECTED_URL,
        params={"cveId": CVE_ID},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_sends_key_only_in_header(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "fake-key-123")
    fake_get = install_get(monkeypatch, fake_response(200, {}))
    api_client.fetch_response(CVE_ID)
    _, kwargs = fake_get.call_args
    assert kwargs["headers"]["apiKey"] == "fake-key-123"
    assert kwargs["params"] == {"cveId": CVE_ID}  # ключа немає в URL


# ---------- Помилки ----------


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ConnectTimeout("connect timeout"),
        requests.exceptions.ReadTimeout("read timeout"),
        requests.exceptions.ConnectionError("no route"),
    ],
)
def test_network_errors_propagate(monkeypatch, error):
    install_get(monkeypatch, error=error)
    with pytest.raises(type(error)):
        api_client.fetch_response(CVE_ID)


@pytest.mark.parametrize("status", [403, 404, 500, 503])
def test_http_error(monkeypatch, status):
    response = fake_response(status)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"{status} error", response=response
    )
    install_get(monkeypatch, response)
    with pytest.raises(requests.exceptions.HTTPError) as caught:
        api_client.fetch_response(CVE_ID)
    assert caught.value.response.status_code == status
    response.json.assert_not_called()


def test_invalid_json(monkeypatch):
    response = fake_response(200)
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    install_get(monkeypatch, response)
    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(CVE_ID)


@pytest.mark.parametrize("status", [204, 301, 302])
def test_unexpected_status_is_error(monkeypatch, status):
    install_get(monkeypatch, fake_response(status, {}))
    with pytest.raises(api_client.UnexpectedStatusError) as caught:
        api_client.fetch_response(CVE_ID)
    assert caught.value.status_code == status


def test_real_network_is_blocked():
    # Фікстура isolated_environment прибирає Session.request.
    with pytest.raises(AttributeError):
        requests.get(EXPECTED_URL, timeout=1)
