param([switch]$Prepare,[switch]$SceneOnly)
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
python -B "$g/native/gears.py"
if($LASTEXITCODE){throw 'Gears of War PC required'}
$e='C:\dev\helworks\helengine'
$p=$e+'-ps1'
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
Set-Location -LiteralPath $p
$env:MSBUILDDISABLENODEREUSE='1'
$env:DOTNET_CLI_USE_MSBUILD_SERVER='0'
$rev=(git -C $e rev-parse HEAD).Trim()
$cli="$b\sdk\bin\helengine.buildcli\debug"
function Invoke-ManagedBuild([string]$Name,[string]$ProjectPath){
    dotnet build $ProjectPath --artifacts-path "$b\sdk" -m:1 --disable-build-servers -p:RunAnalyzers=false -v:q *> "$b\$Name.log"
    if($LASTEXITCODE){Get-Content "$b\$Name.log" -Tail 12;throw $Name}
}
New-Item -ItemType Directory -Path "$b\registry","$b\generated-core","$b\native" -Force | Out-Null
if($Prepare){
    Invoke-ManagedBuild builder "$p\builder\helengine.ps1.builder.csproj"
    Invoke-ManagedBuild cli "$e\tools\build-cli\helengine.buildcli.csproj"
    dotnet publish "$e\engine\vendor\csharpcodegen\codegen\codegen.csproj" -c Release --artifacts-path "$b\codegen" -o "$cli\codegen" --disable-build-servers -m:1 -v:q *> "$b\codegen.log"
    if($LASTEXITCODE){throw 'codegen'}
}
Invoke-ManagedBuild author "$g\tools\Author.csproj"
dotnet "$b\sdk\bin\Author\debug\Engrenagens.dll" $g $rev "$b\native"
if($LASTEXITCODE){throw 'scene'}
if($SceneOnly){return}
$env:HELENGINE_SOURCE_ROOT=$e
$env:HELENGINE_ENGINE_USER_SETTINGS_ROOT="$b\registry"
$env:HELENGINE_BUILD_WORKSPACE_ROOT="$b\workspace"
$env:HELENGINE_BUILD_CONFIGURATION='Debug'
$env:HELENGINE_BUILD_PROFILE='release'
$env:HELENGINE_BUILD_CACHE_ROOT=$null
$env:HELENGINE_PS1_REPOSITORY_ROOT=$p
$env:HELENGINE_PS1_BUILD_RUN_ROOT="$b\native"
$env:UseArtifactsOutput='true'
$env:ArtifactsPath="$b\sdk"
@{platforms=@(@{engineVersion="1.0.0+$rev";platformId='ps1';displayName='PlayStation';builderAssemblyPath="$b\sdk\bin\helengine.ps1.builder\debug\helengine.ps1.builder.dll";playerSourceRootPath=$p;generatedCoreCppRootPath="$b\generated-core";pluginManifestPath=''})} | ConvertTo-Json -Depth 6 | Out-File "$b\registry\platforms.json" -Encoding utf8
$ErrorActionPreference="Continue"
dotnet "$cli\helengine.buildcli.dll" --default-font-source C:\Windows\Fonts\arial.ttf --project "$g\project.heproj" --build ps1 --build-profile release --output "$b\package" > "$b\cook.log" 2> "$b\cook.err"
if($LASTEXITCODE){Get-Content "$b\cook.log" -Tail 10; Get-Content "$b\cook.err" -Tail 12;throw 'cook'}
Get-ChildItem "$b\package" -Filter *.ps-exe -Recurse
