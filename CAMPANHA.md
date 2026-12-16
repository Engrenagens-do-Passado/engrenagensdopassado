# Campanha do PS1

## PS1 de 2 MiB a 100%

Use gerar-rom.ps1 -Plataforma PS1 -WorkRoot $work e abra o CUE de output/ps1/Console-2MiB junto da ISO. O disco dispensa o lançador. Para o replay use campanha.ps1 -Retail -Replay -WorkRoot $work. A confirmação da dificuldade congela o quadro e libera o menu antes da leitura do CD. Verifique o vídeo bruto com tools/check_loading_video.py e a pasta da sessão.

## Desenvolvimento com 8 MiB

O perfil de desenvolvimento de 8 MiB inicia os vídeos da Epic e da Microsoft, abre o menu e carrega a primeira cena de **Cinzas**. O mesmo processo entrega o controle na cela. A campanha usa a cena de Steps desde o início. O marcador de tempo do comparador serve para localizar o trecho no vídeo de referência.

## Como rodar

Use a instalação local de Gears of War para PC, as entradas de Steps em `references/entrada` e o ambiente de build do PS1. Os pacotes de áudio da prisão em `CookedPC/Maps/SP_Prison` e os arquivos de tradução da abertura e da prisão ficam fora do Git. O lançador exige uma reserva ativa do Sweet Storage. Passe em `$work` o caminho absoluto de uma pasta reservada para esta sessão.

```powershell
.\ps1.ps1 -Campaign
.\campanha.ps1 -WorkRoot $work -SkipBuild -Cpu100
.\campanha.ps1 -WorkRoot $work -SkipBuild
```

As duas últimas chamadas usam a mesma compilação. Elas gravam áudio da SPU e vídeo do jogo no DuckStation isolado do Linux, com CPU a 100% e 800%, respectivamente. A velocidade de emulação é 1,0 e os multiplicadores de leitura e de busca do CD são 1. O carregamento da imagem inteira pelo emulador fica desativado. O disco de sessão só existe na RAM do Linux. Os dois arquivos Helvideo podem ser reutilizados na mesma reserva.

`.\ps1.ps1 -Menu -Steps` compila o mesmo perfil integrado. Os modos individuais `-Menu` e `-Steps` continuam disponíveis para testar as cenas separadamente.

Para jogar, use `.\campanha.ps1 -WorkRoot $work -SkipBuild -Play`. A prévia na área de trabalho do Linux é silenciosa. Enter inicia o menu. Use W e S para navegar, X para confirmar e C para voltar. Confirme a campanha para um jogador, o novo jogo e a dificuldade. A confirmação da dificuldade inicia a leitura da prisão pelo CD. A barra indica os bytes recebidos. Ao concluir a cena, use WASD para andar e Q e E para girar a câmera. F corresponde a R3 e acompanha o evento enquanto o aviso estiver ativo. Esc fecha a prévia.

Em **Options → Control Settings → Vibration**, a vibração começa ligada. No salão, os três impactos usam o relógio da cena mesmo com R3 solto. A captura isolada com teclado permite conferir a negociação e os comandos do DualShock pelo log. Para sentir os pulsos é preciso um controle com os motores mapeados. Confira a [gravação no segundo impacto](http://localhost:8794/?take=af126741b79e#features/steps@7327).

Use `.\campanha.ps1 -WorkRoot $work -Replay` para gravar a [Campanha](http://localhost:8794/#features/steps) desde o menu até a porta. A gravação segue sem cortes durante o carregamento e a abertura. O comparador seleciona 2 MiB a 100%. Use ?ram=8 para este perfil. Use `-Replay -Cpu800` para medir a mesma cena com overclock. O seletor acompanha a última versão sincronizada a 100%, inclusive quando há uma gravação mais nova a 800%. Escolha uma data para fixar um take antigo ou ver um teste sem sincronização.

Ao abrir o comparador sem número de quadro, a campanha começa pelas vinhetas da Epic e da Microsoft. Use o [atalho do menu](http://localhost:8794/#features/steps@463) para voltar ao início da tomada. No PC, o quadro 1567 dispara a cena e o quadro 1571 já cobre a troca do último quadro de carregamento no PS1. Os links com quadro explícito usam os tempos originais do OBS.

Use `.\campanha.ps1 -WorkRoot $work -Studios` para gravar a Epic, a Microsoft e a chegada ao menu a 100%. Acrescente `-Cpu800` para o segundo perfil. O contador mede a cadência da apresentação do jogo, que pode repetir imagens dos filmes codificados a 15 FPS. A gravação começa depois do início da amostragem, antes da primeira imagem da Epic. O publicador verifica o painel em cada quadro da cópia de revisão, 90 imagens da Epic e 132 da Microsoft, sem perdas nem falta de áudio.

## Conferência

`-Probe` executa a navegação automática sem gravar. O lançador imprime a pasta da sessão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\campanha`. Confira o log e os setores da imagem com o comando abaixo, substituindo a variável pelo caminho impresso.

```powershell
python -B tools/check_campaign.py $sessao
```

A verificação exige os dois filmes completos, a sequência das telas do menu, a música sem falta de dados, as onze falas, a passagem automática no tick 1643 e movimento do personagem e da câmera. Para conferir o replay completo e gravar o relatório de memória ao lado do log, use `.\harness.ps1 -Campaign -Ps1Log "$sessao\emulator.log"`. O lançador executa essa etapa antes de publicar a sincronização.

## Leitura e RAM no DuckStation

Os setores de `ASSETS.BIN` no CD CAM4 são independentes. O verificador confere os limites físicos usando o log e o recibo de montagem do disco.

1. No menu, a leitura da prisão deve permanecer em zero. A escolha da dificuldade libera os 3.362.816 bytes de áudio e abertura. A barra acompanha a leitura real.
2. No fim da abertura, o jogo lê 1.306.768 bytes da área jogável no espaço já liberado pelo áudio. A entrega do controle aguarda a leitura e libera os dados da cena.
3. A escolha de Combate solicita os 160 KiB do salão. O PS1 reaproveita a área das texturas de Marcus que já foram enviadas à VRAM. Na passagem, aguarda a GPU e descarta as referências do Dom.

O relatório `streaming.json` mostra os picos observados por fase. A meta de 2 MiB se aplica à RAM em uso. O perfil reserva uma arena de tamanho fixo e ainda exige o PS1 de desenvolvimento de 8 MiB. A [harness compartilhada](tools/steps_harness.md) permite que cada console use sua própria estratégia de leitura.

### Comparação de CPU de 16/12/2026

Os dois takes usaram o mesmo disco, 8 MiB e CD em 1×. Os FPS são medianas das amostras do painel por fase. Os tempos vêm dos eventos do emulador. A duração da tela de carregamento também inclui a entrega do áudio do menu.

| CPU | Carregamento | Abertura | Caminhada | Leitura do salão | Pico de RAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| [100%](http://localhost:8794/?take=c4b582d6bc94#features/steps@1571) | 11,469 s | 13,4 FPS | 15,9 FPS | 0,920 s | 4,75 MiB |
| [800%](http://localhost:8794/?take=16632b624de4#features/steps@1571) | 12,039 s | 59,4 FPS | 59,4 FPS | 0,619 s | 4,75 MiB |

Os dois takes da tabela registraram a câmera durante o desenho. Para auditar todos os ticks de efeito mesmo quando a CPU não entrega um desenho por atualização, use `.\campanha.ps1 -WorkRoot $work -Replay -TraceCamera`. O executável fica em `campanha-trace` e os logs permanecem na pasta da sessão. A harness distingue as amostras desenhadas (`rendered=1`) das calculadas entre dois desenhos (`rendered=0`).

A [captura de diagnóstico](http://localhost:8794/?take=c2731f947eba#features/steps@7327) validou 88 amostras e desenhou 31 delas. O custo das mensagens adicionais afeta os FPS. Por isso a Campanha dá preferência às gravações comuns para comparar desempenho.

Os vídeos ficam em `footage/menu` nos destinos definidos em `AGENTS.md`, inclusive quando a validação falha. O executável salvo no build contém apenas o espaço reservado para a autorização da sessão e continua bloqueado quando iniciado sozinho.
