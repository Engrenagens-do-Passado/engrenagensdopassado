# Engrenagens do Passado

## Decisões de arquitetura

**Escopo e prioridade.** Engrenagens do Passado é um demake completo do Gears of War original na Helengine. A meta é atender a todas as plataformas que a engine suporta hoje. Priorize PlayStation 1, depois Nintendo 64, Dreamcast e GameCube, nessa ordem.

Use a versão original de PC como fonte principal dos recursos e referência de jogabilidade e tempos na harness compartilhada.

**Use primeiro a Helengine.** Antes de implementar uma funcionalidade, procure a API existente no Core e no backend da plataforma, os testes e um uso real no Demo Disc. Reutilize o caminho da engine. Se faltar uma capacidade, implemente essa funcionalidade na Helengine, com teste de regressão, e faça o Engrenagens consumi-la. Recursos específicos de plataforma pertencem ao respectivo backend da Helengine, como `helengine-ps1`, `helengine-n64`, `helengine-dc` e `helengine-gc`. Mantenha no jogo as regras, os dados, a identidade visual e a composição das telas.

Não crie subsistemas paralelos no jogo, nem como alternativa silenciosa quando a API da engine estiver ausente. Ao encontrar duplicação, identifique qual caminho deve ser compartilhado e migre os consumidores. Preserve o trabalho simultâneo dos demais agentes.

Mantenha este registro no Git. Ao aceitar ou substituir uma decisão, atualize a regra aplicável e acrescente uma entrada com data, motivo, componentes afetados e como verificar. Antes de entregar, confira se a implementação e os testes ainda seguem as decisões vigentes. Uma decisão precisa estar acessível a quem abrir uma sessão nova.

### Registro

- **2026-12-16 · Contêiner HVID compartilhado.** Para converter cada filme da instalação original no lançamento ou antecipar a conversão, use o catálogo e a mistura de áudio em `native/campaign_video.py`. Mantenha cabeçalho, pacotes, CRC e índice no Helvideo. Cada plataforma define os codecs aceitos. O PS1 usa BS v2 e ADPCM da SPU. O N64 usa MPEG-1 e PCM16 big-endian no mesmo contêiner e lê os arquivos com `Nintendo64Hvid` da Helengine. Evite duplicar os filmes como faixas soltas na ROM. Confira com `.\harness.ps1 -Hvid -WorkRoot $work`, `python -B tests/test_campaign_video.py` e `.\harness.ps1 -Studios -WorkRoot $work`.

- **2026-12-16 · Referência de PC.** Para comparar cada port com o jogo original, use a instalação de PC validada e os comandos gravados nela. Confira a versão indicada no README com `gerar-rom.ps1 -Verificar` e a reprodução com `harness.ps1`.

- **2026-12-16 · Escopo do demake.** O jogo inteiro orienta a harness compartilhada e os ports. A abertura é o primeiro trecho implementado. Ao atualizar o README em inglês, mantenha a ordem das plataformas e confira os alvos disponíveis em `gerar-rom.ps1` antes de descrever as builds atuais.

- **2026-12-16 · Configuração privada do comparador.** Mantenha endereços da rede de testes fora do Git. Os lançadores usam `ENGRENAGENS_SSH` ou o arquivo local descrito no README. Os links de revisão usam localhost. Confira com `python -B tests/test_review_host.py` e verifique o índice antes de publicar.

- **2026-12-16 · Entrada da campanha e vídeo no N64.** Por decisão do usuário, o link simples `#features/steps` e o reinício começam nas vinhetas da Epic e da Microsoft. O quadro 1571 fica disponível por link direto. Para preservar a procedência de cada captura, o comparador usa o vídeo gravado no console selecionado e deixa visíveis os intervalos sem gravação. O N64 usa `Nintendo64Hvid` e `Nintendo64Movie` da Helengine com as mesmas fontes validadas por `native/campaign_video.py`. Confira com `.\harness.ps1 -Studios`, `python -B tests/test_campaign_harness.py` e `node comparador/test_steps.js`.

- **2026-12-16 · Geração da campanha.** O ponto de entrada `gerar-rom.ps1` seleciona a instalação de PC e delega a cada backend a construção da imagem bloqueada. Mantenha o executável, os pacotes e os filmes sob a mesma validação utilizada no lançamento. Confira o README, `-Verificar` e as duas opções de `-Plataforma` antes de ampliar o suporte.

- **2026-12-16 · Modelos HELE da campanha.** A abertura e a caminhada precisam usar os mesmos leitores da Helengine para que os ports recebam geometria e clipes verificáveis. Importe os dados locais com `native/game_content.py` e `native/character_content.py`. Em `tools/GameContent.cs`, serialize com a precisão do host e carregue pelo `ContentManager`. O adaptador recebe os dados carregados, inclusive os canais dos clipes. Preserve a falha se faltar uma dependência, o bloqueio sem o jogo instalado e a importação exclusivamente em memória. Confira com `.\verify.ps1 -Room`. Use `ENG_TRACE_CONTENT=1` no lançador para registrar os identificadores da importação. Em [Campanha](http://localhost:8794/#features/steps), comece pela Epic e pela Microsoft. O fade da prisão permanece em [@1571](http://localhost:8794/#features/steps@1571).

- **2026-12-16 · Painel de desempenho do N64.** Para comparar as versões da campanha, use `Nintendo64FrameStats` da Helengine após cada apresentação e `Nintendo64Ui` para desenhar o painel no alto à esquerda. `codebase/CampaignPanel.cs` define a formatação. Use a RAM compartilhada uma única vez e mantenha as capacidades do aparelho no canto direito. Confira com `python -B tests/test_n64.py`, os testes nativos de `helengine-n64` e `.\harness.ps1 -Opening -N64 -Video`. Compare as linhas `ENG_STATS` com o painel do mesmo take.

- **2026-12-16 · Abertura da campanha em várias plataformas.** Escreva as regras da cena em C# em `codebase/CampaignOpening.cs`. O PS1 usa a mesma inclusão de fontes de `Walk.cs`. No N64, `campaign-codegen.ps1` usa o conversor C# da Helengine. Ambos recebem a mesma abertura de `native/campaign_harness.py` para conservar as malhas, a câmera e os tempos de fala. O N64 adapta a apresentação e a memória em `native/n64_opening.py` e `native/n64_opening.cpp`. Confira com `python -B tests/test_campaign_harness.py` e `.\harness.ps1 -Opening -N64`. O perfil `-Video` mantém cada bruto e cada prévia com nome próprio.

- **2026-12-16 · Material histórico.** Preserve inclusive tentativas incompletas na pasta local, na biblioteca Linux, no volume de mídia do servidor e no Drive montado. A validação de uma build não afeta o arquivamento. Verifique as contagens de SHA-256 com `python -B tools/footage.py` e o histórico em Campanha.

- **2026-12-16 · Tremores da câmera.** Mantenha a leitura de Kismet, os parâmetros de S02 e a escolha de fases em `native/scene_shakes.py`. Use `CameraShakeTimeline` do Core da Helengine para compor os eventos pelo relógio da cena. Preserve os dois canais de vibração, o movimento e a interface independentes da câmera. Confira a sobreposição com `.\harness.ps1 -Interest -Frame 7327 -Ps1Log $log`, inclusive com R3 solto na simulação de controle.

- **2026-12-16 · Câmera de evento.** Na rota Combate, Q ou R3 acompanha o ponto de interesse ativo. O relógio do salão avança mesmo com o botão solto. Compartilhe a trilha Matinee de S02 em `native/interest.py`, a simulação em `Walk.cs` e a câmera de Steps. Confira a pressão tardia e a volta da câmera com `.\harness.ps1 -Interest -Ps1Log $log`. A referência de 840 ticks e o caso de abertura do N64 continuam independentes.

- **2026-12-16 · Início da campanha no PS1.** Use `-Campaign` ou `-Menu -Steps` para a [partida contínua](CAMPANHA.md). A Helengine reproduz Epic e Microsoft em ordem pelo `Ps1HvidPlayer` e carrega menu e prisão por `Ps1DiscStream`. A escolha de dificuldade abre a cena de Steps no quadro zero e entrega o controle no tick 1643. Preserve os perfis isolados de comparação. Monte o CD apenas em memória com a instalação local e valide a sessão interativa com `python -B tools/check_campaign.py <pasta-da-sessao>`.

- **2026-12-16 · Vídeo padrão da campanha.** Para medir a CPU sem overclock, grave o replay do PS1 e selecione a última captura sincronizada a 100% e 8 MiB. Preserve `-Cpu800`, os links com `?take=` e os vídeos históricos. As vinhetas devem usar o perfil do take. Confira com `node comparador/test_steps.js`.

- **2026-12-16 · LOD por peça na harness de Steps.** Para comparar plataformas na mesma câmera, mantenha os cortes por modelo e a composição de S01 em `native/steps_lods.py`. Use a regra de faixas de `native/detail.py` e os modelos, materiais e texturas da Helengine via `native/prison_lods.py`. Ao incorporar uma peça à textura, remova sua geometria e preserve a superfície sem a peça para a volta. O relatório separa os custos de origem da memória usada no console. Confira com `python -B tests/test_steps_lods.py` e `.\harness.ps1 -Frame 3482 -Lod 'heater=texture','door=lod2'`. Preserve a assinatura do replay e os dados do PS1 gravado.

- **2026-12-16 · Efeitos de seleção no PS1.** Siga os eventos de `DefaultWarSkin.SoundCues` em `WarfareUISkin.upk` e resolva `FirstNode` no pacote local `Interface_Audio.upk`. Por exemplo, `Clicked` usa `MenuChoose01Cue`, cuja amostra é `MenuChoose02`. Use `Ps1SpuStereoBank` da Helengine para os efeitos estéreo e preserve a voz 23 da música. Confira os dois sentidos da navegação, confirmação, retorno e os dois sentidos dos ajustes com `tools/check_menu_audio.py` no vídeo do perfil `-Menu`.

- **2026-12-16 · Música e memória do menu de PS1.** Em `-Menu`, use a fila `Ps1HvidAudio` da Helengine e o codificador de `native/steps_audio.py` para tocar `Music_Menu` da instalação local. O menu controla volume, repetição e pausa durante a partida. Conte `Ps1HvidAudio::RingBytes` uma única vez na SPU, inclusive durante a pausa. Apenas as texturas enviadas à GPU entram em `sceneVram`. Confira no log `ENG_MENU_MUSIC` e `ENG_MEMORY`, no painel de **Video Settings → Show Stats** e em **Audio Settings → Music**. A faixa e os dados da sessão ficam fora do Git.

- **2026-12-16 · Memória do passeio no PS1.** A entrada direta usa só os descritores da sala, as texturas e o ambiente sonoro. O perfil de CD lê páginas pelo `Ps1DiscStream` da Helengine. A sala reaproveita a memória de transferência para duas listas de desenho após o encerramento do DMA. Uma lista compartilhada aumentou o tempo das 600 poses. Confira com `C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1 -Case Tour` e compare as assinaturas da imagem e do áudio.

- **2026-12-16 · GameCube no comparador.** A aba Dolphin mostra a partida de Bastião com controles próprios para preservar o quadro do OBS da prisão. `tools/dolphin.py` grava apenas a janela isolada e a saída de áudio do jogo. Reserve o nome `bastiao-*.mp4` para os takes com vídeo e áudio verificados. `tools/footage.py` guarda tentativas incompletas em Brutos. Confira com `.\gamecube.ps1 -Video` e `node comparador/test_steps.js` no ambiente com Chrome e Playwright.

- **2026-12-16 · Prévia do Flycast no comparador.** Bastião e a abertura da prisão são cenas diferentes. A aba Dreamcast mantém a prévia de Bastião em um player independente da referência, sem sobreposição ou comandos do PS1. O modo `.\dc.ps1 -Video` lê o quadro emulado em `native/dc_linux.py` e usa `tools/footage.py` para arquivar o MP4. Confira com `python -B tests/test_dc.py`, `python -B comparador/test_server.py` e `node comparador/test_steps.js`. Em `?emulator=flycast#features/steps@4728`, reproduzir Bastião deve manter o PC pausado no quadro 4728.

- **2026-12-16 · Referência de Steps para os ports.** A escolha de Bastião para o N64 foi substituída porque a comparação exige a prisão do DuckStation de 8 MiB no quadro 4728. Use a [harness](tools/steps_harness.md), o material de `native/steps_material.py`, os comandos de `native/obs.py` e a câmera e simulação compartilhadas em `native/steps_*.inc`, `native/path_motion.inc`, `native/obs_motion.inc` e `codebase/Walk.cs`. `.\harness.ps1 -N64` confere primeiro a referência e depois o cartucho de diagnóstico do Gopher64. Preserve a distinção entre o teste de lógica e uma gravação de jogo. Para habilitar outra aba de Steps, valide o vídeo e o log da mesma execução com `tools/check_steps_take.py`.

- **2026-12-16 · Identificação das builds de revisão.** Para distinguir o overclock da velocidade de reprodução, cada build de revisão exibe no canto superior direito a CPU configurada em porcentagem e as capacidades de RAM, vídeo e demais memórias aplicáveis. `native/review_profile.py` concentra os perfis. Use essa mesma informação nos lançadores, na interface da harness e nas cópias de revisão. Mantenha os brutos intactos. Verifique com `python -B tests/test_steps_harness.py` e com uma revisão a 100% e outra a 800%.

- **2026-12-16 · Passagem para o salão.** Para manter a perspectiva ao cruzar a porta, a vista do salão e a sala completa usam a mesma malha da Helengine gerada por `native/prison_block.py`. O adaptador `native/prison.py` reduz as subdivisões à distância e aproveita o espaço livre nas páginas de textura. `native/prison.inc` verifica a visibilidade pela abertura e `native/steps.inc` troca o nível de detalhe após a travessia. Confira a profundidade, o encaixe do batente e os limites do pacote com `.\verify.ps1 -Room` e assista ao trecho de 1:18 a 1:22 em `#features/steps`.

- **2026-12-16 · Áudio de `-Steps`.** A abertura e o controle compartilham a fila `Ps1HvidAudio` da Helengine para manter a música contínua sem reservar toda a trilha na SPU. O lançador prepara os sons dos pacotes locais em `native/steps_audio.py`. A sequência das falas, a escolha de rota e a liberação das amostras ficam em `native/steps_audio.inc`. Confira com `python -B tests/test_steps_audio.py` e `python -B tools/check_steps_audio.py caminho-do-take.mp4 --log emulator.log` usando o replay de Combate do mesmo take.

- **2026-12-16 · Menu do PS1.** O menu usa o renderizador 2D da Helengine para que as correções de emissão de comandos beneficiem também o Demo Disc. A navegação, o conteúdo, as coordenadas e as transições ficam em `native/menu.inc`. A API nativa `Ps1UiBatch` encaminha o desenho ao `Ps1RasterRenderer` no mesmo quadro que o jogo abriu. O Core usa esse mesmo renderizador via `Ps1RenderManager2D`. Rode `python -B tests/test_menu.py` ou `.\verify.ps1`. No perfil `-Menu`, confira os três modos de mistura, a ordem das camadas e a volta da partida ao menu.

## Arquivo de gravações

**Toda footage do projeto é material histórico.** Guarde todas as tentativas, inclusive falhas, testes da harness, bugs, takes incompletos, versões substituídas, brutos, revisões, recortes e capturas do jogo. O resultado da validação só determina a identificação do take. Nunca apague, sobrescreva, descarte ou use uma versão nova para substituir os arquivos de uma gravação anterior. Ao interromper ou falhar uma execução, finalize a gravação quando possível e execute o arquivamento mesmo se o teste falhar. Preserve o original mesmo se a verificação, a publicação ou uma cópia falhar. Na aba Campanha, mantenha o histórico de tentativas e identifique as parciais.

Cada gravação deve permanecer no projeto, no arquivo de mídia do servidor e no Google Drive. A biblioteca do comparador no Linux fica em um disco separado e também precisa ser preservada.

- No projeto, use `C:\dev\helprojs\engrenagens\footage`.
- No servidor, use `S:\videos\Engrenagens\footage` em `media_8tb_1`. Se o volume estiver desmontado, use `T:\videos\Engrenagens\footage` em `media_8tb_3`. No Linux as raízes são `/mnt/media_8tb_1` e `/mnt/media_8tb_3`. Só grave com o volume montado. Repita a sincronização quando S voltar.
- Para o comparador no Linux, preserve `~/dev/helprojs/engrenagens/footage`.
- No Google Drive, use `G:\My Drive\Engrenagens\footage`.

Execute `python -B tools/footage.py` depois de cada captura e antes de reutilizar qualquer caminho de saída. O lançador `capture.ps1` integra essa rotina. Para perfis novos, acrescente a origem à lista em `tools/footage.py`. Use nomes com data, perfil e hash. Não substitua gravações anteriores. Confira SHA-256 em todas as cópias e mantenha os originais das gravações. Se um destino estiver indisponível, guarde os originais, informe a pendência e repita a sincronização. A leitura pelo Drive montado confirma a cópia no cliente. Só afirme que a nuvem terminou de sincronizar se tiver verificado isso no serviço.

Grave apenas o jogo no emulador isolado do Linux. Preserve a harness e a transmissão. Exclua o longplay de referência, pacotes do Gears e arquivos pessoais do arquivo de gravações. Mantenha vídeos, imagens, assets e executáveis fora do Git.

## Instalação do Gears

Cada perfil jogável exige a instalação local do Gears of War para PC no build e na execução. Carregue os recursos em memória pelo lançador. O executável em disco deve continuar bloqueado quando aberto sozinho.

## Temporários

Use o MCP `storage` para temporários dos agentes. Solicite uma pasta com `request_folder`, registre seu caminho e vencimento, renove quando necessário e use apenas o caminho fornecido em `C:\sweet-temp`. Não improvise outra pasta se o serviço falhar. Ao concluir, preserve os resultados duráveis nos destinos apropriados e cancele somente a sua própria reserva descartável. Não esvazie a Lixeira.
