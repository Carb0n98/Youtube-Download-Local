"""Validação da URI personalizada recebida do Windows."""
from models import DownloadTask


def task_from_uri(uri: str) -> DownloadTask:
    if len(uri) > 16_384:
        raise ValueError("A URI recebida é maior que o limite permitido.")
    return DownloadTask.from_protocol(uri)
