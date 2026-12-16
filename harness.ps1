[CmdletBinding()]
param(
    [switch]$N64,
    [int]$Frame=4728,
    [string]$Helworks='C:\dev\helworks',
    [Alias('WorkRoot')][string]$BuildRoot="$PSScriptRoot\builds\harness",
    [switch]$FullReplay,
    [ValidateSet('All','Host','PS1','N64','Dreamcast','GameCube')][string]$Console='All',
    [switch]$Hvid,
    [ValidateSet('PS1','N64','Dreamcast','Both')][string]$Platform='Both',
    [string]$Ps1Log="$PSScriptRoot\tests\steps_duckstation.txt",
    [string[]]$Lod=@(),
    [switch]$Campaign,
    [switch]$Interest,
    [switch]$Opening,
    [switch]$Studios,
    [switch]$Video
)
$ErrorActionPreference='Stop'
if($FullReplay){
    if($Hvid -or $Opening -or $Studios -or $Campaign -or $Video -or $Interest -or $Lod.Count){
        throw 'Use -FullReplay como etapa independente.'
    }
    if(!$PSBoundParameters.ContainsKey('BuildRoot')){throw 'Use -FullReplay -WorkRoot com a reserva do Sweet Storage.'}
    if($N64){$Console='N64'}
    $options=@{}
    if($PSBoundParameters.ContainsKey('Ps1Log')){$options.Ps1Log=$Ps1Log}
    & "$PSScriptRoot/replay.ps1" -Console $Console -Helworks $Helworks -WorkRoot $BuildRoot @options
    return
}
if($Hvid){
    if($Opening -or $Studios -or $Video -or $Campaign -or $Interest -or $Lod.Count){throw 'Use -Hvid como etapa separada.'}
    if(!$PSBoundParameters.ContainsKey('BuildRoot')){throw 'Use -Hvid -WorkRoot com a pasta reservada para a sessão.'}
    if($N64){$Platform='N64'}
    python -B "$PSScriptRoot\native\campaign_video.py" --platform $Platform.ToLowerInvariant() --work $BuildRoot --helworks $Helworks
    if($LASTEXITCODE){throw 'Falha ao preparar os vídeos HVID da campanha.'}
    return
}
if($Studios){$Opening=$true;$N64=$true}
if($Campaign -and $N64){$Opening=$true}
$previous=$env:PYTHONPATH
try {
    $deps="$Helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps"
    if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previous"}
    if(($Campaign -and !$N64) -or ($Interest -and $PSBoundParameters.ContainsKey('Ps1Log') -and
        (Select-String -LiteralPath $Ps1Log -SimpleMatch 'ENG_RESIDENCY ' -Quiet))){
        if($N64 -or $Opening -or $Video -or $Lod.Count){throw 'Use um perfil de campanha por vez.'}
        if(!$PSBoundParameters.ContainsKey('Ps1Log')){throw 'Forneça -Ps1Log com o emulator.log da sessão.'}
        $session=Split-Path -Parent (Resolve-Path -LiteralPath $Ps1Log).ProviderPath
        python -B "$PSScriptRoot/tools/check_campaign.py" $session --streaming
        if($LASTEXITCODE){throw 'Falha na leitura por fases ou no limite de RAM.'}
        if(!$Interest){return}
    }
    New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
    if($Video -and !($Opening -and $N64)){throw 'Use -Video com -Opening -N64.'}
    if($Opening){
        if($Interest -or $Lod.Count){throw 'Escolha um trecho da campanha por execução.'}
        if($N64){
            & "$PSScriptRoot\n64.ps1" -Opening -Campaign:$Campaign -Helworks $Helworks -BuildRoot "$BuildRoot\n64"
            $hvidRoot=Join-Path $BuildRoot 'hvid\n64'
            if(!(Test-Path -LiteralPath $hvidRoot -PathType Container)){$hvidRoot=$null}
            & "$PSScriptRoot\n64.ps1" -Opening -Campaign:$Campaign -Helworks $Helworks -Test -Video:$Video -Studios:$Studios -HvidRoot $hvidRoot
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
