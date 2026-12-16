param([switch]$Room)
$ErrorActionPreference='Stop'
python -B "$PSScriptRoot/tests/test_gears.py"
if($LASTEXITCODE){throw 'Gears PC runtime checks'}
python -B "$PSScriptRoot/tests/test_dc.py"
if($LASTEXITCODE){throw 'Dreamcast launcher'}
python -B "$PSScriptRoot/tests/test_n64.py"
if($LASTEXITCODE){throw 'Cartucho N64'}
python -B "$PSScriptRoot/tests/test_campaign_video.py"
if($LASTEXITCODE){throw 'Vídeos HVID da campanha'}
python -B "$PSScriptRoot/tests/test_n64_menu.py"
if($LASTEXITCODE){throw 'Menu N64 da campanha'}
python -B "$PSScriptRoot/tests/test_steps_harness.py"
if($LASTEXITCODE){throw 'Referência de Steps e perfis de hardware'}
python -B "$PSScriptRoot/tests/test_campaign_replay.py"
if($LASTEXITCODE){throw 'Replay da campanha'}
python -B "$PSScriptRoot/tests/test_menu.py"
if($LASTEXITCODE){throw 'Menu PS1 fora do renderizador da Helengine'}
$build='C:\dev\helworks\builds\helengine-ps1\engrenagens\tests'
dotnet build "$PSScriptRoot\tests\Logic.csproj" -c Release --artifacts-path $build -m:1 --disable-build-servers -v:q
if($LASTEXITCODE){throw 'Compilacao dos testes'}
dotnet "$build\bin\Logic\release\Logic.dll"
if($LASTEXITCODE){throw 'Falha de simulacao'}
if($Room){
    dotnet build "$PSScriptRoot\tests\CheckLods.csproj" -c Release --artifacts-path $build -m:1 --disable-build-servers -v:q
    if($LASTEXITCODE){throw 'Leitores de assets da Helengine'}
    $previousPath=$env:PYTHONPATH
    $previousCheck=$env:HELENGINE_LOD_CHECK
    try {
        $env:HELENGINE_LOD_CHECK="$build\bin\CheckLods\release\CheckLods.dll"
        $deps=Join-Path (Split-Path $build -Parent) 'ue3-audit\deps'
        if(Test-Path $deps){$env:PYTHONPATH="$deps;$previousPath"}
        foreach($test in 'test_prison_lods','test_game_content','test_campaign_interest','test_scene_rumble','test_campaign_harness','test_steps_lods','test_dom_lods','test_wretch','test_prison_ps1','test_intro','test_steps_audio'){
            python -B "$PSScriptRoot/tests/$test.py"
            if($LASTEXITCODE){throw $test}
        }
    } finally {
        $env:PYTHONPATH=$previousPath
        $env:HELENGINE_LOD_CHECK=$previousCheck
    }
}
