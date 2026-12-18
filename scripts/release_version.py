#!/usr/bin/env python3
"""Release version extraction and validation for Memora.

Single source of truth: Git release tag (e.g. v1.0.1 -> 1.0.1).
Validates strict MAJOR.MINOR.PATCH integers (0..65535) compatible with:
- macOS CFBundleShortVersionString / CFBundleVersion
- Windows / Electron / NSIS / npm version
- Chrome Extension Manifest V3 version
- Backend MEMORA_APP_VERSION
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

_SEMVER_CORE_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_CHROME_MAX_PART = 65535


class VersionError(ValueError):
    """Raised when a release tag or version string is invalid."""


def validate_version(version: str) -> str:
    """Validate a bare MAJOR.MINOR.PATCH version string."""
    cleaned = version.strip()
    match = _SEMVER_CORE_RE.match(cleaned)
    if not match:
        raise VersionError(
            f"Invalid release version '{version}': expected MAJOR.MINOR.PATCH (e.g. 1.0.1)."
        )
    parts = [int(p) for p in match.groups()]
    if any(part > _CHROME_MAX_PART for part in parts):
        raise VersionError(
            f"Invalid release version '{version}': each numeric component must be <= {_CHROME_MAX_PART}."
        )
    return cleaned


def extract_version_from_tag(tag: str, *, require_v_prefix: bool = True) -> str:
    """Extract and validate a release version from a Git tag such as 'v1.0.1'."""
    cleaned = tag.strip()
    if not cleaned:
        raise VersionError("Release tag is empty.")
    if require_v_prefix:
        if not cleaned.startswith("v"):
            raise VersionError(
                f"Invalid release tag '{tag}': expected tag starting with 'v' (e.g. v1.0.1)."
            )
        cleaned = cleaned[1:]
    elif cleaned.startswith("v"):
        cleaned = cleaned[1:]
    return validate_version(cleaned)


def update_manifest_version(manifest_path: Path, version: str) -> None:
    """Update the 'version' field in a Chrome extension manifest.json."""
    validated = validate_version(version)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["version"] = validated
    manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Memora release version helper")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tag", help="Git tag to extract version from (e.g. v1.0.1)")
    group.add_argument(
        "--from-env",
        action="store_true",
        help="Read Git tag from GITHUB_REF_NAME environment variable",
    )
    group.add_argument("--validate", help="Validate a bare version string (e.g. 1.0.1)")
    group.add_argument(
        "--update-manifest",
        type=Path,
        help="Path to manifest.json to update (requires --version)",
    )
    parser.add_argument("--version", help="Version to write when using --update-manifest")

    args = parser.parse_args(argv)
    try:
        if args.tag is not None:
            print(extract_version_from_tag(args.tag))
        elif args.from_env:
            raw_tag = os.environ.get("GITHUB_REF_NAME", "")
            print(extract_version_from_tag(raw_tag))
        elif args.validate is not None:
            print(validate_version(args.validate))
        elif args.update_manifest is not None:
            if not args.version:
                raise VersionError("--version is required with --update-manifest")
            update_manifest_version(args.update_manifest, args.version)
            print(validate_version(args.version))
    except VersionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
