# Registro de bancada | 26 de novembro de 2026

## Estado inicial e versões

A árvore ativa fica em `Projeto_todo1/motor_controle/controle_discreto`. O estado
local anterior à preparação, incluindo sete arquivos já modificados, está no
Git em `backup/bancada-20261126-inicial` (commit
`5220ca9d0608a49a87f72a70188b3287da82c7b7`, sobre a revisão
`9ed69c3a6fbe4784b20702131adbf9d3e2629ff5`). O histórico `versao_anterior/`
foi consultado apenas como referência de versões.

Nesta preparação, foram atualizados o painel, o gravador e o leitor de CSV.
O firmware ativo envia `MOTOR,1` a 115200 baud, com janela nominal de 50 ms.
A porta detectada é `/dev/ttyUSB0`, identificada pelo sistema como
`/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`. Um processo já estava com
a serial aberta durante a inspeção. O binário instalado na placa segue sem
identificação independente. O arquivo `motor_20261114_150226.csv` é histórico,
com cadência de 100 ms, e foi mantido em seu formato original.

## Inventário e confirmações

| Item | Evidência disponível | Verificação pendente |
|---|---|---|
| Controlador | Nano clássico; firmware para ATmega328P | Versão instalada na placa |
| Driver | BTS7960 informado pela operadora; o firmware usa D5/D6 para RPWM/LPWM e D8/D9 para R_EN/L_EN | Etiqueta e ligações do módulo atual; corte físico de B+ |
| Fonte | 12 V e 3 A informados | Tensão efetiva e limite de corrente ajustado, se houver |
| Motor e redutor | Referências do projeto indicam família Maxon RE40 e GP52C. Motor sem carga externa segundo a operadora. Após o piloto em PWM 50, a resposta “máximo 1,8” à pergunta sobre a corrente foi interpretada como teto de 1,8 A para o ensaio. | Código e dados de placa, proteção efetiva da corrente no ramo do motor, relação de redução, eixo medido e origem do valor de 6000 RPM. |
| Encoder | Alimentação de 12 V e B verde em D3 informados. O firmware espera A em D2 e B em D3 e habilita os pull-ups internos. A etiqueta fotografada mostra o sufixo G24N | Confirmar o código completo da unidade instalada, as saídas NPN de coletor aberto, os níveis A/B e as 1440 contagens por volta no eixo medido |
| Corrente | Foto do módulo mostra VCC, OUT e GND. O projeto prevê ACS712-20A, leitura A0 e sensor em série entre driver e motor | Inscrição do componente, alimentação, posição exata dos bornes, zero e ganho. Multímetro disponível; tacômetro a confirmar |

As fotos incluíam um driver de uma montagem anterior. A operadora confirmou
que o módulo atual é o BTS7960. As ligações descritas no projeto são a base
para a conferência física. Às 14h33, a operadora confirmou o isolamento físico da potência.
Foram coletadas duas janelas de 35 s com PWM zero e um diagnóstico dos canais.
Os resultados e os dados brutos constam no [relatório de observação estática](observacao_estatica_20261126_1432.md).

## Validação do encoder com a potência do motor isolada

1. Confirme o desligamento físico da alimentação de potência do driver.
   Se o encoder compartilhar a fonte de 12 V, isole o ramo de potência
   do driver com tudo desligado antes de reenergizar a lógica e o encoder.
   Se não for possível isolar os ramos com segurança, interrompa o teste.
2. Confira o código do encoder e a saída NPN de coletor aberto antes de
   ligar seus sinais ao Nano. Os pull-ups ficam no domínio de 5 V do
   Nano. Com a referência comum, confirme os níveis baixo e alto dos
   canais A e B girando devagar. O multímetro pode ajudar a observar
   níveis estáveis. Para verificar bordas e ruído, use um osciloscópio.
3. Com PWM aplicado em zero e motor parado, marque uma posição no eixo
   que o encoder efetivamente mede. No painel, anote a contagem inicial,
   gire esse eixo uma volta completa e aguarde estabilizar a contagem.
   Anote a contagem final. Faça três voltas individuais em cada sentido.
4. Envie os seis pares de contagens junto com a identificação do eixo e
   informe se a contagem deriva em repouso. A expectativa de magnitude é
   1440 por volta, com sinais opostos entre sentidos. Se só houver acesso
   ao eixo de saída do redutor, informe isso antes de interpretar o delta.
5. Em etapa posterior com limites aprovados, compare patamares estáveis
   com um tacômetro no mesmo eixo, se houver. Registre a referência, o
   RPM do encoder, o erro e as condições de leitura.

Se o encoder medir diretamente um eixo a 6000 RPM e tiver 360 pulsos por
canal a cada volta, o sinal terá 36 kHz por canal. Confira a frequência
admissível do encoder instalado e a capacidade de leitura em quadratura
do Nano antes de adotar essa rotação como condição experimental.

## Validação da corrente em repouso

1. Mantenha o sensor ligado na parte lógica e a potência do motor isolada.
   Confirme corrente nula nos bornes de potência do sensor. Com o multímetro
   em tensão contínua, meça VCC-GND no sensor e a referência AVcc do Nano
   em relação ao GND. A referência efetiva do ADC é AVcc no firmware.
   Se for possível medir apenas 5 V na placa, identifique essa leitura
   como aproximação de AVcc. Meça também OUT-GND do sensor em repouso.
2. Com o painel atualizado e o PWM aplicado em zero, informe o Vref medido
   no painel e deixe zero e sensibilidade em branco. Use **Gravar CSV** por
   cerca de 35 s com o eixo parado, depois **Parar gravação**. Guarde o
   CSV e seu diário de eventos. Registre onde os bornes de potência
   do sensor estão instalados.
3. Calcule o zero e a dispersão do ADC com o comando abaixo. O cálculo
   usa as médias ADC transmitidas pelo firmware, que agrupa oito conversões
   por amostra. Anexe a leitura independente de OUT-GND ao registro.
4. Com um circuito e instrumento adequados, compare a tensão do sensor
   com correntes conhecidas dentro da faixa aprovada. Registre pares de
   corrente de referência e tensão. Use os pontos para validar o ganho
   e a polaridade antes de usar a coluna em ampères em resultados.

```bash
python3 scripts_analise/validar_zero.py caminho/do/ensaio.csv --vref VALOR_MEDIDO
```

Os valores predefinidos no painel (5,0 V, 2,510 V e 0,100 V/A) são provisórios.
O relato de leitura próxima de 1,295 V tem condições de medição pendentes.
A topologia confirmada define se a grandeza medida é corrente de alimentação
do driver ou corrente no ramo do motor.

## Dependências do piloto

- Confirmar corrente, rotação e faixa de PWM aprovadas, tensão da fonte,
  fixação do conjunto, configuração da carga e corte físico.
- Encerrar o ensaio em caso de perda de telemetria, dado inválido,
  corrente acima do limite aprovado, rotação excessiva, travamento,
  ruído mecânico ou aquecimento anormal. A proteção física deve poder
  interromper o acionamento independentemente da serial.
- Após validar os sensores e os limites, gravar uma sequência de repouso,
  PWM previamente confirmado para giro, patamar, comando **PARAR** e espera
  até o RPM voltar a zero. Conferir o CSV e o diário de eventos antes de
  fixar a taxa e a duração dos ensaios seguintes.
- A seguir, fazer o mapa estático ascendente e descendente com três
  repetições, então coletar degraus entre pontos em rotação, reservando
  ensaios inteiros para validação. Implementar e comparar os controladores
  depois que o modelo e a instrumentação estiverem validados.

## Rastreabilidade experimental

Arquivos novos têm identificador comum `ensaio_id` entre CSV bruto e diário.
Complete os metadados de cada ensaio com identificação da bancada, revisão
confirmada do firmware, medições da alimentação, condições iniciais, carga,
calibrações e observações. Para os ensaios futuros de malha fechada, acrescente
referência, saturação, estados usados, ganhos, período, tempos de execução,
violações de prazo e eventos de carga. Registre exclusões usando o identificador
do ensaio e o motivo. Resultados, figuras e modelos dependem da coleta física.

## Condições informadas para a varredura de PWM

Em 26/11/2026 a operadora esclareceu que o limitador de corrente está no motor,
com máximo informado de 1,8 A. A rotação máxima informada é de 6000 RPM no
eixo do motor e 1000 RPM na saída do redutor. O encoder está na saída. O
cálculo da velocidade desse eixo usa diretamente suas contagens por volta.
A relação entre os dois limites é de 6 para 1.

O piloto com PWM 50 produziu deslocamento de −81 contagens. A escala de 1440
contagens por volta transmitida na telemetria vem da configuração do firmware.
O ensaio de uma volta marcada na saída, repetido três vezes em cada sentido,
permitirá conferir a velocidade usada para interromper a varredura.

Para a aquisição, registrar em cada linha o PWM aplicado, a contagem e o delta
do encoder, os dois intervalos de tempo e A0 em contagens. A conversão de A0 em
ampères segue pendente de verificação independente do ganho do sensor.
