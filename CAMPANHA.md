# Campanha do PS1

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

Para jogar, use `.\campanha.ps1 -WorkRoot $work -SkipBuild -Play`. A prévia na área de trabalho do Linux é silenciosa. Enter inicia o menu. Use W e S para navegar, X para confirmar e C para voltar. Confirme a campanha para um jogador, o novo jogo e a dificuldade. Durante os primeiros 1,5 s de carregamento, C permite cancelar. Ao concluir a cena, use WASD para andar e Q e E para girar a câmera. Esc fecha a prévia.

## Conferência

`-Probe` executa a navegação automática sem gravar. O lançador imprime a pasta da sessão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\campanha`. Confira o log e os setores da imagem com o comando abaixo, substituindo a variável pelo caminho impresso.

```powershell
python -B tools/check_campaign.py $sessao
```

A verificação exige os dois filmes completos, a sequência das telas de menu, a música sem falta de dados, as onze falas, a passagem automática no tick 1643 e movimento do personagem e da câmera. Compare os tempos de carregamento a partir da escolha de dificuldade. A leitura da prisão começa em segundo plano no menu, então o tempo na tela de carregamento depende do tempo gasto na navegação.

Os vídeos ficam em `footage/menu` nos três arquivos permanentes. O executável salvo no build contém apenas o espaço reservado para a autorização da sessão e continua bloqueado quando iniciado sozinho.
