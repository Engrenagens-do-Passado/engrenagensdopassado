[CmdletBinding(DefaultParameterSetName='Build')]
param(
    [Parameter(ParameterSetName='Play',Mandatory=$true)][switch]$Play,
    [Parameter(ParameterSetName='Test',Mandatory=$true)][switch]$Test,
    [Parameter(ParameterSetName='Still',Mandatory=$true)][switch]$Still,
    [Parameter(ParameterSetName='Video',Mandatory=$true)][switch]$Video,
    [switch]$Campaign,
    [string]$WorkRoot,
    [string]$Server,
    [string]$BuildRoot="$PSScriptRoot\builds\dc"
)
$ErrorActionPreference='Stop'
if($Campaign){
    if(!$WorkRoot -or $Still){throw 'Use -Campaign -WorkRoot with -Video, -Test or -Play.'}
    & "$PSScriptRoot/tools/dc_campaign.ps1" -WorkRoot $WorkRoot -Play:$Play -Video:$Video -BuildOnly:(!$Play -and !$Video -and !$Test)
    return
}
$game=$PSScriptRoot
$engine='C:\dev\helworks\helengine'
$dc="$engine-dc"
$output="$game\output\dc"
$elf="$output\Engrenagens.elf"
if($Play -or $Test -or $Still -or $Video){
    if(!$Server){
        $configured=python -B "$PSScriptRoot\native\review_host.py"
        if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
        if(!$Server){$Server=$configured}
    }
    $previous=$env:PYTHONPATH
    try {
        $deps='C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps'
        if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previous"}
        $modes=if($Play){'play'}elseif($Still){'still'}elseif($Video){'video'}else{'locked','test'}
        foreach($mode in $modes){
            python -B "$game\native\dc.py" $mode $elf --host $Server
            if($LASTEXITCODE){throw "Falha no Flycast ($mode)"}
        }
        if($Still -or $Video){
            python -B "$game\tools\footage.py"
            if($LASTEXITCODE){throw 'Sincronizacao da captura Dreamcast pendente'}
        }
    } finally {
        $env:PYTHONPATH=$previous
    }
    return
}

python -B "$game\native\gears.py"
if($LASTEXITCODE){throw 'Gears of War PC required'}
$lock=Get-Content "$dc\toolchain-lock.txt" | Where-Object {$_ -match '^(KosCommit|LocalImageTag|LocalImageId)='} | ConvertFrom-StringData
$kos="$dc\.dreamcast\dependencies\kos"
$commit=git -c "safe.directory=$($kos.Replace('\','/'))" -C $kos rev-parse HEAD
if($LASTEXITCODE -or $commit -ne $lock.KosCommit){throw 'KallistiOS revision'}
$image=docker image inspect $lock.LocalImageTag --format '{{.Id}}'
if($LASTEXITCODE -or $image -ne $lock.LocalImageId){throw 'Dreamcast SDK image mismatch'}
$rev=git -C $engine rev-parse HEAD
if($LASTEXITCODE){throw 'Helengine revision'}
$work="$BuildRoot\work"
$scene="$BuildRoot\scene"
New-Item -ItemType Directory -Force -Path $work,"$scene\codebase",$output | Out-Null
# Isolate editor caches from simultaneous builds for other consoles.
Copy-Item -Path "$game\codebase\*.cs","$game\codebase\code.module.json" -Destination "$scene\codebase"
dotnet build "$game\tools\Author.csproj" --artifacts-path "$BuildRoot\sdk" -m:1 --disable-build-servers -p:NuGetAudit=false -p:RunAnalyzers=false -v:q *> "$BuildRoot\author.log"
if($LASTEXITCODE){Get-Content "$BuildRoot\author.log" -Tail 12;throw 'Author'}
dotnet "$BuildRoot\sdk\bin\Author\debug\Engrenagens.dll" $scene $rev $work --stage-only
if($LASTEXITCODE){throw 'Bastiao'}
python -B "$game\native\dc.py" pack $work
if($LASTEXITCODE){throw 'Bastiao data'}
$argsDC=@('run','--rm','--network','none',
    '--mount',"type=bind,source=$work,target=/out",
    '--mount',"type=bind,source=$dc\src,target=/engine/src,readonly",
    '--mount',"type=bind,source=$dc\Makefile,target=/engine/Makefile,readonly",
    '--mount',"type=bind,source=$game\native,target=/game/native,readonly",
    '--mount',"type=bind,source=$game\tests\dc_controls.cpp,target=/game/tests/dc_controls.cpp,readonly",
    '--mount',"type=bind,source=$game\codebase,target=/game/codebase,readonly",
    '--entrypoint','/bin/bash',$image,'-c',
    'set -e; export KOS_BASE=/opt/toolchains/dc/kos-built; source /opt/toolchains/dc/kos-built/environ.sh; make -j6 -C /engine -f /game/native/dc.mk BUILD_ROOT=/out game')
docker @argsDC > "$work\make.log"
if($LASTEXITCODE){throw 'KOS build'}
python -B "$game\native\dc.py" check "$work\Engrenagens.runtime.elf"
if($LASTEXITCODE){throw 'Dreamcast ELF'}
Copy-Item -LiteralPath "$work\Engrenagens.runtime.elf" -Destination $elf
Get-Content "$work\make.log" | Where-Object {$_ -match '^DC_'}
Get-Content "$work\make.log" -Tail 5
Get-FileHash -Algorithm SHA256 -LiteralPath $elf
