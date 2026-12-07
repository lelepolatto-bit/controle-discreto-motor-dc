# Como compilar, gravar, abrir painel e verificar (sem editar código)

## Pré-requisitos

- PC com VS Code e extensão PlatformIO (ou CLI PlatformIO), driver USB/serial do Nano e cabo USB de dados.
- Python 3 e pip; Tkinter disponível na instalação (Linux Debian/Ubuntu costuma exigir `python3-tk`).
- Firmware principal em `motor_controle/controle_discreto/firmware`. **Não usar o `.ino` para ESP32.**

## Gravar via VS Code

1. Extrair este ZIP e abrir a pasta `motor_controle/controle_discreto/firmware` no VS Code.
2. Instalar/habilitar PlatformIO, identificar porta serial (Windows `COMx`, Linux `/dev/ttyUSBx` ou `/dev/ttyACMx`).
3. **Desligar alimentação de potência do motor** e fechar o painel/monitor serial.
4. Compilar (PlatformIO: Build) escolhendo `nano_novo` (bootloader novo) ou `nanoatmega328` (antigo).
5. Fazer Upload (PlatformIO: Upload) para a porta do Nano. O projeto registra upload com `nano_novo` em 14/11/2026; isso não comprova o bootloader da placa atual.
6. Conferir mensagens de sucesso/erro. Upload não foi executado nesta preparação do pacote.

## Terminal (a partir da pasta firmware)

```bash
pio run -e nano_novo
pio run -e nano_novo -t upload
# especificar a porta quando necessário:
pio run -e nano_novo -t upload --upload-port /dev/ttyUSB0
# no Windows, exemplo: --upload-port COM3
# se o Nano usar bootloader antigo:
pio run -e nanoatmega328 -t upload
```

Se `pio` não estiver no PATH, usar terminal da extensão PlatformIO ou caminho configurado pelo PlatformIO da máquina.

## Painel Python (a partir da pasta dashboard)

**Windows:**

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

**Linux/macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Selecionar a porta e Conectar. O painel não liga automaticamente o motor. Enquanto parado, `PING` mantém indicador de conexão. Para ligar, o usuário clica em **Iniciar**, com PWM definido na interface, e **PARAR** solicita zerar imediatamente.

## Parâmetros e protocolo originais

- UART: 115200 baud, ASCII 8N1.
- Encoder: 1440 CPR presumido, pull-up interno nos canais A/B.
- PWM: D5 / Timer0, ~977 Hz, faixa 0–255, sentido fixo.
- Tempo de telemetria: 50 ms; painel renova comando a cada ~200 ms.
- Timeout do firmware: 1000 ms sem renovação do comando PWM -> saída desabilitada.
- `PWM,127\n`, `STOP\n`, `PING\n`, `DISCONNECT\n`, `DIAG\n` (representações textuais; `\n` é o caractere de nova linha).
- Telemetria: `MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr`.
- `DIAG` corta PWM e informa sinais, bordas e transições inválidas do encoder.
- Corrente: painel permite Vref, zero e sensibilidade (0,100 V/A para ACS712-20A nominal).

## Diagnóstico e teste sem potência

- Na pasta `motor_controle/controle_discreto`, executar `python -m unittest discover -s tests -v`.
- Conferir que a interface conecta, recebe telemetria e para/desconecta sem ligar a potência.
- Para encoder, com motor desenergizado, girar o eixo manualmente com segurança e comparar variação de contagem.
- Validar zero ADC do ACS712 sem corrente; ajuste de calibração no painel.
- Não abrir simultaneamente o painel e outro monitor na mesma porta.

## Se houver erro

- `pio` não encontrado: instalar/abrir PlatformIO corretamente.
- Porta ocupada: fechar painel, monitor serial e outros processos.
- `stk500_recv`/timeout: tentar ambiente de bootloader adequado, confirmar cabo, porta, drivers e alimentação lógica.
- Telemetria não aparece: reiniciar conexão, verificar 115200 e usar firmware e dashboard da mesma versão.
- Encoder conta incorretamente: confirmar PPR, A/B, GND, pull-up/níveis e posição mecânica; `DIAG` para investigar.
- Corrente absurda: verificar alimentação 5 V, Vref ADC, zero, sensibilidade, aterramento e localização dos bornes.

**Não foi realizado upload físico nem validação de bancada durante a criação deste pacote.**
