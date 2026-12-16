[CmdletBinding()]
param(
    [Parameter(Position=0)][Alias('GearsHome')][string]$Gears=$env:GEARS_HOME,
    [Parameter(Position=1)][Alias('Platform')][ValidateSet('PS1','N64')][string]$Plataforma,
    [switch]$Verificar,
    [string]$Helworks='C:\dev\helworks',
    [string]$BuildRoot,
    [string]$WorkRoot,
    [switch]$Retail,
    [switch]$Dev8
)
$ErrorActionPreference='Stop'
if(!$Verificar -and !$Plataforma){throw 'Escolha -Plataforma PS1 ou -Plataforma N64.'}
if($Retail -and $Dev8){throw 'Escolha -Retail ou -Dev8.'}
if(($Retail -or $Dev8) -and $Plataforma -ne 'PS1'){throw 'Os perfis de memoria sao do PS1.'}
$console=$Plataforma -eq 'PS1' -and !$Dev8
$original=$env:GEARS_HOME
$oldPath=$env:PYTHONPATH
$oldHelworks=$env:HELWORKS
Push-Location
try {
    if($Gears){
        $source=Get-Item -LiteralPath $Gears -ErrorAction Stop
        if(!$source.PSIsContainer){
            if($source.Name -ne 'WarGame-G4WLive.exe' -or $source.Directory.Name -ne 'Binaries'){
                throw 'Indique a pasta do jogo ou Binaries\WarGame-G4WLive.exe.'
            }
            $source=$source.Directory.Parent
        }
        $env:GEARS_HOME=$source.FullName
    }
    $g=$PSScriptRoot
    python -B "$g\native\campaign.py" check | Out-Null
    if($LASTEXITCODE){throw 'A instalação precisa corresponder ao Gears of War para PC 1.0.3340.131, incluindo os pacotes e as duas vinhetas.'}
    Write-Host 'Gears of War para PC 1.0.3340.131 validado.'
    if($Verificar){return}

    $Helworks=(Resolve-Path -LiteralPath $Helworks).ProviderPath
    if($BuildRoot){$BuildRoot=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BuildRoot)}
    $out=Join-Path "$g\output" $Plataforma.ToLowerInvariant()
    $base=Join-Path $out 'Engrenagens-Campanha'
    switch($Plataforma){
        'PS1' {
            if($console){
                if(!$WorkRoot){$WorkRoot=$env:TEMP}
                $scratch=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
                if(!$scratch.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){
                    throw 'Indique a pasta reservada pelo Sweet Storage com -WorkRoot.'
                }
                $env:HELWORKS=$Helworks
                $env:PYTHONPATH="$Helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps;$oldPath"
                $work=if($BuildRoot){"$BuildRoot\ps1-retail"}else{"$Helworks\builds\helengine-ps1\engrenagens\campanha-retail"}
                & "$g\ps1.ps1" -Campaign -Retail -Helworks $Helworks -CampaignRoot $work | Out-Host
                $base=Join-Path $out 'Console-2MiB\Engrenagens'
                python -B "$g\native\campaign_image.py" --template "$work\out\helengine_ps1.ps-exe" --work $scratch --helworks $Helworks --output "$base.iso"
                if($LASTEXITCODE){throw 'Falha ao exportar o disco de 2 MiB.'}
                $files=@("$base.cue","$base.iso","$base.json")
                break
            }
            $work=if($BuildRoot){"$BuildRoot\ps1"}else{"$Helworks\builds\helengine-ps1\engrenagens\campanha"}
            & "$g\ps1.ps1" -Campaign -Helworks $Helworks -CampaignRoot $work | Out-Host
            $exe="$work\out\helengine_ps1.ps-exe"
            New-Item -ItemType Directory -Path $out -Force | Out-Null
            # The launcher supplies the actual ASSETS.BIN and the two movies only in RAM.
            python -B "$Helworks\helengine-ps1\scripts\pack-scene-module-disc.py" --executable $exe --archive "$work\gears.bin" --output "$base.bin"
            if($LASTEXITCODE){throw 'Falha ao montar a imagem de CD do PS1.'}
            Copy-Item -LiteralPath $exe -Destination "$base.ps-exe"
            $files=@("$base.cue","$base.bin","$base.ps-exe")
        }
        'N64' {
            $opts=@{}
            if($BuildRoot){$opts.BuildRoot="$BuildRoot\n64"}
            & "$g\n64.ps1" -Opening -Helworks $Helworks @opts | Out-Host
            $files=@("$base.z64")
        }
    }
    if($console){Write-Host 'PS1 2 MiB. Abra o CUE com a ISO ao lado. O disco nao precisa do Windows.'}
    else{Write-Host 'Perfil de desenvolvimento. O lancador valida a instalacao novamente ao iniciar.'}
    foreach($file in $files){Get-Item -LiteralPath $file | Select-Object FullName,Length}
} finally {
    Pop-Location
    $env:GEARS_HOME=$original
    $env:PYTHONPATH=$oldPath
    $env:HELWORKS=$oldHelworks
}
