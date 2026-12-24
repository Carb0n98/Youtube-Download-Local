param(
    [Parameter(Mandatory=$true)]
    [string]$ExePath
)

$resolved = (Resolve-Path $ExePath).Path
$key = 'HKCU:\Software\Classes\ytdlp'
New-Item -Path $key -Force | Out-Null
Set-Item -Path $key -Value 'URL:YouTube Downloader Local Protocol'
New-ItemProperty -Path $key -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
New-Item -Path "$key\shell\open\command" -Force | Out-Null
$command = '"' + $resolved + '" "%1"'
Set-Item -Path "$key\shell\open\command" -Value $command
Write-Host "Protocolo ytdlp:// registrado para: $resolved"
