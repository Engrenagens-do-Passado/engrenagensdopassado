param([ValidateSet('Synthetic','Long','Installed','Poses','Tour','All')][string]$Case='Synthetic')
# Every run owns a fresh Linux build tree. No X display, capture or media file.
$ErrorActionPreference='Stop'
$game=(Resolve-Path "$PSScriptRoot\..\..").ProviderPath
$platform='C:\dev\helworks\helengine-ps1'
$build='C:\dev\helworks\builds\helengine-ps1\engrenagens'
$server=python -B "$game\native\review_host.py"
if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
$base='dev/helworks/builds/helengine-ps1/engrenagens'
$env:PYTHONPATH="$build\ue3-audit\deps;$game\native;$env:PYTHONPATH"
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='2'
python -B "$game\native\gears.py"
if($LASTEXITCODE){throw 'Gears PC required'}
$lock=Get-Content "$platform\toolchain.lock.json" -Raw|ConvertFrom-Json
if((git -C "$platform\third_party\nugget" rev-parse HEAD) -ne $lock.sdk.commit -or
   (git -C "$platform\third_party\uC-sdk" rev-parse HEAD) -ne $lock.math.commit){throw 'SDK revision'}
$remote=ssh -o BatchMode=yes $server "mkdir -p $base && mktemp -d $base/memory-XXXXXXXX"
if($LASTEXITCODE -or $remote -notmatch '^dev/helworks/builds/helengine-ps1/engrenagens/memory-[a-zA-Z0-9]{8}$'){
    throw 'Private Linux directory'
}
$report=Join-Path "$build\memory" (Split-Path $remote -Leaf)
New-Item -ItemType Directory -Path $report | Out-Null
Set-Content "$report\remote.txt" $remote
Write-Output $report
scp -q "$PSScriptRoot\runner.rs" "$($server):$remote/engrenagens32.rs"
if($LASTEXITCODE){throw 'Verification runner'}
scp -q "$game\tools\build_oxide32.py" "$($server):$remote/"
if($LASTEXITCODE){throw 'Linux builder'}
ssh -o BatchMode=yes $server "cd $remote && ulimit -c 0 && nice -n 12 python3 -B build_oxide32.py > build.log 2>&1 && ./oxide32 --test"
if($LASTEXITCODE){
    ssh -o BatchMode=yes $server "cd $remote && tail -24 build.log"
    throw 'Emulator build'
}

function Build-MemoryCase([string]$Name,[bool]$Cd=$false,[bool]$Fixed=$false){
    $out="$report\$Name"
    New-Item -ItemType Directory -Path $out,"$out\out" |Out-Null
    $argsDocker=@('run','--rm','--network','none','--mount',"type=bind,source=$out,target=/work",
        '--mount',"type=bind,source=$game,target=/work/game,readonly",'--workdir','/work')
    foreach($part in 'Makefile','src','scripts','linker','third_party'){
        $argsDocker+=@('--mount',"type=bind,source=$platform\$part,target=/work/$part,readonly")
    }
    $argsDocker+=$lock.image.reference
    $make=@('make','-j4','-f')
    if($Name -eq 'probe'){
        $make+=@('game/tests/ps1_memory/probe.mk','BUILD=Release','all')
    }else{
        $pack=@('--dev8','--marcus','--lancer','--obs','--steps','--hall')
        if($Cd){$pack+='--stream'}
        python -B "$game\native\pack.py" $out $platform @pack
        if($LASTEXITCODE){throw 'Install check or asset validation'}
        $make+=@('game/native/game.mk','BUILD=Release','DEV32=1','DEV8=1','MARCUS=1','OBS=1',
            'STEPS=1','HALL=1',"HALL_CD=$([int]$Cd)","HALL_VERIFY=$([int]$Fixed)",'all')
    }
    $ErrorActionPreference='Continue'
    docker @argsDocker @make > "$out\make.log" 2> "$out\make.err"
    if($LASTEXITCODE){Get-Content "$out\make.err" -First 18;throw "Build $Name"}
    docker @argsDocker python3 -B game/tools/check_dev8.py > "$out\layout.log"
    if($LASTEXITCODE){throw 'DMA window or stack layout'}
    $ErrorActionPreference='Stop'
    if($Name -ne 'probe'){
        $flags=@('--marcus','--obs','--steps','--hall')
        if($Cd){$flags+='--stream'}
        python -B "$game\native\gears.py" --check-template "$out\out\helengine_ps1.ps-exe" @flags
        if($LASTEXITCODE){throw 'Invalid template'}
    }
    ssh -o BatchMode=yes $server "cd $remote && mkdir $Name"
    if($LASTEXITCODE){throw 'Case folder'}
    scp -q "$out\out\helengine_ps1.ps-exe" "$PSScriptRoot\run_case.py" "$PSScriptRoot\run_probe.py" @sources "$($server):$remote/$Name/"
    if($LASTEXITCODE){throw 'Transfer diagnostic sources'}
}

function Invoke-TourCase([string]$Name,[string]$Kind){
    $cmd="cd $remote/$Name && ulimit -c 0 && nice -n 12 python3 -B run_case.py $Kind 1"
    python -B "$game\native\launch.py" $server $cmd --marcus --walk --lancer --room --steps --block --hall
    $result=$LASTEXITCODE
    scp -q "$($server):$remote/$Name/$Kind-1-1.log" "$report\$Name\$Kind-1-1.log"
    if($result -or $LASTEXITCODE){throw "Tour failed $Name $Kind"}
}

$sources=@("$game\native\gears.py","$game\native\stream_pages.py","$game\native\hall_stream.py")
if($Case -ne 'Tour'){
    Build-MemoryCase 'probe'
    foreach($scenario in 'Synthetic','Long','Installed','Poses'){
        if($Case -ne 'All' -and $Case -ne $scenario){continue}
        $name=$scenario.ToLowerInvariant()
        $options=@()
        if($scenario -ne 'Synthetic'){$options+="--$name"}
        python -B "$PSScriptRoot\stream_cases.py" $remote "$report\probe\$name.json" @options > "$report\probe\$name.log"
        if($LASTEXITCODE){throw "Stream experiment $name"}
        Get-Content "$report\probe\$name.log" | Select-String '^MEM_|^BENCH_DONE'
    }
}
if($Case -in @('Tour','All')){
    Build-MemoryCase 'hall'
    Build-MemoryCase 'stream' $true
    Build-MemoryCase 'fixed-hall' $false $true
    Build-MemoryCase 'fixed-stream' $true $true
    Invoke-TourCase 'hall' 'hall'
    Invoke-TourCase 'stream' 'raw'
    Invoke-TourCase 'stream' 'stream'
    Invoke-TourCase 'fixed-hall' 'hall'
    Invoke-TourCase 'fixed-stream' 'stream'
    python -B "$PSScriptRoot\compare.py" "$report\fixed-hall\hall-1-1.log" "$report\fixed-stream\stream-1-1.log"
    if($LASTEXITCODE){throw 'Image or sound mismatch'}
    scp -q "$report\hall\out\helengine_ps1.ps-exe" "$($server):$remote/hall.exe"
    if($LASTEXITCODE){throw 'Blank slot test'}
    scp -q "$report\stream\out\helengine_ps1.ps-exe" "$($server):$remote/stream.exe"
    if($LASTEXITCODE){throw 'Blank CD test'}
    scp -q "$PSScriptRoot\check_guards.py" @sources "$($server):$remote/"
    if($LASTEXITCODE){throw 'Guard sources'}
    $cmd="cd $remote && ulimit -c 0 && nice -n 12 python3 -B check_guards.py > guards.log"
    python -B "$game\native\launch.py" $server $cmd --marcus --walk --lancer --room --steps --block --hall
    $result=$LASTEXITCODE
    scp -q "$($server):$remote/guards.log" "$report\guards.log"
    if($result -or $LASTEXITCODE){throw 'Lock or integrity test'}
}
python -B "$PSScriptRoot\report.py" $report
if($LASTEXITCODE){throw 'Inconsistent measurement data'}
Write-Output $report
