from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path

import uvicorn

from app.config import settings
from app.main import app


def main() -> None:
    multiprocessing.freeze_support()
    host = os.environ.get("MEMORA_HOST", settings.host)
    port = int(os.environ.get("MEMORA_PORT", str(settings.port)))
    if getattr(sys, "frozen", False):
        # Ensure bundled frontend/dist is resolved cleanly
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        os.environ.setdefault("MEMORA_FRONTEND_DIST", str(bundle_root / "frontend" / "dist"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
