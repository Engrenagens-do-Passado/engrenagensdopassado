# Engrenagens

## Decisões de arquitetura

**Use primeiro a Helengine.** Antes de implementar uma funcionalidade, procure a API existente no Core e no backend da plataforma, os testes e um uso real no Demo Disc. Reutilize o caminho da engine. Se faltar uma capacidade, implemente essa funcionalidade na Helengine, com teste de regressão, e faça o Engrenagens consumi-la. Recursos específicos do PS1 pertencem ao backend helengine-ps1. Mantenha no jogo as regras, os dados, a identidade visual e a composição das telas.

Não crie subsistemas paralelos no jogo, nem como alternativa silenciosa quando a API da engine estiver ausente. Ao encontrar duplicação, identifique qual caminho deve ser compartilhado e migre os consumidores. Preserve o trabalho simultâneo dos demais agentes.

Mantenha este registro no Git. Ao aceitar ou substituir uma decisão, atualize a regra aplicável e acrescente uma entrada com data, motivo, componentes afetados e como verificar. Antes de entregar, confira se a implementação e os testes ainda seguem as decisões vigentes. Uma decisão precisa estar acessível a quem abrir uma sessão nova.

### Registro

- **2026-12-16 · Início da campanha no PS1.** Use `-Campaign` ou `-Menu -Steps` para a [partida contínua](CAMPANHA.md). A Helengine reproduz Epic e Microsoft em ordem pelo `Ps1HvidPlayer` e carrega menu e prisão por `Ps1DiscStream`. A escolha de dificuldade abre a cena de Steps no quadro zero e entrega o controle no tick 1643. Preserve os perfis isolados de comparação. Monte o CD apenas em memória com a instalação local e valide a sessão interativa com `python -B tools/check_campaign.py <pasta-da-sessao>`.

- **2026-12-16 · Efeitos de seleção no PS1.** Siga os eventos de `DefaultWarSkin.SoundCues` em `WarfareUISkin.upk` e resolva `FirstNode` no pacote local `Interface_Audio.upk`. Por exemplo, `Clicked` usa `MenuChoose01Cue`, cuja amostra é `MenuChoose02`. Use `Ps1SpuStereoBank` da Helengine para os efeitos estéreo e preserve a voz 23 da música. Confira os dois sentidos da navegação, confirmação, retorno e os dois sentidos dos ajustes com `tools/check_menu_audio.py` no vídeo do perfil `-Menu`.

- **2026-12-16 · Música e memória do menu de PS1.** Em `-Menu`, use a fila `Ps1HvidAudio` da Helengine e o codificador de `native/steps_audio.py` para tocar `Music_Menu` da instalação local. O menu controla volume, repetição e pausa durante a partida. Conte `Ps1HvidAudio::RingBytes` uma única vez na SPU, inclusive durante a pausa. Apenas as texturas enviadas à GPU entram em `sceneVram`. Confira no log `ENG_MENU_MUSIC` e `ENG_MEMORY`, no painel de **Video Settings → Show Stats** e em **Audio Settings → Music**. A faixa e os dados da sessão ficam fora do Git.

- **2026-12-16 · Memória do passeio no PS1.** A entrada direta usa só os descritores da sala, as texturas e o ambiente sonoro. O perfil de CD lê páginas pelo `Ps1DiscStream` da Helengine. A sala reaproveita a memória de transferência para duas listas de desenho após o encerramento do DMA. Uma lista compartilhada aumentou o tempo das 600 poses. Confira com `C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1 -Case Tour` e compare as assinaturas da imagem e do áudio.

- **2026-12-16 · Áudio de `-Steps`.** A abertura e o controle compartilham a fila `Ps1HvidAudio` da Helengine para manter a música contínua sem reservar toda a trilha na SPU. O lançador prepara os sons dos pacotes locais em `native/steps_audio.py`. A sequência das falas, a escolha de rota e a liberação das amostras ficam em `native/steps_audio.inc`. Confira com `python -B tests/test_steps_audio.py` e `python -B tools/check_steps_audio.py caminho-do-take.mp4 --log emulator.log` usando o replay de Combate do mesmo take.

- **2026-12-16 · Menu do PS1.** O menu usa o renderizador 2D da Helengine para que as correções de emissão de comandos beneficiem também o Demo Disc. A navegação, o conteúdo, as coordenadas e as transições ficam em `native/menu.inc`. A API nativa `Ps1UiBatch` encaminha o desenho ao `Ps1RasterRenderer` no mesmo quadro que o jogo abriu. O Core usa esse mesmo renderizador via `Ps1RenderManager2D`. Rode `python -B tests/test_menu.py` ou `.\verify.ps1`. No perfil `-Menu`, confira os três modos de mistura, a ordem das camadas e a volta da partida ao menu.

## Arquivo de gravações

Preserve todas as gravações do jogo para edição futura, incluindo os takes completos, os vídeos brutos, os recortes do comparador e as capturas da janela do jogo. Cada gravação deve ter três cópias permanentes.

- No projeto, use `C:\dev\helprojs\engrenagens\footage`.
- No Linux, use `helena@192.168.15.12:~/dev/helprojs/engrenagens/footage`.
- No Google Drive, use `G:\My Drive\Engrenagens\footage`.

Execute `python -B tools/footage.py` depois de cada captura e antes de sobrescrever saídas de uma sessão anterior. O lançador `capture.ps1` integra essa rotina. Para perfis novos, acrescente a origem à lista em `tools/footage.py`. Use nomes com data, perfil e hash. Não substitua gravações anteriores. Confira SHA-256 nos três destinos antes de descartar temporários. Se um destino estiver indisponível, guarde os originais, informe a pendência e repita a sincronização. A leitura pelo Drive montado confirma a cópia no cliente. Só afirme que a nuvem terminou de sincronizar se tiver verificado isso no serviço.

Grave apenas o jogo no emulador isolado do Linux. Preserve a harness e a transmissão. Exclua o longplay de referência, pacotes do Gears e arquivos pessoais do arquivo de gravações. Mantenha vídeos, imagens, assets e executáveis fora do Git.

## Instalação do Gears

Cada perfil jogável exige a instalação local do Gears of War para PC no build e na execução. Carregue os recursos em memória pelo lançador. O executável em disco deve continuar bloqueado quando aberto sozinho.

## Temporários

Use o MCP `storage` para temporários dos agentes. Solicite uma pasta com `request_folder`, registre seu caminho e vencimento, renove quando necessário e use apenas o caminho fornecido em `C:\sweet-temp`. Não improvise outra pasta se o serviço falhar. Ao concluir, preserve os resultados duráveis nos destinos apropriados e cancele somente a sua própria reserva descartável. Não esvazie a Lixeira.
