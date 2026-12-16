# Comparador de Engrenagens

Os links usam o servidor local na porta 8794. Para servir em outro endereço, defina `ENGRENAGENS_BIND` no Linux para o servidor e o importador. Veja a [configuração privada](../README.md#configure-the-review-host) para os testes no PC.

A aba [Footage](http://localhost:8794/#footage) abre o arquivo de gravações do servidor. Filtre por demo, escolha o take e use **Baixar MP4** para editar fora do comparador. O endereço de cada take pode ser compartilhado na rede local. A aba **Comparar** preserva a posição da referência ao voltar. A lista é atualizada a cada dois segundos enquanto estiver visível.

O servidor lê os MP4 arquivados por `tools/footage.py` em `~/dev/helprojs/engrenagens/footage`. Os caminhos listados em `diagnostics.txt` ficam no filtro **Testes de diagnóstico**. As miniaturas em `thumbs/` são geradas a partir dos próprios vídeos. O servidor não expõe o conteúdo do Google Drive.

O [comparador](http://localhost:8794/) abre direto na tela de título de Gears of War, no quadro 931 (00:31,065). O corte pula o boot e as vinhetas e mantém o longplay completo no disco. Os tempos e números de quadro continuam relativos ao arquivo original.

Abra [Menu principal](http://localhost:8794/#menu), [Campanha](http://localhost:8794/#campaign), [Primeira cutscene](http://localhost:8794/#intro) ou [Movimento e cobertura](http://localhost:8794/#cover) na rede local. Os links usam o identificador do alvo. O ícone de corrente ao lado da contagem filtra os alvos com captura vinculada.

## Revisão

Em **Footage**, o filtro **Wretch** reúne a prévia das cinco animações da abertura da prisão [com painel](http://localhost:8794/#footage/wretch/20261216-140635Z-wretch-9f126b5fee30.mp4) e [sem painel](http://localhost:8794/#footage/wretch/20261216-140636Z-wretch-clean-a40f17f5359b.mp4). O vídeo mostra o modelo isolado. As animações da grade começam em 3,53 s para `Prison_A` e em 11,23 s para `Prison_B`.

Em **Campanha**, selecione [OBS · Segunda sala](http://localhost:8794/#features/passage) para comparar a travessia de 1:38 a 2:08 da [gravação completa do PC](http://localhost:8794/#footage/obs/20261216-132557Z-obs-pc-d9f4c21852ab.mp4) com os dois perfis do DuckStation. O trecho começa em zero na régua. Os links [aproximação](http://localhost:8794/#features/passage@6360) e [dentro da sala](http://localhost:8794/#features/passage@6660) usam o quadro da referência original a 60 fps. Durante a escolha da rota no PC, o PS1 mantém Marcus e Dom na sala. A sequência usa `data/passage.json`. O percurso [sem personagens nem painel](http://localhost:8794/#footage/walk/20261216-134438Z-walk-passage-clean-7c9095af0f98.mp4) fica em **Footage**.

A [sala inicial da prisão](http://localhost:8794/#footage/walk/20261216-125221Z-walk-prison-clean-15ee4365b674.mp4) tem um percurso de câmera sem personagem em **Footage → Locomoção**. [A versão com painel](http://localhost:8794/#footage/walk/20261216-125219Z-walk-prison-38935283f82c.mp4) mostra a mesma sala e a mesma rota. A espera do Dom na porta tem um take próprio [com painel](http://localhost:8794/#footage/walk/20261216-131724Z-walk-dom-46ab2ffc14bb.mp4) e [sem painel](http://localhost:8794/#footage/walk/20261216-131726Z-walk-dom-clean-281feef13d86.mp4). Em **Campanha**, os replays incluem o Marcus e o Dom. Para exibir a terceira coluna, o comparador confere o identificador da cena e a sequência de comandos.

[Campanha](http://localhost:8794/#features/steps) começa com a [Epic Games](http://localhost:8794/#features/steps@epic) e segue para a [Microsoft Game Studios](http://localhost:8794/#features/steps@microsoft). Os primeiros 20 segundos vêm do OBS `fd6bc7fb1dd6`, a partir do quadro 612. A segunda vinheta começa no quadro 965. Nesse intervalo o PS1 usa a última gravação de vinhetas do perfil selecionado com o painel de FPS validado desde o quadro zero. O campo `panelFrames` conta os quadros verificados em cada captura. No [menu](http://localhost:8794/#features/steps@463), a reprodução passa automaticamente ao OBS `f4b3c5228738` e ao take contínuo selecionado. A comparação cobre todos os comandos até o limite do quadro 9113. Os arquivos completos, incluindo a marca de sincronização posterior ao replay, continuam disponíveis em Footage. Os links por quadro mantêm a numeração da campanha, inclusive o [disparo da cena](http://localhost:8794/#features/steps@1567) e o [fade](http://localhost:8794/#features/steps@1571).

No PS1, **Última · 100% · 8 MiB** acompanha apenas as capturas sincronizadas desse perfil. Uma nova gravação a 800% ou com **Diagnóstico de câmera** continua disponível no seletor e preserva a preferência pelo replay comum a 100%. Os outros consoles acompanham a última gravação sincronizada disponível. Escolha uma data para fixar uma versão no endereço. **Abrir em Footage** leva à gravação em uso naquele instante. A seção **Testes e brutos** permite assistir a tentativas sem sincronização com o PC. O teclado à esquerda mostra os eventos gravados a partir do menu. O DualShock acompanha a conversão da entrada em takes sincronizados.

Na [Campanha do Nintendo 64](http://localhost:8794/?emulator=gopher64#features/steps), a primeira faixa mostra as vinhetas dos estúdios. A segunda acompanha título, menu, abertura e Combate até a volta da câmera. O [direcional para baixo](http://localhost:8794/?emulator=gopher64#features/steps@7177) equivale a Q no PC. Confira [o teto](http://localhost:8794/?emulator=gopher64#features/steps@7327) e [a volta ao controle](http://localhost:8794/?emulator=gopher64#features/steps@7423). Depois do último quadro disponível, **Prévia do PC** mostra os comandos convertidos da referência. As gravações antigas mantêm sua própria cobertura.

No [quadro 5119](http://localhost:8794/?emulator=gopher64#features/steps@5119), o analógico indica frente e esquerda e o botão C direito indica a câmera. No [quadro 5217](http://localhost:8794/?emulator=gopher64#features/steps@5217) também acende Z. A prévia usa A para Espaço, B para interagir, L para caminhar, Z para mirar e R para disparar. Na escolha da rota, Z e R correspondem aos lados esquerdo e direito. O direcional indica objetivo (↑) e olhar (↓).

O [evento do salão](http://localhost:8794/#features/steps@7177) usa a câmera dirigida por Q ou R3. O [recorte anterior de 840 ticks](http://localhost:8794/#features/steps-cut@4728) preserva os perfis de 800% e 100% do DuckStation, ambos com 8 MiB.

As abas de PS1, Nintendo 64, Dreamcast e GameCube preservam o quadro de referência. As faixas amarelas mostram os trechos sincronizados disponíveis em cada console. As gravações avulsas de Bastião no Flycast e no Dolphin têm reprodução independente enquanto o OBS fica parado. Verifique cada gravação pela [harness](../tools/steps_harness.md).

A marca superior direita identifica a CPU configurada e a memória de cada build de revisão. O relógio da comparação permanece em 60 Hz e a trilha de comandos em 30 Hz.

**Ver OBS inteiro** mantém a posição ao trocar o recorte de 82,77 s pela [gravação de 5 min 44 s](http://localhost:8794/#features/steps-full@0). As faixas amarelas levam aos três intervalos que já têm PS1. Antes da abertura, durante a pausa e o carregamento e depois da entrada no salão, o PC segue sozinho. Se o som estiver ativo, toca o áudio do PC nesses intervalos. O relógio do OBS controla os vídeos, o teclado, os dois controles e os contadores. Para voltar, use **Ver só os trechos sincronizados**.

[Primeiros passos no recorte](http://localhost:8794/#features/steps-cut@3286) e [no OBS inteiro](http://localhost:8794/#features/steps-full@6562) apontam para o mesmo quadro do PS1. Os links usam o número do quadro de referência a 60 Hz, começando do zero. A tabela `STEPS_RANGES` em `native/obs.py` guarda cada par de início inclusivo e fim exclusivo. Ao estender a cena, atualize esses intervalos e a duração da simulação juntos.

Para conferir o comparador publicado, rode `node comparador/test_steps.js` com o Chrome e o módulo `playwright-core` disponíveis. O teste lê a biblioteca da rede sem modificar seus dados. Ele verifica os dois lados de cada corte, a posição dos controles, a troca de áudio, as velocidades de reprodução e a seleção de takes da campanha.

Use [Dom](http://localhost:8794/#features/steps-cut@3690) para ver a câmera trocar de ombro. Na [escolha do caminho](http://localhost:8794/#features/steps-cut@4290), o clique da esquerda no PC corresponde a LT no Xbox e a L2 no PS1. A opção da direita corresponde a RT e R2. [Combate](http://localhost:8794/#features/steps-cut@4370) mostra o comando registrado na referência.

[Movimentação e câmera](http://localhost:8794/#features/obs) preserva os 120,05 s do replay anterior. Use [Controle](http://localhost:8794/#features/obs@4470) ou [Avanço](http://localhost:8794/#features/obs@4572) para ir aos primeiros comandos. Os indicadores mostram teclado e mouse do PC e os eixos correspondentes do DualShock.

Em [Mira L2](http://localhost:8794/#features/obs@6096), o botão direito do mouse e os gatilhos L2 dos dois DualShock acendem juntos. O marcador indica o começo do primeiro trecho prolongado de mira. A transição da câmera e da pose leva 200 ms. Em [Disparo R2](http://localhost:8794/#features/obs@6412), o botão esquerdo acende junto com R2.

O seletor **Com painel** ou **Sem painel** muda as duas capturas. **Sobrepor** compara o PC com o perfil principal do PS1. Volte a **Lado a lado** para ver as três colunas. Os cortes são alinhados pelas marcas de início e fim da simulação. A taxa de 60 quadros por segundo do arquivo inclui quadros repetidos.

Use os valores sob cada captura para comparar o desempenho da engine. FPS, RAM, Update e Draw vêm do log do jogo. Cada arquivo `data/metrics-<hash>.json` corresponde aos 12 primeiros dígitos do SHA-256 do vídeo. Os tempos em milissegundos são médias por quadro em janelas de cerca de meio segundo. Draw mede o trabalho de CPU na renderização, sem isolar o tempo da GPU.

O perfil de PC fica disponível quando o arquivo do Linux contém a referência OBS e `data/obs.json` contém a sequência gerada por `native/obs.py`. A API publica a linha do tempo convertida e as métricas de cada captura. O CSV permanece no PC. A prévia HVID é outra gravação em **Footage → Sessão OBS**, separada do replay 3D.

No seletor da esquerda também estão [a passarela em 29:34](http://localhost:8794/#features/passarela) e o [portão em 1:25:04](http://localhost:8794/#features/portao). Esses trechos do longplay duram 20,7 segundos. À direita, alterne entre a versão com FPS e RAM e a captura limpa do mesmo percurso.

O controle de Xbox 360 mostra os eixos estimados a partir do longplay. O DualShock reproduz os mesmos valores. Em `motion.json`, cada linha de `pad` contém o instante a 30 Hz e os eixos X e Y dos analógicos esquerdo e direito. A demo mantém cada comando até o próximo. Os eixos vão de −127 a 127, com direita e cima positivas. Nenhum botão é inferido. A simulação do PS1 usa uma pista de teste.

Depois de mudar os comandos, execute `.\capture.ps1 -Match` e publique o mesmo `motion.json` junto com o comparador. A aba seleciona a gravação mais recente de cada rota e variante no arquivo do Linux. As escolhas preservam os cortes, as notas e a posição de **Comparar**.

A referência é o longplay de 2006 do LongplayArchive, ID bdvhRpvruEI. São 4 h 36 min 27 s a 30000/1001 fps. Os 41 alvos iniciais combinam cortes manuais da abertura e do início do Ato 1 com os demais capítulos embutidos. O menu abre pausado após o clarão. O botão de reinício volta ao começo exato do alvo. A primeira cutscene inclui a transição do carregamento para a imagem escura.

1. Selecione o alvo. Use espaço para reproduzir e pausar, vírgula e ponto para percorrer quadros da referência e as setas horizontais para saltar um segundo.
2. Use o lápis para ajustar limites em segundos. Os vizinhos compartilham o mesmo ponto de corte. Para criar um novo alvo, pause no quadro desejado e escolha **Dividir alvo**. A nova parte herda a miniatura da anterior e começa sem captura. O trecho mínimo é 0,1 s.
3. Escolha a captura pela pasta no cabeçalho do PS1. Um MP4 do dispositivo fica em prévia temporária. Para compartilhar, copie o MP4 H.264 com nome exclusivo para a pasta media no Linux e vincule pelo seletor do servidor.
4. O instante do PS1 é o tempo decorrido no alvo mais o ajuste em segundos. Um ajuste positivo adianta o vídeo B. Antes e depois da duração dele, o quadro fica parado e aparece um aviso. O áudio é da referência. Em **Sobrepor**, controle a opacidade do PS1. O player preserva as proporções dos vídeos.
5. O comparador verifica o Linux a cada dois segundos com a aba visível e ao voltar para ela. A lista de MP4, os alvos, as notas, os ajustes e os vídeos são atualizados automaticamente. A referência mantém a posição, a velocidade e o estado de reprodução. Uma prévia local continua aberta até você trocar de alvo ou escolher outro arquivo. Se alguém editar o alvo durante uma edição sua, o servidor recusa a gravação desatualizada e mantém o rascunho na janela.

O comando `.\capture.ps1 -Video` publica a gravação de movimento validada em [Movimento e cobertura](http://localhost:8794/#cover). O importador mantém o ajuste e a gravação anterior. A publicação automática reconhece `dev8.mp4` e `dev8-<hash>.mp4`. Um vínculo com outro nome é preservado. A captura técnica usa CPU a 400% e 8 MiB. Os 60 fps da legenda indicam a taxa do arquivo. O painel no canto superior esquerdo informa a taxa medida pelo jogo e a estimativa de RAM em KiB.

Em **Footage**, o filtro **Locomoção** reúne o trajeto automático de `.\capture.ps1 -Walk`, a versão sem painel e as sessões de `.\capture.ps1 -Play`. A opção interativa abre uma janela no Linux. Feche a janela para concluir a gravação.

## Quadros de revisão

Use os botões abaixo do player ou as teclas `[` e `]` para pular entre pontos do alvo. Copie o endereço com o vídeo pausado para compartilhar aquele quadro. O número depois de @ conta os quadros da referência a partir de zero. Se alguém dividir o alvo, o link continua buscando o quadro no trecho que o contém.

- [Menu estável](http://localhost:8794/#menu@1031)
- [Plano inicial](http://localhost:8794/#intro@1647)
- [Diálogo](http://localhost:8794/#intro@3090)
- [Retorno ao jogo](http://localhost:8794/#control@3284)

## Animações entre o título e o carregamento

Os números abaixo são quadros do longplay a 30000/1001 fps. As durações são estimativas visuais. O PS1 usa o relógio de 30 Hz do menu para animar as texturas dos pacotes de PC. A imagem do longplay serve para comparar os movimentos. O executável desenha a interface e responde ao controle.

| Trecho | Movimento observado | Adaptação do PS1 |
|---|---|---|
| [Título → menu](http://localhost:8794/#menu@1014) | A lista entra no quadro 1011. A caveira muda de escala e o fundo alterna entre claro, preto e vermelho até cerca de 1029. | Recorte animado de `T_UI_GameOver_Omen` por 18 passos. A composição de cores é aproximada. |
| [Menu → campanha](http://localhost:8794/#campaign@1093) | O brilho horizontal surge em 1093. Um feixe diagonal alcança o cabeçalho no alto à esquerda e o título muda em 1099. | `UI_Transition_Glow01` e oito texturas de risco, com troca de tela no sexto passo. |
| [Campanha → novo jogo](http://localhost:8794/#newgame@1157) | Repete o brilho em 1151 e troca o cabeçalho em 1157. | Mesma sequência de 14 passos. |
| [Novo jogo → dificuldade](http://localhost:8794/#difficulty@1207) | O clarão começa em 1201 e o painel aparece em 1207. | A caveira começa na tela anterior. O painel aparece após 0,2 s. |
| [Casual](http://localhost:8794/#difficulty@1230), [Hardcore](http://localhost:8794/#difficulty@1260) e [Insane](http://localhost:8794/#difficulty@1276) | O realce muda de linha e a imagem anterior se mistura à seguinte. | Mistura aditiva das imagens `UI_Difficulty_Normal`, `Hard` e `Insane` durante 0,2 s. |
| [Carregamento](http://localhost:8794/#loading@1300) | Do quadro 1294 ao 1569, o logo fica parado e a engrenagem gira no sentido horário. | Anel desenhado para o PS1 sobre o fundo animado, com uma espera de 276 passos. Start ou X pula a espera. |

O fundo original tem fumaça, pontos luminosos e clarões independentes da navegação. No PS1 o fundo usa luzes em movimento e partículas. A captura não mostra a navegação em Opções, e as curvas originais de animação não foram recuperadas.

## Entrada de capturas da harness

No Linux, a partir da pasta do comparador, execute o comando após o término de uma gravação de jogo em MP4 H.264. Exemplo para o teste técnico existente

```sh
python3 -B app/import_capture.py cover ../dev8/dev8.mp4
```

O primeiro argumento é o identificador do alvo após #, sem o sufixo de quadro. O segundo aponta para o vídeo pronto. A ferramenta verifica o vídeo, copia para media e vincula pela API local. A página aberta detecta a troca automaticamente. Repetir a mesma gravação preserva o ajuste. Para trocar um vínculo existente por outro arquivo, acrescente `--replace`. Essa troca zera o ajuste e preserva o vídeo anterior. O importador não inicia emuladores nem monitora outras pastas. Para repetir a publicação automática da cena técnica após uma falha de rede, acrescente `--auto-cover` ao comando acima.

## Marcas nas abas

Os SVG ficam em `media/logos/` no comparador instalado, fora do Git. Os arquivos de referência são [PlayStation, Sony e Manabu Sakamoto](https://commons.wikimedia.org/wiki/File:Playstation_logo_colour.svg), [Nintendo 64](https://worldvectorlogo.com/logo/nintendo-64-2), [Dreamcast, Sega e Kenji Eno](https://commons.wikimedia.org/wiki/File:Dreamcast_swirl.svg) sob [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) e [GameCube, Yoshii Lizcano](https://commons.wikimedia.org/wiki/File:Nintendo_GameCube_symbol_logo.svg).

## Linux

Diretório do comparador na conta de revisão do Linux

```sh
cd ~/dev/helworks/builds/helengine-ps1/engrenagens/comparador
sh app/start.sh
systemctl --user status engrenagens-review.service
```

O script inicia ou reinicia apenas o comparador. O serviço é transitório e precisa ser iniciado novamente depois de reiniciar a máquina ou encerrar o gerenciador de serviços do usuário. Para parar, use `systemctl --user stop engrenagens-review.service`. O serviço escuta em loopback por padrão e não exige autenticação. Para compartilhar a aba na rede, defina o endereço da interface em ENGRENAGENS_BIND antes de iniciar o serviço. Qualquer dispositivo com acesso à porta pode ler os vídeos e editar alvos. Use somente em rede confiável.

Para instalar do zero, use Python 3, FFmpeg, ffprobe e systemd de usuário. Dentro do diretório acima, copie os arquivos desta pasta para app/, o longplay para media/reference.mp4 e a captura técnica para media/dev8.mp4. Execute `python3 -B app/prepare.py` e depois `sh app/start.sh`. A preparação preserva um índice existente. Faça backup de data/targets.json antes de substituir o índice. Execute `python3 -B app/test_server.py` para validar a API em um diretório temporário.
