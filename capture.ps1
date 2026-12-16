param([switch]$Video,[switch]$Retail,[switch]$Preview,[switch]$Menu,[switch]$Marcus,[switch]$Lancer,[switch]$Walk,[switch]$Play,[switch]$Match,[switch]$Obs,[switch]$CleanOnly,[switch]$Run,[switch]$Aim,[switch]$Cpu100,[switch]$Room,[switch]$Dom,[switch]$S02,[switch]$Fast,[switch]$Wretch,[switch]$Intro,[switch]$Steps,[switch]$Dev32,[switch]$Stream,[switch]$Door,[switch]$Compact)
if($Compact -and (!$Dev32 -or !$Steps)){throw 'Use -Compact com -Dev32 -Steps.'}
if($Door){
    if($Play -or $Dev32 -or $Stream -or $Room -or $Retail){throw 'Use -Door ou -Door -Cpu100.'}
    $Steps=$true
}
if($Stream -and (!$Dev32 -or ($Steps -and !$Compact))){throw 'Use -Dev32 -Stream ou -Dev32 -Steps -Compact -Stream.'}
$ErrorActionPreference='Stop'
function Invoke-EngrenagensFootageSync {
    # Profiles can record concurrently. Only one copy process should inspect
    # the archive and create missing PC/Drive files at a time.
    $mutex=[System.Threading.Mutex]::new($false,'Local\EngrenagensFootageSync')
    $owned=$false
    try {
        try { $owned=$mutex.WaitOne() }
        catch [System.Threading.AbandonedMutexException] { $owned=$true }
        python -B "$PSScriptRoot/tools/footage.py"
        if($LASTEXITCODE){throw 'Arquivo incompleto. Verifique o Drive e o servidor e repita tools/footage.py.'}
    } finally {
        if($owned){$mutex.ReleaseMutex()}
        $mutex.Dispose()
    }
}
$server=python -B "$PSScriptRoot\native\review_host.py"
if($LASTEXITCODE){throw "Configure ENGRENAGENS_SSH."}
if($Dev32){
    if($Play -or $Retail -or $Menu -or $Obs -or $Intro -or $CleanOnly){throw 'Use -Dev32 sozinho para o passeio no bloco de celas.'}
    $remote='dev/helworks/builds/helengine-ps1/engrenagens/oxide32'
    # The hall tour and replay have distinct executables and scanout logs.
    if($Steps){
        if($Compact){$remote+='-compact'}else{$remote+='-steps'}
        if($Cpu100){$remote+='1x'}
    }
    $base='C:\dev\helworks\builds\helengine-ps1\engrenagens'
    $native="$base\block32"
    $compactArgs=@()
    if($Compact){
        $native="$base\block32-compact"
        $compactArgs+='--compact'
    }
    if($Stream){
        $remote+='-stream'
        $native=if($Compact){"$base\block32-compact-stream"}else{"$base\block32-stream"}
    }elseif(!$Steps){
        $native="$base\block32-tour"
    }
    $profile=python -B "$PSScriptRoot/native/gears.py" --check-template "$native/out/helengine_ps1.ps-exe" --marcus --obs --steps --detect-hall @compactArgs
    if($LASTEXITCODE -or $profile -notin @('full','hall','stream','compact','compact-stream')){throw 'Dev32 template or Gears PC'}
    if($Stream.IsPresent -ne ($profile -in @('stream','compact-stream'))){throw 'Perfil de CD incorreto. Recompile o perfil escolhido.'}
    if($Compact.IsPresent -ne ($profile -in @('compact','compact-stream'))){throw 'Recompile a campanha com o perfil de poses selecionado.'}
    if($Steps -and $profile -notin @('full','compact','compact-stream')){throw 'Compile com -Dev32 -Steps para iniciar pela abertura.'}
    $tourArgs=@('--marcus','--walk','--lancer','--room','--steps','--block')
    if(!$Steps -and $profile -notin @('hall','stream')){throw 'Compile o passeio com -Dev32.'}
    if($profile -in @('hall','stream')){$tourArgs+='--hall'}
    Invoke-EngrenagensFootageSync
    ssh -o BatchMode=yes $server "mkdir -p $remote"
    if($LASTEXITCODE){throw 'SSH'}
    scp -q "$native/out/helengine_ps1.ps-exe" "${server}:$remote/dev32.exe"
    if($LASTEXITCODE){throw 'Template'}
    scp -q "$PSScriptRoot/native/review_profile.py" "$PSScriptRoot/tools/capture_oxide32.py" "$PSScriptRoot/tools/build_oxide32.py" "$PSScriptRoot/tools/engrenagens32.rs" "$PSScriptRoot/native/gears.py" "$PSScriptRoot/native/stream_pages.py" "$PSScriptRoot/native/hall_stream.py" "$PSScriptRoot/native/steps_stream.py" "${server}:$remote/"
    if($LASTEXITCODE){throw 'PSoXide inputs'}
    ssh -o BatchMode=yes $server "cd $remote && python3 -B build_oxide32.py && ./oxide32 --test"
    if($LASTEXITCODE){throw 'PSoXide 8+24'}
    $previousPyPath=$env:PYTHONPATH
    try {
        $env:PYTHONPATH="$base\ue3-audit\deps;$previousPyPath"
        $clockFlag=if($Cpu100){'--cpu100'}else{''}
        if($Steps){
            python -B "$PSScriptRoot/native/launch.py" $server "cd $remote && python3 -B capture_oxide32.py --steps $clockFlag" --marcus --walk --lancer --obs --steps --s02 --oxide @compactArgs
        }else{
            python -B "$PSScriptRoot/native/launch.py" $server "cd $remote && python3 -B capture_oxide32.py $clockFlag" @tourArgs
        }
        $code=$LASTEXITCODE
        $logName=if($Steps -and $Cpu100){'emulator100.log'}else{'emulator.log'}
        scp -q "${server}:$remote/emulator.log" "$native/$logName"
        if($code -or $LASTEXITCODE){throw 'PSoXide recording'}
    } finally {
        $env:PYTHONPATH=$previousPyPath
        Invoke-EngrenagensFootageSync
    }
    return
}
if($Steps){
    if($Play){$Room=$true}else{$Obs=$true; $S02=$true}
}
if($S02){
    if($Dom -or $Room){throw 'Use -S02, -S02 -Play ou -S02 -Obs.'}
    $Room=!($Obs -or $Cpu100)
}
if($Dom){
    if($Play -or $Room){throw 'Use -Dom sozinho ou -Room -Play para jogar.'}
    $Room=$true
}
if($Room){
    if($Run -or $Aim -or $Match -or $Obs -or $Cpu100 -or $CleanOnly){throw 'Use -Room ou -Room -Play.'}
    $Walk=$true
}
if($Cpu100){$Obs=$true}
if(!$PSBoundParameters.ContainsKey('Fast') -and !$Play -and ($Obs -or $Room)){$Fast=$true}
if($Fast -and ($Play -or !($Obs -or $Room -or $Wretch -or $Intro))){throw 'Use -Fast com um replay OBS ou percurso automatico da prisao.'}
if($Aim -and ($Run -or $Play -or $Obs -or $Match)){throw 'Use -Aim sozinho.'}
if($Run -and ($Play -or $Obs -or $Match)){throw 'Use -Run sozinho.'}
if($Run -or $Aim){$Walk=$true}
if($CleanOnly -and !$Obs -and !$Intro){throw 'Use -CleanOnly com -Obs ou -Intro.'}
if($Intro){
    if($Marcus -or $Lancer -or $Walk -or $Wretch -or $Obs -or $Room -or $Play){throw 'Use -Intro sozinho.'}
    $Marcus=$true
    $Fast=$true
}
if($Obs -and ($Play -or $Match)){throw 'Use -Obs sozinho.'}
if($Obs){$Walk=$true}
if($Play -and $Match){throw 'Escolha -Play ou -Match.'}
if($Play -or $Match){$Walk=$true}
if($Walk){$Lancer=$true}
if($Wretch){
    if($Marcus -or $Lancer){throw 'Use -Wretch sozinho.'}
    $Marcus=$true
    $Fast=$true
}
if($Lancer){$Marcus=$true}
python -B "$PSScriptRoot/native/gears.py"
if($LASTEXITCODE){throw 'Gears of War PC required'}
if($Marcus -and ($Menu -or $Retail -or $Preview)){throw 'Use -Marcus sozinho.'}
if($Menu -and ($Retail -or $Preview)){throw 'Use -Menu sem -Preview ou -Retail.'}
$b='C:\dev\helworks\builds\helengine-ps1\engrenagens'
$remote='dev/helworks/builds/helengine-ps1/engrenagens'
$game='bastiao'
$native="$b\native"
if(!$Retail){
    $profileName=if($Menu){'menu'}elseif($Walk){'walk'}elseif($Lancer){'lancer'}elseif($Marcus){'marcus'}elseif($Preview){'preview'}else{'dev8'}
    if($Obs){$profileName='obs'}
    if($Room){$profileName='room'}
    if($Dom){$profileName='dom'}
    if($Intro){$profileName='intro'}
    if($Wretch){$profileName='wretch'}
    if($S02){$profileName='s02'}
    if($Cpu100){$profileName='obs1x'}
    if($S02 -and $Obs){$profileName=if($Cpu100){'cross1x'}else{'cross'}}
    if($Steps){$profileName=if($Cpu100){'steps1x'}else{'steps'}}
    if($Door){$profileName=if($Cpu100){'door1x'}else{'door'}}
    $remote+="/$profileName"
    $b+="\$profileName"
    $native=$b
    if(($Lancer -and !$Obs) -or $Wretch){
        $native=Join-Path (Split-Path -Parent $b) 'marcus'
        New-Item -ItemType Directory -Force -Path $b | Out-Null
    }
    $game='dev8'
    if($Cpu100 -or $Room -or $S02){
        $native=Join-Path (Split-Path -Parent $b) $(if($Steps){'steps'}else{'obs'})
        New-Item -ItemType Directory -Force -Path $b | Out-Null
    }
}
if($Preview -and ($Video -or $Retail)){throw 'Use -Preview sozinho para conferir a imagem e a entrada no jogo.'}
Invoke-EngrenagensFootageSync
ssh -o BatchMode=yes $server "mkdir -p $remote"
if($LASTEXITCODE){throw 'SSH'}
scp -q "$native\out\helengine_ps1.ps-exe" "${server}:$remote/$game.exe"
if($LASTEXITCODE){throw 'PS-X EXE'}
scp -q "$PSScriptRoot\native\review_profile.py" "$PSScriptRoot\tools\capture.py" "$PSScriptRoot\native\gears.py" "${server}:$remote/"
if($LASTEXITCODE){throw 'capture scripts'}
if($Play){
    scp -q "$PSScriptRoot\tools\walk_window.py" "${server}:$remote/"
    if($LASTEXITCODE){throw 'interactive window'}
}
$flag=''
$files='titulo.png','jogo.png','abrigo.png','mira.png','flanco.png','metricas.png','eixos.png','digital.png','reconexao.png'
if($Video){$flag='--video'; $files='bastiao.mp4','dente.png','giro.png','pausa.png'}
if(!$Retail){
    $flag+=" --dev8"
    $files=if($Video){'dev8.mp4'}else{'cobertura.png','movimento.png'}
    if($Preview){$flag+=' --preview'; $files='preview.png','entrada.png'}
    if($Marcus){
        $flag='--dev8 --marcus --video'
        $files='marcus.mp4','idle.png','walk.png','run.png','roadie.png','kick.png','rise.png','headset.png'
        if($Intro){
            $flag+=' --intro'
            $files='opening.mp4'
            if($CleanOnly){$flag+=' --clean-only'; $files='opening-clean.mp4'}
        }
        if($Wretch){$flag+=' --wretch'; $files='wretch.mp4','clean.mp4'}
    }
    if($Walk){
        $flag+=' --walk'
        $files='walk.mp4','clean.mp4','forward.png','back.png','left.png','right.png','diagonal.png','idle.png'
        if($Room){$flag+=' --room'; $files='prison.mp4','prison-clean.mp4'}
        if($Dom){$flag+=' --dom'; $files='dom.mp4','dom-clean.mp4'}
        if($S02){$flag+=' --s02'; $files='passage.mp4','passage-clean.mp4'}
        if($Play){$flag+=' --play'; $files='session.mp4'}
        if($Run){$flag+=' --run'; $files='gaits.mp4','gaits-clean.mp4'}
        if($Aim){$flag+=' --aim'; $files='aim.mp4','aim-clean.mp4'}
        if($Obs){$flag+=' --obs'; $files='replay.mp4','clean.mp4'}
        if($CleanOnly){$flag+=' --clean-only'; $files='clean.mp4'}
        if($Cpu100){
            $flag+=' --cpu100'
            $files=if($CleanOnly){'cpu100-clean.mp4'}else{'cpu100.mp4','cpu100-clean.mp4'}
        }
        if($S02 -and $Obs){
            $stem=if($Cpu100){'passage100'}else{'passage800'}
            $files=if($CleanOnly){"$stem-clean.mp4"}else{"$stem.mp4","$stem-clean.mp4"}
        }
        if($Match){
            $flag+=' --match'
            $files='passarela.mp4','portao.mp4','passarela-clean.mp4','portao-clean.mp4'
        }
    }
    if($Menu){
        $flag='--dev8 --menu --video'
        $files='menu.mp4','title.png','main.png','campaign.png','newgame.png','casual.png','hardcore.png','insane.png','loading.png','options.png','controls.png','play.png','return.png'
    }
}
if($Steps){
    $flag+=' --steps'
    if(!$Play){
        $stem=if($Cpu100){'steps100'}else{'steps800'}
        if($Door){$flag+=' --door'; $stem=if($Cpu100){'door100'}else{'door800'}}
        $files=if($CleanOnly){"$stem-clean.mp4"}else{"$stem.mp4"}
    }
}
if($Fast){$flag+=' --fast'}
$remoteCommand="cd $remote && xvfb-run -a -s '-screen 0 640x480x24 -nolisten tcp' python3 -B capture.py $flag"
$previousPyPath=$env:PYTHONPATH
try {
    $deps='C:\dev\helworks\builds\helengine-ps1\engrenagens\ue3-audit\deps'
    if(Test-Path -LiteralPath "$deps\lzokay"){$env:PYTHONPATH="$deps;$previousPyPath"}
    $launchArgs=@($server,$remoteCommand)
    if($Fast){$launchArgs+='--fast'}
    if($Menu){$launchArgs+='--menu'}
    if($Marcus){$launchArgs+='--marcus'}
    if($Intro){$launchArgs+='--intro'}
    if($Steps){$launchArgs+='--steps'}
    if($Door){$launchArgs+='--door'}
    if($Wretch){$launchArgs+='--wretch'}
    if($Lancer){$launchArgs+='--lancer'}
    if($Walk){$launchArgs+='--walk'}
    if($Room){
        $launchArgs+='--room'
        if($Dom){$launchArgs+='--dom'}
        if($Play){$launchArgs+='--play'}
    }
    if($S02){$launchArgs+='--s02'}
    if($Match){$launchArgs+='--match'}
    if($Obs){$launchArgs+='--obs'}
    if($Cpu100){$launchArgs+='--cpu100'}
    python -B "$PSScriptRoot/native/launch.py" @launchArgs
} finally {
    $env:PYTHONPATH=$previousPyPath
}
$runCode=$LASTEXITCODE
scp -q "${server}:$remote/emulator.log" "$b\emulator.log"
$logCode=$LASTEXITCODE
Invoke-EngrenagensFootageSync
if($logCode -or $runCode){throw 'DuckStation'}
if($Obs){
    $review='dev/helworks/builds/helengine-ps1/engrenagens/comparador/data'
    $track=if($Door){'door.json'}elseif($Steps){'steps.json'}elseif($S02){'passage.json'}else{'obs.json'}
    scp -q "$b\$track" "${server}:$review/$track"
    if($LASTEXITCODE){throw 'Falha ao publicar a linha do tempo no comparador.'}
}
if($Video -and !$Retail -and !$Menu -and !$Preview -and !$Marcus){
    # Publish only a finished game capture that passed the controller checks.
    ssh -o BatchMode=yes $server "cd $remote && python3 -B ../comparador/app/import_capture.py cover dev8.mp4 --auto-cover"
    if($LASTEXITCODE){Write-Warning 'Gravacao pronta. Falha ao atualizar o comparador em #cover.'}
}
if(!$Retail){
    $pattern=if($Walk){'ENG_STATS|ENG_WALK peak'}else{'ENG_DEV8|CPU clock speed is set'}
    if($Intro){$pattern='ENG_INTRO|ENG_RELEASE|ENG_REUSE'}
    Get-Content "$b\emulator.log" | Select-String $pattern | ForEach-Object { $_.Line } | Select-Object -Last 9
}
foreach($file in $files){
    scp -q "${server}:$remote/$file" "$b\$file"
    if($LASTEXITCODE){throw $file}
}
if($Obs){
    $metrics=python -B "$PSScriptRoot/tools/obs_metrics.py" $b
    if($LASTEXITCODE){throw 'Falha ao ler o desempenho do replay.'}
    foreach($name in $metrics){
        if($name -notmatch '^metrics-[0-9a-f]{12}\.json$'){throw 'Nome de metricas invalido.'}
        scp -q "$b\$name" "${server}:$review/$name"
        if($LASTEXITCODE){throw 'Falha ao publicar o desempenho do replay.'}
    }
}
if($Video -and !$Retail -and !$Menu -and !$Preview -and !$Marcus){
    Invoke-EngrenagensFootageSync
}
