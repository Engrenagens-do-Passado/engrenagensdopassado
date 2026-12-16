# Harness de campanha

## Leitura local do quadro de PC

Para interpretar um quadro novo, use o modelo de visão local do HelenUI. O modo `--vision-only` precisa só dos pixels e do modelo. O modo `--vision` acrescenta os sinais do perfil de recortes na mesma linha. Os dois usam o relógio de 60 Hz da Campanha. Envie vários quadros por comando para carregar o modelo uma vez.

```powershell
$pc = 'C:\dev\helenui\artifacts\windows\gears-of-war-pc\GearsPc.exe'
$obs = 'C:\dev\helprojs\engrenagens\footage\obs'
& $pc campaign $obs 1571 4226 4292 4360 6716 7179 --vision-only
& $pc campaign $obs 4226 6025 7179 --vision --text
```

Em `vision`, confira a descrição em `scene`, o aviso em `prompt` e cada pessoa em `people`. As direções `torso` e `face` são independentes e relativas à tela. No quadro 4226, Dom está com o peito de frente e olha à direita. O campo `candidate` é uma hipótese apoiada em `cue`. Mesmo um JSON válido pode errar uma identidade em cena escura, como no quadro 4727. Use a sequência para avaliar movimentos. A opção `--text` acrescenta OCR independente.

Para consultar as amostras de visão já calculadas sem rodar o modelo outra vez, filtre o JSONL local pelo quadro. Cada linha corresponde a uma amostra de um trecho sem reconhecimento específico de pelo menos meio segundo.

```powershell
Get-Content 'C:\dev\helprojs\engrenagens\output\helenui\campanha-f4b3c5228738-v2-visao.jsonl' -Encoding UTF8 |
    ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { $_.frame -eq 6716 } |
    Select-Object -ExpandProperty vision
```

Para localizar mudanças na campanha já analisada, abra `C:\dev\helprojs\engrenagens\output\helenui\campanha-f4b3c5228738-v2.md` ou consulte o índice local abaixo. Cada intervalo inclui as duas pontas. Os números são os quadros da aba Campanha, inclusive os negativos das vinhetas.

```powershell
$leitor = 'C:\dev\helenui\tools\gears-of-war-pc\Read-Timeline.ps1'
$linha = 'C:\dev\helprojs\engrenagens\output\helenui\campanha-f4b3c5228738-v2.json'
& $leitor $linha -Motion -Links
& $leitor $linha -First 5900 -Last 9100
& $leitor $linha -Review -Limit 12 -Links
& $leitor $linha -Review -Limit 12 -Vision
& $leitor $linha -Text -First 4600 -Last 5000
```

O perfil reconhece vistas específicas de Marcus e Dom, da prisão, do pátio e do helicóptero. Use `-Motion` para localizar a abertura da cela, a virada de Dom, a abertura das portas duplas e a descida de Marcus atrás da barreira. Cada sequência exige três poses em ordem, sustentadas por pelo menos três quadros cada, na mesma gravação. Os intervalos delimitam as evidências visuais. Para medir a duração da animação, confira o vídeo. O quadro 9060 mostra a passagem já aberta (`door-open`).

O resumo junta reaparições de um sinal separadas por até 12 quadros e omite o HUD genérico. Use `-All` para preservar os intervalos exatos. A opção `-Review` sugere quadros para trechos ambíguos ou sem reconhecimento específico. `-Limit` distribui a seleção pelo intervalo solicitado. Omita o limite e acrescente `-All` para incluir todas as lacunas, mesmo as menores que meio segundo. A leitura das legendas é amostrada a cada 15 quadros e pode ter erros.

Para gerar de novo, escolha um destino JSON inédito em uma pasta existente. O comando confere as duas gravações por SHA-256 e passa todos os quadros pelo HelenUI. Os resultados locais ficam fora do Git.

```powershell
$novaLinha = 'C:\dev\helprojs\engrenagens\output\helenui\campanha-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.json'
& 'C:\dev\helenui\artifacts\windows\gears-of-war-pc\GearsPc.exe' timeline campaign 'C:\dev\helprojs\engrenagens\footage\obs' $novaLinha --text
```

Com `-Review -Vision`, o índice escolhe as amostras e o leitor volta às gravações para analisá-las. A descrição vale para o quadro selecionado. Para consultar só os sinais do perfil `C:\dev\helenui\gears-of-war-pc.json` sem carregar o modelo, omita as opções de visão. Cada linha de JSON identifica uma tela ou aviso em `screen` e pode indicar objetivos, HUD e trechos reconhecidos em `visible`.

```powershell
& 'C:\dev\helenui\artifacts\windows\gears-of-war-pc\GearsPc.exe' campaign 'C:\dev\helprojs\engrenagens\footage\obs' 4728 6025 7167 7327 8573 8965 --text
```

Uma tela `unknown` ainda pode ter sinais reconhecidos. Confira a imagem quando faltar evidência para responder à pergunta. O perfil cobre a interface em inglês e algumas vistas da prisão. A presença de um aviso não confirma o comando do jogador. Para preparar as referências locais ou consultar outro vídeo, veja `C:\dev\helenui\tools\gears-of-war-pc\README.md`.

## Replay de 2.064 comandos

Reserve uma pasta de trabalho pelo Sweet Storage e use o caminho absoluto em `$work`. Abra o PowerShell na raiz do projeto. Para repetir a validação completa, use o primeiro comando. Os demais selecionam um trecho da verificação.

```powershell
.\harness.ps1 -FullReplay -WorkRoot $work
.\harness.ps1 -FullReplay -WorkRoot $work -Console PS1 -Ps1Log $log
.\harness.ps1 -FullReplay -WorkRoot $work -Console N64
.\harness.ps1 -FullReplay -WorkRoot $work -Console Dreamcast
.\harness.ps1 -FullReplay -WorkRoot $work -Console GameCube
.\harness.ps1 -FullReplay -WorkRoot $work -Console Host
```

O perfil completo usa a campanha do DuckStation a 100% com 8 MiB, a simulação local e três diagnósticos nos emuladores isolados do Linux. No PS1, uma execução sem `-Ps1Log` grava, arquiva e publica um novo take. Para reaproveitar uma sessão, passe o caminho do `emulator.log` que contém `ENG_FLOW`, `ENG_REPLAY` e `ENG_ACTIONS` e mantenha os arquivos de medição na mesma pasta. Os outros diagnósticos apresentam os quadros no emulador e devolvem os contadores. A opção `Host` exercita os cálculos sem uma GPU.

### O que comparar

O jogo de PC é exigido na compilação e no lançamento. A harness prepara os modelos e as animações HELE em memória e valida o SHA-256 dos comandos convertidos da gravação das 15h32min45s. O analógico, o diálogo, a câmera dirigida, o evento de S02 e a interação com a porta usam o mesmo relógio de 30 Hz. A abertura tem 1.643 ticks. O primeiro comando do jogador vem depois dela.

O fechamento esperado é `controls=3346998816 state=4244293899`. A primeira soma cobre os oito bytes de cada comando. A segunda acumula 23 campos inteiros por tick, incluindo posição, direção, pesos de movimento, rota e parâmetros de câmera. O PS1 calcula os hashes mesmo entre dois desenhos. Os demais perfis exigem também 2.064 apresentações, presença das três áreas e dos dois personagens e a porta no estado final. Os hashes conferem a simulação. Eles não medem fidelidade visual, áudio ou desempenho em tempo real.

### Testes de controle e HUD

`ENG_FLOW opening=1643 stage=3` confirma a transferência de controle. A assinatura `ENG_ACTIONS mask=31 hud=317213414` cobre os estados do HUD, as legendas, as dicas, a câmera da conversa e o aviso sonoro de escolha. O cálculo usa cada tick da simulação. Os dois cliques esquerdos da gravação escolhem Combate e o jogador não dispara. A máscara acumula cinco verificações executadas com um jogador e um relógio separados.

| Bit | Verificação |
| --- | --- |
| 1 | Um disparo sem mirar mostra o retículo e consome uma unidade. |
| 2 | Após 30 ticks de mira e disparo, restam 294 unidades e 20 segmentos visíveis. |
| 4 | Treinamento mostra a pergunta e as duas respostas certas. Manter o gatilho da escolha não dispara. |
| 8 | Soltar e apertar novamente o gatilho permite disparar. |
| 16 | Mouse e controle escolhem os caminhos certos. Dois gatilhos simultâneos deixam a escolha em aberto. |

O perfil `Host` também confirma pausa, troca de analógicos, inversão, chegada a Dom pela posição e Treinamento sem abrir o salão de Combate. O perfil `-Campaign` continua aceitando as medições de streaming anteriores à inclusão de `ENG_ACTIONS`.

### Controle pelo emulador

Use os comandos abaixo para validar os adaptadores de entrada em sessões isoladas do Linux. O teste usa o mecanismo de controle do Flycast e o teclado virtual do servidor X privado do Dolphin. Confirma as cinco telas com A, aguarda o fim da abertura e envia A e X juntos. O resultado esperado é `ENG_PAD phase=3 actions=3 tick=1643`. O tick é o final da abertura, não a hora em que os botões foram apertados. A entrada gravada fica zerada nesse modo.

```powershell
.\replay.ps1 -WorkRoot $work -Console Dreamcast -CheckPad
.\replay.ps1 -WorkRoot $work -Console GameCube -CheckPad
```

Para jogar no desktop Linux, use `-Play` no lugar de `-CheckPad`. O mesmo lançador exige a instalação de PC no build e no início da sessão. As imagens armazenadas continuam bloqueadas. O menu e a apresentação nesses dois perfis são simplificados.

| Ação | Dreamcast | GameCube |
| --- | --- | --- |
| Confirmar ou voltar | A ou B | A ou B |
| Movimento e câmera | Analógico e direcional | Analógico e C-stick |
| Correr e interagir | A e X | A e X |
| Inspecionar e ver objetivo | Y e B | Y e Z |
| Mirar e disparar | L e R | L e R |
| Combate ou Treinamento | L ou R | L ou R |
| Pausar e retomar | Start | Start |

### Campanha no Dolphin

Mantenha o LOD de `steps_material.prepare(door=True)` do PS1, inclusive a vista parcial do salão antes da travessia. A sessão usa `CampaignFlow`, `CampaignMenu`, `CampaignOpening`, `Walk`, `CampaignTimeline` e `CampaignHud` compartilhados. O backend da Helengine lê os bancos por fase, desenha pelo GX e toca o áudio pelo ASND. A conversão de `campaign_video.prepare('gc')` usa HVID GX56 com blocos RGB565 de 4 × 4, 192 × 108 a 24 FPS e PCM16 mono big-endian a 23.040 Hz.

Reserve `$work` no MCP storage. Cada comando valida a instalação de PC e cria uma imagem bloqueada em `output/gamecube/campaign/game.gcm`. A sessão com recursos existe só em memória. O primeiro comando verifica o bloqueio no Dolphin. Use `-Play` para jogar no desktop Linux com o controle da tabela acima.

```powershell
.\gamecube.ps1 -Campaign -WorkRoot $work
.\gamecube.ps1 -Campaign -WorkRoot $work -CheckPad
.\gamecube.ps1 -Campaign -WorkRoot $work -Smoke
.\gamecube.ps1 -Campaign -WorkRoot $work -Video
```

`-Video` grava somente o Dolphin e sua saída privada no Linux. O lançador arquiva inclusive falhas com `tools/footage.py`. Use em `$log` o caminho `video-*.log` impresso por essa execução. Confira o resultado e a imagem antes de publicar.

```powershell
python -B tools/gc_review.py $log
python -B tools/gc_review.py $log --publish
node comparador/test_gamecube.js
```

O verificador confere os hashes do MP4 e da referência `09d4b41306a9`, os 2.064 comandos, a câmera, 45 transições na faixa do painel e 15 amostras do áudio contra a mistura de PC. O fim das duas faixas deve ultrapassar o último marcador da porta. A diferença entre as durações inclui o tempo que as filas de captura levam para encerrar. Use `audioOffsetsMs` para medir o sincronismo dentro da partida.

No [take fcf9738ec30a](http://localhost:8794/?emulator=dolphin&take=fcf9738ec30a#features/steps), confira Y no quadro 7177, o teto no 7327, a soltura em 7401 e o retorno em 7423. A reprodução começa na Epic. A mediana da jogabilidade foi de 30 FPS, com 13.992.584 bytes de RAM nessa fase e pico de 18.588.296 bytes nas vinhetas. O painel mostra as capacidades de EFB, cache de texturas e ARAM. Só a RAM principal tem medição de uso.

### Divisão por plataforma

| Perfil | Como obtém os dados | Renderização |
| --- | --- | --- |
| DuckStation | Lê do CD depois de confirmar a dificuldade. Solicita a gameplay durante a abertura e o salão antes da passagem. | Usa o menu e a campanha texturizados, com áudio e painel. |
| Gopher64 | Lê os pares de poses da ROM, fecha a trilha e reutiliza a área da abertura para a gameplay. | Usa a Helengine com Tiny3D e 4 MiB de RAM. |
| Flycast | Lê a imagem de sessão em memória e copia as poses usadas no quadro. | Usa a geometria e o renderizador PVR da Helengine. |
| Dolphin | Lê a imagem de sessão em memória e copia as poses usadas no quadro. | Usa `GameCubeDiagnosticFrame` do backend da Helengine para apresentar pelo GX. |

Os diagnósticos dos três últimos consoles começam no menu, navegam automaticamente até a dificuldade Hardcore e usam cores amostradas das texturas, sem áudio. Os limites de triângulos e subdivisões ficam em `native/campaign_mesh.py`. Os desenhos da abertura usam `CampaignOpening.cs` e `intro_motion.inc`. A gameplay compartilha a câmera, a composição das salas e as poses do PS1. Cada backend faz a projeção final e a submissão à GPU. Use `-Studios` ou `-Opening -N64` para avaliar o player HVID e a apresentação do port do N64.

### Validação de 16/12/2026

A sessão `continuous-campaign-20261216-215700-257` passou nos dois hashes de simulação e no do HUD, com CPU a 100%, 8 MiB, zero comandos perdidos e zero interrupções de áudio. O perfil completo dos outros três emuladores reproduziu a mesma sequência. O pico de memória do PS1 foi 4.982.696 bytes no carregamento, acima do alvo de 2 MiB. A entrada ao vivo passou pelo menu, pela abertura e pelo primeiro quadro de jogo no Flycast e no Dolphin.

Na execução anterior de 2.064 comandos, os quatro emuladores entregaram o controle no tick 1.643 e terminaram com os dois hashes acima. A sessão do DuckStation foi `continuous-campaign-20261216-213949-287`, com CPU a 100%, 8 MiB, zero comandos perdidos e zero interrupções de áudio. O salão ficou pronto no tick 2.198 da campanha, antes da entrada no tick 2.458.

| Emulador de diagnóstico | Quadros de gameplay | Triângulos enviados durante a caminhada |
| --- | ---: | ---: |
| Gopher64 | 2.064 | 1.683.168 |
| Flycast | 2.064 | 2.619.749 |
| Dolphin | 2.064 | 3.843.269 |

A contagem de triângulos é anterior ao recorte final de cada GPU. O perfil curto também passou no Gopher64 com 840 comandos, `controls=2216468728` e `state=3067241926`.

## Campanha contínua do Dreamcast

Use a pasta reservada no Sweet Storage em `$work`. Os dois primeiros comandos conferem o diagnóstico e a entrega do controle. O perfil `-Campaign` usa os materiais do PS1 com a porta interativa e o mesmo roteiro C#.

```powershell
.\replay.ps1 -WorkRoot $work -Console Dreamcast
.\replay.ps1 -WorkRoot $work -Console Dreamcast -CheckPad
.\harness.ps1 -WorkRoot $work -Hvid -Platform Dreamcast
.\dc.ps1 -Campaign -WorkRoot $work -Test
.\dc.ps1 -Campaign -WorkRoot $work -Video
```

O terceiro comando é opcional. O lançador converte e valida os filmes de PC automaticamente em `hvid\dreamcast`. A Helengine codifica quadros independentes DCVQ para o PVR a 256 × 128, 16∶9 e 15 fps. Cada pacote leva 1.470 amostras S16L mono a 22.050 Hz. O relógio da AICA controla os quadros e os ticks de 30 Hz. A abertura e a caminhada usam uma trilha contínua PCM de 8 bits, com vozes de rota e efeitos separados. O ELF contém a reserva bloqueada. A sessão com os recursos de PC só existe na memória.

Para jogar, substitua `-Test` por `-Play`. Na gravação, A confirma, o direcional seleciona Hardcore e L escolhe Combate. Compare com o [DuckStation de referência](http://localhost:8794/?emulator=duckstation&take=09d4b41306a9#features/steps@7177). No [Flycast](http://localhost:8794/?emulator=flycast#features/steps), Y acompanha o ponto de interesse nos ticks 1096 a 1207. Confira a pressão em [7177](http://localhost:8794/?emulator=flycast&take=43144642bb6a#features/steps@7177), o teto em [7327](http://localhost:8794/?emulator=flycast&take=43144642bb6a#features/steps@7327) e o retorno em [7423](http://localhost:8794/?emulator=flycast&take=43144642bb6a#features/steps@7423).

`-Video` captura apenas a janela do Flycast no Xvfb privado e o monitor de áudio exclusivo. O lançador arquiva o bruto antes da revisão. `tools/check_dc_campaign.py` mede as transições no MP4 e correlaciona o áudio com as amostras do jogo. `tools/dc_sync.py` ajusta os tempos em outro arquivo e verifica os hashes dos pacotes de cada faixa. O lançador arquiva também essa cópia. Após a inspeção visual, use o log da mesma execução em `$log` para publicar.

```powershell
python -B tools/check_dc_campaign.py $log --work $work --publish
node comparador/test_steps.js
```

O take `43144642bb6a` usa o log `output/dc/campaign-20261216-230128-7558912.log`. O painel mostra FPS, D para quadros descartados na fase, RAM em KiB, triângulos médios e tempo de desenho. A RAM mede do início da memória até o fim do heap, inclusive a reserva do ELF. A pilha acima do heap fica fora dessa conta. O relatório usa a disponibilidade do PVR e da AICA para medir seus picos. Os 15 descartes da caminhada ocorreram antes da escolha. O hash de controles é 3346998816 e o de estado é 4244293899.

## Vinhetas da campanha em HVID

Execute `.\harness.ps1 -Studios` para compilar e verificar a Epic e a Microsoft no Gopher64 com 4 MiB. Acrescente `-Video` para gravar o trecho e publicar as duas vinhetas na primeira faixa da Campanha. A opção `-Opening -N64` verifica a mesma sequência e continua até a entrega do controle na prisão. Use `.\n64.ps1 -Opening -Test` para testar o cartucho já compilado.

Os lançadores usam o catálogo, os hashes e a mistura de seis canais de `native/campaign_video.py`. A conversão acontece no lançamento. Para antecipá-la, use `.\harness.ps1 -Hvid -WorkRoot $work` na pasta da sessão, com `-Platform PS1` ou `-Platform N64` para escolher um único console. Cada pasta `hvid\ps1` e `hvid\n64` recebe `EPIC.HVD` e `MGS.HVD`. A harness verifica o perfil, os pacotes, o índice e a duração a partir do relógio dos arquivos Bink originais. Use a mesma pasta em `.\campanha.ps1 -WorkRoot $work` e `.\harness.ps1 -Studios -WorkRoot $work` para reaproveitar o material.

HVID é o contêiner. O PS1 recebe BS v2 a 320 × 240 e 15 fps com ADPCM da SPU. O perfil da Helengine N64 em `tools/harness/n64_movie.py` gera MPEG-1 a 256 × 144 e 24 fps com PCM16 big-endian. Ambos usam áudio mono a 22.050 Hz. No N64, `Nintendo64Hvid` valida cada pacote antes de iniciar o relógio de áudio. Duas janelas de 16 KiB alimentam o decodificador e o mixer do libdragon pelo `Nintendo64Movie`. O lançador preenche os dois espaços no cartucho em memória. `-Studios` deixa os espaços da cena e trilha da prisão sem conteúdo do jogo.

O registro `output/n64/Engrenagens-Studios.json` informa duração, quadros apresentados, descartes e ocupação dos arquivos. A conversão preserva 143 quadros da Epic e 212 da Microsoft. O campo DRAW fica em traços durante os vídeos porque a apresentação ocorre dentro do player. A primeira referência é o OBS `fd6bc7fb1dd6`. O índice desconta o tempo em que o emulador prepara a tela antes de aparecer a identificação de hardware. O bruto permanece completo.

O [artigo de Todd Meynink sobre o port de Resident Evil 2](https://ultra64.ca/files/other/Game-Developer-Magazine/GDM_September_2000_Achieving_Full-Motion_Video_on_the_Nintnedo_64.pdf) descreve o orçamento de cartucho e a divisão de trabalho entre CPU e RSP. Para medir o custo no Engrenagens, some os tamanhos de `EPIC.HVD` e `MGS.HVD` no registro. O espaço reservado na ROM fica em `native/n64_opening.py`.

## Abertura da campanha

No N64, `.\n64.ps1 -Opening -Test` passa das vinhetas ao título e reproduz seis comandos no menu a 30 Hz até a seleção de Hardcore. A e Start confirmam, B volta e o direcional ou o analógico navegam. Uma entrada real cancela a sequência automática. O adaptador lê os comandos da sessão, chama `CampaignMenu.Tick` e usa `CampaignFlow` para confirmar a dificuldade antes da leitura de `stage.bin`. A área do atlas do menu e a da cena ocupam o mesmo endereço. A Helengine libera a música e os seis efeitos antes de abrir a trilha da prisão.

Com `-Video`, a captura contínua vai da tela de título até o fim da cena. O relatório da sessão guarda cada comando do menu, os instantes da navegação e o pico de RDRAM por fase. Os pares do relógio usam os mesmos marcos de PC do PS1 para Campanha, Single Player, dificuldade, carregamento e abertura. O perfil `-Studios` continua independente do menu e da prisão. Verifique o contrato com `python -B tests/test_n64_menu.py`.

O endereço histórico [Campanha](http://localhost:8794/?emulator=gopher64#features/steps@2250) usa o relógio do OBS contínuo. A abertura ocupa o intervalo do quadro 1567 até antes do 4985. O jogo avança 1643 passos de 30 Hz. O comparador alinha o início e o fim do trecho de cada console e deixa o PC seguir sozinho fora dele.

1. Use `.\harness.ps1 -Opening` para conferir os blocos de atores, as poses e a câmera de `native/campaign_harness.py`. A função `opening()` carrega em memória a mesma cena que entra no disco do PS1 em `native/campaign.py`. O relatório contém números e assinaturas. Mantenha os pacotes do jogo e as conversões em memória.
2. Defina no C# de `codebase/CampaignOpening.cs` os eventos, a lente, a iluminação e os critérios de exibição. O conversor da Helengine compila `tools/Campaign.csproj` pelo perfil do N64. A inclusão de fontes do PS1 usa essas mesmas regras. Os arquivos `intro_layout.inc`, `intro_motion.inc` e `intro_overlay.inc` compartilham o acesso aos dados, as transformações e a composição das legendas.
3. Use `.\harness.ps1 -Opening -N64` para rodar o adaptador. O carregador conserva os índices das faces, divide as texturas CI8 em regiões de até 2048 bytes e ajusta a resolução quando necessário. O N64 carrega as poses por amostra e reproduz a mistura da abertura pela API de áudio da Helengine. `Nintendo64Renderer` apresenta as malhas e `Nintendo64Ui` desenha as legendas e a identificação de hardware.
4. Acrescente `-Video` para gravar e publicar uma prévia. O log identifica o trecho, os quadros apresentados e descartados e as onze legendas. Os arquivos `opening-<sessão>.json` em `output\n64` guardam os dados de cada take. `tools/footage.py` arquiva os dois vídeos e `tools/publish_campaign_segment.py` confere o hash, as faixas de áudio e vídeo e a referência antes de indexar o take. Para repetir a indexação, execute `python -B tools/publish_campaign_segment.py --remote $env:ENGRENAGENS_SSH n64 output/n64/opening-<sessão>.json` com o identificador numérico da captura.

### Painel do N64

O painel superior esquerdo usa o relógio emulado. Ele atualiza a cada meio segundo. Os traços iniciais indicam que a primeira medição ainda está em andamento. O canto superior direito identifica a configuração da máquina.

| Campo | Medição |
|---|---|
| FPS | Quadros efetivamente apresentados por segundo emulado, incluindo a espera entre apresentações. |
| RAM | Memória instalada menos espaço livre no heap em KiB. Inclui o sistema, os buffers e as alocações do jogo. A memória de vídeo é compartilhada. |
| TRIS | Média de triângulos enviados ao renderizador 3D por quadro apresentado. |
| DROP | Total acumulado de passos da cena que ficaram sem apresentação desde o início. |
| DRAW | Tempo médio em milissegundos desde a aquisição do buffer até o fim da apresentação. Inclui poses, desenho e espera pela conclusão da GPU. |

As linhas `ENG_STATS` do relatório de cada gravação guardam a mesma amostra. O campo `fps10` usa décimos de FPS e `draw_us` usa microssegundos.

## Primeiro trecho jogável

O trecho de referência é [Abertura e primeiros passos no DuckStation](http://localhost:8794/#features/steps-cut@4728). A primeira etapa do port cobre os 28 segundos em que o jogador está no controle. A abertura tem um relógio próprio.

## Rodar a referência

Na raiz do jogo, com o Gears de PC instalado, Python com as dependências do projeto e g++ com C++17, execute

```powershell
.\harness.ps1 -Frame 4728
.\harness.ps1 -Frame 4728 -N64
```

O segundo comando inclui o primeiro. Para o N64, use o backend local `helengine-n64`, a imagem Docker `helengine-n64-build` e o Gopher64 do Linux do projeto. A sessão roda em tela privada e não grava vídeo. Os dados do PC e o replay entram no cartucho somente na memória do lançador. Ao abrir a ROM sozinha, o teste deve ficar bloqueado.

O relatório `output\harness\steps.json` contém a identidade da cena, as assinaturas dos dados, os perfis de hardware e uma linha por passo em `trace`. Os valores de X e Z usam unidades de 1/64 da malha. Uma volta da câmera vale 65.536 unidades. O campo `yaw` preserva o comando e `camera` inclui a mudança de ombro durante a conversa.

A cada execução, `tools/steps_review.py` confere os dois vídeos arquivados com SHA-256, extrai a trilha do CSV local e confronta a simulação com 28 amostras do DuckStation. O registro estável em `tests/steps_duckstation.txt` preserva as linhas do log de 16/12/2026. Para conferir outra execução do mesmo perfil, passe `-Ps1Log caminho\emulator.log`.

| Marco | Quadro no recorte | Quadro no OBS inteiro | Passo do jogo |
|---|---:|---:|---:|
| Controle na cela | 3286 | 6562 | 0 |
| Encontro | 3690 | 6966 | 202 |
| Escolha | 4278 | 7554 | 496 |
| Combate | 4370 | 7646 | 542 |
| [Passagem](http://localhost:8794/#features/steps-cut@4728) | 4728 | 8004 | 721 |
| Retomada | 4776 | 8052 | 745 |
| Último passo | 4964 | 8240 | 839 |

Os quadros são numerados a partir de zero. Cada passo ocupa dois quadros de referência a 60 Hz. O recorte termina antes do quadro 4966. O quadro 4728 fica a 24,033 s do primeiro comando.

## Memória por fase

Cada adaptador escolhe as leituras, a antecipação de dados e a liberação de buffers. A harness usa `MemoryProfile(target, capacity)` em `native/campaign_memory.py`. Passe os valores em bytes. `summarize(samples, phases)` recebe pares de fase e medição de RAM. O relatório registra o maior valor observado em cada fase e `overTarget`. Uma fase ausente, fora de ordem ou acima da capacidade reprova a execução.

No Gopher64, o adaptador lê `ram_kib` de `ENG_FMV` e `ENG_STATS` no perfil de 4 MiB. As vinhetas e a abertura são medidas separadamente. O painel já inclui a memória de vídeo compartilhada.

No DuckStation, `measure(log, phases)` também confere a vida dos recursos usando `ENG_RESIDENCY phase=… tick=… ram=… live=… opening=… gameplay=…`. As fases são `menu`, `loading`, `opening` e `gameplay`. A meta é 2 MiB e o limite é 8 MiB. A RAM em uso exclui o espaço reutilizável da arena. O executável ainda reserva a arena completa. SPU e VRAM têm contadores próprios.

```powershell
.\harness.ps1 -Campaign -Ps1Log "$sessao\emulator.log"
```

A validação do PS1 cruza o log com `disc.json` da mesma pasta e grava `streaming.json`. O replay da [campanha](../CAMPANHA.md) executa essa etapa automaticamente. O perfil de câmera com `-Interest -Ps1Log` também confere esses limites se o log incluir a telemetria por fase. A seleção de Combate e a entrada do salão são contadas a partir da caminhada. Some o tick de entrega do controle para comparar esses eventos com o relógio da campanha.

## Acompanhar o evento do salão

O [Q na campanha](http://localhost:8794/#features/steps@7177) usa o OBS das 15h32min45s. O quadro 4985 corresponde ao primeiro comando. O caso longo usa 2.064 ticks a 30 Hz, com dois quadros de PC por tick. Use o log da mesma execução do DuckStation para comparar os valores da câmera desenhada com a simulação.

```powershell
.\harness.ps1 -Interest -Frame 7240
.\harness.ps1 -Interest -Frame 7240 -Ps1Log "$sessao\emulator.log"
```

Para conferir todos os ticks a 100%, use um log de `campanha.ps1 -Replay -TraceCamera`. O perfil comum registra a câmera quando há desenho. Entre desenhos, o modo detalhado mede os valores com a mesma função de câmera, com custo adicional de saída de log.

O primeiro comando valida a gravação e repete a simulação com a pressão atrasada e sem apertar R3. O segundo exige amostras de câmera antes, durante e depois de R3, todos os ticks com efeito ativo e cada início e fim de vibração. Em `output/harness/interest.json`, `actor` traz posição, matriz de rotação e alvo no instante selecionado. `deviceSamples` conta as amostras da simulação e `renderedSamples` conta as desenhadas. Um PS1 a 100% pode executar várias atualizações entre dois desenhos. Os dois campos e `motorsReady` ficam nulos sem log. A negociação do protocolo não mede o movimento físico dos motores. O relatório fica fora do Git.

| Marco | Quadro OBS | Tick jogável |
|---|---:|---:|
| Aviso do ponto de interesse | 7123 | 1069 |
| Início de Q nesta gravação e origem de S02 | 7177 | 1096 |
| Primeiro tremor | 7285 | 1150 |
| Impacto sobreposto ao primeiro tremor | 7327 | 1171 |
| Último tremor | 7381 | 1198 |
| Soltura | 7401 | 1208 |
| Fim da vibração | 7411 | 1213 |
| Retorno da câmera | 7423 | 1219 |

Em `native/interest.py`, a trajetória do King Raven e o ponto vinculado ao ator 3379 usam curvas Matinee distintas. A harness confere posição e orientação durante 884 ticks e o evento `fox1`. A câmera usa o campo de visão de 50 graus do pacote. A origem da cena foi alinhada à gravação 27 ticks após o aviso, independentemente de R3. O desenho do helicóptero e a destruição do teto ainda estão pendentes.

Em `native/scene_shakes.py`, os atrasos de Kismet e os parâmetros de `WarfareGame.u` alimentam `CameraShakeTimeline` da Helengine pelo adaptador `tools/CameraTrack.cs`. As fases aleatórias têm sementes fixas para comparar plataformas. O impacto de dano assume a passagem do jogador pela área atingida na rota gravada. O pacote POI2 usa 2.504 bytes no espaço de comandos já reservado, com 55 posições e 120 amostras de câmera e controle. No quadro 7327, `mask=3` indica dois eventos de câmera simultâneos. Em `native/scene_rumble.py`, os motores conservam a duração das próprias curvas.

## LOD por modelo

Para testar as trocas na primeira sala, execute

```powershell
.\harness.ps1 -Frame 3482 -Lod 'heater=texture','door=lod2'
```

No quadro 3482 a escolha automática é o aquecedor em billboard e a porta em `lod1`. O comando acima monta também uma segunda versão com o aquecedor na parede e a porta em `lod2`. As duas usam a mesma câmera. No quadro 4728, as duas peças já ficaram para trás.

| Peça | Cortes de profundidade iniciais | lod0 | lod1 | lod2 | billboard | texture |
|---|---|---:|---:|---:|---:|---:|
| `heater` | 200, 320, 450, 700 | 628 | 386 | 136 | 2 | 0 |
| `door` | 120, 215, 285 | 576 | 322 | 250 | 2 | — |

Os números de cada nível são triângulos adicionais à sala. Os cortes usam a profundidade do centro da peça ao longo do eixo de visão, em unidades do mapa. A margem inicial de oito unidades evita alternância quando a câmera oscila no limite. A escolha `behind` só ocorre quando a esfera que envolve a peça passou toda para trás da câmera. Os demais níveis indicam profundidade. A visibilidade nas laterais da tela e a oclusão ainda dependem do renderizador.

No relatório `output\harness\steps.json`, consulte

- `lods.heater.changes` e `lods.door.changes` para localizar os quadros de troca e suas profundidades.
- `trace[tick].lods` para reproduzir a escolha automática com a margem acumulada.
- `s01.auto` e, ao usar `-Lod`, `s01.forced` para comparar triângulos, bytes RGBA e SHA-256 dos assets HELE da primeira sala. As texturas são medidas antes da conversão de formato, paleta e alinhamento do console. O relatório não inclui os assets.

Para preparar um perfil, passe uma sequência de `Prop` a `StepsLods` em `native/steps_lods.py`. Cada peça exige um ator e uma projeção independente de `Room`. Cada `Detail` define nome, limite da textura e tamanho do agrupamento de vértices. Zero mantém a malha de origem. Um valor positivo simplifica a malha. `None` monta um billboard vertical que acompanha o giro da câmera. Um `receiver` acrescenta a última faixa na textura de uma superfície paralela e alinhada. A porta inclinada preserva a silhueta separada da parede.

Um perfil pode dispensar todas as malhas das duas peças. Com os módulos de `native` no caminho do lançador, use

```python
from steps_lods import Detail, Prop, StepsLods

scene = StepsLods((
    Prop('heater', 3188, (), (), receiver='windows'),
    Prop('door', 3026, (), (Detail('sprite', 48, None),)),
))
choices = scene.select(row)
parts = scene.compose(row, choices)
```

Use uma linha de `trace` como `row`. Nos próximos passos, passe a seleção anterior a `scene.select(row, choices)`. Cada parte produz modelos, materiais e texturas HELE em memória via `part.assets()`. A harness compara a composição no computador. O PS1 gravado conserva os dados de referência e a ROM de diagnóstico do N64 continua verificando o replay. Rode `.\verify.ps1 -Room` para testar a leitura das variantes na Helengine.

## Adicionar uma plataforma

1. Use `native/steps_material.py` no lançador após a verificação da instalação. `prepare()` produz em memória o personagem, a prisão, o salão, o companheiro e os comandos. `check()` confere o conjunto da referência. O salão gravado tem 96 superfícies. O PS1 em desenvolvimento chama `prepare(door=True)` para incluir a porta nova. Preserve os dados no formato do jogo até a conversão pelo adaptador da plataforma.
2. Reutilize `codebase/Walk.cs`, `native/path_motion.inc`, `native/obs_motion.inc` e `native/steps_camera.inc`. O esqueleto, as poses e a interface estão em `steps_rig.inc`, `steps_pose.inc`, `steps_glyphs.inc` e `steps_prompt.inc`. A plataforma trata o arranjo dos bytes, a memória, a renderização e o áudio com a Helengine.
3. Compile `native/steps_probe.inc` no alvo, como em `native/n64.cpp`. Alimente `advance` com uma entrada de oito bytes por passo. Use a mesma simulação que alimenta a imagem. A assinatura cumulativa inclui a posição, pose, escolha e câmera. `verify_probe` exige os marcos da tabela e o encerramento do replay. O controle termina em `2216468728` e o estado em `3067241926`.
4. Escolha o perfil de `native/review_profile.py` a partir da configuração aplicada ao emulador. Use `label` para a interface nativa e `filter` na revisão em FFmpeg. Registre `ENG_BUILD` com o emulador e o mesmo texto. A marca branca no canto superior direito identifica a CPU configurada, a RAM e os bancos de memória disponíveis. FPS e uso da memória continuam em contadores separados.
5. Ao renderizar a cena real, conte os passos apresentados e os descartados. Registre `ENG_SCENE` seguido da identidade da cena e dos campos `presented` e `dropped`. A ROM de diagnóstico não emite esse registro. Grave apenas a janela do jogo no Linux e preserve a gravação bruta. Para a revisão dos 28 segundos, use H.264 com 840 imagens a 30 fps e o nome `steps-<sessão numérica>.mp4`.
6. Rode `python -B tools/footage.py` e confirme os três SHA-256. Use `python -B tools/check_steps_take.py caminho-do-mp4-arquivado --log log-da-mesma-execução --data pasta-de-metadados`. O teste confere o perfil, a cena, a trilha, o vídeo e o hash do nome. O comparador lê `metrics-<hash>.json` da pasta `data` junto aos demais registros. Somente publique após conferir o visual no emulador. O log comprova a execução da lógica e os contadores declarados pelo port. A revisão visual continua necessária.

## Perfis de revisão

| Emulador | CPU configurada | RAM | Vídeo e outros bancos |
|---|---|---|---|
| DuckStation | 100% | 2 MiB | VRAM 1 MiB, SPU 512 KiB |
| DuckStation | 100% ou 800% | 8 MiB | VRAM 1 MiB, SPU 512 KiB |
| PSoXide | 100% ou 800% | 32 MiB | VRAM 1 MiB, SPU 512 KiB |
| [Gopher64](https://www.copetti.org/writings/consoles/nintendo-64/) | 100% | 4 MiB | Vídeo compartilhado, Expansion Pak desligado |
| [Flycast](https://mc.pp.se/dc/hw.html) | 100% | 16 MiB | VRAM 8 MiB, AICA 2 MiB |
| [Dolphin](https://www.copetti.org/writings/consoles/gamecube/) | 100% | 24 MiB | EFB 2 MiB, texturas 1 MiB, ARAM 16 MiB |

O percentual acompanha o multiplicador da CPU emulada. A velocidade de reprodução do navegador e a duração da gravação não alteram esse valor. Os vídeos antigos conservam a identificação original.
