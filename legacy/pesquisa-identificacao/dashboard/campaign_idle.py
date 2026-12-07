"""E01: cinco registros de repouso a 100 Hz, sem comando PWM nao nulo."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import time
import serial

from csv_recorder import CsvRecorder
from protocol import decode_line,decode_firmware_status


def capture_idle(port,prefix,seconds=30):
    prefix=Path(prefix)
    files={k:prefix.with_suffix(ext) for k,ext in [('csv','.csv'),('json','.json'),('serial','.serial')]}
    if any(p.exists() for p in files.values()):raise ValueError('Use um prefixo novo.')
    prefix.parent.mkdir(parents=True,exist_ok=True)
    result={'experimento':'E01','modo':'diagnostico','inicio_utc':datetime.now(timezone.utc).isoformat(),
            'duracao_alvo_s':seconds,'calibracao_ganho':None,'vref_nominal_v':5,
            'comandos':[],'status':'iniciado','porta':port,'exclusive_pyserial':True}
    recorder=None
    try:
        with files['serial'].open('xb') as raw,serial.Serial(port,115200,timeout=.05,write_timeout=.2,exclusive=True) as link:
            def send(command):
                assert command in (b'STOP\n',b'STATUS\n',b'DIAG\n',b'DISCONNECT\n')
                if link.write(command)!=len(command):raise RuntimeError('Escrita incompleta.')
                result['comandos'].append({'comando':command.decode().strip(),'pc_s':time.monotonic()})
            try:
                send(b'STOP\n');send(b'STATUS\n')
                opened=time.monotonic();next_stop=opened+.2
                first=None;info=None
                while True:
                    now=time.monotonic()
                    if now-opened>seconds+12:raise RuntimeError('Prazo total excedido.')
                    if now>=next_stop:
                        send(b'STOP\n');next_stop=now+.2
                    line=link.readline()
                    raw.write(line)
                    if line.startswith(b'STATUS,'):
                        info=decode_firmware_status(line);result['firmware_status']=info
                        continue
                    try:sample=decode_line(line)
                    except (ValueError,UnicodeError):
                        if first is not None and now-last_received>1:raise RuntimeError('Telemetria ausente.')
                        if first is None and now-opened>8:raise RuntimeError('Sem telemetria inicial.')
                        continue
                    last_received=now
                    if sample['pwm']!=0:raise RuntimeError('PWM nao nulo observado; interromper.')
                    if info is None:continue
                    if first is None:
                        first=now
                        continue
                    if now-first<1:continue
                    if recorder is None:
                        if sample['dt']!=10 or sample['cpr']!=1440:raise RuntimeError('Configuracao inesperada.')
                        send(b'DIAG\n')
                        recorder=CsvRecorder(files['csv'],calibration=None,vref=5)
                    recorder.record(sample,0)
                    if recorder.elapsed_ms>=seconds*1000:break
                send(b'DISCONNECT\n')
                verification_end=time.monotonic()+.25
                verified=[]
                while time.monotonic()<verification_end:
                    line=link.readline();raw.write(line)
                    try:verified.append(decode_line(line)['pwm'])
                    except (ValueError,UnicodeError):pass
                result['pwm_zero_final_verificado']=bool(verified) and all(v==0 for v in verified)
                if not result['pwm_zero_final_verificado']:raise RuntimeError('Nao foi possivel verificar PWM final zero.')
                result.update(status='concluido',amostras=recorder.rows_written,duracao_real_s=recorder.elapsed_ms/1000)
            finally:
                send(b'STOP\n');send(b'DISCONNECT\n')
    except Exception as error:
        result.update(status='interrompido',motivo=str(error))
        raise
    finally:
        if recorder:recorder.close()
        result['fim_utc']=datetime.now(timezone.utc).isoformat()
        result['sha256_arquivos']={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in files.items() if k!='json' and p.exists()}
        with files['json'].open('x') as file:json.dump(result,file,ensure_ascii=False,indent=2)
    print(prefix.name,result['status'],result.get('amostras'),result.get('duracao_real_s'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta',default='/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0')
    parser.add_argument('--saida',type=Path,required=True)
    args=parser.parse_args()
    for repetition in range(1,6):
        print(f'E01 repeticao {repetition}/5: manter eixo parado por 30s.',flush=True)
        capture_idle(args.porta,args.saida/f'E01_rep{repetition:02d}')
