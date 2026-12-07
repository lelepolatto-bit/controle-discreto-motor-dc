# Rastreabilidade do projeto

| Material | Origem | Local |
| --- | --- | --- |
| Firmware, painel, testes e aquisições | Árvore de trabalho do Git original em `Projeto_todo1/motor_controle/controle_discreto` | [Firmware](../firmware/README.md), [dashboard](../dashboard/README.md), [telemetria](../data/raw/README.md) e [histórico](../legacy/README.md) |
| C0–C6 exportados | Pasta original `Coleta de dados` e metadados de exportação por sessão | [Ensaios](ensaios.md) |
| Campanha histórica de identificação de 14/11 | Instantâneo do ramo de pesquisa em `c08f16c` | [Protocolo e acervo](../legacy/pesquisa-identificacao/docs/modelagem/protocolo_experimental.md) |
| Análise MATLAB de 03/12 | Pacote local `Analises_Motor_2026-12-03` | [Originais MATLAB](../matlab/originais), [tabelas](../data/processed/analise-2026-12-03) e [figuras](../results/figuras/analise-2026-12-03) |
| Scripts faltantes em arquivo-fonte | Listagens do volume técnico e relatórios de código e saídas | [Códigos recuperados](../matlab/recuperados/README.md) |
| Imagens de montagem e supervisão | Render de 07/12, fotos de 30/11, captura Tkinter de 07/12 e material de eletrônica anterior | [Imagens](../images) |
| PCB | ZIP local `Controle_Discreto_PCB_Preliminar.zip` | [KiCad preliminar](../hardware/pcb-preliminar/README.md) |
| Artigo e relatórios científicos | Versão inicial JME, revisão de 04/12 e documentação consolidada de 110 páginas | [Acervo editorial e condições de divulgação](../article/README.md) |

O volume consolidado usa o cabeçalho IFCE em partes dos relatórios. A identificação acadêmica de portada segue a informação do projeto e a afiliação do manuscrito revisado, IFSP Campus Catanduva. Os PDFs de origem mantêm seus cabeçalhos.

## Conferências

- A cópia do Git remonta aos commits, à tag, ao backup de bancada de 26/11 e à linha histórica de identificação. A árvore de trabalho de origem foi preservada.
- Os CSVs brutos foram copiados byte a byte. [Manifesto SHA-256](../data/raw/SHA256SUMS)
- A compilação PlatformIO foi validada para os bootloaders antigo e novo. Os 32 testes unitários Python e o teste de controle em C passaram no ambiente local. O acervo reúne os resultados da bancada e os cenários simulados descritos nos relatórios.
- As rotinas recuperadas de Python foram executadas. O reajuste C0–C6 reproduziu médias, amplitudes e fases com diferenças máximas de até 0,0005 nas unidades respectivas, em relação às tabelas arredondadas. As saídas do ensaio de 119,31 g estão no [reprocessamento](../data/processed/reproducao-119g/README.md).
- Os scripts `.m` passaram por conferência sintática. O MATLAB local apresentou erro por falta de licença. As simulações e a geração do `.slx` seguem pendentes de execução nesse software.

## Pendências de acervo e pesquisa

- Recuperar CAD editável, desenhos cotados, materiais, especificações de fixação e `sistema_motor.slx` original.
- Confirmar o cadastro e a etiqueta do motorredutor, a relação exata e o histórico de fabricação/uso das PCBs. A identificação de 16 g tem base na exportação e nos relatórios. A identificação e montagem da massa de 119,31 g devem incluir foto, escala de raio e orientação para uma réplica metrológica.
- Verificar compatibilidade do dashboard em Windows e validar as cinco leis em malha fechada na bancada.
- Confirmar autorização dos autores para divulgar o acervo editorial e revisar os anexos antes da publicação remota.
