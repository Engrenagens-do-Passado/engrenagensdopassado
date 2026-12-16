[CmdletBinding()]
param(
    [switch]$N64,
    [int]$Frame=4728,
    [string]$Helworks='C:\dev\helworks',
    [string]$BuildRoot="$PSScriptRoot\builds\harness",
    [string]$Ps1Log="$PSScriptRoot\tests\steps_duckstation.txt",
    [string[]]$Lod=@(),
    [switch]$Interest,
    [switch]$Opening,
    [switch]$Studios,
    [switch]$Video
)
$ErrorActionPreference='Stop'
if($Studios){$Opening=$true;$N64=$true}
$previous=$env:PYTHONPATH
try {
    $deps="$Helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps"
    if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previous"}
    New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
    if($Video -and !($Opening -and $N64)){throw 'Use -Video com -Opening -N64.'}
    if($Opening){
        if($Interest -or $Lod.Count){throw 'Escolha um trecho da campanha por execução.'}
        if($N64){
            & "$PSScriptRoot\n64.ps1" -Opening -Helworks $Helworks -BuildRoot "$BuildRoot\n64"
            & "$PSScriptRoot\n64.ps1" -Opening -Helworks $Helworks -Test -Video:$Video -Studios:$Studios
        } else {
            python -B "$PSScriptRoot\native\campaign_harness.py"
            if($LASTEXITCODE){throw 'Dados da abertura da campanha'}
        }
        return
    }
    $exe=if($Interest){"$BuildRoot\InterestMotion.exe"}else{"$BuildRoot\StepsMotion.exe"}
    g++ -O2 -std=c++17 -Wall -Wextra -Werror "$PSScriptRoot\tools\StepsMotion.cpp" -o $exe
    if($LASTEXITCODE){throw 'Compilação do teste de Steps'}
    if($Interest){
        if($N64 -or $Lod.Count){throw 'Use -Interest separadamente do teste de 840 ticks e dos LODs.'}
        if(!$PSBoundParameters.ContainsKey('Frame')){$Frame=7177}
        $options=@()
        if($PSBoundParameters.ContainsKey('Ps1Log')){$options=@('--ps1-log',$Ps1Log)}
        python -B "$PSScriptRoot\tools\interest_review.py" --runner $exe --frame $Frame --output "$PSScriptRoot\output\harness\interest.json" @options
        if($LASTEXITCODE){throw 'Divergencia na camera de evento'}
        return
    }
    python -B "$PSScriptRoot\tools\steps_review.py" --runner $exe --ps1-log $Ps1Log --frame $Frame --output "$PSScriptRoot\output\harness\steps.json" --lod @Lod
    if($LASTEXITCODE){throw 'Referência de Steps divergente'}
    if($N64){
        & "$PSScriptRoot\n64.ps1" -Helworks $Helworks -BuildRoot "$BuildRoot\n64"
        & "$PSScriptRoot\n64.ps1" -Helworks $Helworks -Test
    }
} finally {
    $env:PYTHONPATH=$previous
}
