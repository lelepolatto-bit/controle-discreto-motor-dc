"""Diagnostico pontual: comandos permitidos nao incluem PWM."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path.cwd()/'dashboard'))
import serial
from protocol import decode_line,decode_firmware_status
base=Path('dados/identificacao/campanha_20261114_auditoria')
raw_path=base/'brutos/diagnostico_pwm_zero.serial'
metadata_path=base/'metadados/diagnostico_pwm_zero.json'
result={'modo':'diagnostico_pwm_zero','inicio_utc':datetime.now(timezone.utc).isoformat(),
        'porta':'/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0','exclusive_pyserial':True,
        'comandos_permitidos':['STOP','STATUS','DIAG','DISCONNECT'],
        'comandos_enviados':[],'status_recebidos':[],'diagnosticos_encoder':[],
        'amostras':[],'equivalencia_hash_binario_embarcado':False}
allow={b'STOP\n',b'STATUS\n',b'DIAG\n',b'DISCONNECT\n'}
try:
    with raw_path.open('xb') as raw,serial.Serial(result['porta'],115200,timeout=.05,
                                                write_timeout=.2,exclusive=True) as port:
        def send(command):
            assert command in allow
            if port.write(command)!=len(command):raise RuntimeError('Escrita incompleta.')
            result['comandos_enviados'].append({'comando':command.decode().strip(),'pc_monotonic_s':time.monotonic()})
        def receive():
            line=port.readline()
            if not line:return
            raw.write(line);raw.flush()
            try:
                if line.startswith(b'STATUS,'):
                    result['status_recebidos'].append(decode_firmware_status(line))
                elif line.startswith(b'ENCODER,'):
                    values=list(map(int,line.decode().strip().split(',')[1:]))
                    if len(values)==7:result['diagnosticos_encoder'].append(values)
                elif line.startswith(b'MOTOR,'):
                    m=decode_line(line)
                    result['amostras'].append(m)
                    if m['pwm']!=0:
                        send(b'STOP\n')
                        raise RuntimeError('PWM nao nulo informado; diagnostico interrompido.')
            except (ValueError,UnicodeError):
                result['linhas_invalidas']=result.get('linhas_invalidas',0)+1
        try:
            deadline=time.monotonic()+9
            next_stop=0
            first_sample_time=None
            diag_sent=False
            while time.monotonic()<deadline:
                now=time.monotonic()
                if now>=next_stop:
                    send(b'STOP\n');send(b'STATUS\n')
                    next_stop=now+.5
                receive()
                if result['amostras'] and first_sample_time is None:first_sample_time=time.monotonic()
                if first_sample_time is not None:
                    if not diag_sent and now-first_sample_time>1:
                        send(b'DIAG\n');diag_sent=True
                    if now-first_sample_time>=5:break
            if not result['amostras'] or not result['status_recebidos']:
                raise RuntimeError('Sem STATUS e MOTOR validos.')
            send(b'DISCONNECT\n')
            stop_at=len(result['amostras'])
            deadline=time.monotonic()+.3
            while time.monotonic()<deadline:receive()
            after=result['amostras'][stop_at:]
            result['pwm_zero_apos_disconnect_verificado']=bool(after) and all(m['pwm']==0 for m in after)
            result['status']='concluido'
        finally:
            send(b'STOP\n');send(b'DISCONNECT\n')
except Exception as error:
    result['status']='interrompido';result['motivo']=str(error)
finally:
    result['fim_utc']=datetime.now(timezone.utc).isoformat()
    with metadata_path.open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2)
print('Status:',result['status'],'amostras:',len(result['amostras']))
print('Firmware reportado:',result['status_recebidos'][-1] if result['status_recebidos'] else None)
print('Encoder DIAG:',result['diagnosticos_encoder'])
print('PWM zero depois:',result.get('pwm_zero_apos_disconnect_verificado'))
print('Nenhum PWM nao nulo enviado. Nenhum upload.')
