[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BuildRoot,
    [Parameter(Mandatory)][string]$Platform,
    [Parameter(Mandatory)][string]$Provider,
    [Parameter(Mandatory)][ValidateSet('big','little')][string]$Endian,
    [string]$Helworks='C:\dev\helworks'
)
$ErrorActionPreference='Stop'
$source="$Helworks\helengine\engine\vendor\csharpcodegen\codegen"
$cli="$source\bin\Release\net9.0\codegen.exe"
if(!(Test-Path -LiteralPath $cli)){
    $cli="$BuildRoot\compiler\codegen.exe"
    if(!(Test-Path -LiteralPath $cli)){
        dotnet publish "$source\codegen.csproj" -c Release --artifacts-path "$BuildRoot\sdk" -o "$BuildRoot\compiler" --disable-build-servers -m:1 -v:q
        if($LASTEXITCODE){throw 'Compilação do conversor C# da Helengine'}
    }
}
$prior=@($env:UseArtifactsOutput,$env:ArtifactsPath)
try {
    $env:UseArtifactsOutput='true'
    $env:ArtifactsPath="$BuildRoot\sdk"
    & $cli --cpp --project "$PSScriptRoot\tools\Campaign.csproj" --output "$BuildRoot\generated" --platform $Platform --endianness $Endian --runtime stl-lite --set codegen-use-exceptions=true --set codegen-use-std-chrono=false --set "codegen-runtime-provider-header=$Provider"
    if($LASTEXITCODE -or !(Test-Path -LiteralPath "$BuildRoot\generated\CampaignOpening.cpp")){
        throw 'Conversão da campanha em C#'
    }
} finally {
    $env:UseArtifactsOutput,$env:ArtifactsPath=$prior
}
