# Memória de Steps no PS1 de 32 MiB

A comparação seguinte move as poses e o cenário para o CD. Os ensaios de carga e a medição do código estão em `C:\dev\helprojs\engrenagens\tests\ps1_memory\STREAMING.md`.

## Revisão integrada com a animação compartilhada

A versão mais recente reutiliza as funções de transformação e pose de descanso que entraram no projeto durante o ensaio. Repetimos a abertura e os 840 comandos nas duas builds a 100%. A reserva do compacto continuou em **4.368.117 B**, com **135.904 B de código**. A redução sobre a referência integrada foi de **2.508.800 B (2.450 KiB)**. A execução do compacto a 800% registrada adiante pertence à build anterior.

| Medida | Referência integrada | Compacto integrado |
| --- | ---: | ---: |
| Reserva estática | 6.876.917 B | 4.368.117 B |
| Pico no painel durante a abertura | 6.274 KiB | 3.631 KiB |
| Pico no painel durante o controle | 2.426 KiB | 1.337 KiB |
| Última janela no salão | 1.946 KiB | 761 KiB |
| Abertura em FPS | 9,09 | 13,99 |
| Controle em FPS | 12,45 | 12,53 |
| Desenho durante o controle | 68,383 ms | 65,653 ms |

O executável gerado pelo comando normal tem o mesmo SHA-256 do teste integrado, `3f035f485a7fb91376b0f6d8d113a4fef05f8e0bb3a550d4c68268c5b858be88`. A entrada de cada compilação está registrada em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\postmerge8-sources.json`.

Na comparação de cadência fixa com o código integrado, a referência usou 14.662 campos e o compacto 11.397. As 2.483 imagens tiveram as mesmas assinaturas nas duas versões e na rodada anterior. A música tocou sem esvaziar a fila e o banco de áudio foi idêntico. Na parte sob controle, o ganho de 0,08 FPS é pequeno. O benefício principal nessa fase foi a memória.

- Relatório da revisão integrada em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\memoria-integrada.html`.
- Dados de abertura, controle e integridade em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\integracao.json`.
- Executável de desenvolvimento bloqueado em `C:\dev\helworks\builds\helengine-ps1\engrenagens\block32-compact\out\helengine_ps1.ps-exe`.

## Rodada anterior com os dois relógios

Em 16 de dezembro de 2026, a entrada direta compacta liberou **2.510.848 bytes (2.452 KiB)** para o heap da área baixa em relação à referência da mesma rodada. O perfil inclui a abertura da prisão, a entrega do controle no tick 1.643 e mais 840 ticks até o salão. A versão exige a instalação local do jogo de PC tanto na preparação quanto na execução. O executável sozinho permaneceu bloqueado durante os 180 campos do teste.

O painel termina em **761 KiB**. Para iniciar, o executável reserva **4.368.117 bytes (4,17 MiB)**. Ainda não cabe em um PS1 de varejo com 2 MiB. A máquina de desenvolvimento usada neste ensaio é o PSoXide no Linux com 32 MiB e CPU a 100%. A janela de 8 MiB aceita DMA e os 24 MiB restantes são exclusivos da CPU. O mapa do linker descreve apenas a primeira janela. Os testes verificam os 16 bancos de memória.

## Três maneiras de ler a memória

| Medida | Referência | Compacto anterior | Compacto atual |
| --- | ---: | ---: | ---: |
| Reserva estática, incluindo código e dados | 6.878.965 B | 5.048.405 B | 4.368.117 B |
| Código `.text`, incluído na reserva | 167.216 B | 171.328 B | 136.224 B |
| Pico da abertura no painel | 6.276 KiB | 4.338 KiB | 3.631 KiB |
| Pico sob controle no painel | 2.425 KiB | 1.502 KiB | 1.337 KiB |
| Última amostra do salão no painel | 1.950 KiB | 926 KiB | 761 KiB |
| FPS da abertura | 9,81 | 13,06 | 13,95 |
| FPS sob controle | 12,35 | 12,67 | 12,73 |

As colunas das extremidades foram medidas com o mesmo código e a mesma entrada. A coluna central é histórica, anterior às alterações paralelas de telemetria e da campanha. Sobre essa versão, a reserva caiu mais **680.288 B**, inclusive **35.104 B de código**. Para isolar a comparação atual use as colunas das extremidades.

1. **Reserva estática.** O mapa da build contabiliza código, dados e reservas. O espaço para o heap na janela baixa subiu de 1.378.568 para 3.889.416 B. O código já entra no total.
2. **Ocupação durante o replay.** A telemetria contabilizou 3.716.272 B no pico da abertura, 1.367.468 B no pico do controle e 777.532 B na última janela. O painel usa KiB e inclui arredondamentos. Cada perfil tem janelas próprias. Compare os picos por fase e observe o tick de cada amostra.
3. **Áreas reutilizáveis da cena.** Ao entregar o controle, a abertura devolveu os 1.654.784 B da sua área. Havia mais 228.564 B na área das salas, totalizando 1.883.348 B. A travessia devolveu outros 262.656 B, deixando 491.220 B na área das salas. Esses trechos continuam reservados no executável. São usados localmente pela cena e não devem ser somados ao heap como memória livre nem tratados como um intervalo contíguo.

As duas builds chegaram ao mesmo pico de 1.028.416 B na VRAM, 447.840 B na SPU e 3.248 B na área exclusiva da CPU. Cada memória tem seu próprio orçamento.

## O que muda no carregamento

A opção `-Dev32 -Steps -Compact` ativa `ENG_PACKED_PLAYER`. A referência `-Dev32 -Steps`, a campanha pelo menu e a entrada direta do passeio continuam com seus caminhos próprios. A trilha de música permanece em RAM. O empacotador só prepara os recursos privados em memória, após validar a instalação. Cada área tem limites verificados antes de entrar no console. Um pacote fora dos limites é recusado.

- A abertura caiu de 3.037.792 B para 1.610.460 B de dados. Os 434.260 B de transferências e os 1.176.200 B de conteúdo ativo têm tempos de vida diferentes. A abertura usa 13.200 B de cache e 26.112 B de trabalho. As listas de desenho da abertura ocupam 188.232 B e as da partida, 131.232 B, em momentos distintos. Há duas listas por fase. A reutilização depende da conclusão do DMA.
- O personagem usa um bloco MRC2 de 560 KiB. `Ps1Indexed16` restaura 128 faixas de 2.048 texels de 16 bits. As cores e o bit de semitransparência são exatos. A representação indexada inclui saída literal para uma faixa que não economizaria espaço. A textura ocupa 297.540 B no pacote e produz 524.288 B temporários.
- `Ps1Delta16` conserva 128 poses de uso frequente em 71.512 B e as expande para 181.248 B. As outras 220 ocupam 174.516 B e têm um ponto de reinício a cada cinco poses. Cada uma das sete direções tem duas linhas, 19.824 B de cache no total. O leitor respeita o início dos dados ainda não consumidos. Cada passo usa a memória preparada antes da partida.
- A partir do tick 1.307, a pré-carga aproveita somente a parte da música que a fila da SPU já copiou. Se não houver bytes suficientes, ela espera. Na medição a 100% o personagem ficou pronto no tick 1.562, após 695.552 B enviados. Não há leitura de música no CD durante esse percurso.
- O bloco RMS1 guarda os dois ambientes e o companheiro em 312 KiB. As 48 páginas de 8 KiB reconstituem 384 KiB. Cada página usa RLE de até 128 bytes repetidos ou dados literais. O decodificador expande uma página por tick até o tick 1.610. Só usa cópia intermediária quando há sobreposição. A tabela de comprimentos, o HUD e essa cópia cabem em 15.204 B já disponíveis. A troca preserva 33 ticks de margem até o controle. A verificação de integridade cobre comprimentos, conteúdo e preenchimento.

## Tempo de quadro e integridade

| Perfil | Abertura FPS | Update ms | Draw ms | Controle FPS | Update ms | Draw ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Referência a 100% | 9,81 | 2,016 | 99,091 | 12,35 | 1,790 | 69,318 |
| Compacto a 100% | 13,95 | 2,498 | 63,681 | 12,73 | 1,659 | 64,844 |
| Compacto a 800% | 49,75 | 0,441 | 8,945 | 35,91 | 0,569 | 14,541 |

São médias das janelas com painel, som e relógio normal. O trabalho de atualização da abertura subiu 0,482 ms a 100%, enquanto o desenho caiu 35,410 ms. A opção `-O2 -finline-limit=200` usa 10 KiB a mais que `-O2` isolado, que mediu 12,45 FPS na abertura e 12,06 FPS sob controle. A opção escolhida vale só para a cena compacta e ainda reduz o código em 30.992 B frente à referência atual. Os 800% são um ensaio de desenvolvimento separado.

A verificação visual usa compilação com cadência fixa, sem o painel ou a música por tempo real. A referência apresentou 14.666 campos e o compacto 11.253. A comparação por tick encontrou 2.483 assinaturas FNV iguais, sem omissões. O SHA-256 da sequência foi `855ce60e3078a64f0df22386070fc0ba9d426e7f6423a3a6dcb79171b2cda8ff`. Os FPS da tabela vêm da reprodução normal.

Na reprodução normal, os dois perfis usaram o mesmo banco de áudio e roteiro, com 11 falas, 21 contatos, 17 liberações, 1.841.336 amostras de música e zero esvaziamentos da fila. A SPU voltou aos 125.952 B permanentes. A análise de PCM verificou atividade e duração pelos ciclos reais de barramento. O instante exato de uma fala pode variar com o quadro. A equivalência bit a bit do PCM foi verificada separadamente no passeio.

O diagnóstico `-Cycles` percorre os 220 pares de poses de três formas. Com acesso sequencial, a média foi 1,145 ms e o pior caso 1,664 ms. Com salto de 17 posições, 4,060 e 5,760 ms. Com cache frio a cada par, 4,056 e 5,824 ms. Grupos de dez chegaram a 12,544 ms em um ensaio anterior, por isso o pacote atual reinicia a cada cinco. Os três testes rodam na variante de comparação e não pesam no executável normal.

## Criar, liberar e reduzir

Ensaio da Helengine na máquina de 32 MiB, usando 50 lotes de 200 registros de 64 B. O custo se refere a registros, sem a lógica de instanciar uma entidade completa, carregar um modelo ou transferir uma textura.

| Método | Criar em ms | Liberar em ms | Retidos antes de reduzir |
| --- | ---: | ---: | ---: |
| SDK, em ordem | 0,595 | 0,411 | 0 B |
| Blocos de 32, em ordem | 0,495 | 0,483 | 15.316 B |
| SDK, ordem alternada | 0,596 | 2,129 | 0 B |
| Blocos de 32, ordem alternada | 0,494 | 0,489 | 15.316 B |

Outro teste substituiu 50 dos 200 registros em cada uma de 1.000 atualizações. O limite foi de 256. Os metadados da tabela de páginas estão incluídos nas duas colunas de bytes abaixo. Depois da redução, sobra um registro vivo. Após a liberação total, todas as cinco configurações chegaram a zero bytes de páginas.

| Registros por página | Com 200 ativos | Com 1 ativo | Criar 200 a frio | Reduzir a 1 | Substituir 50, criar + liberar |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 14.044 B | 700 B | 0,696 ms | 0,071 ms | 0,255 ms |
| 16 | 14.380 B | 1.180 B | 0,581 ms | 0,038 ms | 0,248 ms |
| 32 | 15.364 B | 2.236 B | 0,547 ms | 0,018 ms | 0,244 ms |
| 64 | 17.488 B | 4.396 B | 0,532 ms | 0,011 ms | 0,243 ms |
| 128 | 17.456 B | 8.740 B | 0,496 ms | 0,008 ms | 0,237 ms |

Se a cena alterna entre um único registro e muitos, 8 ou 16 registros por página reduzem a reserva mínima. Blocos de 32 equilibram as duas cargas. Para liberação sequencial sem reutilização, o SDK liberou mais rápido. Os números não justificam um tamanho único para todas as cenas.

## Streaming a 2×

O diagnóstico passa pelo leitor da Helengine, com setores de 2.048 B, páginas de 8 KiB e fila de 16 KiB. A tabela usa o tempo total, inclusive o encerramento da leitura. Cada coluna mede o bloco do pacote compacto, já com sua representação interna, e o ganho adicional possível ao aplicar RLE no transporte.

| Bloco | Sem RLE externo | RLE até 32 | RLE até 128 |
| --- | ---: | ---: | ---: |
| Abertura | 5.467,456 ms | 5.301,120 ms | 5.281,216 ms |
| Personagem | 1.954,624 ms | 1.861,440 ms | 1.848,128 ms |
| Salas | 1.129,600 ms | 1.109,696 ms | 1.109,632 ms |

As nove leituras terminaram sem paradas. Em outra carga com 3 MiB de poses no formato anterior, houve uma parada controlada com fila de 16 KiB. Com 32 KiB ela desapareceu. A prova de tamanho maior que a RAM processou 36 MiB em 4.608 páginas, com pico de 10.232 B na fila e 122,865 s no total. A taxa de leitura continua limitada à unidade a 2×.

No passeio direto jogável, o painel caiu de 266 para 192 KiB com o CD. O tempo de leitura do ambiente caiu de 818,880 para 745,728 ms com RLE. Incluindo a reinicialização do leitor, os tempos foram 960,640 e 887,488 ms. A partida passou de 31,00 a 30,99 FPS. O teste de cadência fixa conferiu 600 imagens e 450.560 amostras estéreo, assinatura PCM `15138afe`. Já a abertura compacta ainda parte de um pacote em RAM. O ensaio de 36 MiB mede o leitor separadamente.

## Reproduzir

Use o servidor Linux autorizado em sessão isolada. A harness usa o executável bloqueado, prepara os dados em memória, verifica a saída e guarda apenas as contagens e assinaturas. Nenhuma gravação de jogo é gerada.

```powershell
# Configure ENGRENAGENS_SSH ou o arquivo privado de revisão antes de executar.
& 'C:\dev\helprojs\engrenagens\ps1.ps1' -Dev32 -Steps -Compact
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case Campaign -Cycles -Fast
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case WorkingSet
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case Tour
python -B 'C:\dev\helprojs\engrenagens\tests\test_ps1_compact.py'
python -B 'C:\dev\helprojs\engrenagens\tests\test_ps1_player.py'
```

O teste padrão compara a CPU a 100%. `-Fast` acrescenta uma execução com a CPU a 800% usando o mesmo executável compacto, com log separado. `-Cycles` acrescenta o ensaio de acesso às poses na compilação de cadência fixa. A opção `-Case WorkingSet` cobre criação, descarte, variação da capacidade das páginas e leitura sequencial.

A suíte local passou em 141 testes. A verificação nativa reconstruiu as oito trilhas da abertura, 262.144 texels, 348 poses, 660 pares e 6.289 misturas. A passagem com sanitizadores de memória e comportamento indefinido terminou sem erro. Os testes dos codecs da Helengine incluíram 258 casos de Delta16 e 81 de Indexed16.

## Evidências locais desta rodada

- Relatório interativo em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\memoria-ps1.html`.
- Comparação das compilações em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-khlNyg0S\campaign.json`. O SHA-256 do executável normal conferido foi `d2faaf7425befff998b086cebe288c8c952977dc1dfef5b3cb590c310c497e08`.
- Revisões e integridade do código que gerou os executáveis em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\accept8-sources.json`.
- Medição do compacto anterior em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-O5XlJS5D\campaign.json`.
- Criação e leitura em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-3PIXudzf\results.json`.
- Passeio direto em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-sCE6ZBEA\results.json`.
- Testes em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\accepted8-python.log` e `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-196205\final7-check\asan.log`.
- Integração dos recursos da Helengine em `C:\dev\helworks\helengine-ps1\docs\AnimationAndRecordMemory.md`.
