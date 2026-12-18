from __future__ import annotations

import ipaddress
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "0.0.0.0",
}

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "igshid",
    "mc_cid",
    "mc_eid",
    "si",
}


class UnsafeURLError(ValueError):
    """Raised when a URL fails validation or resolves to a restricted network target."""


def validate_url_syntax(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        raise UnsafeURLError("URL is required.")
    if len(url) > 2048:
        raise UnsafeURLError("URL exceeds maximum length of 2048 characters.")
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise UnsafeURLError("Only http:// and https:// URLs are supported.")
    if not parsed.netloc or not parsed.hostname:
        raise UnsafeURLError("URL must include a valid hostname.")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URLs containing embedded credentials are not allowed.")
    return url


def _is_restricted_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_public_target(url: str) -> str:
    """Validate URL syntax and verify host does not resolve to localhost/private/link-local IPs."""
    url = validate_url_syntax(url)
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise UnsafeURLError(f"Restricted hostname: {hostname}")

    # Direct IP literal check
    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None
    if ip_obj is not None:
        if _is_restricted_ip(hostname):
            raise UnsafeURLError(f"Restricted IP address: {hostname}")
        return url

    # Resolve DNS and check all returned addresses
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        # Allow saving even if DNS fails temporarily or offline; extraction will handle failure gracefully
        return url

    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = sockaddr[0].split("%")[0]
        try:
            if _is_restricted_ip(ip_str):
                raise UnsafeURLError(f"URL resolves to restricted IP address: {ip_str}")
        except ValueError:
            continue

    return url


def assert_safe_redirect_target(url: str) -> str:
    """Strict check during HTTP fetch/redirect: DNS must resolve and must not be private/local."""
    url = validate_url_syntax(url)
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise UnsafeURLError(f"Blocked redirect target: {hostname}")

    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None
    if ip_obj is not None:
        if _is_restricted_ip(hostname):
            raise UnsafeURLError(f"Blocked IP target: {hostname}")
        return url

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"Could not resolve host {hostname}: {exc}") from exc

    if not infos:
        raise UnsafeURLError(f"No DNS records for {hostname}")

    for info in infos:
        ip_str = info[4][0].split("%")[0]
        if _is_restricted_ip(ip_str):
            raise UnsafeURLError(f"Blocked private/local IP {ip_str} for {hostname}")

    return url


def normalize_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if netloc.endswith(":80") and scheme == "http":
        netloc = netloc[:-3]
    elif netloc.endswith(":443") and scheme == "https":
        netloc = netloc[:-4]

    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    filtered_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    filtered_params.sort(key=lambda pair: pair[0])
    query = urlencode(filtered_params)
    return urlunparse((scheme, netloc, path, "", query, ""))
