# PROJETO CONTROLE DISCRETO — PACOTE DE TRANSFERÊNCIA

**Data de organização:** 23/11/2026. **Objetivo:** transferir integralmente o conteúdo útil do projeto para outro chat/computador, sem reescrever o código existente.

## O que há no ZIP

- `motor_controle/`: projeto ORIGINAL exportado de `motor_controle.zip`, com firmware em C AVR, painel Python, documentação, testes, dados e modelagem, a versão anterior e histórico `.git` preservado.
- `DOCUMENTACAO_TRANSICAO/`: visão geral, lista de componentes, instruções de montagem, upload, funcionamento, limitações, pendências e prompt para iniciar outro chat.
- `REFERENCIAS_ORIGINAIS/`: PDFs técnicos e imagens já disponibilizados no projeto.

**Removidos apenas artefatos reconstituíveis de IDE/build:** banco `motor_controle/.vscode/browse.vc.db` (937 MB descompactado), cache `__pycache__`, `.pio` e arquivos temporários de travamento. Arquivos-fonte, `.git`, versões históricas, dados, resultados e documentação foram retidos. Essa limpeza não modifica o conteúdo de nenhum arquivo-fonte.

## Projeto ativo — onde abrir

Abra a pasta `motor_controle/controle_discreto/firmware` no VS Code com a extensão PlatformIO; o projeto ativo contém `platformio.ini`. O painel Python é `motor_controle/controle_discreto/dashboard/app.py`. O README e o guia manual ORIGINAIS ficam em `motor_controle/controle_discreto/`.

**Não usar** o ESP32/`.ino` como firmware principal. O código ativo é C puro para Arduino Nano ATmega328P.

## Aviso sobre operação

Primeiro fazer gravação e ensaios de comunicação com potência do motor desligada. O L298N foi escolhido no projeto, mas sua capacidade de corrente NÃO foi comprovada para toda a faixa de operação do Maxon RE40 150 W; não energizar sem dimensionamento e proteções apropriadas. Não há corte automático de sobrecorrente. O ACS712 é um instrumento de medição, não um limitador de corrente.

Leia na ordem: `01_ESTADO_COMPONENTES.md`, `02_MONTAGEM_E_SEGURANCA.md`, `03_COMPILAR_GRAVAR_TESTAR.md`, `04_CODIGO_E_MELHORIAS.md`, `05_PROMPT_PARA_OUTRO_CHAT.md`.
