from __future__ import annotations

import pytest

from app.security import UnsafeURLError, normalize_url, validate_public_target


def test_blocks_localhost_and_private_ips():
    for bad in [
        "http://localhost:8080/admin",
        "http://127.0.0.1:11434/api/tags",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.1/internal",
        "http://192.168.1.1/",
        "http://[::1]/",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pass@example.com/",
    ]:
        with pytest.raises(UnsafeURLError):
            validate_public_target(bad)


def test_allows_public_urls_and_normalizes():
    url = "https://GitHub.com/fastapi/fastapi/?utm_source=twitter&ref=abc"
    validated = validate_public_target(url)
    assert validated == url
    norm = normalize_url(url)
    assert norm == "https://github.com/fastapi/fastapi?ref=abc"
