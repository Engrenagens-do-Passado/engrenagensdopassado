param([switch]$Prepare,[switch]$Fast,[switch]$Retail,[string]$Preview,[switch]$Menu,[switch]$Marcus,[switch]$Lancer,[switch]$Walk,[switch]$Obs,[switch]$Intro,[switch]$Steps,[switch]$Dev32,[switch]$Stream,[switch]$Campaign,
      [string]$Helworks='C:\dev\helworks',[string]$CampaignRoot)
if($Menu -and $Steps){$Campaign=$true;$Menu=$false;$Steps=$false}
if($Campaign -and ($Menu -or $Steps -or $Marcus -or $Lancer -or $Walk -or $Obs -or $Intro -or $Preview -or $Retail -or $Dev32 -or $Stream)){throw 'Use -Campaign ou -Menu -Steps para a campanha de 8 MiB.'}
if($Stream -and (!$Dev32 -or $Steps)){throw 'Use -Dev32 -Stream para o passeio pelo CD.'}
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
# Keep the different launcher layouts in separate output directories.
$hall=$Dev32 -and !$Steps
if($Dev32){$Steps=$true}
if($Steps){$Obs=$true}
if($Obs){$Walk=$true}
if($Walk){$Lancer=$true}
if($Intro){
    if($Lancer -or $Walk -or $Obs){throw 'Use -Intro sozinho.'}
    $Marcus=$true
}
if($Lancer){$Marcus=$true}
if($Marcus -and ($Menu -or $Retail -or $Preview)){throw 'Use -Marcus sozinho.'}
if($Menu -and ($Retail -or $Preview)){throw 'Use -Menu sem -Preview ou -Retail.'}
if($Preview){
    if($Retail){throw 'Preview requer o perfil de desenvolvimento.'}
    $Preview=(Resolve-Path -LiteralPath $Preview).ProviderPath
}
$p="$Helworks\helengine-ps1"
$b="$Helworks\builds\helengine-ps1\engrenagens"
$n=if($Retail){"$b\native"}elseif($Menu){"$b\menu"}elseif($Marcus){"$b\marcus"}elseif($Preview){"$b\preview"}else{"$b\dev8"}
Set-Location -LiteralPath $p
if($Intro){$n="$b\intro"}
if($Obs){$n="$b\obs"}
if($Steps){$n="$b\steps"}
if($Dev32){$n="$b\block32"}
if($hall){$n="$b\block32-tour"}
if($Stream){$n="$b\block32-stream"}
if($Campaign){$n=if($CampaignRoot){$CampaignRoot}else{"$b\campanha"}}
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
if($Campaign){
    python -B "$g\native\campaign.py" check
    if($LASTEXITCODE){throw 'Filmes da abertura'}
    $packArgs+='--campaign'
}
if($Marcus){$packArgs += '--marcus'}
if($Lancer){$packArgs += '--lancer'}
if($Intro){$packArgs+='--intro'}
if($Obs){$packArgs+='--obs'}
if($Steps){$packArgs+='--steps'}
if($hall){$packArgs+='--hall'}
if($Stream){$packArgs+='--stream'}
if($Preview){$packArgs += @('--preview',$Preview)}
python -B "$g\native\pack.py" @packArgs
if($LASTEXITCODE){throw 'assets'}
$opts=@('run','--rm','--network','none','--mount',"type=bind,source=$n,target=/work",'--mount',"type=bind,source=$g,target=/work/game,readonly",'--workdir','/work')
foreach($part in 'Makefile','src','scripts','linker','third_party'){
    $opts+=@('--mount',"type=bind,source=$p\$part,target=/work/$part,readonly")
}
$opts+=$lock.image.reference
$ErrorActionPreference='Continue'
docker @opts make -j4 -f game/native/game.mk BUILD=Release "CAMPAIGN=$([int]$Campaign.IsPresent)" "HALL_CD=$([int]$Stream.IsPresent)" "HALL=$([int]$hall)" "DEV32=$([int]$Dev32.IsPresent)" "DEV8=$([int](!$Retail))" "MENU=$([int]$Menu.IsPresent)" "MARCUS=$([int]$Marcus.IsPresent)" "INTRO=$([int]$Intro.IsPresent)" "STEPS=$([int]$Steps.IsPresent)" "OBS=$([int]$Obs.IsPresent)" all > "$n\make.log" 2> "$n\make.err"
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
$exe="$n\out\helengine_ps1.ps-exe"
$checkArgs=@('--check-template',$exe)
if($Menu){$checkArgs+='--menu'}
if($Marcus){$checkArgs+='--marcus'}
if($Intro){$checkArgs+='--intro'}
if($Obs){$checkArgs+='--obs'}
if($Steps){$checkArgs+='--steps'}
if($hall){$checkArgs+='--hall'}
if($Stream){$checkArgs+='--stream'}
python -B "$g\native\gears.py" @checkArgs
if($LASTEXITCODE){throw 'Gears PC template'}
Get-Item -LiteralPath $exe | Select-Object FullName,Length
