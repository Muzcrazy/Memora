from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    env_dir = os.environ.get("MEMORA_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    if sys.platform == "darwin":
        return (Path.home() / "Library" / "Application Support" / "Memora").resolve()
    if sys.platform == "win32" or os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return (Path(local_app_data) / "Memora").resolve()
        return (Path.home() / "AppData" / "Local" / "Memora").resolve()
    return (Path.home() / ".memora").resolve()


def default_shared_import_dir() -> Path:
    if sys.platform == "win32" or os.name == "nt":
        public_dir = os.environ.get("PUBLIC", str(Path.home()))
        return (Path(public_dir) / "MemoraImports").resolve()
    return Path("/Users/Shared/MemoraImports")


def default_app_version() -> str:
    env_ver = os.environ.get("MEMORA_APP_VERSION", "").strip()
    if env_ver:
        return env_ver
    candidates = []
    if getattr(sys, "frozen", False):
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        candidates.append(bundle_root / "VERSION")
    candidates.append(Path(__file__).resolve().parent.parent / "VERSION")
    for candidate in candidates:
        if candidate.is_file():
            text = candidate.read_text(encoding="utf-8").strip()
            if text:
                return text
    return "1.0.0-dev"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MEMORA_", extra="ignore")

    app_name: str = "Memora"
    app_version: str = default_app_version()
    host: str = "127.0.0.1"
    port: int = 8742
    api_token: str = ""
    data_dir: Path = default_data_dir()
    db_path: Optional[Path] = None

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    ollama_embed_model: str = "nomic-embed-text"
    qdrant_url: Optional[str] = None
    qdrant_collection: str = "memora_vectors"

    fetch_timeout_seconds: float = 12.0
    max_fetch_bytes: int = 2 * 1024 * 1024  # 2 MB
    max_redirects: int = 5
    max_upload_bytes: int = 50 * 1024 * 1024  # 50 MB
    shared_import_dir: Path = default_shared_import_dir()

    def resolved_db_path(self) -> Path:
        if self.db_path is not None:
            return Path(self.db_path).expanduser().resolve()
        return self.data_dir / "memora.db"

    def settings_file_path(self) -> Path:
        return self.data_dir / "settings.json"

    def resolved_qdrant_path(self) -> Path:
        return self.data_dir / "qdrant"

    def resolved_files_dir(self) -> Path:
        return self.data_dir / "files"

    def resolved_thumbnails_dir(self) -> Path:
        return self.data_dir / "thumbnails"

    def resolved_backups_dir(self) -> Path:
        return self.data_dir / "backups"

    def resolved_logs_dir(self) -> Path:
        return self.data_dir / "logs"


settings = Settings()


def ensure_data_dir() -> Path:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings.data_dir


def load_persisted_overrides() -> dict:
    path = settings.settings_file_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_persisted_overrides(updates: dict) -> dict:
    ensure_data_dir()
    current = load_persisted_overrides()
    current.update({k: v for k, v in updates.items() if v is not None})
    settings.settings_file_path().write_text(
        json.dumps(current, indent=2), encoding="utf-8"
    )
    apply_persisted_overrides()
    return current


def apply_persisted_overrides() -> None:
    data = load_persisted_overrides()
    if "ollama_base_url" in data and data["ollama_base_url"]:
        settings.ollama_base_url = str(data["ollama_base_url"]).rstrip("/")
    if "ollama_model" in data and data["ollama_model"]:
        settings.ollama_model = str(data["ollama_model"])
    if "ollama_embed_model" in data and data["ollama_embed_model"]:
        settings.ollama_embed_model = str(data["ollama_embed_model"])
    if "api_token" in data and data["api_token"]:
        settings.api_token = str(data["api_token"])


def ensure_api_token() -> str:
    apply_persisted_overrides()
    if not settings.api_token:
        token = secrets.token_urlsafe(32)
        save_persisted_overrides({"api_token": token})
    return settings.api_token


def rotate_api_token() -> str:
    token = secrets.token_urlsafe(32)
    save_persisted_overrides({"api_token": token})
    return token


apply_persisted_overrides()
