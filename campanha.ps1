param(
    [Parameter(Mandatory=$true)][string]$WorkRoot,
    [switch]$CheckReplay,[switch]$Retail,[string]$Image,[switch]$Digital,[switch]$Loop,
    [switch]$SkipBuild, [switch]$Play, [switch]$Cpu100, [switch]$Cpu800, [switch]$Probe, [switch]$Replay, [switch]$TraceCamera, [switch]$Studios
)
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
$p='C:\dev\helworks\helengine-ps1'
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
if($Image){
    $Image=(Resolve-Path -LiteralPath $Image).ProviderPath
    $receipt=[System.IO.Path]::ChangeExtension($Image,'.json')
    $discInfo=Get-Content -LiteralPath $receipt -Raw |ConvertFrom-Json
    if([System.IO.Path]::GetExtension($Image) -ne '.iso' -or
       (Get-FileHash -LiteralPath $Image -Algorithm SHA256).Hash -ne $discInfo.discSha256){throw 'Imagem diferente do manifesto.'}
    $Retail=$true
    $SkipBuild=$true
}
if(($Digital -or $Loop) -and !$Retail){throw 'Use -Retail para testar o controle ou o loop.'}
$a=if($Retail){"$b\campanha-retail"}else{"$b\campanha"}
$server=python -B "$g\native\review_host.py"
if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
$work=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
if(!$work.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){throw 'Use a pasta reservada pelo Sweet Storage.'}
if($Studios -and ($Play -or $Probe -or $Replay)){throw 'Use -Studios sem -Play, -Probe ou -Replay.'}
if($Replay -and ($Play -or $Probe)){throw 'Use -Replay sozinho.'}
if($Play -and $Probe){throw 'Escolha -Play ou -Probe.'}
if($Retail -and $Cpu800){throw 'O perfil de 2 MiB usa a CPU a 100%.'}
if($Retail){$Cpu100=$true}
if($Cpu100 -and $Cpu800){throw 'Escolha -Cpu100 ou -Cpu800.'}
if($TraceCamera -and !$Replay){throw 'Use -TraceCamera com -Replay.'}
$campaignBuild=if($TraceCamera){"$a-trace"}else{$a}
$env:TEMP=$env:TMP=$env:TMPDIR=$work
$env:PYTHONPATH="$b\ue3-audit\deps;$env:PYTHONPATH"
if(!$SkipBuild){
    $flags=@('-Campaign')
    if($Retail){$flags+='-Retail'}
    if($TraceCamera){$flags+='-TraceCamera'}
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$g\ps1.ps1" @flags
    if($LASTEXITCODE){throw 'build'}
}
$movies=if(Test-Path "$work\hvid\ps1" -PathType Container){"$work\hvid\ps1"}else{$work}
if(!$Image -and (!(Test-Path "$movies\EPIC.HVD") -or !(Test-Path "$movies\MGS.HVD"))){
    python -B "$g\native\campaign.py" encode --work "$work"
    if($LASTEXITCODE){throw 'Helvideo'}
}
$session='campaign-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fff')
if($Retail){$session='retail-'+$session}
if($Replay){$session='continuous-'+$session}
$dest="dev/helworks/builds/helengine-ps1/engrenagens/menu/$session"
$record="$a\$session"
New-Item -ItemType Directory -Path $record | Out-Null
if($Image){
    Copy-Item -LiteralPath $receipt -Destination "$record\disc.json"
    $file="$record\disc.json"
}else{
    $file="$record\template.exe"
    Copy-Item -LiteralPath "$campaignBuild\out\helengine_ps1.ps-exe" -Destination $file
    Copy-Item -LiteralPath "$campaignBuild\layout.log","$campaignBuild\out\helengine_ps1.map" -Destination $record
}
Write-Host $record
ssh -o BatchMode=yes $server "mkdir -p dev/helworks/builds/helengine-ps1/engrenagens/menu && mkdir $dest"
if($LASTEXITCODE){throw 'mkdir'}
scp -q $file "$g\native\gears.py" "$g\native\review_profile.py" "$g\tools\campaign_linux.py" "$g\tools\walk_window.py" "$p\scripts\pack-scene-module-disc.py" "$($server):$dest/"
if($LASTEXITCODE){throw 'send'}
$command="cd $dest && xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' python3 -B campaign_linux.py"
if($Cpu100 -or (($Replay -or $Studios) -and !$Cpu800)){$command+=' --cpu100'}
if($Retail){$command+=' --retail'}
if($Digital){$command+=' --digital'}
if($Loop){$command+=' --loop'}
if($Image){$command+=' --image'}
if($Studios){$command+=' --studios'}
if($Play){$command+=' --play'}
if($Probe){$command+=' --probe'}
if($Replay){$command+=' --replay'}
try {
    $ErrorActionPreference='Continue'
    if($Image){
        python -B -c "import subprocess,sys;sys.exit(subprocess.call(['ssh','-T','-o','BatchMode=yes',sys.argv[1],sys.argv[2]],stdin=open(sys.argv[3],'rb')))" $server $command $Image 2>&1 | Tee-Object -FilePath "$record\capture.log"
    }else{
        python -B "$g\native\campaign.py" launch --work "$work" --server $server --command "$command" 2>&1 | Tee-Object -FilePath "$record\capture.log"
    }
    $rc=$LASTEXITCODE
} finally {
    $ErrorActionPreference='Stop'
    if(!$Play -and !$Probe){
        $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
        $owned=$false
        try{
            try{$owned=$mutex.WaitOne()}catch [System.Threading.AbandonedMutexException]{$owned=$true}
            $archiveFlags=if($Retail -and !$rc){@('--session',$session)}else{@()}
            python -B "$g\tools\footage.py" @archiveFlags | Tee-Object -FilePath "$record\arquivo.log"
            if($LASTEXITCODE){throw 'archive'}
        }finally{if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
    }
    scp -q "$($server):$dest/emulator.log" "$($server):$dest/disc.json" "$($server):$dest/settings.ini" "$record\"
    if($LASTEXITCODE){throw 'logs'}
}
if($rc){throw 'campaign'}
if($Studios){
    Get-Content -Raw -Encoding UTF8 "$g\tools\campaign_review.py" | ssh -T -o BatchMode=yes $server "python3 -B - $session --studios"
    if($LASTEXITCODE){throw 'Falha ao validar as vinhetas e o painel.'}
}
if($Replay){
    & "$g/harness.ps1" -Campaign -Ps1Log "$record\emulator.log"
    if($CheckReplay){
        python -B "$g/native/campaign_replay.py" run ps1 "$record/emulator.log"
        if($LASTEXITCODE){throw 'CheckReplay'}
    }
    scp -q "$record\streaming.json" "$($server):$dest/"
    if($LASTEXITCODE){throw 'Falha ao copiar a medição da campanha.'}
    Get-Content -Raw -Encoding UTF8 "$g\tools\campaign_review.py" | ssh -T -o BatchMode=yes $server "python3 -B - $session"
    if($LASTEXITCODE){throw 'Falha ao publicar a gravacao continua.'}
}
