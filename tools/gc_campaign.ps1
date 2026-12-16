param([Parameter(Mandatory)][string]$WorkRoot,[string]$Image,[string]$Server,
    [switch]$Play,[switch]$CheckPad,[switch]$Smoke,[switch]$Video)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
if(!$root.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){
    throw 'Use a pasta reservada no Sweet Storage.'
}
$g=Split-Path -Parent $PSScriptRoot
$gc='C:\dev\helworks\helengine-gc'
$b=Join-Path $root 'campaign'
$tool="$g\native\gc_campaign.py"
$saved=@($env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR)
try {
    $env:TEMP=$root
    $env:TMP=$root
    $env:TMPDIR=$root
    $env:PYTHONPATH="C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps;$gc\tools;$env:PYTHONPATH"
    python -B $tool pack "$b/locked"
    if($LASTEXITCODE){throw 'GameCube campaign source'}
    $mounts=@('run','--rm','--network','none',
        '--mount',"type=bind,source=$b,target=/out",
        '--mount',"type=bind,source=$gc/src,target=/out/src,readonly",
        '--mount',"type=bind,source=$gc/third_party,target=/out/third_party,readonly",
        '--mount',"type=bind,source=$gc/Makefile,target=/out/Makefile,readonly",
        '--mount',"type=bind,source=$g/native,target=/game/native,readonly",
        '--mount',"type=bind,source=$g/codebase,target=/game/codebase,readonly")
    docker @mounts --workdir /out --entrypoint make helengine-gc:latest -f /game/native/gc_campaign.mk -j4 build/helengine_gc.dol packaged-disc-assets > "$b/compile.log"
    if($LASTEXITCODE){throw 'GameCube campaign build'}
    dotnet build "$g/tools/GameCubeCampaign.csproj" --artifacts-path "$b/sdk" "-p:GcRoot=$gc" --disable-build-servers -v:q
    if($LASTEXITCODE){throw 'GameCube disc builder'}
    dotnet "$b/sdk/bin/GameCubeCampaign/debug/GameCubeCampaign.dll" $b
    if($LASTEXITCODE){throw 'GameCube campaign layout'}
    python -B $tool check "$b/game.gcm"
    if($LASTEXITCODE){throw 'GameCube campaign lock'}
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Image) | Out-Null
    Copy-Item -LiteralPath "$b/game.gcm" -Destination $Image -Force
    $mode=if($Play){'play'}elseif($CheckPad){'pad'}elseif($Smoke){'test'}elseif($Video){'video'}else{'locked'}
    $options=@()
    if($Server){$options=@('--server',$Server)}
    if($Video -and $Server -and $Server -ne (python -B "$g/native/review_host.py")){throw 'Use o servidor do arquivo.'}
    $logs=if($Video){"$g/output/gamecube/campaign"}else{$b}
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    $log=Join-Path $logs ($mode+'-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')+'.log')
    Write-Host $log
    try{
        python -B $tool $mode $Image @options | Tee-Object -FilePath $log
        $rc=$LASTEXITCODE
    }finally{
        if($Video){
            $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
            $owned=$false
            try{
                try{$owned=$mutex.WaitOne()}catch [System.Threading.AbandonedMutexException]{$owned=$true}
                python -B "$g/tools/footage.py"
                if($LASTEXITCODE){throw 'Arquivo incompleto. O original permanece no Linux.'}
            }finally{if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
        }
    }
    if($rc){throw "GameCube campaign $mode"}
}finally{
    $env:PYTHONPATH,$env:TEMP,$env:TMP,$env:TMPDIR=$saved
}
