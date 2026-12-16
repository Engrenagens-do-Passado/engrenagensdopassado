[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkRoot,
    [switch]$Video,
    [switch]$Play,
    [switch]$BuildOnly
)
$ErrorActionPreference='Stop'
$game=Split-Path -Parent $PSScriptRoot
$engine='C:\dev\helworks\helengine-dc'
$root=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
if(!$root.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){throw 'Use Sweet Storage.'}
$dir=Join-Path $root 'campaign-dc'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$before=@($env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR)
function Save-DreamcastFootage {
    $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
    $owned=$false
    try {
        try{$owned=$mutex.WaitOne()}catch [System.Threading.AbandonedMutexException]{$owned=$true}
        python -B "$game/tools/footage.py"
        if($LASTEXITCODE){throw 'Archive pending'}
    } finally {if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
}
try {
    $env:TEMP=$root
    $env:TMP=$root
    $env:TMPDIR=$root
    $env:PYTHONPATH="$game\native;C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps;$env:PYTHONPATH"
    python -B -c "import sys,dc_campaign as d;d.gears.require_game();d.Path(sys.argv[1]).write_bytes(d.blank())" "$dir/campaign.bin"
    if($LASTEXITCODE){throw 'Dreamcast launch slot'}
    $lock=Get-Content "$engine/toolchain-lock.txt" | Where-Object {$_ -match '^LocalImage(Tag|Id)='} | ConvertFrom-StringData
    $sdk=docker image inspect $lock.LocalImageTag --format '{{.Id}}'
    if($LASTEXITCODE -or $sdk -ne $lock.LocalImageId){throw 'Dreamcast SDK mismatch'}
    docker run --rm --network none --mount "type=bind,source=$dir,target=/out" `
        --mount "type=bind,source=$engine/src,target=/engine/src,readonly" `
        --mount "type=bind,source=$engine/Makefile,target=/engine/Makefile,readonly" `
        --mount "type=bind,source=$game/native,target=/game/native,readonly" `
        --mount "type=bind,source=$game/codebase,target=/game/codebase,readonly" `
        --entrypoint /bin/bash $sdk -c 'set -e; export KOS_BASE=/opt/toolchains/dc/kos-built; source /opt/toolchains/dc/kos-built/environ.sh; make -j6 -C /engine -f /game/native/dc.mk BUILD_ROOT=/out DC_CAMPAIGN=1 replay; sh-elf-size /out/Engrenagens.replay.elf' > "$dir/compile.log"
    if($LASTEXITCODE){throw 'Dreamcast build'}
    Get-Content "$dir/compile.log" -Tail 2
    if($BuildOnly){return}
    $mode=if($Video){'video'}elseif($Play){'play'}else{'test'}
    $out="$game/output/dc"
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $log=Join-Path $out ("campaign-"+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')+".log")
    try {
        python -B "$game/native/dc_campaign.py" $mode $root | Tee-Object -FilePath $log
        $rc=$LASTEXITCODE
    } finally {
        Write-Host $log
        if($Video){Save-DreamcastFootage}
    }
    if($rc){throw 'Dreamcast campaign failed'}
    if($Video){
        try {
            python -B "$game/tools/check_dc_campaign.py" $log --work $root --prepare
            if($LASTEXITCODE){throw 'Dreamcast timing verification failed'}
        } finally {Save-DreamcastFootage}
    }
    if(!$Play){
        python -B "$game/tools/check_dc_campaign.py" $log --work $root
        if($LASTEXITCODE){throw 'Dreamcast campaign verification failed'}
    }
} finally {
    $env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR=$before
}
