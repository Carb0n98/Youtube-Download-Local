param(
    [string]$PackagePath = $PSScriptRoot
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $PackagePath).Path
$sourceExe = Join-Path $source 'YTDownloadManager.exe'
if (-not (Test-Path -LiteralPath $sourceExe -PathType Leaf)) {
    throw "YTDownloadManager.exe não foi encontrado em: $source"
}

if (Get-Process -Name 'YTDownloadManager' -ErrorAction SilentlyContinue) {
    throw 'Feche o YTDownloadManager antes de instalar ou atualizar.'
}

$installDir = Join-Path $env:LOCALAPPDATA 'Programs\YTDownloadManager'
New-Item -ItemType Directory -Path $installDir -Force | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $installDir -Recurse -Force
$installedExe = Join-Path $installDir 'YTDownloadManager.exe'

$registryKey = 'HKCU:\Software\Classes\ytdlp'
if (Test-Path -LiteralPath $registryKey) {
    $desktop = [Environment]::GetFolderPath('Desktop')
    $backup = Join-Path $desktop 'ytdlp-backup.reg'
    if (Test-Path -LiteralPath $backup) {
        $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
        $backup = Join-Path $desktop "ytdlp-backup-$stamp.reg"
    }
    & reg.exe export 'HKCU\Software\Classes\ytdlp' $backup /y | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao exportar o registro atual; associação não alterada.' }
    Write-Host "Backup do protocolo salvo em: $backup"
}

New-Item -Path $registryKey -Force | Out-Null
Set-Item -Path $registryKey -Value 'URL:YouTube Downloader Local Protocol'
New-ItemProperty -Path $registryKey -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
$commandKey = Join-Path $registryKey 'shell\open\command'
New-Item -Path $commandKey -Force | Out-Null
Set-Item -Path $commandKey -Value ('"' + $installedExe + '" "%1"')

$programs = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
New-Item -ItemType Directory -Path $programs -Force | Out-Null
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $programs 'YTDownloadManager.lnk'))
$shortcut.TargetPath = $installedExe
$shortcut.WorkingDirectory = $installDir
$shortcut.Save()

Write-Host "Instalado em: $installDir"
Write-Host 'O protocolo ytdlp:// foi associado ao aplicativo para este usuário.'
