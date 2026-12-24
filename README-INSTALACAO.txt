YTDownloadManager - Instalacao no Windows

1. Extraia todos os arquivos deste pacote para uma pasta local.
2. Feche uma versao anterior do YTDownloadManager, se estiver aberta.
3. Abra o PowerShell nessa pasta. Se a politica do Windows bloquear scripts,
   execute: Set-ExecutionPolicy -Scope Process Bypass
4. Execute: .\install.ps1

O instalador copia o aplicativo para %LOCALAPPDATA%\Programs\YTDownloadManager,
cria um atalho no menu Iniciar e associa o protocolo ytdlp:// para o usuario atual.
Se ja existir uma associacao ytdlp://, ela sera exportada para a Area de Trabalho
antes de ser substituida. Nenhuma permissao de administrador e necessaria.

Para remover, feche o aplicativo e execute .\uninstall.ps1 nesta pasta do pacote.
O script preserva a associacao se ela tiver sido alterada por outro programa,
pergunta antes de remover os arquivos instalados e mantem historico e configuracoes.

O pacote ja inclui Python, Tkinter, yt-dlp e FFmpeg. Nao e necessario instalar Python.
