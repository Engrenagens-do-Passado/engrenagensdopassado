[CmdletBinding(DefaultParameterSetName='Build')]
param(
    [Parameter(ParameterSetName='Build')][switch]$Prepare,
    [switch]$Campaign,
    [switch]$CheckPad,
    [string]$WorkRoot="$PSScriptRoot\builds\gamecube",
    [Parameter(ParameterSetName='Play',Mandatory)][switch]$Play,
    [Parameter(ParameterSetName='Smoke',Mandatory)][Alias('Test')][switch]$Smoke,
    [Parameter(ParameterSetName='Video',Mandatory)][switch]$Video,
    [string]$Server,
    [string]$Image="$PSScriptRoot\output\gamecube\game.gcm"
)
$ErrorActionPreference='Stop'
$g=$PSScriptRoot
$e='C:\dev\helworks\helengine'
$p="$e-gc"
$Image=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Image)
if($Campaign){
    if(!$PSBoundParameters.ContainsKey('Image')){$Image="$g\output\gamecube\campaign\game.gcm"}
    if($CheckPad -and ($Play -or $Smoke -or $Video)){throw 'Use -CheckPad separadamente.'}
    & "$g/tools/gc_campaign.ps1" -WorkRoot $WorkRoot -Image $Image -Server $Server -Play:$Play -CheckPad:$CheckPad -Smoke:$Smoke -Video:$Video
    return
}
if($CheckPad){throw 'Use -Campaign -CheckPad.'}
if($Play -or $Smoke -or $Video){
    if(!$Server -or $Video){
        $configured=python -B "$PSScriptRoot\native\review_host.py"
        if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
        if(!$Server){$Server=$configured}
    }
    if($Video){
        if($Server -ne $configured){throw 'Use the project Linux host for archived captures.'}
        python -B "$g\tools\footage.py"
        if($LASTEXITCODE){throw 'Verifique as copias das gravacoes anteriores.'}
    }
    $previousPath=$env:PYTHONPATH
    try {
        $deps='C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps'
        if(Test-Path "$deps\lzokay"){$env:PYTHONPATH="$deps;$previousPath"}
        $mode=if($Smoke){'--smoke'}elseif($Video){'--video'}else{'--play'}
        python -B "$g\native\gamecube.py" $mode $Image --server $Server
        if($LASTEXITCODE){throw 'Dolphin'}
    } finally {
        $env:PYTHONPATH=$previousPath
        if($Video){
            python -B "$g\tools\footage.py"
            if($LASTEXITCODE){throw 'Confira o arquivo de gravacoes. O original continua no Linux.'}
        }
    }
    return
}
python -B "$g\native\gears.py"
if($LASTEXITCODE){throw 'Gears of War PC required'}
$b=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($WorkRoot)
$rev=(git -C $e rev-parse HEAD).Trim()
if($LASTEXITCODE){throw 'Helengine'}
$cli="$b\sdk\bin\helengine.buildcli\debug"
$builder="$b\sdk\bin\helengine.gamecube.builder\debug\helengine.gamecube.builder.dll"
New-Item -ItemType Directory -Force "$b\registry","$b\generated-core" | Out-Null
function Invoke-GameCubeBuildStep([string]$Name,[string[]]$Arguments){
    # Codegen writes nonfatal warnings to stderr on Windows PowerShell.
    $ErrorActionPreference='Continue'
    dotnet @Arguments > "$b\$Name.log" 2> "$b\$Name.err"
    if($LASTEXITCODE){
        Select-String -LiteralPath "$b\$Name.log","$b\$Name.err" -Pattern 'failed:|error:|error [A-Z]+[0-9]+:' | Select-Object -First 6
        Get-Content "$b\$Name.log" -Tail 12
        Get-Content "$b\$Name.err" -Tail 20
        throw "GameCube $Name ($b\$Name.log, $b\$Name.err)"
    }
}
$environment=@{
    MSBUILDDISABLENODEREUSE='1'
    DOTNET_CLI_USE_MSBUILD_SERVER='0'
    HELENGINE_SOURCE_ROOT=$e
    HELENGINE_ENGINE_USER_SETTINGS_ROOT="$b\registry"
    HELENGINE_BUILD_WORKSPACE_ROOT="$b\workspace"
    HELENGINE_BUILD_CONFIGURATION='Debug'
    HELENGINE_BUILD_PROFILE='release'
    HELENGINE_BUILD_CACHE_ROOT="$b\cache"
    HELENGINE_GAMECUBE_REPOSITORY_ROOT=$p
    HELENGINE_GAMECUBE_WIT_PATH=$null
    UseArtifactsOutput='true'
    ArtifactsPath="$b\sdk"
}
$saved=@{}
Push-Location -LiteralPath $p
try {
    foreach($key in $environment.Keys){
        $saved[$key]=[Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key,$environment[$key])
    }
    $flags=@('--artifacts-path',"$b\sdk",'-m:1','--disable-build-servers','-p:RunAnalyzers=false','-v:q')
    if($Prepare -or !(Test-Path $builder) -or !(Test-Path "$cli\codegen\codegen.exe")){
        Invoke-GameCubeBuildStep builder (@('build',"$p\builder\helengine.gamecube.builder.csproj")+$flags)
        Invoke-GameCubeBuildStep codegen @('publish',"$e\engine\vendor\csharpcodegen\codegen\codegen.csproj",'-c','Release','--artifacts-path',"$b\codegen",'-o',"$cli\codegen",'--disable-build-servers','-m:1','-v:q')
    }
    Invoke-GameCubeBuildStep cli (@('build',"$g\tools\GameCubeBuild.csproj","-p:GameCubeCliRoot=$cli")+$flags)
    Invoke-GameCubeBuildStep author (@('build',"$g\tools\Author.csproj")+$flags)
    Invoke-GameCubeBuildStep scene @("$b\sdk\bin\Author\debug\Engrenagens.dll",$g,$rev)
    Invoke-GameCubeBuildStep checks (@('build',"$g\tests\GameCube.csproj","-p:EngineBin=$b\sdk\bin\Author\debug")+$flags)
    Invoke-GameCubeBuildStep pad @("$b\sdk\bin\GameCube\debug\GameCube.dll")
    python -B "$g\tests\test_gamecube.py"
    if($LASTEXITCODE){throw 'GameCube launcher'}
    @{platforms=@(@{
        engineVersion="1.0.0+$rev";platformId='gamecube';displayName='GameCube'
        builderAssemblyPath=$builder;playerSourceRootPath=$p
        generatedCoreCppRootPath="$b\generated-core";pluginManifestPath=''
    })} | ConvertTo-Json -Depth 6 | Out-File "$b\registry\platforms.json" -Encoding utf8
    Invoke-GameCubeBuildStep cook @("$cli\GameCubeBuild.dll","$env:WINDIR\Fonts\arial.ttf",'--project',"$g\project.heproj",'--build','gamecube','--build-profile','release','--output',"$b\package")
    $disc="$b\package\game.gcm"
    python -B "$g\native\gamecube.py" --check $disc
    if($LASTEXITCODE){throw 'Imagem GameCube sem bloqueio de sessao'}
    New-Item -ItemType Directory -Force (Split-Path -Parent $Image) | Out-Null
    Copy-Item -LiteralPath $disc -Destination $Image -Force
    Get-Item -LiteralPath $Image | Select-Object FullName,Length
} finally {
    Pop-Location
    foreach($key in $saved.Keys){[Environment]::SetEnvironmentVariable($key,$saved[$key])}
}
