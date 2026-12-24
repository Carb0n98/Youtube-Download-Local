"""Ponto de entrada: recebe ytdlp:// ou abre a interface normalmente."""
import sys
from app import DownloadApp
from ipc import forward_to_running_instance


def main():
    initial_uri = None
    if len(sys.argv) > 1 and sys.argv[1].lower().startswith("ytdlp://"):
        initial_uri = sys.argv[1]
        # Se o gerenciador já estiver aberto, encaminha o pedido para a fila existente.
        if forward_to_running_instance(initial_uri):
            return
    app = DownloadApp(initial_uri=initial_uri)
    app.run()


if __name__ == "__main__":
    main()
