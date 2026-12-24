"""Preferências locais do aplicativo."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path


def settings_path() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    folder = base / "YTDownloadManager"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


def load_settings() -> dict:
    defaults = {"destination": str(Path.home() / "Downloads"), "format": "mp4",
                "quality": "1080", "scope": "video", "notifications": True,
                "max_concurrent_downloads": 1, "download_limit_mbps": 0}
    try:
        saved = json.loads(settings_path().read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            defaults.update(saved)
    except (OSError, ValueError, TypeError):
        pass
    if defaults["format"] not in ("mp4", "mp3", "avi", "m4a", "wav", "best"):
        defaults["format"] = "mp4"
    if defaults["quality"] not in ("best", "360", "480", "720", "1080", "1440", "2160"):
        defaults["quality"] = "1080"
    if defaults["scope"] not in ("video", "playlist"):
        defaults["scope"] = "video"
    defaults["destination"] = str(defaults["destination"] or (Path.home() / "Downloads"))
    defaults["notifications"] = bool(defaults["notifications"])
    try:
        defaults["max_concurrent_downloads"] = max(1, min(4, int(defaults["max_concurrent_downloads"])))
    except (ValueError, TypeError):
        defaults["max_concurrent_downloads"] = 1
    try:
        limit = float(defaults["download_limit_mbps"])
        defaults["download_limit_mbps"] = min(1024.0, max(0.0, limit)) if math.isfinite(limit) else 0.0
    except (ValueError, TypeError):
        defaults["download_limit_mbps"] = 0.0
    return defaults


def save_settings(values: dict) -> None:
    path = settings_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
