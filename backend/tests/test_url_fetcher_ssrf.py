"""SSRF security tests for url_fetcher.py."""

import socket
import httpx
import pytest

from backend.app.adapters.evidence.url_fetcher import (
    URLSecurityError,
    fetch_allowlisted_url,
    validate_and_resolve_url,
)


def _public_dns(*_args, **_kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


@pytest.mark.parametrize(
    "bad_url,expected_match",
    [
        ("https://rbi.org.in.attacker.example/press", "exact allowlist"),
        ("https://sub.rbi.org.in/press", "exact allowlist"),
        ("http://rbi.org.in/press", "https://"),
        ("https://user:pass@rbi.org.in/press", "credentials"),
        ("https://127.0.0.1/admin", "IP-literal"),
        ("https://rbi.org.in:8443/press", "port"),
        ("ftp://rbi.org.in/file", "https://"),
        ("   ", "empty"),
    ],
)
def test_ssrf_url_validation_rejects_unsafe_urls(bad_url: str, expected_match: str) -> None:
    with pytest.raises(URLSecurityError, match=expected_match):
        validate_and_resolve_url(bad_url)


def test_ssrf_blocks_private_ip_dns_resolution(monkeypatch) -> None:
    def _private_dns(*_args, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]

    monkeypatch.setattr("backend.app.adapters.evidence.url_fetcher.socket.getaddrinfo", _private_dns)
    with pytest.raises(URLSecurityError, match="non-public destination IP"):
        validate_and_resolve_url("https://rbi.org.in/circular")


def test_ssrf_rejects_3xx_redirects(monkeypatch) -> None:
    monkeypatch.setattr("backend.app.adapters.evidence.url_fetcher.socket.getaddrinfo", _public_dns)
    transport = httpx.MockTransport(
        lambda request: httpx.Response(302, headers={"Location": "http://127.0.0.1/secret"})
    )
    with httpx.Client(transport=transport, follow_redirects=False) as client:
        with pytest.raises(URLSecurityError, match="redirect"):
            fetch_allowlisted_url("https://rbi.org.in/press", client=client)


def test_ssrf_rejects_oversized_response(monkeypatch) -> None:
    monkeypatch.setattr("backend.app.adapters.evidence.url_fetcher.socket.getaddrinfo", _public_dns)
    big_body = b"A" * (600 * 1024)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=big_body))
    with httpx.Client(transport=transport, follow_redirects=False) as client:
        with pytest.raises(URLSecurityError, match="max size limit"):
            fetch_allowlisted_url("https://nseindia.com/report", max_bytes=512 * 1024, client=client)


def test_allowlisted_https_fetch_succeeds(monkeypatch) -> None:
    monkeypatch.setattr("backend.app.adapters.evidence.url_fetcher.socket.getaddrinfo", _public_dns)
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text="RBI Monetary Policy Statement")
    )
    with httpx.Client(transport=transport, follow_redirects=False) as client:
        res = fetch_allowlisted_url("https://rbi.org.in/mpc", client=client)
        assert res.hostname == "rbi.org.in"
        assert res.status_code == 200
        assert "RBI Monetary Policy Statement" in res.body_text
