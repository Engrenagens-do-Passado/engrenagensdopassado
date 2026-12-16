[CmdletBinding()]
param(
    [switch]$N64,
    [int]$Frame=4728,
    [string]$Helworks='C:\dev\helworks',
    [Alias('WorkRoot')][string]$BuildRoot="$PSScriptRoot\builds\harness",
    [switch]$Hvid,
    [ValidateSet('PS1','N64','Both')][string]$Platform='Both',
    [string]$Ps1Log="$PSScriptRoot\tests\steps_duckstation.txt",
    [string[]]$Lod=@(),
    [switch]$Interest,
    [switch]$Opening,
    [switch]$Studios,
    [switch]$Video
)
$ErrorActionPreference='Stop'
if($Hvid){
    if($Opening -or $Studios -or $Video -or $Interest -or $Lod.Count){throw 'Use -Hvid como etapa separada.'}
    if(!$PSBoundParameters.ContainsKey('BuildRoot')){throw 'Use -Hvid -WorkRoot com a pasta reservada para a sessão.'}
    if($N64){$Platform='N64'}
    python -B "$PSScriptRoot\native\campaign_video.py" --platform $Platform.ToLowerInvariant() --work $BuildRoot --helworks $Helworks
    if($LASTEXITCODE){throw 'Falha ao preparar os vídeos HVID da campanha.'}
    return
}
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
            $hvidRoot=Join-Path $BuildRoot 'hvid\n64'
            if(!(Test-Path -LiteralPath $hvidRoot -PathType Container)){$hvidRoot=$null}
            & "$PSScriptRoot\n64.ps1" -Opening -Helworks $Helworks -Test -Video:$Video -Studios:$Studios -HvidRoot $hvidRoot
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
