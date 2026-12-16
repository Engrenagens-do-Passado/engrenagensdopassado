# Engrenagens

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
