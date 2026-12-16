# Streaming de cena de Steps no PS1

Em 16 de dezembro de 2026, a entrada direta com CD reservou **2.752.928 bytes**. A versão compacta com tudo na RAM reservou **4.368.101 bytes**. A economia de 1.615.173 bytes já inclui os 19.840 bytes a mais de código. A música inteira chega pela RAM. O leitor fica disponível para poses, geometria, texturas e os próximos dados do jogo.

Esta medição usa o PSoXide de desenvolvimento no Linux com 32 MiB, DMA limitado aos primeiros 8 MiB e leitura de dados a 2×. A campanha de varejo, o menu CAM5 e a execução no DuckStation têm verificação própria. A entrada direta medida aqui **ainda excede 2 MiB**. A reserva estática sozinha ultrapassa esse limite em 655.776 bytes, antes de contar região de sistema, pilha e heap.

## Reprodução do ensaio

Execute no ambiente autorizado com o Gears de PC instalado, o backend da Helengine e a máquina Linux configurados. Use a raiz do backend para a compilação. A primeira linha de saída da medição identifica a pasta nova de resultados. O relatório recebe essa pasta como argumento.

~~~powershell
Set-Location -LiteralPath C:\dev\helworks\helengine-ps1
& C:\dev\helworks\helengine-ps1\scripts\test-stream-memory.ps1
python -B C:\dev\helprojs\engrenagens\tests\test_steps_stream.py
& C:\dev\helprojs\engrenagens\ps1.ps1 -Dev32 -Steps -Compact -Stream
& C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1 -Case Campaign -Stream -Load -Compression -Cycles -Fast
~~~

Para gerar outra cópia do painel com os logs desta rodada, escolha um nome de saída ainda livre.

~~~powershell
$root = 'C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-213540\validated'
python -B C:\dev\helprojs\engrenagens\tests\ps1_memory\dashboard.py $root --fast
~~~

Os dados da sessão são montados em memória. O modelo em disco permanece bloqueado. As verificações usam a saída interna de vídeo e áudio com contagens e assinaturas. Não há mídia do jogo no relatório.

## Resultados da integração

| Perfil a 100% de CPU | Reserva estática, B | Código, B | Heap baixo, B | Pico da abertura, KiB | Pico com controle, KiB | Última leitura, KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Referência | 6.876.901 | 165.424 | 1.380.632 | 6.274 | 2.427 | 1.946 |
| Compacto em RAM | 4.368.101 | 136.656 | 3.889.432 | 3.631 | 1.336 | 762 |
| Compacto com CD | 2.752.928 | 156.496 | 5.504.608 | 2.454 | 1.377 | 752 |
| CD com a carga de teste | 2.759.120 | 161.296 | 5.498.416 | 2.457 | 1.381 | 758 |

O mapa mede a reserva ao carregar o executável. O painel mede uma janela de cerca de meio segundo e inclui a posição da pilha e os descritores na RAM exclusiva da CPU. Ele desconta intervalos já disponíveis para a cena. Uma área devolvida dentro de outro recurso continua na reserva estática. O pico com controle do perfil CD ficou **41 KiB acima** do compacto em RAM e a última amostra ficou 10 KiB abaixo. Evite deduzir a memória de arranque desse último valor.

| Perfil | FPS na abertura | FPS com controle | Update com controle, ms | Draw com controle, ms |
| --- | ---: | ---: | ---: | ---: |
| Referência a 100% | 10,00 | 12,45 | 1,75 | 68,48 |
| Compacto a 100% | 13,95 | 14,73 | 1,47 | 62,11 |
| CD a 100% | 13,15 | 14,65 | 1,85 | 62,28 |
| CD com carga a 100% | 13,19 | 12,12 | 8,52 | 70,33 |
| Compacto a 800% | 49,59 | 38,47 | 0,44 | 11,57 |
| CD a 800% | 49,55 | 38,54 | 0,54 | 12,51 |
| CD com carga a 800% | 49,60 | 37,61 | 0,83 | 12,72 |

São médias das janelas com áudio. As três últimas execuções alteram só a CPU. A diferença de centésimos de FPS entre os perfis a 800% cabe na variação de agendamento. A interpolação incremental da malha preserva as frações até o deslocamento final, calcula a última coluna na borda exata e evita cópias de vértices durante o recorte. No perfil CD, o custo de desenho com controle caiu de 64,92 para 62,28 ms, a média de FPS subiu de 12,59 para 14,65 e o código diminuiu 720 bytes.

## O que fica na RAM

- O banco SPU3 ocupa 1.622.016 bytes ao iniciar. Contém 1.052.192 bytes de música ADPCM e os demais sons. A fila da Helengine fornece a trilha à SPU. Só o prefixo já copiado pode voltar a ser usado. Preservar o som em RAM deixa a leitura de cenário independente da reprodução da música.
- A abertura ativa ocupa 658.460 bytes no espaço de 933.888 bytes. Os 952.000 bytes de poses retirados do corpo antigo viram 21 blocos com tabelas e alinhamento. O empacotador mantém linhas e diferenças inteiras, inclusive o vizinho que a interpolação pode pedir antes de uma fronteira.
- Duas janelas de 64 KiB alternam leitura e consumo. A janela ociosa pode servir de fila para o cenário. A próxima pose só usa dados verificados. A Helengine termina as linhas puladas antes de transferir cada trilha para outro bloco. A passagem do controle no tick 1.643 devolve 131.072 bytes após a última cadeia da GPU.
- As duas listas da abertura usam 120.968 bytes e as duas da sala, 93.424 bytes em outra fase da mesma área. Cada uma começa com 1.408 comandos e pode crescer em páginas de 128 até 2.250 e 2.000, respectivamente. Em cadência fixa os picos foram de 1.372 e 1.337. Uma execução separada com base 1.024 forçou o crescimento dos dois lados e conservou os 2.483 hashes. A redução de páginas aguarda o DMA. As medições de áreas dos dois lados pertencem a fases distintas.
- O acompanhante e os comandos entram a partir do tick 80. O personagem entra a partir de 1.120, sobre intervalos já devolvidos. No tick 1.562 as 128 poses de uso imediato estavam prontas. A cela entra a partir de 1.600. O salão ocupa o mesmo espaço de 160 KiB depois da transferência da cela para a VRAM. No ensaio integrado essa leitura começou no tick 1.703 e terminou em 1.717. A troca de sala devolveu mais 262.656 bytes.

## Disco e integridade

O diretório SCD3 de 316 bytes contém a assinatura, o setor inicial 32, 25 trios de tamanho físico útil, tamanho decodificado e verificador, a soma de setores e o CRC32 do diretório. Cada valor tem 32 bits em little-endian. Os setores de dados têm 2.048 bytes. A imagem transitória usa o enquadramento do emulador e não é uma masterização para hardware físico. O perfil CAM5 compartilha a decodificação das poses e o pacote MRC2, mas possui outro diretório.

O leitor usa DMA direto para os blocos de poses. Cada um começa com onze tamanhos em bytes e os intervalos correspondentes das trilhas. As outras quatro transferências usam páginas de até 8 KiB e uma área temporária de uma página. O codificador só guarda a versão comprimida se economizar pelo menos 1/16 do tamanho daquele bloco. O cabeçalho e o alinhamento entram no total de setores. A leitura fecha e devolve o leitor entre trechos. O lançador compara a estrutura e o console verifica a integridade antes de expor os dados.

| Modo no mesmo executável | Setores | Páginas com RLE | Soma das leituras, s | Folga antes do controle, ticks |
| --- | ---: | ---: | ---: | ---: |
| Sem RLE adicional | 967 | 0 | 9,715 | 25 |
| Até 32 bytes | 910 | 47 | 9,428 | 27 |
| Até 128 bytes | 905 | 55 | 9,378 | 27 |

Todas as variantes reconstruíram 1.948.476 bytes. O modo de 128 bytes economizou 62 setores, ou 126.976 bytes, sobre a entrada sem RLE. A soma inclui espera e fechamento. A fila teve pico de 64.672 bytes. O primeiro bloco ocupou cinco consultas antes da cena. As poses seguintes chegaram com pelo menos 15 ticks de folga a 100%. O replay não precisou segurar a simulação nem perdeu setores.

## Carga durante o controle

A opção -Load acrescenta 5 MiB de páginas numeradas das duas salas, repetidas em memória para ocupar o leitor. Esse volume é sintético. A cena, a música, a câmera e o trajeto continuam ativos. O leitor transferiu as 640 páginas entre os ticks 1.719 e 2.227 em 1.020 campos, ou **17,203 s a 297,61 KiB/s**. A máquina usa 2.172 ciclos por linha, 263 linhas por campo e 33.868.800 ciclos de base por segundo. O cálculo conserva o relógio de CD mesmo com CPU acelerada.

Cada página cria 128 registros de 64 bytes. A conferência lê em ordem permutada, calcula uma assinatura e libera em outra ordem. Os 81.920 registros custaram em média 8,206 µs para criar com cópia e 2,927 µs para liberar. O pior lote completo levou 3,648 ms. As referências vencidas foram rejeitadas. A fila atingiu 45.056 bytes e não precisou parar. Voltaram os 75.344 bytes emprestados, incluindo fila, tabela, páginas e identificadores. Esses custos medem registros simples. Instanciar uma entidade com malha, IA e física acrescenta o trabalho dos componentes.

Ao repetir essa mesma carga com a CPU a 800%, o leitor entregou **298,20 KiB/s em 17,170 s**. A fila chegou a 22.528 bytes e não precisou parar. A criação e o descarte levaram 1,260 e 0,363 µs por registro, respectivamente, e o pior lote levou 0,512 ms. Os totais, as assinaturas dos dados e dos registros e os 75.344 bytes devolvidos coincidiram entre os dois relógios. O limite de leitura de 2× continuou valendo.

## Arquivos maiores que a RAM e entrada direta no salão

São dois ensaios separados da carga simultânea da campanha. O comando `C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1 -Case WorkingSet` exercita um arquivo sintético de 36 MiB úteis em 4.608 páginas. A leitura passou por uma fila de 16 KiB, chegou a 10.232 bytes enfileirados e terminou sem pausas. Os cabeçalhos elevaram os bytes de entrada a 37.785.600. O teste confere o conteúdo de cada página em sequência. Os valores estão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-6recbHZv\results.json`.

No passeio direto, `C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1 -Case Tour` mediu 192 KiB e 30,99 FPS com CD. A entrada residente usou 266 KiB. As 600 imagens e os 450.560 pares estéreo coincidiram. Esse trecho usa apenas o ambiente sonoro da sala. Os resultados estão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-j9FY8Awg\results.json`.

## Verificações e limites

No host, as oito trilhas reconstruíram 2.133.144 bytes originais com 13.200 bytes de linhas em cache. O verificador do personagem comparou 262.144 pixels, 348 poses, 660 pares de poses e 6.289 combinações. As seis suítes nativas passaram com verificadores de endereço e comportamento indefinido. Os testes entre os codificadores e leitores cobriram 258 exemplos de diferenças de poses e 81 de pixels indexados.

Cada perfil de diagnóstico produziu as mesmas 2.483 assinaturas FNV de tela, uma por tick lógico, com painel e áudio de tempo real desligados. As 840 entradas de controle após a abertura terminaram com assinatura 2216468728. O diagnóstico de carga em cadência fixa reduziu a velocidade de consumo e provocou 52 pausas por fila cheia. O leitor retomou a transferência e conferiu todos os dados. O teste de carga em tempo real teve zero pausas.

Nas execuções normais o banco de áudio teve o mesmo SHA-256. A música tocou 1.841.336 amostras, com onze falas, 21 contatos e zero faltas de áudio. A contagem da saída estéreo bateu com o relógio da SPU. Isso verifica o conteúdo de origem, os eventos e a continuidade. A mistura final pode variar com os instantes de atualização. O teste de corrupção alterou um byte da primeira leitura, verificou o bloqueio por 180 campos e confirmou o leitor fechado sem área de trabalho retida.

O diretório local `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-213540\validated` reúne os controles da primeira execução e as novas medições após a revisão da malha. `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-213540\validated\complete-inputs.json` identifica a origem e o SHA-256 de cada entrada. Após a integração com a frente de 2 MiB, a recompilação de 32 MiB e o replay completo a 100% reproduziram o mesmo executável e o mesmo log, byte por byte. O executável bloqueado do perfil com CD tem SHA-256 34922e79c96ce1430b0535b18f3d605004e1610d91116f9b815cb5a0789d020c. A série dos quadros tem SHA-256 855ce60e3078a64f0df22386070fc0ba9d426e7f6423a3a6dcb79171b2cda8ff.

A documentação da Helengine está em `C:\dev\helworks\helengine-ps1\docs\AnimationAndRecordMemory.md`. O relatório desta rodada está em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-213540\memoria-ps1.html`.
