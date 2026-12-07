# Dashboard em Python

![Interface original em 07/12/2026 com o Arduino desconectado](../images/dashboard-2026-12-07.png)

O painel Tkinter usa PySerial para a comunicação com o Nano e Matplotlib para gráficos. Na seção de conexão, **Atualizar** lista as portas disponíveis e **Conectar** abre a porta selecionada. Aguarde a telemetria inicial antes de operar. O painel mantém a saída parada ao abrir e ao reconectar.

| Parte | Implementação |
| --- | --- |
| Interface gráfica | [app.py](app.py) cria as seções de conexão, medições, acionamento manual, calibração e gravação. |
| Comunicação serial | O painel abre a porta em 500000 baud, 8N1, e lê linhas completas sem bloquear a interface. |
| Dados | [protocol.py](protocol.py) interpreta motor e MPU, confere limites dos campos e converte ADC, posição, RPM, aceleração, giro e temperatura. São exibidos também contagem, PWM aplicado e a leitura do sensor de corrente. |
| Comandos | O controle deslizante seleciona 0 a 255. **Iniciar** envia PWM e permite atualizações manuais. **PARAR** zera o controle e envia parada. Em movimento o PWM é repetido a cada 200 ms. |
| CSV | [csv_recorder.py](csv_recorder.py) preserva relógio do Nano, intervalo, PWM, dados do motor e eventos. [vibration_recorder.py](vibration_recorder.py) grava o fluxo dedicado à vibração e sinaliza lacunas, saturação e reinícios. |
| Gráficos | [live_plot.py](live_plot.py) apresenta as amostras do motor recebidas durante a gravação. [plot_csv.py](plot_csv.py) plota os registros posteriormente. |

## Linux

No Debian/Ubuntu, instale `python3`, `python3-venv` e `python3-tk`. Use uma conta com acesso à porta USB-serial. Quando houver restrição no Linux, confira o grupo da porta (frequentemente `dialout`) e faça novo login após ajustar a associação ao grupo.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
.venv/bin/python dashboard/app.py
```

## Windows

Instale Python 3 com Tcl/Tk e confira no Gerenciador de Dispositivos se o adaptador USB aparece como uma porta COM. Execute em PowerShell, na raiz do repositório.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard\requirements.txt
.\.venv\Scripts\python.exe dashboard\app.py
```

O painel usa interfaces Tkinter e PySerial disponíveis em ambas as plataformas. A operação em Windows depende do adaptador e do driver suportarem 500000 baud e não foi ensaiada nesta organização do repositório.

## Gravação e calibração

Preencha referência ADC, zero e sensibilidade medidos. O painel exibe corrente limitada a zero e a exportação registra também o valor com sinal. Abra **Gravar CSV** e escolha um arquivo novo, de preferência em `data/local/`. O painel armazena um CSV do motor, o diário associado e o CSV de vibração quando há fluxo `VIB`. Em um ensaio, registre repouso, acionamento e desaceleração. **PARAR** precede **Parar gravação**. Alinhe os dois CSVs pelo relógio `tempo_arduino_ms` e pelo identificador de ensaio.

[Conversão e calibração de corrente](../firmware/README.md#corrente) · [Protocolo](../docs/protocolo-serial.md)
