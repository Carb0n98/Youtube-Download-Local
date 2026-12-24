$ErrorActionPreference = 'Stop'
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\YTDownloadManager'
$exe = Join-Path $installDir 'YTDownloadManager.exe'
$registryKey = 'HKCU:\Software\Classes\ytdlp'
$shortcut = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\YTDownloadManager.lnk'

if (Get-Process -Name 'YTDownloadManager' -ErrorAction SilentlyContinue) {
    throw 'Feche o YTDownloadManager antes de desinstalar.'
}

if (Test-Path -LiteralPath $registryKey) {
    $commandKey = Join-Path $registryKey 'shell\open\command'
    $registered = if (Test-Path -LiteralPath $commandKey) { (Get-Item $commandKey).GetValue('') } else { '' }
    if ($registered -and $registered.Contains($exe)) {
        Remove-Item -LiteralPath $registryKey -Recurse -Force
        Write-Host 'Associação ytdlp:// removida.'
    } else {
        Write-Host 'A associação ytdlp:// aponta para outro aplicativo; foi preservada.'
    }
}

if (Test-Path -LiteralPath $installDir) {
    $answer = Read-Host "Remover os arquivos do programa em '$installDir'? (s/N)"
    if ($answer -match '^(s|sim)$') {
        Remove-Item -LiteralPath $installDir -Recurse -Force
        Write-Host 'Arquivos do aplicativo removidos.'
    } else {
        Write-Host 'Arquivos do aplicativo preservados.'
    }
}
if (Test-Path -LiteralPath $shortcut) {
    Remove-Item -LiteralPath $shortcut -Force
}
