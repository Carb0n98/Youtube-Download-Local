"""Modelos e validação dos pedidos de download."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
from threading import Event
import os

FORMATS = {"mp4", "mp3", "avi", "m4a", "wav", "best"}
QUALITIES = {"best", "360", "480", "720", "1080", "1440", "2160"}
SCOPES = {"video", "playlist"}


def default_destination(folder: str, custom_folder: str = "") -> Path:
    """Resolve os destinos conhecidos ou um caminho personalizado."""
    if folder == "custom":
        if not custom_folder.strip():
            raise ValueError("Informe o caminho da pasta personalizada.")
        path = Path(os.path.expandvars(os.path.expanduser(custom_folder.strip())))
    else:
        home = Path.home()
        mapping = {
            "downloads": home / "Downloads",
            "videos": home / "Videos",
            "music": home / "Music",
        }
        path = mapping.get(folder, home / "Downloads")
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


@dataclass
class DownloadTask:
    url: str
    format: str = "mp4"
    quality: str = "1080"
    scope: str = "video"
    destination: Path = field(default_factory=lambda: Path.home() / "Downloads")
    id: str = field(default_factory=lambda: uuid4().hex[:10])
    status: str = "Pendente"
    title: str = "Obtendo título..."
    error: str = ""
    pause_event: Event = field(default_factory=Event, repr=False, compare=False)
    cancel_event: Event = field(default_factory=Event, repr=False, compare=False)

    def __post_init__(self):
        # Event set = execução liberada; clear = pausado.
        self.pause_event.set()

    @classmethod
    def from_protocol(cls, uri: str) -> "DownloadTask":
        """Converte ytdlp://download?... em um DownloadTask."""
        parsed = urlsplit(uri)
        if parsed.scheme.lower() != "ytdlp" or parsed.netloc.lower() != "download":
            raise ValueError("Protocolo inválido. Esperado ytdlp://download?... .")

        query = parse_qs(parsed.query, keep_blank_values=True)

        def value(key: str, default: str) -> str:
            return query.get(key, [default])[0].strip()

        url = value("url", "")
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError("A URL recebida não é uma URL HTTP/HTTPS válida.")

        fmt = value("format", "mp4").lower()
        quality = value("quality", "best").lower()
        scope = value("scope", "video").lower()
        folder = value("folder", "downloads").lower()
        custom = value("custom_folder", "")

        if fmt not in FORMATS:
            raise ValueError(f"Formato não suportado: {fmt}")
        if quality not in QUALITIES:
            raise ValueError(f"Qualidade não suportada: {quality}")
        if scope not in SCOPES:
            raise ValueError(f"Tipo de download não suportado: {scope}")

        destination = default_destination(folder, custom)
        return cls(url=url, format=fmt, quality=quality, scope=scope,
                   destination=destination)

    @classmethod
    def direct(cls, url: str, fmt: str, quality: str, scope: str,
               destination: str) -> "DownloadTask":
        parts = urlsplit(url.strip())
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError("Informe uma URL HTTP/HTTPS válida.")
        fmt, quality, scope = fmt.lower(), quality.lower(), scope.lower()
        if fmt not in FORMATS or quality not in QUALITIES or scope not in SCOPES:
            raise ValueError("Formato, qualidade ou tipo de download inválido.")
        destination = destination.strip()
        if not destination:
            raise ValueError("Escolha uma pasta de destino.")
        path = Path(os.path.expandvars(os.path.expanduser(destination)))
        path.mkdir(parents=True, exist_ok=True)
        return cls(url=url.strip(), format=fmt, quality=quality, scope=scope,
                   destination=path.resolve())
