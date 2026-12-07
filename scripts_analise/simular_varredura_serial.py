"""Testa a aquisição completa do dashboard em um par de terminais virtuais Linux."""
import csv
from datetime import datetime
import json
import math
import os
import pty
import select
from threading import Event, Thread
import time
import tty
from unittest.mock import patch

from varredura_painel import ROOT, Sweep, read_profile
import app

DT = 0.05
CPR = 1440
TAU = 0.18
RPM_MAX = 510.0


def emulate(fd, done):
    pwm = 0
    rpm = position = 0.0
    count = ticks = 0
    pending = bytearray()
    next_tick = time.monotonic() + DT
    last_command = time.monotonic()
    while not done.is_set():
        if select.select([fd], [], [], max(0, next_tick-time.monotonic()))[0]:
            pending.extend(os.read(fd, 2048))
            while b'\n' in pending:
                line, _, rest = pending.partition(b'\n')
                pending = bytearray(rest)
                if line.startswith(b'PWM,'):
                    value = int(line[4:])
                    pwm = value if 0 <= value <= 255 else 0
                    last_command = time.monotonic()
                elif line in (b'STOP', b'DISCONNECT'):
                    pwm = 0
        if time.monotonic() < next_tick:
            continue
        if time.monotonic()-last_command >= 1:
            pwm = 0
        target = -RPM_MAX*pwm/255
        transient = (rpm-target)*(1-math.exp(-DT/TAU))
        position += (target*DT + transient*TAU)*CPR/60
        rpm -= transient
        new_count = round(position)
        delta = new_count-count
        count = new_count
        ticks += 1
        adc = 513 + round(24*pwm/255)
        line = f'MOTOR,1,{ticks*50},50,{count},{delta},{adc},{pwm},{CPR}\n'
        os.write(fd,line.encode('ascii'))
        next_tick += DT


def main():
    folder = ROOT / 'simulacoes' / datetime.now().strftime('varredura_%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True)
    master, slave = pty.openpty()
    tty.setraw(slave)
    port = os.ttyname(slave)
    levels = read_profile()
    metadata = dict(natureza='SIMULAÇÃO de aquisição com serial virtual', porta=port,
                    periodo_telemetria_s=DT, cpr_virtual=CPR, modelo='primeira ordem linear',
                    tau_s=TAU, rpm_equilibrio_em_255=-RPM_MAX, adc='513 + round(24*PWM/255)',
                    origem_parametros='cenário ilustrativo, sem ajuste aos dados de bancada',
                    pwms=levels, duracao_patamar_s=1.7)
    (folder/'cenario.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
    done = Event()
    worker = Thread(target=emulate,args=(master,done),daemon=True)
    open_serial = app.serial.Serial

    def virtual_only(device, *args, **kwargs):
        if device != port:
            raise ValueError('A simulação utiliza exclusivamente sua porta virtual.')
        return open_serial(device,*args,**kwargs)

    print(folder,flush=True)
    worker.start()
    try:
        with patch('varredura_painel.RAW_DIR',folder), patch('app.RAW_DIR',folder), \
             patch('app.METADATA_DIR',folder), patch.object(app.serial,'Serial',virtual_only):
            panel = Sweep(CPR,'CPR configurado no simulador',levels,port)
            panel.title('SIMULAÇÃO • varredura em porta virtual')
            panel.mainloop()
    finally:
        done.set()
        worker.join(timeout=1)
        os.close(master)
        os.close(slave)
    path, = folder.glob('varredura_*.csv')
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    journal, = folder.glob('*.jsonl')
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    commands = [e['pwm'] for e in events if e['tipo']=='comando_patamar']
    stops = [e['motivo'] for e in events if e['tipo']=='parada_varredura']
    if (commands != levels[:-1] or stops != ['perfil_concluido'] or not rows
            or events[-1].get('motivo') != 'fim_varredura' or rows[-1]['pwm_aplicado'] != '0'
            or rows[-1]['encoder_delta_contagens'] != '0'):
        raise RuntimeError(f'Coleta incompleta. Comandos {commands}, parada {stops}.')
    print(f'SIMULAÇÃO concluída: {len(rows)} amostras.',flush=True)


if __name__ == '__main__':
    main()
