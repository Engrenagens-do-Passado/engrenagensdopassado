[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkRoot,
    [string]$Helworks='C:\dev\helworks',
    [ValidateSet('All','Host','PS1','N64','Dreamcast','GameCube')][string]$Console='All',
    [switch]$Play,
    [switch]$CheckPad,
    [switch]$Video,
    [string]$Ps1Log
)
$ErrorActionPreference='Stop'
if($Play -and $CheckPad){throw 'Escolha -Play ou -CheckPad.'}
if($Video -and ($Play -or $CheckPad)){throw 'Use -Video separadamente.'}
if($Video -and ($Console -notin 'N64','Dreamcast','GameCube' -or $Ps1Log)){
    throw 'Use -Video com N64, Dreamcast ou GameCube.'
}
if(($Play -or $CheckPad) -and ($Console -notin 'Dreamcast','GameCube' -or $Ps1Log)){
    throw 'Use -Play ou -CheckPad com -Console Dreamcast ou GameCube.'
}
$game=$PSScriptRoot
$root=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
if(!$root.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){
    throw 'Use a pasta reservada pelo Sweet Storage.'
}
$before=@($env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR)
try {
    $env:TEMP=$root
    $env:TMP=$root
    $env:TMPDIR=$root
    $env:PYTHONPATH="$Helworks/builds/helengine-ps1/engrenagens/ue3-audit/deps;$env:PYTHONPATH"
    $tool="$game/native/campaign_replay.py"
    if($Console -in 'All','PS1'){
        if($Ps1Log){
            & "$game/harness.ps1" -Campaign -Ps1Log $Ps1Log -Helworks $Helworks
            python -B $tool run ps1 $Ps1Log
            if($LASTEXITCODE){throw 'DuckStation replay'}
        }else{
            & "$game/campanha.ps1" -WorkRoot $root -Replay -Cpu100 -CheckReplay
        }
    }
    $ports=@{Host='host';N64='n64';Dreamcast='dc';GameCube='gc'}
    foreach($name in 'Host','N64','Dreamcast','GameCube'){
        if($Console -notin 'All',$name){continue}
        $id=$ports[$name]
        $dir=Join-Path $root "full\$id"
        python -B $tool pack $id $dir
        if($LASTEXITCODE){throw "Replay data for $name"}
        $backend="$Helworks/helengine-$id"
        $target=if($id -eq 'gc'){'/out'}else{'/engine'}
        $mounts=@('run','--rm','--network','none',
            '--mount',"type=bind,source=$dir,target=/out",
            '--mount',"type=bind,source=$backend/src,target=$target/src,readonly",
            '--mount',"type=bind,source=$backend/Makefile,target=$target/Makefile,readonly",
            '--mount',"type=bind,source=$game/native,target=/game/native,readonly",
            '--mount',"type=bind,source=$game/codebase,target=/game/codebase,readonly")
        switch($id){
            host {
                $image="$dir/host.exe"
                g++ -std=c++17 -O2 -Wall -Wextra -Werror "$game/tests/campaign_replay.cpp" -o $image
            }
            n64 {
                $image="$dir/engrenagens.z64"
                docker @mounts --workdir /out helengine-n64-build make -j4 -f /game/native/n64_replay.mk SOURCE_DIR=/engine/src engrenagens.z64
            }
            dc {
                $image="$dir/Engrenagens.replay.elf"
                $lock=Get-Content "$backend/toolchain-lock.txt" | Where-Object {$_ -match '^(LocalImageTag|LocalImageId)='} | ConvertFrom-StringData
                $sdk=docker image inspect $lock.LocalImageTag --format '{{.Id}}'
                if($LASTEXITCODE -or $sdk -ne $lock.LocalImageId){throw 'Dreamcast SDK image mismatch'}
                docker @mounts --entrypoint /bin/bash $sdk -c 'set -e; export KOS_BASE=/opt/toolchains/dc/kos-built; source /opt/toolchains/dc/kos-built/environ.sh; make -j6 -C /engine -f /game/native/dc.mk BUILD_ROOT=/out FULL_REPLAY=1 replay' > "$dir/compile.log"
            }
            gc {
                $image="$dir/build/helengine_gc.dol"
                docker @mounts --workdir /out --entrypoint make helengine-gc:latest -f /game/native/gc_replay.mk -j4 build/helengine_gc.dol > "$dir/compile.log"
            }
        }
        if($LASTEXITCODE){throw "Replay build for $name"}
        $action=if($Video){'movie'}elseif($CheckPad){'pad'}elseif($Play){'play'}else{'run'}
        $log="$dir/$action.log"
        if($Video){
            $reports="$Helworks/builds/helengine-$id/engrenagens/campanha"
            New-Item -ItemType Directory -Force -Path $reports | Out-Null
            $log=Join-Path $reports ("campaign-"+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')+".log")
        }
        try{
            python -B $tool $action $id $image | Tee-Object -FilePath $log
            $rc=$LASTEXITCODE
        }finally{
            if($Video){
                $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
                $owned=$false
                try{
                    try{$owned=$mutex.WaitOne()}catch [System.Threading.AbandonedMutexException]{$owned=$true}
                    python -B "$game/tools/footage.py"
                    if($LASTEXITCODE){throw 'archive'}
                }finally{if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
            }
        }
        if($rc){throw "Replay failed for $name"}
        if($Video){
            python -B "$game/tools/publish_replay.py" $id $log
            if($LASTEXITCODE){throw 'Campaign publishing'}
        }
    }
}finally{
    $env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR=$before
}
