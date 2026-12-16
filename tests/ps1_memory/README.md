# Memória do passeio pelo bloco de celas

A leitura contínua pelo CD durante Steps, com a trilha em RAM, está em `C:\dev\helprojs\engrenagens\tests\ps1_memory\STREAMING.md`. Para a comparação anterior, com personagem e salas residentes, veja `C:\dev\helprojs\engrenagens\tests\ps1_memory\PLAYER.md`.

Este relatório registra a entrada direta no bloco. A comparação posterior de Steps, da abertura até a troca de sala, está em `C:\dev\helprojs\engrenagens\tests\ps1_memory\CAMPAIGN.md`. Ela inclui medições novas de criação, descarte e leitura de páginas. Os valores históricos abaixo foram obtidos em outras builds.

Medição local de 16 de dezembro de 2026 no PSoXide de desenvolvimento, com CPU a 100%, 32 MiB de RAM e DMA nos primeiros 8 MiB. O teste verifica os 16 bancos antes de iniciar. O mapa do linker diz `development-8MiB` porque descreve a janela baixa. A execução usa o perfil de 32 MiB. Não houve teste em console físico nem no perfil de 2 MiB.

## Entrada direta

A instalação local do Gears para PC é obrigatória na compilação e no lançamento. Os executáveis em disco têm espaços vazios. Os recursos da sessão chegam pelo lançador em memória. A campanha mantém seu banco de áudio, a abertura e as mudanças de sala.

| Percurso de 600 passos | Painel de RAM | Reserva estática em bytes | Código .text em bytes | FPS médio | Draw médio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Entrada direta anterior, com reserva da campanha | 1.877 KiB | 6.538.909 | 137.872 | 24,56 | 35,26 ms |
| Entrada direta compacta | 266 KiB | 271.445 | 49.888 | 28,71 | 31,12 ms |
| Entrada direta compacta pelo CD | 192 KiB | 195.496 | 59.984 | 29,12 | 30,81 ms |

O painel soma a memória residente e a pilha observada no instante de amostragem. Antes, descontava 4.620.288 bytes declarados reutilizáveis, embora o linker ainda os reservasse. A coluna estática mede o intervalo do início do programa ao fim dos dados e das áreas zeradas. Já inclui o código. Exclui a pilha, a área livre do heap e a reserva do sistema abaixo do programa. A coluna de código corresponde à seção de instruções, sem os dados constantes. Os FPS e tempos de desenho são médias de 39 janelas do painel de aproximadamente meio segundo, sem a carga inicial. A frequência de atualização da câmera é de 30 Hz.

A reserva estática do passeio com CD se divide em 100.392 bytes das duas listas com suas tabelas, 59.984 bytes de instruções e 35.120 bytes de outros dados, buffers e alinhamento. A pilha fica fora desses 195.496 bytes. O leitor reaproveita a área das listas na inicialização, portanto somar também 32 KiB de leitura contaria a mesma memória duas vezes. A diferença estática em relação à entrada direta anterior é de 6.343.413 bytes, cerca de 6,05 MiB.

O passeio usa apenas a identificação da sessão, os dados da sala e os 46.896 bytes do ambiente sonoro. Os descritores ficam no mesmo local após o envio dos pixels. O painel indica 458.304 bytes em VRAM e 55.088 bytes na SPU, incluindo a área inicial de 8.192 bytes. A extensão de 24 MiB não guarda descritores nesse perfil.

- No modo direto, a região de entrada da textura vira duas listas de comandos depois do upload. Elas ocupam 130.088 bytes dentro dessa região.
- No CD, as listas ocupam 100.392 bytes. Cada uma suporta 1.536 triângulos. O pico nas 600 posições foi de 1.450, sem descartes. Os 86 lugares restantes são margem para esse percurso específico. Outro percurso ou outra geometria exigem nova medição.
- Apenas duas linhas de vértices ficam vivas. As células inteiramente visíveis reutilizam as projeções. As demais passam pelo recorte em coordenadas de câmera.
- A variante de lista única levou 1.829 intervalos de vídeo numa primeira tentativa. A melhor variante com área compartilhada levou 1.294 contra 1.289 com duas listas no mesmo estágio da otimização. Foi mantida a dupla, uma por paridade do DMA. Os dois framebuffers de vídeo continuam na VRAM.

## Referência de campanha na data do passeio

Na campanha de 32 MiB desta versão, o painel chegou a 6.037 KiB na abertura, marcou 2.188 KiB na primeira amostra após a transferência do controle e 1.879 KiB na última. A reserva estática foi de 6.661.773 bytes, incluindo 149.008 bytes de instruções. O áudio terminou com 1.841.336 amostras e zero interrupções por falta de dados. Os 840 passos do replay produziram a assinatura esperada, 2216468728, sem descartes.

No passeio com a câmera controlada pelo teste, o executável anterior levou 1.561 intervalos de vídeo. O direto compacto levou 1.283 e a versão pelo CD levou 1.274. Todos os quadros conferiram com a referência. A assinatura do áudio foi `15138afe`. Os testes de tempo real do CD foram repetidos três vezes por modo com CPU a 100%. Os três logs coincidiram em cada modo.

A tabela de medições, os tempos, as assinaturas dos binários e os resultados das experiências estão em `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory\results.json`. O diagnóstico de compressão e o replay da campanha medem cenários diferentes. O replay usa a versão de dois ambientes da campanha e a Helengine PS1 no commit 31bd62e. A entrada direta usa o mesmo trecho ambiente da campanha. O resultado de 192 KiB é específico do passeio pelo CD.

## Leitura e compressão

O lançador monta um disco em memória no Linux. Ele usa setores de dados de 2.048 bytes, em modo 2 para o emulador, a partir do LBA 32. O empacotamento não gera uma mídia física com EDC e ECC. Um manifesto de 16 bytes identifica a sessão de CD, o comprimento útil, o total descompactado e a soma das páginas.

A primeira página contém os descritores e a paleta. Outras 24 enviam faixas de 16 linhas à VRAM. As últimas seis enviam o áudio ADPCM à SPU. O anel de 16 KiB e duas páginas de 8 KiB ocupam o espaço das futuras listas. A transferência é encerrada antes que o jogo crie as listas. A carga da sala termina antes do movimento da câmera. O diagnóstico de fluxo longo verifica a leitura contínua separadamente. A campanha ainda não troca regiões em segundo plano durante o passeio.

Cada página tem dois comprimentos de 16 bits e uma soma de 32 bits em little-endian. Comprimentos iguais indicam dados crus. O bit alto do token indica repetição e os sete bits baixos guardam a quantidade menos um. O passeio usa valores de um byte e até 128 por token. Uma página só é comprimida quando encolhe pelo menos 1/16. A soma usa a posição da página como semente e detecta corrupção acidental. Não é uma assinatura criptográfica.

| Medição a 2× | Bytes com cabeçalhos | Tempo após reset | Tempo com reset |
| --- | ---: | ---: | ---: |
| Sala e áudio sem compressão | 199.240 | 818,88 ms | 960,70 ms |
| Sala e áudio, 14 de 31 páginas comprimidas | 177.416 | 745,73 ms | 887,55 ms |
| Mesmos dados comprimidos, CPU a 800% | 177.416 | 744,70 ms | 886,40 ms |

Os tempos usam a aproximação do painel de 64 µs por HSync. Incluem leitura, conferência, transferências das faixas, áudio e fechamento. A preparação da sessão no PC e os uploads posteriores ao fechamento ficam fora do intervalo. O anel atingiu 8.784 bytes com compressão, sem pausas por falta de espaço nem perda de setores. A 800%, o painel registrou 54,07 FPS e 12,12 ms de draw.

No ensaio só da sala com páginas uniformes, o tempo caiu de 584,06 ms para 510,91 ms com repetições de até 32 bytes e para 504,26 ms com 128. Em outro teste, 36 MiB de dados sintéticos incompressíveis atravessaram o leitor em 4.608 páginas, com pico de 10.232 bytes no anel, aproximadamente 122,9 segundos e nenhum setor perdido.

Na abertura de 3 MiB, a combinação de diferenças entre poses de 16 bits e repetições de 128 bytes reduziu a leitura de 10,35 s para 7,46 s com anel de 32 KiB. Essa variante gastou cerca de 2,36 s de processamento sobreposto à leitura e chegou a 9,09 ms em uma página. Com anel de 16 KiB houve uma pausa. A variante ficou no diagnóstico.

## Criação e descarte

O ensaio usa 50 lotes aquecidos de 200 registros triviais de 64 bytes. A versão por páginas aloca 32 posições de cada vez, invalida referências com uma geração e libera páginas vazias durante a redução explícita. O teste não altera as entidades da campanha. Nenhum código desse alocador entra no executável do passeio.

| Operação por lote | Alocador do SDK | Páginas de 32 |
| --- | ---: | ---: |
| Criar com descarte posterior em ordem alternada | 0,918 ms | 0,499 ms |
| Descartar em ordem alternada, passo 73 | 2,134 ms | 0,489 ms |
| Descartar na ordem de criação | 0,416 ms | 0,490 ms |

Em 1.000 ciclos, 150 registros ficaram vivos e outros 50 foram substituídos por ciclo. A reserva das páginas chegou a 15.316 bytes para 200 registros, caiu para 2.188 com um registro e chegou a zero depois da última liberação e da redução. A estrutura de controle ocupa outros 44 bytes. Os números não incluem as referências do chamador nem o custo interno de cada alocação do SDK. Uma página com um registro vivo continua reservada.

## Como reproduzir

Execute no PowerShell com as dependências do projeto, o SDK fixado, Docker e acesso SSH já autorizado ao Linux de testes. Os comandos de medição usam apenas logs em diretórios privados e descartam a saída de vídeo e PCM depois da conferência.

```powershell
& 'C:\dev\helprojs\engrenagens\ps1.ps1' -Dev32
& 'C:\dev\helprojs\engrenagens\ps1.ps1' -Dev32 -Stream
& 'C:\dev\helprojs\engrenagens\tests\ps1_memory\measure.ps1' -Case All
```

O parâmetro `-Case` também aceita `Tour`, `Synthetic`, `Long`, `Installed` e `Poses`. Para a campanha, use `C:\dev\helprojs\engrenagens\ps1.ps1 -Dev32 -Steps`. A medição imprime o caminho do relatório gerado sob `C:\dev\helworks\builds\helengine-ps1\engrenagens\memory`.

A verificação de imagem avança uma posição por submissão e exclui o painel variável. Compara as 600 somas FNV em ordem e a soma das primeiras 450.560 amostras estéreo a partir do primeiro som. O ensaio em tempo real é separado e pode avançar várias posições entre quadros. Os testes também exigem que os dois executáveis vazios e duas sessões com dados corrompidos continuem bloqueados por 180 intervalos de vídeo.
