param([string]$GameRoot = $env:GEARS_HOME, [switch]$BuildOnly)
$ErrorActionPreference = 'Stop'
if (!$GameRoot) { $GameRoot = 'C:\Program Files (x86)\Microsoft Games\Gears of War' }
$game = (Get-Item -LiteralPath (Join-Path $GameRoot 'Binaries\wargame-g4wlive.exe')).FullName
$bin = 'C:\dev\helworks\builds\helengine-ps1\engrenagens\input'
$exe = Join-Path $bin 'WalkRecorder.exe'
$folder = Join-Path $PSScriptRoot 'footage\inputs'
if (Get-Process -Name WalkRecorder -ErrorAction SilentlyContinue) {
    Write-Host 'O gravador ja esta aberto. Use F8 no Gears.'
    return
}
New-Item -ItemType Directory -Force -Path $bin,$folder | Out-Null
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ "/out:$exe" "$PSScriptRoot\tools\WalkRecorder.cs"
if ($LASTEXITCODE) { throw 'Falha ao compilar o gravador.' }
if (!$BuildOnly) {
    $app = Start-Process -FilePath $exe -ArgumentList ('"{0}" "{1}"' -f $game,$folder) -PassThru -WindowStyle Normal
    $null = $app.WaitForInputIdle(5000)
    $app.Refresh()
    $app | Select-Object Id,MainWindowTitle,Responding
}
