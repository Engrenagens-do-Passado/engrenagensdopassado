# Engrenagens • PS1 de desenvolvimento

## Instalação local obrigatória

O build e cada nova execução exigem **Gears of War para PC 1.0.3340.131**. O lançador confere o SHA-256 de `Binaries/WarGame-G4WLive.exe` e de quatro pacotes de interface. Uma pasta `CookedPC` avulsa, um executável substituído ou um pacote alterado interrompem a inicialização. Mantenha os dados locais, os vídeos e os executáveis gerados fora do Git.

Instale as dependências com `python -m pip install -r requirements.txt`. O local padrão é `C:\Program Files (x86)\Microsoft Games\Gears of War`. Para outra instalação, defina `$env:GEARS_HOME` com a pasta que contém `Binaries` e `Wargame`.

1. Execute `python -B native/gears.py` para validar a instalação.
2. Execute `.\ps1.ps1 -Menu` no ambiente de desenvolvimento com Helengine, helengine-ps1 e Docker.
3. Execute `.\capture.ps1 -Menu` para validar o Gears novamente e testar no host Linux configurado.

Os arquivos C# usados pelo build e pelos testes ficam em `codebase/`. O autor de cenas recria a cópia do editor em `assets/codebase/`. Faça as edições nos fontes.

Todos os perfis de PS1 geram uma base vazia para os dados do Gears. Abrir o arquivo diretamente exibe `GEARS PC REQUIRED` e bloqueia o controle. A cada execução, `capture.ps1` valida a instalação e envia por SSH os recursos necessários em memória. As demos do Marcus também conferem o pacote do personagem e, em `-Lancer`, o pacote do acessório. O Linux monta a sessão em `/dev/shm` e remove a cópia ao sair.

Novos perfis devem passar pela mesma validação e pelo mesmo carregamento em memória. `.\verify.ps1` testa a recusa de instalações incompletas, dados de sessão inválidos e reutilização de uma imagem já preenchida.

O perfil padrão roda no DuckStation com CPU em **800% (270,96 MHz)** e **8 MiB de RAM**. Esta cena técnica usa um manequim e obstáculos estáticos para avaliar movimento, câmera e cobertura com dois analógicos. A simulação avança a 30 Hz e o jogo desenha a 320 × 240. A versão de 2 MiB continua disponível separadamente.

## Jogar com o Marcus

Compile com `.\ps1.ps1 -Walk` e execute `.\capture.ps1 -Play` no PowerShell. O emulador fica no Xvfb isolado. Só esse comando interativo abre uma janela de jogo na sessão gráfica do Linux. Ele usa GTK 3 e o primeiro controle SDL conectado ao Linux. A gravação começa depois dos avisos de inicialização. Pressione Esc ou feche a janela para finalizar e arquivar a sessão.

| DualShock | Teclado na janela | Ação |
|---|---|---|
| Analógico esquerdo | W A S D | Inclinar pouco para andar e até o fim para correr em pé. WASD equivale à inclinação máxima |
| Segurar L1 | Segurar Shift ou H | Caminhar mesmo com o analógico no máximo |
| Analógico direito | Q / E e U / I | Girar para a esquerda ou direita e olhar para cima ou baixo |
| Segurar L2 | Segurar J | Mirar por cima do ombro, parado ou caminhando. O analógico direito orienta a mira |
| R2 | K | Tocar para um disparo ou segurar para repetir, com ou sem L2 |
| Segurar X (cruz) | Segurar X | Fazer a corrida abaixada (Roadie Run). Ao soltar, o ritmo volta a depender do analógico e de L1 |
| Start | Enter | Pausar e retomar |
| L3 | V | Voltar ao centro da pista |
| Quadrado | Z | Alternar o painel |

A câmera gira em torno do Marcus mesmo parado. Na caminhada e na corrida em pé, ele acompanha a orientação da câmera. Cada ritmo tem quatro ciclos direcionais do Gears. Nas diagonais, os ciclos se misturam sem perder a fase da passada. Na corrida abaixada, Marcus vira para a direção do movimento.

A demo começa a misturar caminhada e corrida acima de 80 e chega à corrida normal em 112, na escala de 0 a 127 do analógico. Com o analógico no máximo, a corrida normal atinge o dobro da velocidade da caminhada e a abaixada, o triplo. Esses valores são ajustes da demo. Uma troca completa de ritmo leva seis passos de simulação (200 ms). O botão inferior do controle SDL corresponde à cruz do DualShock. Segurar X parado mantém o repouso.

O gatilho esquerdo do controle SDL aciona L2. O Marcus gira com a câmera e mantém a pose de mira da cintura para cima nas quatro direções. A inclinação acompanha o tronco e os braços. L2 tem prioridade sobre as corridas. Soltar L2 retoma o ritmo dos comandos ainda pressionados. A demonstração automática `.\capture.ps1 -Aim` inclui mira parada, movimento lateral, inclinação, transições com X e disparos com e sem L2. O quadrado alterna o painel de desempenho e preserva o retículo.

O gatilho direito do controle SDL aciona R2. A [demonstração de L2 e R2](http://192.168.15.12:8794/#footage/walk/20261216-122127Z-walk-aim-cd196bb9b94b.mp4) mostra o clarão, o recuo e os impactos na sala. O retículo, o ícone e os números do canto superior direito usam texturas da instalação local do Gears. A barra se recompõe automaticamente enquanto houver reserva. A sala de teste ainda não tem inimigos nem cálculo de dano.

Para repetir o teste sem abrir janela, use `.\capture.ps1 -Walk`. Ele percorre as oito direções, valida o retorno ao repouso e exige zero triângulos descartados. O [filtro Locomoção em Footage](http://192.168.15.12:8794/#footage) reúne os vídeos com painel, sem painel e as sessões livres.

Use `.\capture.ps1 -Match` para gravar a passarela e o portão com e sem painel. Cada execução reproduz no PS1 621 amostras dos dois analógicos a 30 Hz. O lançador confere os quatro eixos pelo hash calculado na demo. [Features](http://192.168.15.12:8794/#features/passarela) exibe o longplay e o resultado lado a lado. Os comandos da referência são estimativas visuais e a pista do PS1 é um cenário de teste.

Use `.\capture.ps1 -Run` para gravar a [demonstração dos três ritmos](http://192.168.15.12:8794/#footage/walk/20261216-030633Z-walk-gaits-164f7aecd5c7.mp4) com e sem painel. No [primeiro avanço da gravação de PC](http://192.168.15.12:8794/#features/obs@4572), W sozinho aciona a corrida normal. O replay converte Espaço em cruz e Shift em L1.

### Sala inicial da prisão

Veja a sala sem personagem em [percurso com painel](http://192.168.15.12:8794/#footage/walk/20261216-125219Z-walk-prison-38935283f82c.mp4) ou [percurso limpo](http://192.168.15.12:8794/#footage/walk/20261216-125221Z-walk-prison-clean-15ee4365b674.mp4). A câmera percorre a cela central, entra no salão e gira em direção à saída, às portas e às três janelas. A geometria é estática.

1. Compile com `.\ps1.ps1 -Obs`. O mesmo executável atende aos perfis das duas salas e fica bloqueado sem o lançador.
2. Use `.\capture.ps1 -Room` para gravar o percurso de 20 segundos no Linux com e sem painel.
3. Use `.\capture.ps1 -Dom` para gravar a espera na porta [com painel](http://192.168.15.12:8794/#footage/walk/20261216-131724Z-walk-dom-46ab2ffc14bb.mp4) ou [sem painel](http://192.168.15.12:8794/#footage/walk/20261216-131726Z-walk-dom-clean-281feef13d86.mp4).
4. Para controlar o Marcus na sala, use `.\capture.ps1 -Room -Play`. O Dom já espera na porta e se vira para o Marcus. Para comparar com a gravação de PC, use os comandos de replay abaixo.

O leitor em `native/prison_ue3.py` recupera o modelo BSP, as malhas estáticas, os materiais e as transformações do mapa `SP_Prison_S01.war`. No percurso isolado da primeira sala, a soleira se estende até o ponto de espera e termina antes do próximo setor. A iluminação, a extensão da soleira, o fundo além da porta e as marcas no piso são aproximações. A colisão cobre a cela central, a passagem e os limites do salão. Os objetos menores não têm colisão individual.

No nível mais econômico, `native/prison_room.py` projeta os detalhes das superfícies nas texturas. O conjunto de peças usado para as projeções soma 80.579 triângulos antes da redução, contando cada instância completa uma vez e as faces BSP selecionadas. A malha exibe 920 triângulos em 33 grades antes do recorte de câmera. O número efetivamente enviado à GPU varia com a vista.

O adaptador `native/prison.py` empacota o modelo para a GPU do PS1 somente durante o lançamento. A sala usa 144 KiB para as texturas em 4 bits e 1 KiB para paletas. As texturas ocupam a área livre da VRAM abaixo da interface. A engine recebe uma lista de desenho separada para o cenário, preservando o espaço do personagem.

### Segunda sala da prisão

Abra [a travessia com Marcus](http://192.168.15.12:8794/#features/passage@6360) ou veja o percurso sem personagem [com painel](http://192.168.15.12:8794/#footage/walk/20261216-134436Z-walk-passage-90082d9cc1f1.mp4) ou [sem painel](http://192.168.15.12:8794/#footage/walk/20261216-134438Z-walk-passage-clean-7c9095af0f98.mp4). A segunda sala é o corredor fechado entre o salão e o pátio. Dá para atravessar a porta nos dois sentidos. O pátio visto através da saída ainda é um fundo estático.

Depois de compilar com `.\ps1.ps1 -Obs`, use o lançador com o Gears instalado.

| Comando | Resultado |
|---|---|
| `.\capture.ps1 -Room -Play` | Jogue a partir da primeira sala. |
| `.\capture.ps1 -S02 -Play` | Comece na segunda sala. |
| `.\capture.ps1 -S02` | Grave o percurso de 20 segundos com e sem painel. |
| `.\capture.ps1 -S02 -Obs` | Grave a travessia a 800% de CPU com 8 MiB. |
| `.\capture.ps1 -S02 -Cpu100` | Repita a mesma sequência a 100% de CPU com 8 MiB. |

Os dois replays usam o CSV local da [nova gravação de PC](http://192.168.15.12:8794/#footage/obs/20261216-132557Z-obs-pc-d9f4c21852ab.mp4). O relógio do gravador começa 17,795 s após o início do vídeo. O trecho de 1:38 a 2:08 corresponde a 900 passos de simulação a 30 Hz. O PS1 mantém a cena enquanto o jogador escolhe a rota no PC. Nesse intervalo, os movimentos e cliques do mouse sobre o menu não alteram a câmera nem acionam comandos no jogo. O enquadramento e a iluminação são aproximados.

`passage_lods()` em `native/prison_s02.py` lê `SP_Prison_S02.war` e `SP_Prison_S02_Meshes.war`. As duas salas compartilham coordenadas. Na versão conectada, a primeira sala usa 912 triângulos e texturas com metade da largura e da altura. Com os 608 triângulos da segunda, o pacote das duas salas ocupa 150.052 bytes dos 160 KiB reservados. O PS1 descarta o outro setor quando a abertura entre eles fica fora do campo de visão.

### Passeio pelo bloco de celas no PS1

O perfil de desenvolvimento do PSoXide usa 32 MiB. A CPU acessa os 32 MiB e o DMA fica nos primeiros 8 MiB. Na campanha, a extensão de 24 MiB recebe os descritores da sala. No passeio direto eles ficam na memória baixa e o programa carrega somente a sala e o som ambiente. O teste de início verifica 16 bancos de 2 MiB e a volta do endereço de DMA no limite de 8 MiB. O lançador prepara uma cópia isolada do emulador no Linux.

- Para gravar o passeio direto, compile com `C:\dev\helprojs\engrenagens\ps1.ps1 -Dev32` e rode `C:\dev\helprojs\engrenagens\capture.ps1 -Dev32`.
- Para carregar a mesma sala por setores de CD a 2×, acrescente `-Stream` aos dois comandos. O lançador monta o disco em memória no Linux. A leitura termina antes do início do passeio. Veja os testes sem gravação em `C:\dev\helprojs\engrenagens\tests\ps1_memory\README.md`.
- Para gravar a abertura e os primeiros passos com o áudio da SPU, use `C:\dev\helprojs\engrenagens\ps1.ps1 -Dev32 -Steps` e `C:\dev\helprojs\engrenagens\capture.ps1 -Dev32 -Steps`. Acrescente `-Cpu100` à captura para comparar a frequência original com 800%. O lançador exige os arquivos locais do Gears em todos os perfis.

### LODs e animação na Helengine

O projeto monta os assets HELE v26 em memória após conferir a instalação do Gears. Cada nível tem um identificador próprio. A coordenada vertical é Y e a origem fica no piso do salão. Uma unidade de distância corresponde a uma unidade UE3.

| Nível | Sala inicial isolada | Segunda sala | Corpo do Dom | Lancer | Textura do corpo |
|---|---:|---:|---:|---:|---:|
| LOD0 | 84.743 triângulos | 29.934 | 12.244 | 1.530 | 2.048 × 2.048 |
| LOD1 | 46.239 triângulos | 12.443 | 1.536 | 384 | 1.024 × 1.024 |
| LOD2 | 920 triângulos | 608 | 384 | 96 | 256 × 256 |

Em `native/prison_lods.py`, `room_lod(LODS[i])` monta uma variante da sala. Os dois primeiros níveis preservam malhas individuais. O terceiro usa a projeção das superfícies visíveis, com uma seleção própria de peças. Em `native/dom_lods.py`, `dom_lods(details=(detail_for_distance(distancia),))` escolhe uma variante do Dom. Os limites iniciais são 400 e 800 unidades. O jogo de PS1 usa sempre o LOD2, com texturas adaptadas à VRAM.

Cada variante expõe `.assets()` com pares de identificador e bytes. O corpo e o acessório têm modelos, materiais e texturas separados. O clipe `.hanimclip` contém 108 trilhas. Os pesos, as matrizes de bind inversas e o vínculo do acessório com a mão ficam em um `TextAsset` HELE lido pelo projeto. A deformação por CPU tem uma implementação de referência em `posed_positions`. O `ModelAsset` sozinho não aplica os pesos.

Em `SP_Prison_S01_Scripting.war`, a sequência `time2Go` aponta para o nó 62 e mantém o foco no Marcus. A demo começa com o Dom já no destino. O script não fixa um clipe nessa ação. Usamos o ciclo original `AR_Idle_Ready` do conjunto compartilhado dos soldados com a pose de referência do Dom. O PS1 interpola dez amostras do ciclo de 50 quadros, a 30 Hz. O personagem permanece na porta durante toda a sessão.

Execute `.\verify.ps1 -Room` com a instalação do PC, o SDK da Helengine e as dependências Python. Os testes conferem o piso sob o marcador nos três níveis, os leitores de assets do editor e do runtime, os 50 quadros da espera, a mão e os limites do pacote para PS1. As demais plataformas ainda precisam de integração e execução próprias.

### Gravar os comandos no Gears para PC

1. Abra `.\record.ps1` no Windows e inicie o vídeo pelo OBS. O gravador abre em espera.
2. Volte ao Gears e pressione **F8**. Para facilitar o alinhamento com o vídeo, fique parado por um segundo e faça uma virada rápida. **F9** insere uma marca no CSV.
3. Pressione **F8** de novo ou clique em **Parar e salvar**. Finalize o vídeo pelo OBS. Cada tomada cria um CSV em `footage/inputs` com data e hora UTC no nome. Esses dados ficam no PC, fora do Git.

O arquivo registra milissegundos desde o início, direção de WASD (direita e frente positivas), deslocamento relativo do mouse (direita e baixo positivos), espaço, E, R, Shift e os dois botões principais do mouse. Ao trocar de janela, a coleta pausa e o relógio continua para preservar a sincronização. O CSV guarda os eventos `start`, `sample`, `mark`, `pause`, `resume` e `stop`. A taxa de amostragem varia e movimentos do mouse são contagens brutas. A conversão para o analógico direito depende da sensibilidade usada no jogo. O OBS funciona de forma independente.

### Repetir a sessão do OBS no PS1

Em [Movimentação e câmera](http://192.168.15.12:8794/#features/obs), o vídeo inteiro do PC fica à esquerda. As outras duas colunas mostram a gravação anterior do PS1 a 400% e 100% de CPU no DuckStation. As duas usam 8 MiB de RAM e desenham o personagem na sala inicial da prisão durante os mesmos 120,05 s. O [primeiro avanço](http://192.168.15.12:8794/#features/obs@4572) fica em 1:16,2. Até o jogador assumir o controle, o personagem permanece em repouso. O menu, a abertura e a pausa só aparecem no PC.

Compile uma vez com `.\ps1.ps1 -Obs`. Execute `.\capture.ps1 -Obs` para gravar a 800% e `.\capture.ps1 -Cpu100` para gravar a 100% com o mesmo executável. Cada comando gera uma passagem com painel e outra sem painel. Acrescente `-CleanOnly` para repetir apenas a segunda. Este perfil requer o Gears e o CSV local desta tomada em `footage/inputs`. O lançador confere a assinatura do CSV e anexa 28.816 bytes de comandos aos recursos do personagem. O vídeo do OBS fica exclusivamente no comparador e no arquivo de gravações. O PS1 calcula o hash das 3.602 amostras recebidas e informa os descartes de geometria no fim de cada passagem.

O conversor em `native/obs.py` alinha o relógio de entrada em 4,15 s da referência, medidos pelo movimento da imagem. Ele usa o estado de WASD no analógico esquerdo, acumula os deslocamentos do mouse a cada 1/30 s e compensa a zona morta do direito. O botão direito do mouse aciona [Mira L2](http://192.168.15.12:8794/#features/obs@6096) e o esquerdo aciona [Disparo R2](http://192.168.15.12:8794/#features/obs@6412). O ganho do mouse e o enquadramento são aproximações. A colisão usa os limites simplificados da sala.

### Captura acelerada

Os replays automáticos do OBS, os percursos da prisão e a prévia do Wretch gravam com a velocidade de emulação livre no DuckStation isolado do Linux. A CPU virtual continua em 800% ou 100% conforme o perfil. O gravador interno usa OpenH264 e recebe os quadros do jogo no relógio emulado. A taxa de gravação depende do servidor. A linha `ENG_CAPTURE unlimited` informa os segundos reais, a duração bruta do vídeo e o ganho de velocidade antes da conversão e do arquivamento.

O vídeo bruto inclui marcas de início e fim desenhadas pelo PS1. O recorte publicado usa essas marcas e sai a 640 × 480 e 60 fps. Os dados de desempenho usam `replay_tick` no relógio de simulação de 30 Hz. Para gravar um replay ou percurso em tempo real, use por exemplo `.\capture.ps1 -S02 -Obs -Fast:$false`. O jogo interativo com `-Play` e as sequências que dependem do tempo das teclas do host continuam em tempo real.

### Painel de desempenho

O PS1 usa o mesmo `Ps1PerformancePanel` do Demo Disc, no canto superior esquerdo. Em versões da plataforma anteriores a `rendering/Ps1PerformancePanel.hpp`, o jogo desenha os mesmos dados com sua própria fonte. FPS e RAM em KiB ocupam as duas primeiras linhas. A RAM inclui o espaço até o limite alcançado pelo heap e a pilha em uso. Exclui as áreas do sistema, a VRAM e a RAM de áudio.

A terceira linha mostra **Update | Draw**, em ms de CPU por quadro. Update mede leitura dos comandos e simulação. Draw inclui animação, preparação e envio da cena. O painel atualiza a cada meio segundo usando o contador HSync do PS1, com resolução de 64 µs. A simulação roda a 30 Hz. A média de Update pode aparecer como 0,0 ms por arredondamento. O log `ENG_STATS` também informa as médias em microssegundos.

## Wretches da abertura

[Veja a prévia com o painel](http://192.168.15.12:8794/#footage/wretch/20261216-140635Z-wretch-9f126b5fee30.mp4) ou [abra a versão limpa](http://192.168.15.12:8794/#footage/wretch/20261216-140636Z-wretch-clean-a40f17f5359b.mp4). Para repetir, compile com `.\ps1.ps1 -Marcus` e execute `.\capture.ps1 -Wretch`. O lançador reutiliza o visualizador de personagens e exige a instalação do Gears. O PS1 de desenvolvimento usa 8 MiB e CPU a 800%.

Em `SP_Prison_Cine_Start.war`, os grupos de Matinee `Wretch02` e `Wretch04` compartilham a malha `Locust_Wretch`. O conversor lê os 69 ossos, os 65 canais animados, os tempos, recortes e velocidades de cada grupo. Confere a geometria com `Geist_Wretch.upk` e lê dali a textura `Locust_Wretch_CP_Tex`. `wretch_lods()` em `native/wretch.py` gera os três níveis HELE em memória com 10.292, 1.536 e 512 triângulos. Cada nível inclui os cinco clipes com o deslocamento da raiz. Use `.\verify.ps1 -Room` para conferir os leitores da Helengine e as poses.

O vídeo mostra um Wretch isolado por 21,6 segundos. A câmera acompanha o modelo e olha para cima durante as duas animações da cela. A montagem usa quatro passadas de `run_a`, seguidas por `Swipe`, `Prison_A`, `Prison_B` e `climb_turn180`. O PS1 interpola 295 poses e deforma 246 vértices com 56 ossos ativos e até duas influências por vértice.

## Abertura e primeiros passos

[Features](http://192.168.15.12:8794/#features/steps) compara a referência do PC com duas execuções do mesmo PS-X EXE no Linux. O perfil principal usa 800% de CPU e 8 MiB. Na terceira coluna só a CPU muda para 100%. A marca de CPU e RAM fica no canto superior direito dos vídeos de revisão. O arquivo preserva os brutos e a identificação das gravações antigas a 400%.

1. Compile com `.\ps1.ps1 -Steps`. A base vazia fica em `C:\dev\helworks\builds\helengine-ps1\engrenagens\steps\out\helengine_ps1.ps-exe`.
2. Para jogar, use `.\capture.ps1 -Steps -Play`. O lançador inicia a abertura e entrega o controle ao Marcus na cela.
3. Para repetir os comandos do PC, use `.\capture.ps1 -Steps` e `.\capture.ps1 -Steps -Cpu100`. Cada execução grava uma vez. Acrescente `-CleanOnly` para ocultar o painel da engine e manter a marca da gravação.

[A passagem para o controle](http://192.168.15.12:8794/#features/steps@3286) acontece no tick 1643. A GPU termina a última lista da abertura, o jogo libera os 3 MiB da cena e carrega as texturas da prisão sem reiniciar o emulador. Nos 840 ticks seguintes o replay converte teclado e mouse para os dois analógicos. Ao chegar ao Dom, Marcus para e a câmera muda de ombro. O jogador escolhe [Combate ou Treinamento](http://192.168.15.12:8794/#features/steps@4290) com L2 ou R2. O longplay de Xbox mostra LT e RT aos 2:07. A câmera volta à posição de jogo durante a resposta de Marcus e a movimentação retorna ao fim da conversa. A escolha muda a resposta e fica registrada para a continuação. O trecho termina na saída do corredor, antes dos percursos seguintes.

A abertura exibe **CINZAS** e **14 ANOS APÓS O DIA E**. As falas de gameplay são lidas do pacote localizado da prisão. Para exibi-las em português, o lançador lê `references/entrada/prison.pt-BR.json`. As chaves estão em `native/path_ui.py`. A pergunta do Dom ocupa quatro trechos. Cada uma das outras quatro chaves recebe uma frase. O arquivo de traduções e as texturas geradas ficam fora do Git.

A [gravação integral do PC](http://192.168.15.12:8794/#footage/obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4) fica no arquivo. O recorte de comparação usa os quadros 3014 a 3540, 3670 a 6428 e 6562 a 8241, inclusive, a 60 Hz. A pausa e a tela preta ficam de fora. O resultado tem 4966 quadros em 82,77 s. O vídeo fica fora do PS1. O replay requer o CSV local identificado pela assinatura em `native/obs.py`.

### Áudio de `-Steps`

O lançador verifica o Gears instalado e confere o SHA-256 dos pacotes de áudio em `references/entrada/CookedPC`. O FFmpeg local decodifica os SoundNodeWaves em memória. O banco ADPCM e as legendas passam juntos para o PS1. A gravação de 16/12/2026 às 11h50m49s fornece os tempos das falas e serve para conferir o resultado. O lançador não lê a trilha do vídeo.

A voz 23 da SPU usa a fila de 32 KiB de `Ps1HvidAudio` da Helengine a 22.050 Hz. Ela toca `Music_Menu` de `SP_Prison_Cine_Start.war` na abertura, na saída da cela e durante a escolha do caminho. O lançador mistura a música com os efeitos da prisão, incluindo os gritos de Wretch, os insetos, o vento e o ventilador. As vozes 11 a 16 reproduzem o ambiente contínuo da cela, os diálogos, a entrada no corredor e os contatos dos pés. O jogo dispara cada fala da abertura na apresentação do quadro com a legenda. Os passos acompanham a fase da animação. A pergunta e as respostas de Dom e Marcus acompanham a escolha do jogador.

No PC a música começa aos 29 ms e continua durante os 133 quadros de carregamento retirados da referência de 60 Hz. A versão PS1 une os dois trechos da música e dos sons de ambiente com uma transição de 240 ms centrada no tick 1643. A fila segue tocando enquanto o jogador assume o controle. A música diminui nos últimos 380 ms do trecho preparado e termina aos 82,59 s. O ambiente e os passos continuam disponíveis. Não foi identificada uma troca para `Music_ActionStealth` nesses 82,77 s.

Na rota Combate, duas gravações do Marcus têm a mesma legenda inglesa. A fala usada no PC aos 73,532 s é `MARCUS_E3_07A`, exportação 162 de `SP_Prison_Cine_Start_LOC_int.war`. O pacote marca a exportação 193 como provisória. O conversor rejeita amostras com a indicação `placeholder` nos metadados e aceita a chave antiga `Marcus_PrisonV2_02LetsTakeThePrisonBlocks` apenas para ler a tradução. O verificador compara as 11 falas da abertura e as três da rota com a gravação do PC.

Recompile com `./ps1.ps1 -Steps` após a alteração do espaço de áudio para 1.600 KiB. O pacote para DuckStation ocupa 1.629.400 bytes. Assim que termina a transferência inicial para a SPU, 393.464 bytes da RAM principal já ficam disponíveis. A área cresce conforme o jogo transfere as respostas e enfileira a música. No tick 1643 o jogo libera os 3 MiB da cena. No take rápido a 800%, ainda faltava enviar 320.320 bytes de música e efeitos. Quando o último bloco entra na fila, o jogo reúne as duas áreas de RAM.

O jogo consulta o sinal de fim de reprodução `ENDX` da SPU a cada tick. Cada fala libera sua faixa de memória depois do último bloco ADPCM. As respostas de Dom e Marcus ocupam faixas já liberadas da abertura. A escolha de caminho descarta imediatamente as duas respostas do outro percurso. Os eventos `ENG_AUDIO free` registram o número da fala, o tamanho, o tick e o uso restante. Os números de 0 a 10 identificam a abertura, de 11 a 15 a conversa e 16 o efeito de entrada.

O pico de uso da SPU é 475.280 dos 524.288 bytes. Após a última resposta ficam 146.112 bytes, incluindo a fila de música. Ao terminar a fila restam 113.344 bytes, dos quais 49.152 são reservados pela plataforma e pela engine e 64.192 mantêm o ambiente e os passos. As faixas livres podem ser sobrescritas pela próxima transferência.

O atalho interno `ToggleMediaCapture` grava o vídeo e a saída da SPU no mesmo MP4. Funciona inclusive com o backend de reprodução `Null` no modo rápido. Para gravar em tempo real, use `-Fast:$false`. A captura fica isolada da saída de som do desktop. O recorte usa os mesmos marcadores nas duas trilhas, limita o fim à duração prevista pelo clock NTSC para excluir a espera da GPU e reamostra o áudio a 44.100 Hz. O MP4 tem AAC estéreo com ajuste de −2 dB e 4.966 quadros a 60 Hz.

Com as dependências Python do projeto, FFmpeg e ffprobe disponíveis, execute `python -B tests/test_steps_audio.py` para conferir o banco e `python -B tools/check_steps_audio.py caminho-do-take.mp4` para medir o MP4 final do replay. O verificador compara as ondas sonoras com os pacotes, localiza as legendas nos quadros e informa desvios, duração, volume integrado e pico real. Ele procura silêncios de pelo menos 50 ms abaixo de −55 dBFS.

Para conferir as liberações da rota Combate, use `python -B tools/check_steps_audio.py caminho-do-take.mp4 --log emulator.log` com o log do mesmo replay. A conferência compara as durações e os tamanhos com o banco ADPCM e detecta liberações ausentes, repetidas ou antecipadas.

#### Música e efeitos em 16/12/2026

Os quatro replays de Combate usam DuckStation isolado com 8 MiB. A tabela mostra o maior desvio absoluto da música em relação à gravação do PC e das vozes em relação às legendas do próprio take. O verificador procura `Music_Menu` em sete janelas de dois segundos entre 16 e 82 s. Um desvio acima de 50 ms reprova a música.

| CPU | Captura | Arquivos | Música | Voz na abertura | Voz na conversa | Pico real | Primeiro passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 800% | Rápida | [Take](http://192.168.15.12:8794/footage/obs/20261216-163659Z-obs-steps800-music-32224528-c6e732d20c92.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-162735Z-obs-test-5bb1e75e1f62.mp4) | 7 ms | 23 ms | 14 ms | −2,5 dBTP | 56,978 s |
| 100% | Rápida | [Take](http://192.168.15.12:8794/footage/obs/20261216-163706Z-obs-steps100-music-2ea9509b-3fc334bc7c5c.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-162831Z-obs-test-c94b5fb7e963.mp4) | 11 ms | 11 ms | 61 ms | −2,6 dBTP | 57,084 s |
| 800% | Tempo real | [Take](http://192.168.15.12:8794/footage/obs/20261216-163716Z-obs-steps800-music-clean-58c8dbab-f7e831d6be3b.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-163200Z-obs-test-760f6bfdb8eb.mp4) | 6 ms | 22 ms | 29 ms | −2,5 dBTP | 56,977 s |
| 100% | Tempo real | [Take](http://192.168.15.12:8794/footage/obs/20261216-163913Z-obs-steps100-clean-e23e03632edd.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-163905Z-obs-test-0fc67687a502.mp4) | 8 ms | 38 ms | 75 ms | −2,9 dBTP | 57,081 s |

Todos têm 82,767 s de vídeo, 82,766 s de áudio e −17,5 LUFS. A reprodução rápida preservou o áudio. Não houve saturação, silêncio de 50 ms ou esvaziamento prematuro da fila. Na troca para o controle, o menor nível RMS em janelas de 20 ms foi −31,5 dBFS. A porta da cela foi detectada entre 23,403 e 23,407 s. Em relação ao PC, o maior desvio das falas foi de 97 ms na abertura e 184 ms na conversa.

Os logs registraram 21 contatos dos pés, 14 falas concluídas, duas respostas descartadas e 1.826.608 amostras na fila de áudio. O pico de RAM foi de 6.241 KiB. Durante o controle, o máximo variou de 2.395 a 2.397 KiB. A revisão do clock a 100% reduziu o maior desvio das vozes da abertura em tempo real de 173 para 92 ms em relação ao PC. No bruto rápido a 100%, incluir os nove quadros de espera do marcador final adiantava a música em 134 ms perto do fim. Com o recorte corrigido, o desvio foi de 11 ms.

#### Liberação por fala em 16/12/2026 antes da música contínua

O verificador localizou o início e a última parte audível das 14 falas nos quatro replays de 8 MiB com o ajuste de clock. Cada log registrou 14 falas concluídas, duas respostas descartadas, um efeito de entrada concluído e zero interrupções da fila. O uso final da SPU foi de 113.344 bytes em todos. Os tempos da tabela mostram o desvio máximo absoluto entre o início da voz e a legenda.

| CPU | Captura | Arquivos | Abertura | Conversa |
| --- | --- | --- | --- | --- |
| 800% | Rápida | [Take](http://192.168.15.12:8794/footage/obs/20261216-160617Z-obs-steps800-26c668667086.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-160607Z-obs-test-3b76bc5be71c.mp4) | 22 ms | 30 ms |
| 100% | Rápida | [Take](http://192.168.15.12:8794/footage/obs/20261216-160553Z-obs-steps100-920257e6e128.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-160544Z-obs-test-44b992ca86f2.mp4) | 21 ms | 77 ms |
| 800% | Tempo real | [Take](http://192.168.15.12:8794/footage/obs/20261216-161149Z-obs-steps800-clean-820059314db3.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-161138Z-obs-test-10c1d44f7dab.mp4) | 22 ms | 31 ms |
| 100% | Tempo real | [Take](http://192.168.15.12:8794/footage/obs/20261216-161124Z-obs-steps100-clean-6ab4f067bff2.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-161116Z-obs-test-687d30724069.mp4) | 34 ms | 91 ms |

A última resposta do Dom no take em tempo real a 100% começou 91 ms depois da legenda. Essa medida excede o limite de 85 ms do verificador. A liberação ocorreu no fim da fala. Nos takes em tempo real, a RAM principal teve pico de 5.919 KiB e chegou a 2.083 KiB durante o controle a 800% e 2.081 KiB a 100%. Esta versão já carrega também a próxima sala.

#### Medições de 16/12/2026 antes da liberação por fala

Os quatro replays usaram o mesmo executável em 8 MiB no DuckStation isolado. A velocidade indica a razão entre a duração do bruto e o tempo de gravação. Os dois takes em tempo real ocultam o painel da engine. Os desvios são os maiores valores absolutos entre o início de cada uma das 11 vozes da abertura e o primeiro quadro da legenda ou o início da fala na [referência de PC](http://192.168.15.12:8794/footage/obs/20261216-145049Z-obs-steps-pc-a27acf4a39fa.mp4).

| CPU | Velocidade | Arquivos | Voz e legenda | Voz e PC | Primeiro passo | Pico real |
| --- | --- | --- | --- | --- | --- | --- |
| 800% | 5,67× | [Take](http://192.168.15.12:8794/footage/obs/20261216-155004Z-obs-steps800-121a23c6b556.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-154953Z-obs-test-b7d27515131b.mp4) | 23 ms | 10 ms | 56,978 s | −1,3 dBTP |
| 100% | 6,36× | [Take](http://192.168.15.12:8794/footage/obs/20261216-155021Z-obs-steps100-ad1f17854f06.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-155013Z-obs-test-b762c060dea0.mp4) | 23 ms | 37 ms | 57,074 s | −1,3 dBTP |
| 800% | 1,00× | [Take](http://192.168.15.12:8794/footage/obs/20261216-155457Z-obs-steps800-clean-e76249448eb3.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-155447Z-obs-test-15926e8e5843.mp4) | 22 ms | 11 ms | 56,977 s | −0,5 dBTP |
| 100% | 1,00× | [Take](http://192.168.15.12:8794/footage/obs/20261216-155520Z-obs-steps100-clean-1eaa22d23d41.mp4) · [Bruto](http://192.168.15.12:8794/footage/raw/20261216-155512Z-obs-test-35213cf6c90a.mp4) | 22 ms | 96 ms | 57,082 s | −1,3 dBTP |

Todos os takes têm 82,767 s de vídeo, 82,766 s de áudio e volume integrado de −15,5 LUFS. Não houve esvaziamento prematuro da fila, saturação ou silêncio detectável pelo critério acima. Cada replay registrou 19 contatos dos pés e três falas da rota Combate. O maior desvio entre voz e legenda nessa conversa foi 55 ms. Em relação ao PC, o maior desvio nessa conversa foi 135 ms. O pico de RAM medido pelo painel foi 6.084 KiB. Durante o controle, o máximo foi 1.864 KiB a 800% e 1.862 KiB a 100%.

## Primeira cutscene da prisão

[Compare a abertura com a referência](http://192.168.15.12:8794/#intro). Na aba Footage, o filtro **Abertura da prisão** reúne os takes com painel e sem painel.

```powershell
.\ps1.ps1 -Intro
.\capture.ps1 -Intro
.\capture.ps1 -Intro -CleanOnly
.\verify.ps1 -Room
```

Cada take inicia uma sessão isolada no DuckStation do Linux com CPU a 800% e 8 MiB de RAM. A compilação e o lançamento exigem o Gears de PC. O executável em disco contém uma reserva vazia. A cada execução o lançador verifica a instalação e prepara em memória os dados da cena. Use Triângulo para começar e Quadrado para alternar o painel. A captura envia esses comandos automaticamente.

O perfil independente roda 1.724 passos a 30 Hz. O R3000A interpola as poses de 15 Hz, deforma as malhas e projeta a cena em tempo real. A câmera segue a trilha Camera03. A posição do segundo Wretch, a entrada do Marcus de armadura e o enquadramento final receberam ajustes para a geometria reduzida. A iluminação e os efeitos são aproximações. A cena ainda é silenciosa e termina em preto, sem transição para a fase jogável.

[Veja Jack na porta](http://192.168.15.12:8794/#intro@2355). O drone usa a matriz de repouso da raiz e quatro lentes reconstruídas com o mapa emissivo do jogo. Ajustei o tamanho e o percurso de recuo para manter a silhueta visível no corredor reduzido. A dissolução começa no evento `Jack_FadeOUT` e dura um segundo.

### Legendas

A abertura usa os tempos de FaceFX e das trilhas de som de Matinee. O lançador consulta `SP_Prison_Cine_Start_LOC_int.war` para obter o texto e a duração das 11 falas. Se existir `references/entrada/intro.pt-BR.json`, usa a tradução local. Esse arquivo UTF-8 associa cada nome de fala a uma frase e fica fora do Git. Sem ele, o idioma é inglês.

O lançamento precisa de Arial Bold, Liberation Sans Bold ou DejaVu Sans para montar os caracteres. O PS1 usa a faixa preta inferior para desenhar até duas linhas. As legendas continuam visíveis com `-CleanOnly`, que oculta o painel de desempenho. Os 32 KiB usados para enviar os caracteres à VRAM voltam a ficar disponíveis depois da transferência.

### Memória da cena

O pacote CIN2 ordena os blocos pela última utilização. A área de trabalho de 15 KiB fica no topo da pilha. Quando um personagem sai, o jogo retira essa área, devolve o bloco do personagem e recria a área de trabalho no espaço liberado. Os pacotes de desenho guardam cópias dos vértices transformados. O painel desconta a memória reutilizável da cena da ocupação de RAM. A reserva continua separada do heap geral.

| Instante | Evento | RAM devolvida à pilha |
| --- | --- | ---: |
| 14,90 s | Saem os dois Wretches | 633.064 bytes |
| 27,63 s | Jack sai | 78.772 bytes |
| 35,87 s | Sai Marcus_NoArmor | 369.696 bytes |
| 38,60 s | Marcus de armadura reutiliza a página de textura e a paleta | 0 bytes |
| 57,47 s | A cena termina | Toda a reserva de 3 MiB fica livre |

Os dois modelos de Marcus chegam na mesma sessão. A página de 60,5 KiB de VRAM só recebe a textura nova depois da conclusão da transferência anterior da GPU. O log registra `ENG_RELEASE`, `ENG_REUSE` e `ENG_INTRO closed`. Recomeçar exige uma sessão nova porque os dados da anterior já podem ter sido sobrescritos.

## Visualizador de animações do Marcus

Use Python 3.11 com as dependências de `requirements.txt`. Os dois modos usam o mesmo executável vazio de 8 MiB e recebem os dados da instalação verificada a cada sessão. Escolha o modo no lançamento.

| Modo | Compilar | Gravar no Linux |
|---|---|---|
| Só Marcus | `.\ps1.ps1 -Marcus` | `.\capture.ps1 -Marcus` |
| Marcus com Lancer | `.\ps1.ps1 -Lancer` | `.\capture.ps1 -Lancer` |

A demo mostra repouso, caminhada, corrida, corrida baixa, chute, levantar e comunicador. São sete animações da instalação, com deslocamento global removido. A variante sem acessório conserva as poses originais das mãos. A Lancer é um acessório visual rígido. A demo é silenciosa.

O conversor usa redução por erro quadrático e reprojeta a textura da superfície original em quatro páginas. O PS1 recebe a malha em repouso e as transformações dos ossos e calcula a deformação dos vértices com até duas influências por vértice a cada quadro. A animação avança a 30 Hz. A malha do corpo passou de 10.240 para 768 triângulos e 414 vértices. A segunda variante tem 624 triângulos no corpo e 143 no acessório. A redução e o limite de influências afetam principalmente as mãos e o rosto.

X e círculo percorrem as animações. Start pausa e R3 avança um passo em pausa. O analógico direito gira e desloca o enquadramento verticalmente. L1 e R1 ajustam o zoom, L3 restaura a câmera, triângulo ativa a rotação e quadrado oculta as informações.

Na [aba Footage](http://192.168.15.12:8794/#footage), escolha o filtro da demo para assistir ou baixar o take com contadores, a versão limpa e cada uma das sete animações. As cópias permanentes ficam nos três destinos definidos em `AGENTS.md`.

## Menu de PS1

Execute `.\ps1.ps1 -Menu` para gerar o executável em `C:\dev\helworks\builds\helengine-ps1\engrenagens\menu\out\helengine_ps1.ps-exe`. O perfil usa 8 MiB e lê as texturas da instalação do Gears em memória. O lançador prepara dois fundos de 320 × 240, duas páginas de 256 × 256 para a interface e os efeitos, e três imagens de 128 × 80 para a dificuldade. A interface é desenhada a cada quadro. A lógica de entrada roda a 30 Hz.

| Controle | Ação |
|---|---|
| Start ou X | Abrir o menu e confirmar a seleção |
| Direcional ou analógico esquerdo | Navegar e ajustar valores |
| Círculo | Voltar uma tela |
| Start no teste de movimento | Pausar ou retomar |
| Círculo na pausa | Voltar ao menu principal |

**Campaign → Single Player → New Game → Select Difficulty** permite escolher Casual, Hardcore ou Insane. A tela **Loading** simula a duração da referência por 9,2 s. X ou Start pula a espera. Círculo volta à mesma dificuldade. O próximo destino é o teste de movimento com controle analógico. A escolha fica na sessão e ainda não altera o teste. A primeira cena, as partidas salvas e o multijogador estão pendentes.

Em **Options → Audio Settings**, ajuste **Music** de 0 a 10 independentemente de **Effects** e **Menu Sounds**. A faixa `Music_Menu` toca em repetição no título, nos menus e em **Loading**. Ao entrar na partida ela pausa. Ao voltar ao menu, continua do mesmo ponto. O lançador usa FFmpeg, NumPy, SciPy e lzokay para ler o pacote `SP_Prison_Cine_Start.war` da instalação local e converter a faixa para ADPCM mono a 22.050 Hz em memória.

Os sons de navegação e seleção vêm de `Sounds/Interface_Audio.upk`. O lançador resolve os seis efeitos indicados pela interface do Gears. A confirmação segue `MenuChoose01Cue` até `MenuChoose02`. Voltar toca `MenuBack01`. Subir e descer usam `MenuNavigateUp` e `MenuNavigateDown`. Diminuir e aumentar um ajuste usam `MenuSlideBar01Left` e `MenuSlideBar01Right`. A Helengine toca os efeitos em estéreo a 44.100 Hz nas vozes 16 a 21.

**Video Settings → Show Stats** exibe FPS, RAM, SPU, VRAM e tempos de atualização e desenho. A SPU reserva 48 KiB para o sistema e os efeitos da partida, 134.368 bytes para os seis efeitos do menu e 32 KiB para a fila de música. O painel mostra 212 KiB de SPU. A faixa codificada ocupa 1.787.184 bytes na RAM principal. A VRAM inclui os dois buffers de vídeo, os atlas e o painel. O painel arredonda cada valor para cima em KiB.

Depois da captura, rode `python -B tools/check_menu_audio.py caminho-do-menu.mp4 --log caminho-do-emulator.log` com as dependências do lançador. O verificador compara a música do vídeo com a instalação local e confere os contadores de memória, a pausa e a retomada nas duas entradas na partida. Use o vídeo com som e o log da mesma sessão.

**Options** também ajusta dicas, ombro inicial, brilho do menu, sensibilidade, inversão vertical e troca dos analógicos. As preferências e os desafios de **Achievements** duram a sessão. **Game Settings → Reset All** restaura os ajustes.

Para gravar e testar, execute `.\capture.ps1 -Menu`. A captura roda apenas na janela de jogo do DuckStation em Xvfb no Linux, com CPU a 800%. O teste confere as três dificuldades, a espera completa, o cancelamento, o salto e cinco mudanças de configuração pelo log. O vídeo `menu.mp4`, o log e doze capturas ficam na pasta do build. Compare [título](http://192.168.15.12:8794/#title), [menu](http://192.168.15.12:8794/#menu), [campanha](http://192.168.15.12:8794/#campaign), [novo jogo](http://192.168.15.12:8794/#newgame), [dificuldade](http://192.168.15.12:8794/#difficulty) e [carregamento](http://192.168.15.12:8794/#loading).

## Executar e medir

1. No PowerShell na pasta do projeto, execute `.\verify.ps1` e `.\ps1.ps1`. O build usa o SDK PSYQo fixado pela plataforma, o host C++ do projeto e a simulação compartilhada em `codebase/Siege.cs`.
2. O arquivo em `C:\dev\helworks\builds\helengine-ps1\engrenagens\dev8\out\helengine_ps1.ps-exe` é a base vazia para o lançador. Execute `.\capture.ps1` com o Gears instalado. O DuckStation recebe a configuração de controle analógico, 8 MiB de RAM e CPU a 800%.
3. No ambiente de captura do projeto, `.\capture.ps1 -Video` roda o teste pelo SSH no Linux, em Xvfb isolado. O arquivo `dev8.mp4` e o log `emulator.log` ficam em `dev8`. A gravação mostra o painel de FPS e RAM do jogo. `.\capture.ps1` salva duas imagens.
4. Para reproduzir a versão anterior, use `.\ps1.ps1 -Retail` e `.\capture.ps1 -Retail -Video`. Esse caminho usa Bastião, o linker de 2 MiB e o clock de fábrica.

## Controle da cena técnica

Use o analógico esquerdo para andar e o direito para girar e inclinar a câmera. L3 inicia a corrida em movimento. X adere à cobertura, o analógico esquerdo desliza pela borda, L2 espia e círculo solta. R3 ou quadrado troca o ombro, L1 nivela a câmera, triângulo volta ao ponto inicial e Start pausa ou retoma.

## Medição de 15/12/2026

DuckStation no Linux com OpenBIOS e entradas de teclado mapeadas para DualShock. O log confirmou o clock, os 8 MB e a independência dos quatro bancos de 2 MiB. Foram 720 quadros em 720 VBlanks, cerca de 60 FPS. A telemetria registrou cobertura, espiada, troca de ombro e corrida. O teste de lógica passou com 50 mil entradas aleatórias. Não houve teste em hardware físico.

O EXE tem 143.360 bytes. A pilha começa em `0x807FFF00`, com reserva de 64 KiB. A capacidade calculada para o heap é de 7.995.320 bytes. O pico de uso permanece sem medição. O binário requer memória expandida. Helengine `aab847c909a642846a3fb4fad79e6a90cd824276` e helengine-ps1 `7b475ff032e673caef6f09031ff37c85a6f9f234`, com alterações locais.

---

# Bastião • Engrenagens

Ação de ombro para PlayStation, com a textura das coberturas carregada do Gears. Ative A e B em qualquer ordem. Cada lacre leva 66 s e traz três ondas. Sobreviva, atravesse os flancos e use o portão norte antes de 05:00. O estalo anuncia o sino. Cada dente leva quem está em cobertura por um oitavo de volta.

**Requer dois analógicos.** No DuckStation, selecione Analog Controller (DualShock) na porta 1. Mapeie ambos os sticks e o botão Analog. Se o jogo pedir, ative o modo ANALOG. Ao perder o controle ou mudar para digital, a partida pausa. Volte ao modo analógico e aperte Start.

| Controle | Ação |
|---|---|
| Analógico esquerdo | Andar com velocidade proporcional, deslocar de lado ou deslizar na cobertura |
| L3 em movimento para frente | Correr até soltar o analógico, mirar ou disparar |
| Analógico direito | Girar a câmera e olhar para cima e para baixo. L2 reduz a sensibilidade |
| R3 ou quadrado, L1 | Trocar o ombro, nivelar a câmera |
| X, círculo | Entrar na cobertura, soltar |
| L2, R2 | Mirar ou espiar, emitir pulsos com assistência. Recolha-se para esfriar |
| Triângulo, Start | Interagir, iniciar ou pausar. X reinicia após derrota ou vitória |
| Segurar Select | Posição dos sticks, FPS em décimos nos últimos 30 VBlanks, intervalo máximo em VBlanks e pico de quads |

## Reproduzir no workspace

Em PowerShell na pasta do projeto, com .NET, Python 3 e Docker Linux ativos, execute `.\verify.ps1` e `.\ps1.ps1 -Retail`. O projeto usa o SDK Nugget já preparado pela plataforma e a imagem fixada em `toolchain.lock.json`. Saída em `C:\dev\helworks\builds\helengine-ps1\engrenagens\native\out\helengine_ps1.ps-exe`. Execute `.\capture.ps1 -Retail` para iniciar com a instalação local. O formato é NTSC 320 × 240.

A ferramenta em `tools` grava `project.heproj`, materiais e `assets/scenes/Bastiao.helen` com as APIs de autoria. O adaptador exporta os volumes da mesma cena para `stage.bin`. O empacotador oficial `embed-authored-assets.py` reúne volumes, atlas e ADPCM em HEP1. O executável usa o Makefile da plataforma, Ps1Video, Ps1FrameContext, Ps1EmbeddedArchive e Ps1GamepadButtonMapping. O AdvancedPad do PSYQo lê os quatro eixos a cada quadro. A simulação aplica zonas mortas radiais e uma curva progressiva à câmera. A simulação em `codebase/Siege.cs` compila em C# e C++ com armazenamento de arrays específico para cada destino.

**Limitação** — O fluxo completo da CLI (`.\build.ps1 -Prepare`) para em CPP1001 em `helengine.core/painting/PaintCheckpointOperation.cs`, que requer recuperação de exceções incompatível com o perfil PS1. O EXE entregue usa um host nativo do projeto e projeção própria, sem o Core transpilado. O checkout compartilhado foi preservado.

## Evidências

- Helengine `aab847c909a642846a3fb4fad79e6a90cd824276`, helengine-ps1 `7b475ff032e673caef6f09031ff37c85a6f9f234`. Checkout com alterações locais de cache e SDK. Build Release no Windows, toolchain MIPS em Docker.
- `check-retail-memory.py` passou. EXE de 188.416 B, área estática de 307.245 B, capacidade de heap de 1.658.832 B. VRAM calculada de 339.968 B para dois buffers de 16 bits e atlas 128 × 128. Não medi o pico de heap físico.
- Lógica sem janela com 50 mil entradas aleatórias, 1.056 saídas do dente, câmera junto à parede, pausa no aviso, três reinícios, calor, mira vertical, ajustes finos, zona morta, velocidade, quatro eixos simultâneos e vitórias com comandos analógicos nas duas ordens (4.812 e 4.810 ticks a 30 Hz).
- DuckStation 0.1-12083, OpenBIOS, Linux x64, Xvfb. Teclado mapeado ao DualShock emulado. Início, movimento, câmera, cobertura, disparos, giro e pausa. `eixos.png` mostra os dois sticks inclinados simultaneamente. `digital.png` e `reconexao.png` mostram a suspensão e o retorno ao menu de pausa. Amostra em combate de 30 fps, 33,3 ms por quadro, intervalo máximo de 2 VBlanks nessa janela, pico de 460/512 quads texturizados até a leitura em `metricas.png`.
- Com permissão para captura no Linux, `.\capture.ps1 -Retail` gera PNGs e `.\capture.ps1 -Retail -Video` grava o MP4 na raiz de builds do jogo. Só a janela do jogo é gravada. A vitória completa foi testada na simulação. Faltam testes em console, controle físico e TV CRT.
