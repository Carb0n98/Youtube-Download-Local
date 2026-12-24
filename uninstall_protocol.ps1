$key = 'HKCU:\Software\Classes\ytdlp'
if (Test-Path $key) {
    Remove-Item -Path $key -Recurse -Force
    Write-Host 'Protocolo ytdlp:// removido do usuário atual.'
} else {
    Write-Host 'O protocolo ytdlp:// não estava registrado.'
}
