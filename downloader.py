"""Motor yt-dlp: fila sequencial, estimativa e progresso real."""
from __future__ import annotations

from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Condition
import shutil
import sys

from yt_dlp import YoutubeDL


def bundled_ffmpeg_location() -> str | None:
    """Localiza FFmpeg ao lado do executável ou no PATH do sistema."""
    if getattr(sys, "frozen", False):
        bases = [Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)),
                 Path(sys.executable).resolve().parent]
    else:
        bases = [Path(__file__).resolve().parent]
    for base in bases:
        bundled = base / "bin"
        if (bundled / "ffmpeg.exe").exists() and (bundled / "ffprobe.exe").exists():
            return str(bundled)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return str(Path(ffmpeg).resolve().parent)
    return None


def _best_estimate(info: dict) -> int | None:
    """Retorna uma estimativa de bytes para um vídeo ou playlist."""
    if not info:
        return None
    entries = info.get("entries")
    if entries is not None:
        total = 0
        found = False
        for entry in entries:
            if not entry:
                continue
            size = _best_estimate(entry)
            if size:
                total += size
                found = True
        return total if found else None

    formats = info.get("formats") or []
    video_sizes = []
    audio_sizes = []
    all_sizes = []
    for fmt in formats:
        size = fmt.get("filesize") or fmt.get("filesize_approx")
        if not size:
            continue
        size = int(size)
        all_sizes.append(size)
        if fmt.get("vcodec") not in (None, "none") and fmt.get("acodec") == "none":
            video_sizes.append(size)
        elif fmt.get("acodec") not in (None, "none") and fmt.get("vcodec") == "none":
            audio_sizes.append(size)
    # Quando vídeo e áudio são streams separados, soma as melhores estimativas.
    if video_sizes and audio_sizes:
        return max(video_sizes) + max(audio_sizes)
    if all_sizes:
        return max(all_sizes)
    return info.get("filesize") or info.get("filesize_approx")


class DownloadCancelled(Exception):
    """Cancelamento solicitado pelo usuário via interface."""


class DownloadEngine:
    MAX_WORKERS = 4

    def __init__(self, event_queue: Queue, max_concurrent: int = 1, rate_limit_mbps: float = 0):
        self.events = event_queue
        self.tasks: Queue = Queue()
        self._condition = Condition()
        self._active = 0
        self._max_concurrent = max(1, min(self.MAX_WORKERS, int(max_concurrent)))
        self._rate_limit_mbps = max(0.0, float(rate_limit_mbps))
        self.workers = [Thread(target=self._run, daemon=True, name=f"yt-dlp-worker-{i + 1}")
                        for i in range(self.MAX_WORKERS)]
        for worker in self.workers:
            worker.start()

    def set_configuration(self, max_concurrent: int, rate_limit_mbps: float):
        with self._condition:
            self._max_concurrent = max(1, min(self.MAX_WORKERS, int(max_concurrent)))
            self._rate_limit_mbps = max(0.0, float(rate_limit_mbps))
            self._condition.notify_all()

    def add(self, task):
        self.tasks.put(task)
        self.events.put({"id": task.id, "type": "status", "status": "Pendente"})

    def pause(self, task):
        if not task.cancel_event.is_set():
            task.pause_event.clear()
            self._emit(task, "status", status="Pausado")

    def resume(self, task):
        if not task.cancel_event.is_set():
            task.pause_event.set()
            self._emit(task, "status", status="Baixando")

    def cancel(self, task):
        task.cancel_event.set()
        task.pause_event.set()  # libera eventual espera de pausa
        self._emit(task, "status", status="Cancelando")

    def _emit(self, task, event_type: str, **data):
        self.events.put({"id": task.id, "type": event_type, **data})

    def _run(self):
        while True:
            task = self.tasks.get()
            try:
                with self._condition:
                    self._condition.wait_for(lambda: self._active < self._max_concurrent)
                    self._active += 1
                try:
                    self._download(task)
                finally:
                    with self._condition:
                        self._active -= 1
                        self._condition.notify_all()
            finally:
                self.tasks.task_done()

    def _download(self, task):
        if task.cancel_event.is_set():
            self._emit(task, "cancelled", status="Cancelado")
            return
        self._emit(task, "status", status="Obtendo informações")
        try:
            task.destination.mkdir(parents=True, exist_ok=True)
            ffmpeg_location = bundled_ffmpeg_location()

            # Primeiro consulta metadados para estimar o tamanho, sem baixar.
            estimate_options = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "noplaylist": task.scope != "playlist",
                "ignoreerrors": False,
            }
            with YoutubeDL(estimate_options) as ydl:
                info = ydl.extract_info(task.url, download=False)
                title = info.get("title") or info.get("playlist_title") or "Download"
                estimated = _best_estimate(info)
            task.title = title
            self._emit(task, "metadata", title=title, estimated=estimated)

            with self._condition:
                rate_limit_mbps = self._rate_limit_mbps
            options = self._build_options(task, ffmpeg_location, rate_limit_mbps)

            def progress_hook(data):
                # O hook é chamado pelo yt-dlp durante o download. A espera ocorre
                # somente na thread de trabalho, nunca na thread Tkinter.
                while not task.pause_event.wait(0.2):
                    if task.cancel_event.is_set():
                        raise DownloadCancelled("Download cancelado pelo usuário.")
                if task.cancel_event.is_set():
                    raise DownloadCancelled("Download cancelado pelo usuário.")
                state = data.get("status")
                if state == "downloading":
                    downloaded = data.get("downloaded_bytes", 0) or 0
                    total = data.get("total_bytes") or data.get("total_bytes_estimate") or estimated
                    percent = (downloaded / total * 100) if total else 0
                    self._emit(
                        task, "progress", status="Baixando", downloaded=downloaded,
                        total=total, percent=max(0, min(100, percent)),
                        speed=data.get("speed"), eta=data.get("eta"),
                        filename=data.get("filename", "")
                    )
                elif state == "finished":
                    self._emit(task, "progress", status="Processando arquivo", percent=99,
                               downloaded=data.get("downloaded_bytes", 0), total=estimated)

            options["progress_hooks"] = [progress_hook]
            with YoutubeDL(options) as ydl:
                ydl.download([task.url])

            if task.cancel_event.is_set():
                self._emit(task, "cancelled", status="Cancelado")
                return

            self._emit(task, "completed", status="Concluído", percent=100,
                       title=title, estimated=estimated)
        except DownloadCancelled:
            self._emit(task, "cancelled", status="Cancelado")
        except Exception as exc:
            if task.cancel_event.is_set():
                self._emit(task, "cancelled", status="Cancelado")
            else:
                self._emit(task, "error", status="Erro", error=str(exc))

    @staticmethod
    def _build_options(task, ffmpeg_location, rate_limit_mbps=0):
        fmt = task.format
        quality = task.quality
        height = "" if quality == "best" else f"[height<={quality}]"

        options = {
            "outtmpl": str(task.destination / "%(title).180B [%(id)s].%(ext)s"),
            "noplaylist": task.scope != "playlist",
            "quiet": True,
            "no_warnings": True,
            "windowsfilenames": True,
            "continuedl": True,
            "retries": 5,
            "fragment_retries": 5,
        }
        if ffmpeg_location:
            options["ffmpeg_location"] = ffmpeg_location
        if rate_limit_mbps > 0:
            options["ratelimit"] = int(rate_limit_mbps * 1024 * 1024)

        if fmt == "mp3":
            options.update({"format": "bestaudio/best", "postprocessors": [{
                "key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                "preferredquality": "0"
            }]})
        elif fmt == "m4a":
            options.update({"format": "bestaudio/best", "postprocessors": [{
                "key": "FFmpegExtractAudio", "preferredcodec": "m4a"
            }]})
        elif fmt == "wav":
            options.update({"format": "bestaudio/best", "postprocessors": [{
                "key": "FFmpegExtractAudio", "preferredcodec": "wav"
            }]})
        elif fmt == "avi":
            selector = "bv*+ba/b" if quality == "best" else f"bv*[height<={quality}]+ba/b[height<={quality}]"
            options.update({
                "format": selector,
                "recodevideo": "avi",
                "merge_output_format": "avi",
            })
        elif fmt == "mp4":
            if quality == "best":
                selector = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
            else:
                selector = (
                    f"bv*[height<={quality}][ext=mp4]+ba[ext=m4a]/"
                    f"b[height<={quality}][ext=mp4]/"
                    f"bv*[height<={quality}]+ba/b[height<={quality}]"
                )
            options.update({"format": selector, "merge_output_format": "mp4"})
        else:  # best
            selector = "bv*+ba/b" if quality == "best" else f"bv*[height<={quality}]+ba/b[height<={quality}]"
            options.update({
                "format": selector,
                "merge_output_format": "mp4",
            })
        return options
