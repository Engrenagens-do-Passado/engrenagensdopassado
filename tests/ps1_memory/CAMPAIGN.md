# Memória da abertura e dos primeiros passos no PS1

A medição com a trilha em RAM e leitura da cena durante a partida está em `C:\dev\helprojs\engrenagens\tests\ps1_memory\STREAMING.md`.

Esta é a primeira medição do perfil compacto. A rodada seguinte inclui texturas e poses do personagem, expansão das salas e o custo do código na memória. Confira os novos resultados em `C:\dev\helprojs\engrenagens\tests\ps1_memory\PLAYER.md`.

Medição de 16 de dezembro de 2026. A entrada direta de Steps começa na abertura da prisão, entrega o controle no tick 1.643 e percorre mais 840 ticks, incluindo a passagem ao salão. A referência e o perfil compacto usam a mesma instalação local, a mesma entrada e o mesmo relógio. Os modos de passeio e de campanha pelo menu têm cargas diferentes.

## Integração com câmera e vibração

Outra alteração no projeto acrescentou efeitos de câmera e comandos do controle durante a medição. Repetimos a execução normal dos dois perfis após a integração. Os números desta tabela pertencem à segunda versão, com os mesmos 115 arquivos de entrada nas duas builds. A comparação quadro a quadro da seção seguinte usa a versão congelada antes dessas alterações.

| Indicador | Referência integrada | Compacto integrado |
| --- | ---: | ---: |
| Reserva estática | 6.878.965 B | 5.048.405 B |
| Código `.text` | 166.720 B | 171.328 B |
| Pico na abertura | 6.276 KiB | 4.338 KiB |
| Pico durante o controle | 2.426 KiB | 1.502 KiB |
| Última amostra no salão | 1.950 KiB | 926 KiB |
| FPS médio das janelas de abertura | 9,60 | 13,06 |
| FPS médio das janelas com controle | 12,56 | 12,67 |
| Desenho com controle | 66,197 ms | 65,152 ms |

A reserva estática caiu 1.830.560 bytes, mesmo com 4.608 bytes a mais de código. No salão sobraram exatamente 1.024 KiB adicionais para reutilização segundo o painel. A diferença de 0,11 FPS durante o controle é pequena. Uma execução de cada versão não estabelece ganho estável nessa fase. Os dois testes passaram pela mesma rota, verificaram as amostras da SPU com o relógio em ciclos, reproduziram o mesmo banco de áudio e completaram a música sem falta de dados.

O relatório da integração está em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-a0af61\integration.json`. O manifesto é `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-a0af61\latest-sources.json`.

Depois do teste, a compilação com o comando normal gerou o mesmo modelo integrado em `C:\dev\helworks\builds\helengine-ps1\engrenagens\block32-compact\out\helengine_ps1.ps-exe`. O SHA-256 dessa versão é `81b1d368716a418b265785d3334afe5b4843c7d9abcb05d45a635f3f4a3b772d`. Ele identifica o executável vazio usado pelo lançador. Os dados da instalação continuam fora do arquivo.

## Resultado nas duas fases antes da integração

O perfil compacto reduziu o maior valor observado no painel em 1.936 KiB na abertura e 926 KiB durante o controle. A última amostra ficou 1.022 KiB abaixo da referência. O painel arredonda para cima e inclui o uso da pilha no instante da coleta. Os picos são máximos das janelas de telemetria. A abertura ainda excede 2 MiB.

| Medida | Referência | Compacto | Variação |
| --- | ---: | ---: | ---: |
| Pico do painel na abertura | 6.272 KiB | 4.336 KiB | −30,9% |
| Pico do painel com controle | 2.424 KiB | 1.498 KiB | −38,2% |
| Última amostra no salão | 1.946 KiB | 924 KiB | −52,5% |
| Última amostra residente, sem pilha | 1.991.112 B | 945.096 B | −1.046.016 B |
| VRAM máxima contabilizada | 1.028.416 B | 1.028.416 B | 0 B |
| SPU máxima contabilizada | 447.840 B | 447.840 B | 0 B |

O painel parte do endereço do heap, subtrai áreas já reutilizáveis e soma dados em RAM exclusiva da CPU. Uma faixa de cena reaproveitável continua mapeada no executável. Ela pode receber dados do jogo conforme a sua duração e alinhamento. Somá-la ao heap livre do alocador geral contaria memórias de naturezas diferentes. A menor amostra durante o controle também não representa o custo para iniciar o jogo.

| Componente no mapa da build | Referência | Compacto | Variação |
| --- | ---: | ---: | ---: |
| Código `.text` | 163.120 B | 168.400 B | +5.280 B |
| Arquivo de recursos com espaços para a sessão | 6.314.236 B | 4.840.188 B | −1.474.048 B |
| Outros dados, BSS e alinhamento | 397.457 B | 37.713 B | −359.744 B |
| **Reserva estática total** | **6.874.813 B** | **5.046.301 B** | **−1.828.512 B** |
| Capacidade do heap na janela de DMA | 1.382.720 B | 3.211.232 B | +1.828.512 B |

A terceira linha é o restante da reserva estática após descontar o código e o arquivo de recursos. A queda líquida já considera o decodificador. O linker usa `development-8MiB` para a janela baixa. O teste de inicialização verifica 16 bancos de 2 MiB, 8 MiB acessíveis por DMA e 24 MiB exclusivos da CPU. O teste também verifica o retorno da tabela de ordenação à janela baixa.

## Velocidade e fidelidade

PSoXide isolado no Linux, CPU a 100%, relógio normal e painel ativo. A tabela usa a média das janelas do painel em cada fase. Os tempos medem CPU e espera durante cada operação. A cadência da simulação e as medições de desenho têm relógios distintos.

| Fase | Perfil | Janelas | FPS | Atualização | Desenho |
| --- | --- | ---: | ---: | ---: | ---: |
| Abertura | Referência | 100 | 9,34 | 2,152 ms | 104,095 ms |
| Abertura | Compacto | 106 | 13,31 | 1,540 ms | 67,207 ms |
| Com controle | Referência | 55 | 12,24 | 1,780 ms | 71,042 ms |
| Com controle | Compacto | 53 | 14,07 | 1,561 ms | 62,447 ms |

As duas execuções normais produziram 4.969 campos e a mesma sequência de 28 amostras de movimento e eventos de trajeto. A posição final conservou a assinatura `2216468728`. A comparação visual usa outra dupla de builds com um avanço lógico por submissão, painel e áudio de tempo real desligados. Cada campo verificado representa a superfície exibida de 320 × 240. Ela é comparada por hash FNV por tick. A duração dessas duas execuções de diagnóstico não serve para calcular o FPS acima.

O banco SPU3 teve o mesmo SHA-256. O replay tocou onze falas, registrou 21 contatos, liberou os 17 intervalos esperados e terminou com 125.952 bytes permanentes de SPU. A música permaneceu em RAM, com 1.052.192 bytes ADPCM e 1.841.336 amostras reproduzidas sem falta de dados. O teste também confirmou o bloqueio do modelo vazio por 180 campos antes de injetar a sessão.

O leitor contou 3.695.956 pares estéreo na referência e 3.695.948 no compacto. A saída de cada perfil coincidiu com os dados entregues pela SPU. O maior intervalo interno de pares nulos foi de dois pares nos dois testes. As diferenças de escalonamento entre as builds afetam a mistura final. Esta medição verifica a fonte, os eventos e a continuidade, sem exigir uma mistura idêntica amostra por amostra.

Este emulador usa 2.172 ciclos por linha, 263 linhas por campo e 768 ciclos por amostra. Os 2.838.494.763 e 2.838.488.066 ciclos medidos incluem o fim da instrução no limite do campo. A divisão por 60 Hz nominais dava quase um segundo de erro ao longo do replay. O teste agora confere as bordas do relógio de áudio por campo, os totais do pipe e a fração restante de uma amostra. Nenhum quadro ou áudio bruto foi gravado para esta comparação.

Os **2.483 hashes de imagem** coincidiram, em ordem, da abertura até o salão. A série tem SHA-256 `af5df944be1a93e1c8786e0450c6a2e9fa6d103ceb5efb79af722e1b140e85cf`. A referência exigiu 14.566 campos de diagnóstico e o perfil compacto, 11.175. O modelo da build normal e o da comparação compacta tiveram o mesmo SHA-256 `01914db1dc2584d54694331dfd7b8edee577836a2cbb9d90d1c8db896524c140`.

## Como os recursos são liberados

1. O empacotador da sessão monta CIN3 em memória. A abertura cai de 3.037.792 para 1.701.544 bytes. O espaço de sessão cai de 3.145.728 para 1.740.800 bytes. O CRC32 protege os dados e a fonte da legenda. A verificação do lançador precede o reaproveitamento do espaço temporário.
2. A Helengine guarda diferenças inteiras entre poses e reconstrói até duas linhas por trilha para interpolação. A última pose necessária ao controle é preservada. O teste C++ conferiu 2.133.144 bytes reconstruídos em oito trilhas. As linhas consomem 13.200 bytes e a área de trabalho de geometria ocupa 26.112 bytes. A projeção é reaproveitada antes da emissão dos triângulos.
3. As nove texturas de uso imediato caem de 557.568 para 434.260 bytes com repetições de até 128 bytes e blocos literais. A descompressão usa uma página temporária de 8 KiB e o envio à VRAM termina antes do próximo bloco. A textura de uso tardio permanece com seu ator. A fonte do título ocupa 512 bytes em vez de 32 KiB. O efeito 3 mantém os 4.096 bytes e o endereço originais. A comparação confere glifos e efeito byte a byte.
4. As duas listas da abertura usam 188.232 bytes da região que já terminou o envio para a SPU. A transferência para o jogador aguarda a GPU e encerra as listas. As duas listas de jogo ocupam 131.232 bytes dos 512 KiB que já foram para a VRAM. Sobram 393.056 bytes nessa região. A abertura inteira fica disponível.
5. Os descritores da primeira sala já estão na memória exclusiva da CPU. Dos 163.840 bytes iniciais, o acompanhante usa 33.280 até a passagem. Após o fim do DMA e a troca de sala, o jogo invalida as referências anteriores. As duas salas e o acompanhante formam uma região reutilizável de 393.216 bytes. A transição acrescenta 262.656 bytes aos 130.560 já disponíveis.

## Criar e descartar objetos

O teste separado da Helengine usa registros simples de 64 bytes. A opção paginada preserva o endereço dos registros ativos, rejeita referências vencidas e permite mudar o orçamento ao vivo. O chamador deve aguardar o término do DMA antes de liberar um registro. `Trim` devolve páginas vazias entre quadros e permite manter uma reserva pequena. A campanha usa regiões com duração conhecida. Estes números medem o alocador isolado.

| Registros por página | Primeira página | 200 com tabela | Criar 200 a frio | Trocar 50 mantendo 150 | Reduzir a uma página |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 556 B | 14.044 B | 0,696 ms | 0,255 ms | 0,071 ms |
| 16 | 1.100 B | 14.380 B | 0,581 ms | 0,248 ms | 0,038 ms |
| 32 | 2.188 B | 15.364 B | 0,547 ms | 0,244 ms | 0,018 ms |
| 64 | 4.364 B | 17.488 B | 0,532 ms | 0,243 ms | 0,011 ms |
| 128 | 8.716 B | 17.456 B | 0,496 ms | 0,237 ms | 0,008 ms |

O custo de 200 registros inclui a tabela interna. Acrescente 1.600 bytes se o chamador mantiver 200 identificadores e a sobrecarga do alocador da plataforma. Os tempos médios usam 128 ciclos a frio e 1.000 trocas. O último descarte devolveu todas as páginas nos cinco tamanhos.

No descarte fora de ordem de 200 registros, a média caiu de 2,129 ms com o SDK para 0,489 ms com páginas de 32. Em ordem sequencial o SDK ganhou, com 0,411 ms contra 0,483 ms. A criação em páginas já alocadas ficou em 0,494 ms contra 0,597 ms no caso fora de ordem. O limite de uma página viva por grupo pouco ocupado continua valendo. Para poucos registros, a página de 8 ou 16 reduz a primeira reserva.

## Leitura de dados maiores que a RAM

O diagnóstico usa `Ps1DiscStream`, CD a 2× e verificação do conteúdo. A leitura de 36 MiB passou por 4.608 páginas de 8 KiB, com fila de 16 KiB e pico de 10.232 bytes na fila. O tempo estimado pelo contador de linhas foi de 122,865 s, sem perda de setores. É um teste de transporte. As músicas da partida continuam em RAM.

| Carga transportada | Bytes com cabeçalhos | Tempo | Pior descompressão de página |
| --- | ---: | ---: | ---: |
| Abertura original | 3.148.800 | 10,347 s | 0 ms |
| Abertura compacta | 1.742.504 | 5,747 s | 0 ms |
| Compacta com repetições de até 32 bytes | 1.694.328 | 5,594 s | 4,672 ms |
| Compacta com repetições de até 128 bytes | 1.690.385 | 5,581 s | 4,736 ms |

O ganho adicional de 32 para 128 ficou em 13,3 ms na carga inteira. Uma variante experimental de diferenças por página sobre os dados originais precisou pausar uma vez com a fila de 16 KiB. A fila de 32 KiB evitou a pausa, mas essa variante leva 7,463 s e até 9,088 ms de decodificação por página. O perfil jogável usa as diferenças por trilha e os blocos de textura. Os tempos de CD e de alocação usam a aproximação do painel de 0,064 ms por linha.

## Regressão do passeio direto

O passeio reutiliza a rotina de glifos da abertura compacta. A entrada em RAM registrou 266 KiB e 28,85 FPS médios. O perfil por CD registrou 192 KiB e 29,02 FPS médios com compressão. No mesmo executável de CD a leitura de 31 páginas caiu de 818,944 para 745,728 ms. O arquivo transportado passou de 199.240 para 177.416 bytes, com 14 páginas compactadas, nenhuma parada da fila e nenhum setor perdido.

Os hashes dos 600 quadros com avanço fixo e das 450.560 amostras estéreo coincidiram com a entrada em RAM. Dois executáveis vazios e duas adulterações do disco mantiveram a tela de bloqueio. O relatório está em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-c6lsaHaf\results.json`.

## Reproduzir e auditar

A instalação local do Gears para PC é obrigatória no build e no lançamento. O teste usa o servidor Linux autorizado e cria uma sessão privada por execução. Os dados do jogo passam por memória. O modelo salvo em disco permanece bloqueado. A medição dispensa captura, transmissão e emulador no Windows.

```powershell
& 'C:\dev\helprojs\engrenagens\ps1.ps1' -Dev32 -Steps -Compact
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case Campaign
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case WorkingSet
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case Tour
```

- O relatório da campanha fica em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-VsrUuC3n\campaign.json`.
- O relatório de criação, descarte e leitura fica em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-NSLME5vk\results.json`.
- As revisões e os hashes das fontes usadas na comparação estão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-a0af61\end-release-sources.json`. As alterações locais de desenvolvimento exigem conferir também os hashes.
- A suíte Python fica registrada em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-a0af61\release60-python.log`. A comparação das trilhas reais está em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\memory-20261216-a0af61\codec\v2\release-tracks.log`.
- A documentação de integração do decodificador e do alocador fica em `C:\dev\helworks\helengine-ps1\docs\AnimationAndRecordMemory.md`.
