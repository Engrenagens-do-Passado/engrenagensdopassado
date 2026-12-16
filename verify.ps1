$ErrorActionPreference='Stop'
python -B "$PSScriptRoot/tests/test_gears.py"
if($LASTEXITCODE){throw 'Gears PC runtime checks'}
$build='C:\dev\helworks\builds\helengine-ps1\engrenagens\tests'
dotnet build "$PSScriptRoot\tests\Logic.csproj" -c Release --artifacts-path $build -m:1 --disable-build-servers -v:q
if($LASTEXITCODE){throw 'Compilacao dos testes'}
dotnet "$build\bin\Logic\release\Logic.dll"
if($LASTEXITCODE){throw 'Falha de simulacao'}
