"""Encaminha novas URIs para a instância já aberta do gerenciador.

O servidor escuta somente em 127.0.0.1. Assim, vários cliques em ytdlp://
alimentam a mesma fila em vez de abrir várias janelas independentes.
"""
from __future__ import annotations
import socket
import socketserver
import threading

HOST = "127.0.0.1"
PORT = 47631


def forward_to_running_instance(uri: str) -> bool:
    try:
        with socket.create_connection((HOST, PORT), timeout=0.35) as sock:
            sock.sendall(uri.encode("utf-8") + b"\n")
        return True
    except OSError:
        return False


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw = self.rfile.readline(16_385)
            uri = raw.decode("utf-8", errors="strict").strip()
            if uri.startswith("ytdlp://") and len(uri) <= 16_384:
                self.server.incoming.put(uri)
        except (UnicodeDecodeError, OSError):
            pass


class LocalProtocolServer:
    def __init__(self, incoming_queue):
        self.incoming_queue = incoming_queue
        self.server = None
        self.thread = None

    def start(self):
        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        try:
            self.server = Server((HOST, PORT), _Handler)
        except OSError:
            return False
        self.server.incoming = self.incoming_queue
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return True

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
