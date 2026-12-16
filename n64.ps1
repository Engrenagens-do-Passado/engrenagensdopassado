[CmdletBinding()]
param(
    [Alias('Steps')][switch]$Test,
    [switch]$Opening,
    [Alias('Interest')][switch]$Campaign,
    [switch]$FullCampaign,
    [switch]$Studios,
    [switch]$CheckPad,
    [switch]$Video,
    [string]$Server,
    [string]$HvidRoot,
    [string]$Helworks='C:\dev\helworks',
    [string]$BuildRoot="$PSScriptRoot\builds\n64\steps-harness"
)
$ErrorActionPreference='Stop'
if($FullCampaign){$Campaign=$true}
if($Campaign){
    if($Studios -or $CheckPad){throw 'Use -Campaign sem -Studios ou -CheckPad.'}
    $Opening=$true
}
if($Studios){$Opening=$true}
if($CheckPad){$Opening=$true;$Test=$true}
if($Video){$Opening=$true;$Test=$true}
$g=$PSScriptRoot
$platform="$Helworks\helengine-n64"
$rom="$g\output\n64\Engrenagens.z64"
$profile=@()
$makeProfile='CAMPAIGN=0'
if($Opening){
    $rom="$g\output\n64\Engrenagens-Campanha.z64"
    $profile=@('--opening')
    if($HvidRoot){$profile+=@('--hvid-root',$HvidRoot)}
    if($Studios){$profile+='--studios'}
    if($CheckPad){$profile+='--check-pad'}
    if($Campaign){$profile+='--campaign'}
    if($FullCampaign){
        $profile+='--full-campaign'
        $rom="$g\output\n64\Engrenagens-Campanha-2064.z64"
    }
    if($Video){$profile+='--video'}
    $makeProfile='CAMPAIGN=1'
}
if($Test){
    if(!$Server){
        $configured=python -B "$PSScriptRoot\native\review_host.py"
        if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
        if(!$Server){$Server=$configured}
    }
    if($Video){
        python -B "$g\tools\footage.py"
        if($LASTEXITCODE){throw 'Verifique as cópias das gravações anteriores.'}
    }
    $previous=$env:PYTHONPATH
    try {
        $deps="$Helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps"
        if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previous"}
        $env:PYTHONPATH="$platform\tools\harness;$env:PYTHONPATH"
        python -B "$g\native\n64.py" test $rom --host $Server --helworks $Helworks @profile
        if($LASTEXITCODE){throw 'Falha na harness do Nintendo 64.'}
    } finally {
        $env:PYTHONPATH=$previous
        if($Video){
            python -B "$g\tools\footage.py"
            if($LASTEXITCODE){throw 'Arquivo da abertura do N64 incompleto'}
        }
    }
    if($Video){
        $manifest=if($Studios){'Engrenagens-Studios.json'}else{[IO.Path]::GetFileNameWithoutExtension($rom)+'.json'}
        python -B "$g\tools\publish_campaign_segment.py" --remote $Server n64 "$g\output\n64\$manifest"
        if($LASTEXITCODE){throw 'Falha ao indexar a abertura na Campanha'}
    }
    return
}
$work="$BuildRoot\probe"
if($Opening){
    $work="$BuildRoot\opening-hvid"
    $compiler="$g/output/n64/n64_frames.exe"
    if($FullCampaign){
        $work="$BuildRoot\campaign-2064"
        $compiler="$g/output/n64/n64_frames-2064.exe"
    }
    New-Item -ItemType Directory -Force -Path "$g\output\n64" | Out-Null
    g++ -O3 -std=c++20 "-I$platform/src" "-I$platform/tests/stubs" "$g/native/n64_frames.cpp" `
        "$platform/src/platform/n64/Nintendo64VertexPacking.cpp" -o $compiler
    if($LASTEXITCODE){throw 'N64 geometry compiler'}
    & "$g\campaign-codegen.ps1" -BuildRoot $work -Platform n64 -Endian big -Provider 'platform/n64/Nintendo64RuntimeProvider.hpp' -Helworks $Helworks
}
python -B "$g\native\n64.py" pack $work @profile
if($LASTEXITCODE){throw 'Dados N64'}
$opts=@('run','--rm','--network','none',
    '--mount',"type=bind,source=$work,target=/out",
    '--mount',"type=bind,source=$platform\src,target=/engine/src,readonly",
    '--mount',"type=bind,source=$platform\Makefile,target=/engine/Makefile,readonly",
    '--mount',"type=bind,source=$g\native,target=/game/native,readonly",
    '--mount',"type=bind,source=$g\codebase,target=/game/codebase,readonly",
    '--workdir','/out','helengine-n64-build','make','-j4','-f','/game/native/n64.mk',
    'SOURCE_DIR=/engine/src',$makeProfile,"FULL_CAMPAIGN=$([int]$FullCampaign.IsPresent)",'engrenagens.z64')
docker @opts
if($LASTEXITCODE){throw 'Build nativo do Nintendo 64'}
python -B "$g\native\n64.py" check "$work\engrenagens.z64" @profile
if($LASTEXITCODE){throw 'Cartucho N64 inválido.'}
New-Item -ItemType Directory -Force -Path "$g\output\n64" | Out-Null
Copy-Item -LiteralPath "$work\engrenagens.z64" -Destination $rom
Get-Item -LiteralPath $rom | Select-Object FullName,Length
