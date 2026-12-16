# Harness de campanha

## Vinhetas da campanha em HVID

Execute `.\harness.ps1 -Studios` para compilar e verificar a Epic e a Microsoft no Gopher64 com 4 MiB. Acrescente `-Video` para gravar o trecho e publicar as duas vinhetas na primeira faixa da Campanha. A opção `-Opening -N64` verifica a mesma sequência e continua até a entrega do controle na prisão. Use `.\n64.ps1 -Opening -Test` para testar o cartucho já compilado.

Os lançadores usam o catálogo, os hashes e a mistura de seis canais de `native/campaign_video.py`. A conversão acontece no lançamento. Para antecipá-la, use `.\harness.ps1 -Hvid -WorkRoot $work` na pasta da sessão, com `-Platform PS1` ou `-Platform N64` para escolher um único console. Cada pasta `hvid\ps1` e `hvid\n64` recebe `EPIC.HVD` e `MGS.HVD`. A harness verifica o perfil, os pacotes, o índice e a duração a partir do relógio dos arquivos Bink originais. Use a mesma pasta em `.\campanha.ps1 -WorkRoot $work` e `.\harness.ps1 -Studios -WorkRoot $work` para reaproveitar o material.

HVID é o contêiner. O PS1 recebe BS v2 a 320 × 240 e 15 fps com ADPCM da SPU. O perfil da Helengine N64 em `tools/harness/n64_movie.py` gera MPEG-1 a 256 × 144 e 24 fps com PCM16 big-endian. Ambos usam áudio mono a 22.050 Hz. No N64, `Nintendo64Hvid` valida cada pacote antes de iniciar o relógio de áudio. Duas janelas de 16 KiB alimentam o decodificador e o mixer do libdragon pelo `Nintendo64Movie`. O lançador preenche os dois espaços no cartucho em memória. `-Studios` deixa os espaços da cena e trilha da prisão sem conteúdo do jogo.

O registro `output/n64/Engrenagens-Studios.json` informa duração, quadros apresentados, descartes e ocupação dos arquivos. A conversão preserva 143 quadros da Epic e 212 da Microsoft. O campo DRAW fica em traços durante os vídeos porque a apresentação ocorre dentro do player. A primeira referência é o OBS `fd6bc7fb1dd6`. O índice desconta o tempo em que o emulador prepara a tela antes de aparecer a identificação de hardware. O bruto permanece completo.

O [artigo de Todd Meynink sobre o port de Resident Evil 2](https://ultra64.ca/files/other/Game-Developer-Magazine/GDM_September_2000_Achieving_Full-Motion_Video_on_the_Nintnedo_64.pdf) descreve o orçamento de cartucho e a divisão de trabalho entre CPU e RSP. Para medir o custo no Engrenagens, some os tamanhos de `EPIC.HVD` e `MGS.HVD` no registro. O espaço reservado na ROM fica em `native/n64_opening.py`.

## Abertura da campanha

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

## Acompanhar o evento do salão

O [Q na campanha](http://localhost:8794/#features/steps@7177) usa o OBS das 15h32min45s. O quadro 4985 corresponde ao primeiro comando. O caso longo usa 2.064 ticks a 30 Hz, com dois quadros de PC por tick. Use o log da mesma execução do DuckStation para comparar os valores da câmera desenhada com a simulação.

```powershell
.\harness.ps1 -Interest -Frame 7240
.\harness.ps1 -Interest -Frame 7240 -Ps1Log "$sessao\emulator.log"
```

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
