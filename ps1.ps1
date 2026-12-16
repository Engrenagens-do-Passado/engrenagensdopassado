param([switch]$Prepare,[switch]$Fast,[switch]$Retail,[string]$Preview,[switch]$Menu)
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
if($Menu -and ($Retail -or $Preview)){throw 'Use -Menu sem -Preview ou -Retail.'}
if($Preview){
    if($Retail){throw 'Preview requer o perfil de desenvolvimento.'}
    $Preview=(Resolve-Path -LiteralPath $Preview).ProviderPath
}
$p='C:\dev\helworks\helengine-ps1'
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
if($Menu -and (Test-Path -LiteralPath "$b\ue3-audit\deps\lzokay")){
    $localDeps="$b\ue3-audit\deps"
}
$n=if($Retail){"$b\native"}elseif($Menu){"$b\menu"}elseif($Preview){"$b\preview"}else{"$b\dev8"}
Set-Location -LiteralPath $p
New-Item -ItemType Directory -Force -Path $n,"$n\out" | Out-Null
if($Retail -and !$Fast) {
    & "$g\build.ps1" -Prepare:$Prepare -SceneOnly
    if($LASTEXITCODE){throw 'author'}
}
$lock=Get-Content .\toolchain.lock.json -Raw | ConvertFrom-Json
if((git -C third_party/nugget rev-parse HEAD) -ne $lock.sdk.commit -or (git -C third_party/uC-sdk rev-parse HEAD) -ne $lock.math.commit){throw 'SDK revision'}
$packArgs = @($n,$p)
if(!$Retail){$packArgs += '--dev8'}
if($Menu){$packArgs += '--menu'}
if($Preview){$packArgs += @('--preview',$Preview)}
$previousPyPath=$env:PYTHONPATH
try {
    if($localDeps){$env:PYTHONPATH="$localDeps;$previousPyPath"}
    python -B "$g\native\pack.py" @packArgs
} finally {
    $env:PYTHONPATH=$previousPyPath
}
if($LASTEXITCODE){throw 'assets'}
$opts=@('run','--rm','--network','none','--mount',"type=bind,source=$n,target=/work",'--mount',"type=bind,source=$g,target=/work/game,readonly",'--workdir','/work')
foreach($part in 'Makefile','src','scripts','linker','third_party'){
    $opts+=@('--mount',"type=bind,source=$p\$part,target=/work/$part,readonly")
}
$opts+=$lock.image.reference
$ErrorActionPreference='Continue'
docker @opts make -j4 -f game/native/game.mk BUILD=Release "DEV8=$([int](!$Retail))" "MENU=$([int]$Menu.IsPresent)" all > "$n\make.log" 2> "$n\make.err"
if($LASTEXITCODE){Get-Content "$n\make.err" -First 22;throw 'make'}
if($Retail){
    docker @opts python3 -B scripts/check-retail-memory.py --elf out/helengine_ps1.elf --exe out/helengine_ps1.ps-exe > "$b\retail.log"
    if($LASTEXITCODE){throw 'retail'}
    Get-Content "$b\retail.log" -Tail 8
}else{
    docker @opts python3 -B game/tools/check_dev8.py > "$n\layout.log"
    if($LASTEXITCODE){throw 'dev8'}
    Get-Content "$n\layout.log" -Tail 1
}
Get-Item "$n\out\helengine_ps1.ps-exe" | Select-Object FullName,Length
