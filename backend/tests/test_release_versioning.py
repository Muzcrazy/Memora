from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import Settings, default_app_version

REPO_ROOT = Path(__file__).resolve().parents[2]
RELEASE_VERSION_SCRIPT = REPO_ROOT / "scripts" / "release_version.py"


def _load_release_version_module():
    spec = importlib.util.spec_from_file_location("release_version", RELEASE_VERSION_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["release_version"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_extract_version_from_valid_tags():
    rv = _load_release_version_module()
    assert rv.extract_version_from_tag("v1.0.1") == "1.0.1"
    assert rv.extract_version_from_tag("v1.0.2") == "1.0.2"
    assert rv.extract_version_from_tag("  v2.10.300  ") == "2.10.300"


@pytest.mark.parametrize(
    "bad_tag",
    [
        "",
        "   ",
        "1.0.1",
        "main",
        "v1.0",
        "v1.0.1.2",
        "v1.0.1-beta",
        "v01.0.1",
        "v1.0.65536",
        "refs/tags/v1.0.1",
    ],
)
def test_extract_version_rejects_invalid_tags(bad_tag: str):
    rv = _load_release_version_module()
    with pytest.raises(rv.VersionError):
        rv.extract_version_from_tag(bad_tag)


def test_cli_from_env_and_invalid_exit_code():
    ok = subprocess.run(
        [sys.executable, str(RELEASE_VERSION_SCRIPT), "--from-env"],
        env={"GITHUB_REF_NAME": "v1.0.2"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0
    assert ok.stdout.strip() == "1.0.2"

    bad = subprocess.run(
        [sys.executable, str(RELEASE_VERSION_SCRIPT), "--tag", "main"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode == 1
    assert "ERROR:" in bad.stderr


def test_update_manifest_version_preserves_fields(tmp_path: Path):
    rv = _load_release_version_module()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"manifest_version": 3, "name": "Memora", "version": "1.0.0"}),
        encoding="utf-8",
    )
    rv.update_manifest_version(manifest, "1.0.2")
    updated = json.loads(manifest.read_text(encoding="utf-8"))
    assert updated["version"] == "1.0.2"
    assert updated["manifest_version"] == 3
    assert updated["name"] == "Memora"


def test_backend_version_from_env_and_health_endpoint(client, monkeypatch):
    monkeypatch.setenv("MEMORA_APP_VERSION", "1.0.2")
    assert default_app_version() == "1.0.2"
    cfg = Settings()
    assert cfg.app_version == "1.0.2"

    from app import main as app_main
    from app.routers import settings as settings_router

    monkeypatch.setattr(app_main.settings, "app_version", "1.0.2")
    monkeypatch.setattr(settings_router.settings, "app_version", "1.0.2")

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["version"] == "1.0.2"


def _assert_macos_script_validates_version(build_script: Path) -> None:
    content = build_script.read_text(encoding="utf-8")
    assert 'if [[ -z "${MEMORA_VERSION:-}" ]]' in content
    assert "MEMORA_VERSION environment variable is required" in content
    assert "release_version.py" in content
    assert "--validate" in content
    assert "<string>${MEMORA_VERSION}</string>" in content
    assert "Memora-${MEMORA_VERSION}-macOS.dmg" in content


def test_macos_build_script_requires_valid_memora_version():
    build_script = REPO_ROOT / "scripts" / "build-macos-app.sh"
    _assert_macos_script_validates_version(build_script)

    if sys.platform == "win32":
        # macOS packaging shell script is not executed on Windows runners.
        return

    missing = subprocess.run(
        ["bash", str(build_script)],
        env={"PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert missing.returncode != 0
    assert "MEMORA_VERSION" in missing.stderr

    invalid = subprocess.run(
        ["bash", str(build_script)],
        env={"PATH": "/usr/bin:/bin", "MEMORA_VERSION": "v1.0.1-bad"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert invalid.returncode != 0
    assert "ERROR:" in invalid.stderr
