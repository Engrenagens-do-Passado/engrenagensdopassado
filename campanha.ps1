param(
    [Parameter(Mandatory=$true)][string]$WorkRoot,
    [switch]$SkipBuild, [switch]$Play, [switch]$Cpu100, [switch]$Probe
)
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
$p='C:\dev\helworks\helengine-ps1'
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
$a="$b\campanha"
$server=python -B "$g\native\review_host.py"
if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
$work=(Resolve-Path -LiteralPath $WorkRoot).ProviderPath
if(!$work.StartsWith('C:\sweet-temp\agent-',[StringComparison]::OrdinalIgnoreCase)){throw 'Use a pasta reservada pelo Sweet Storage.'}
if($Play -and $Probe){throw 'Escolha -Play ou -Probe.'}
$env:TEMP=$env:TMP=$env:TMPDIR=$work
$env:PYTHONPATH="$b\ue3-audit\deps;$env:PYTHONPATH"
if(!$SkipBuild){
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$g\ps1.ps1" -Campaign
    if($LASTEXITCODE){throw 'build'}
}
$movies=if(Test-Path "$work\hvid\ps1" -PathType Container){"$work\hvid\ps1"}else{$work}
if(!(Test-Path "$movies\EPIC.HVD") -or !(Test-Path "$movies\MGS.HVD")){
    python -B "$g\native\campaign.py" encode --work "$work"
    if($LASTEXITCODE){throw 'Helvideo'}
}
$session='campaign-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fff')
$dest="dev/helworks/builds/helengine-ps1/engrenagens/menu/$session"
$record="$a\$session"
New-Item -ItemType Directory -Path $record | Out-Null
Copy-Item -LiteralPath "$a\out\helengine_ps1.ps-exe" -Destination "$record\template.exe"
Copy-Item -LiteralPath "$a\layout.log","$a\out\helengine_ps1.map" -Destination $record
Write-Host $record
ssh -o BatchMode=yes $server "mkdir -p dev/helworks/builds/helengine-ps1/engrenagens/menu && mkdir $dest"
if($LASTEXITCODE){throw 'mkdir'}
$profileFiles=@()
if(Test-Path "$g\native\review_profile.py"){$profileFiles+="$g\native\review_profile.py"}
scp -q "$record\template.exe" "$g\native\gears.py" @profileFiles "$g\tools\campaign_linux.py" "$g\tools\walk_window.py" "$p\scripts\pack-scene-module-disc.py" "$($server):$dest/"
if($LASTEXITCODE){throw 'send'}
$command="cd $dest && xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' python3 -B campaign_linux.py"
if($Cpu100){$command+=' --cpu100'}
if($Play){$command+=' --play'}
if($Probe){$command+=' --probe'}
try {
    $ErrorActionPreference='Continue'
    python -B "$g\native\campaign.py" launch --work "$work" --server $server --command "$command" 2>&1 | Tee-Object -FilePath "$record\capture.log"
    $rc=$LASTEXITCODE
} finally {
    $ErrorActionPreference='Stop'
    if(!$Play -and !$Probe){
        $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
        $owned=$false
        try{
            try{$owned=$mutex.WaitOne()}catch [System.Threading.AbandonedMutexException]{$owned=$true}
            python -B "$g\tools\footage.py" | Tee-Object -FilePath "$record\arquivo.log"
            if($LASTEXITCODE){throw 'archive'}
        }finally{if($owned){$mutex.ReleaseMutex()};$mutex.Dispose()}
    }
    scp -q "$($server):$dest/emulator.log" "$($server):$dest/disc.json" "$($server):$dest/settings.ini" "$record\"
    if($LASTEXITCODE){throw 'logs'}
}
if($rc){throw 'campaign'}
