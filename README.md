# DownForge — Gerenciador de Downloads

Aplicativo para organizar downloads em uma fila, acompanhar o progresso, controlar tarefas e consultar o histórico local. A interface atual usa tema escuro, navegação lateral e cartões de download.

## Requisitos

- Windows 10 ou 11.
- Para executar pelo código-fonte: Python 3.10 ou superior, com Tkinter/Tcl-Tk disponível.
- Conexão com a internet para consultar e baixar a URL informada.
- FFmpeg e FFprobe para MP3, M4A, WAV e AVI. Eles não são versionados no Git; disponibilize-os no `PATH` ou em `bin\`.

## Obter o código

```powershell
git clone https://github.com/Carb0n98/Youtube-Download-Local.git
cd Youtube-Download-Local
```

O repositório guarda o código e os scripts. Ambientes virtuais, builds, pacotes ZIP, banco local e executáveis grandes do FFmpeg ficam fora do Git. Instale FFmpeg no Windows e deixe `ffmpeg` e `ffprobe` disponíveis no `PATH`, ou coloque os executáveis localmente em `bin\` antes de gerar um pacote.

## Instalar pelo código-fonte

Abra o PowerShell nesta pasta e execute:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Se o PowerShell bloquear a ativação do ambiente, permita scripts somente nesta janela:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

Para iniciar novamente depois, entre na pasta do projeto, ative `.venv` e execute `python main.py`.

## Instalar o pacote para Windows

Quando houver um pacote ZIP anexado a uma publicação em **Releases**, extraia **todos** os arquivos para uma pasta; não execute o `.exe` de dentro do ZIP. O ZIP de distribuição não é versionado neste repositório.

No PowerShell aberto nessa pasta, execute:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1
```

O instalador copia o aplicativo para `%LOCALAPPDATA%\Programs\YTDownloadManager`, cria um atalho no menu Iniciar e associa o protocolo `ytdlp://` ao programa para o usuário atual. Não exige administrador. Feche o aplicativo antes de instalar uma atualização.

Se já existir uma associação `ytdlp://`, o instalador exporta uma cópia para a Área de Trabalho antes de substituí-la. O nome padrão é `ytdlp-backup.reg`; se esse arquivo já existir, o backup recebe data e hora no nome.

## Primeiro uso

1. Clique em **Novo download**.
2. Cole uma URL HTTP/HTTPS de vídeo ou playlist.
3. Escolha o formato, a qualidade, o escopo e a pasta de destino.
4. Clique em **Adicionar à fila**.
5. Acompanhe o estado, a porcentagem, os bytes, a velocidade e a estimativa de tempo no cartão.

Também é possível adicionar URLs pelo protocolo `ytdlp://`, depois de instalar ou registrar a associação. O aplicativo recebe a solicitação e a envia para a fila aberta.

### Formatos e qualidade

- Formatos: MP4, MP3, AVI, M4A, WAV ou `best` (melhor opção disponível).
- Qualidade de vídeo: melhor disponível, 360p, 480p, 720p, 1080p, 1440p ou 2160p.
- Escopo: vídeo individual ou playlist.
- MP3, M4A, WAV e AVI dependem de FFmpeg. AVI é um contêiner legado e pode não ser compatível com todos os vídeos.

As opções enviadas pelo UserScript são `format`, `quality`, `scope`, `folder`, `custom_folder` e `url`. A pasta personalizada é usada quando `folder=custom`.

## Fila e controles

- Os downloads são processados por até quatro workers. O padrão é um download simultâneo; ajuste em **Configurações**.
- **Pausar** suspende cooperativamente o trabalho nos eventos de progresso do yt-dlp. A pausa pode levar um instante para surtir efeito.
- **Retomar** libera o item pausado.
- **Cancelar** cancela apenas o item selecionado. Arquivos `.part` podem permanecer no destino.
- O limite de velocidade é definido em MB/s por download. `0` significa sem limite. Com vários downloads ativos, a velocidade agregada pode chegar ao limite multiplicado pela quantidade de downloads simultâneos. O novo limite vale para downloads iniciados depois de salvar.

## Histórico e retomada

O histórico fica em `%LOCALAPPDATA%\YTDownloadManager\downloads.db`, fora da pasta de instalação. A tela mostra os 500 registros mais recentes, com título, URL, formato, estado, destino, bytes transferidos e erro.

Ao abrir o aplicativo, itens que estavam pendentes ou ativos são marcados como **Interrompido**. Eles não reiniciam automaticamente. Selecione no histórico um item **Interrompido**, **Cancelado** ou **Erro** e use **Retomar / Reprocessar**. Isso cria uma nova tentativa e mantém o registro anterior; o yt-dlp tenta aproveitar arquivos parciais compatíveis.

**Abrir arquivo** tenta abrir o caminho registrado, caso ainda exista. **Abrir pasta** abre a pasta de destino. A limpeza do histórico remove registros com mais de 90 dias e não apaga os arquivos baixados.

## Configurações

Pasta, formato, qualidade, escopo, notificações, concorrência e limite de velocidade são salvos em `%LOCALAPPDATA%\YTDownloadManager\settings.json`. As notificações informam quando um download termina ou falha. Histórico e configurações permanecem no computador depois de atualizar ou desinstalar o aplicativo.

## Integração com `ytdlp://`

O instalador registra o protocolo automaticamente. Para registrar manualmente um executável já empacotado:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install_protocol.ps1 -ExePath ".\dist\YTDownloadManager\YTDownloadManager.exe"
```

Antes de usar esse script manual, exporte a associação existente se `HKCU\Software\Classes\ytdlp` já estiver configurada. Para removê-la manualmente, execute `uninstall_protocol.ps1`. O script `uninstall.ps1` do pacote remove a associação apenas se ela ainda apontar para esta instalação.

## Desinstalar o pacote

Feche o aplicativo e execute `uninstall.ps1` a partir da pasta extraída do pacote. O script preserva uma associação que tenha sido trocada por outro programa e pergunta antes de remover os arquivos instalados. O histórico e as configurações em `%LOCALAPPDATA%\YTDownloadManager` são mantidos.

## Empacotar uma versão atualizada

Com as dependências instaladas e `bin\ffmpeg.exe` e `bin\ffprobe.exe` disponíveis, gere o pacote:

```powershell
pyinstaller --noconfirm --clean YTDownloadManager.spec
```

O resultado fica em `dist\YTDownloadManager`. Para distribuir, compacte o conteúdo dessa pasta junto com `install.ps1`, `uninstall.ps1` e `README-INSTALACAO.txt`. O pacote inclui Python, Tkinter, yt-dlp e FFmpeg; o computador de destino não precisa ter Python instalado.

O `.gitignore` exclui o conteúdo de `dist\`, `build\`, `.venv\`, `.tcl-runtime\` e os executáveis de FFmpeg. Publique o ZIP como arquivo de uma **GitHub Release**, não como commit do repositório.

## Enviar alterações ao GitHub

Depois de editar e revisar os arquivos:

```powershell
git status
git add .
git commit -m "Descreva a alteração"
git push
```

Revise `git status` antes de `git add .`. O `.gitignore` evita adicionar os artefatos locais listados acima.
