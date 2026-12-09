"""SSRF-safe URL validator and fetcher (exact-host HTTPS allowlist only)."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit
import httpx
from pydantic import BaseModel, Field


ALLOWED_URL_HOSTS = frozenset({"rbi.org.in", "nseindia.com"})
DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_RESPONSE_BYTES = 512 * 1024  # 512 KB


class URLSecurityError(ValueError):
    """Raised when a URL violates SSRF, allowlist, redirect, or size rules."""


class URLFetchResult(BaseModel):
    """Result of an allowlisted HTTPS fetch."""

    url: str
    hostname: str
    status_code: int
    content_type: str | None = None
    body_text: str = ""
    byte_length: int = 0
    resolved_ips: list[str] = Field(default_factory=list)


def _is_ip_literal(host: str) -> bool:
    cleaned = host.strip("[]")
    try:
        ipaddress.ip_address(cleaned)
        return True
    except ValueError:
        return False


def _validate_public_ip(ip_str: str) -> None:
    ip_obj = ipaddress.ip_address(ip_str)
    if (
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        raise URLSecurityError(
            f"Blocked non-public destination IP '{ip_str}'."
        )


def validate_and_resolve_url(
    url: str,
    *,
    allowed_hosts: frozenset[str] = ALLOWED_URL_HOSTS,
) -> tuple[str, str, list[str]]:
    """Validate URL syntax, exact allowlist, port, no credentials/IPs, and public DNS."""
    cleaned = url.strip()
    if not cleaned:
        raise URLSecurityError("URL is empty.")

    try:
        parsed = urlsplit(cleaned)
    except Exception as exc:
        raise URLSecurityError(f"Malformed URL: {exc}") from exc

    if parsed.scheme.lower() != "https":
        raise URLSecurityError("Only https:// URLs are permitted.")

    if parsed.username is not None or parsed.password is not None:
        raise URLSecurityError("URL credentials/userinfo are not permitted.")

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise URLSecurityError("URL is missing a valid hostname.")

    if _is_ip_literal(hostname):
        raise URLSecurityError("IP-literal hosts are not permitted.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise URLSecurityError(f"Malformed URL port: {exc}") from exc

    if port is not None and port != 443:
        raise URLSecurityError(f"Non-standard port '{port}' is not permitted (only 443).")

    if hostname not in allowed_hosts:
        raise URLSecurityError(
            f"Host '{hostname}' is not in exact allowlist {sorted(allowed_hosts)}."
        )

    try:
        addr_infos = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise URLSecurityError(f"DNS resolution failed for '{hostname}': {exc}") from exc

    resolved_ips: list[str] = []
    for info in addr_infos:
        ip_str = str(info[4][0])
        _validate_public_ip(ip_str)
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)

    if not resolved_ips:
        raise URLSecurityError(f"No public IP addresses resolved for '{hostname}'.")

    return cleaned, hostname, resolved_ips


def fetch_allowlisted_url(
    url: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_bytes: int = MAX_RESPONSE_BYTES,
    client: httpx.Client | None = None,
) -> URLFetchResult:
    """Fetch an allowlisted HTTPS URL with redirects disabled and strict size/time bounds."""
    cleaned_url, hostname, resolved_ips = validate_and_resolve_url(url)

    owns_client = client is None
    http_client = client or httpx.Client(
        follow_redirects=False,
        timeout=httpx.Timeout(timeout_seconds),
    )

    try:
        with http_client.stream("GET", cleaned_url) as resp:
            if 300 <= resp.status_code < 400:
                raise URLSecurityError(
                    f"HTTP redirect ({resp.status_code}) rejected; redirects are disabled."
                )

            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise URLSecurityError(
                        f"Response body exceeded max size limit ({max_bytes} bytes)."
                    )
                chunks.append(chunk)

            raw_bytes = b"".join(chunks)
            body_text = raw_bytes.decode(resp.encoding or "utf-8", errors="replace")
            return URLFetchResult(
                url=cleaned_url,
                hostname=hostname,
                status_code=resp.status_code,
                content_type=resp.headers.get("content-type"),
                body_text=body_text,
                byte_length=total,
                resolved_ips=resolved_ips,
            )
    except URLSecurityError:
        raise
    except httpx.HTTPError as exc:
        raise URLSecurityError(f"HTTPS fetch failed for '{hostname}': {exc}") from exc
    finally:
        if owns_client:
            http_client.close()
