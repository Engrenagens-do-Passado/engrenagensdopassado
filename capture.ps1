param([switch]$Video,[switch]$Retail,[switch]$Preview,[switch]$Menu)
$ErrorActionPreference='Stop'
python -B "$PSScriptRoot/native/gears.py"
if($LASTEXITCODE){throw 'Gears of War PC required'}
if($Menu -and ($Retail -or $Preview)){throw 'Use -Menu sem -Preview ou -Retail.'}
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
$server='helena@192.168.15.12'
$remote='dev/helworks/builds/helengine-ps1/engrenagens'
$game='bastiao'
$native="$b\native"
if(!$Retail){
    $profileName=if($Menu){'menu'}elseif($Preview){'preview'}else{'dev8'}
    $remote+="/$profileName"
    $b+="\$profileName"
    $native=$b
    $game='dev8'
}
if($Preview -and ($Video -or $Retail)){throw 'Use -Preview sozinho para conferir a imagem e a entrada no jogo.'}
ssh -o BatchMode=yes $server "mkdir -p $remote"
if($LASTEXITCODE){throw 'SSH'}
scp -q "$native\out\helengine_ps1.ps-exe" "${server}:$remote/$game.exe"
if($LASTEXITCODE){throw 'PS-X EXE'}
scp -q "$PSScriptRoot\tools\capture.py" "$PSScriptRoot\native\gears.py" "${server}:$remote/"
if($LASTEXITCODE){throw 'capture scripts'}
$flag=''
$files='titulo.png','jogo.png','abrigo.png','mira.png','flanco.png','metricas.png','eixos.png','digital.png','reconexao.png'
if($Video){$flag='--video'; $files='bastiao.mp4','dente.png','giro.png','pausa.png'}
if(!$Retail){
    $flag+=" --dev8"
    $files=if($Video){'dev8.mp4'}else{'cobertura.png','movimento.png'}
    if($Preview){$flag+=' --preview'; $files='preview.png','entrada.png'}
    if($Menu){
        $flag='--dev8 --menu --video'
        $files='menu.mp4','title.png','main.png','campaign.png','newgame.png','casual.png','hardcore.png','insane.png','loading.png','options.png','controls.png','play.png','return.png'
    }
}
$run="cd $remote && xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' python3 capture.py $flag"
$previousPyPath=$env:PYTHONPATH
try {
    $deps='C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps'
    if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previousPyPath"}
    $launchArgs=@($server,$run)
    if($Menu){$launchArgs+='--menu'}
    python -B "$PSScriptRoot/native/launch.py" @launchArgs
} finally {
    $env:PYTHONPATH=$previousPyPath
}
$runCode=$LASTEXITCODE
scp -q "${server}:$remote/emulator.log" "$b\emulator.log"
if($LASTEXITCODE -or $runCode){throw 'DuckStation'}
if($Video -and !$Retail -and !$Menu -and !$Preview){
    # Publish only a finished game capture that passed the controller checks.
    ssh -o BatchMode=yes $server "cd $remote && python3 -B ../comparador/app/import_capture.py cover dev8.mp4 --auto-cover"
    if($LASTEXITCODE){Write-Warning 'Gravacao pronta. Falha ao atualizar o comparador em #cover.'}
}
if(!$Retail){
    Get-Content "$b\emulator.log" | Select-String 'ENG_DEV8|CPU clock speed is set' | ForEach-Object { $_.Line } | Select-Object -Last 9
}
foreach($file in $files){
    scp -q "${server}:$remote/$file" "$b\$file"
    if($LASTEXITCODE){throw $file}
}
