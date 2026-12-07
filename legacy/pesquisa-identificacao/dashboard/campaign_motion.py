"""Campanha autorizada em faixa limitada; reutiliza o painel e o sequenciador.

Somente executar com --autorizar-acionamento. Nunca envia PWM acima de 96.
Os limites nominais do coletor nao sao protecao eletrica independente.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

from app import Dashboard
from bench_measure import BenchRun,PROFILES
from protocol import current_amperes

MAX_PWM=96
CURRENT_LIMIT_A=1.25
MOTOR_RPM_LIMIT=1500
MAP=[0,64,80,96,80,64,0,64,80,0,64,80,96,0]
VALIDATION=[0,64,88,72,96,80,64,0]
THRESHOLD=[0]
for value in (32,36,40,44,48,52,56,60):THRESHOLD.extend((value,0))
THRESHOLD.extend((64,60,56,52,48,44,40,36,32,0))
PROFILES['campanha_mapa']=MAP
PROFILES['campanha_validacao']=VALIDATION
PROFILES['campanha_limiar']=THRESHOLD


def allowed_pwm(command):
    if not command.startswith('PWM,'):return True
    try:value=int(command.split(',')[1])
    except ValueError:return False
    return 0<=value<=MAX_PWM


class CampaignRun(BenchRun):
    def __init__(self,port,profile,output,repeat):
        self.campaign_profile=profile
        self.repetition=repeat
        super().__init__(port,'campanha_'+profile,output)
        self.metadata.update(campanha='repeticoes_5x',repeticao=repeat,
            autorizacao='Mensagens explicitas do operador: repetir 5x e pode comecar.',
            protecao_independente='Ausente, conforme operador; nao substituida pelos limites de software.',
            limite_pwm_coletor=MAX_PWM,limite_corrente_indicada_a=CURRENT_LIMIT_A,
            limite_rpm_motor=MOTOR_RPM_LIMIT,limite_dt_ms=30,
            manual_instrumento_modelo=None,medicao_va_manual_neste_ensaio=None,
            identificacao_firmware='STATUS; hash do binario embarcado ainda depende da leitura flash',
            sha256_coletor=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        identity_path=self.prefix.parent.parent/'metadados/identidade_firmware.json'
        self.metadata['verificacao_firmware_previa']=json.loads(identity_path.read_text())

    def send(self,command):
        if not allowed_pwm(command):
            self.failure='Referencia fora da faixa autorizada de 0..96.'
            self.running=False
            self.pwm.set(0)
            command='STOP'
        return super().send(command)

    def process_telemetry_line(self):
        previous=self.latest_measurement
        super().process_telemetry_line()
        sample=self.latest_measurement
        if sample is None or sample is previous:return
        if self.phase not in ('zero','sequencia'):return
        reason=None
        if sample['pwm']>MAX_PWM:reason='PWM aplicado fora da faixa da campanha.'
        if sample['dt']>30:reason='Intervalo de telemetria acima de 30 ms.'
        if abs(sample['rpm']*6)>MOTOR_RPM_LIMIT:reason='Velocidade acima do limite do coletor.'
        if sample['adc'] in (0,1023):reason='ADC no limite de escala.'
        if self.phase=='sequencia':
            expected=self.targets[self.stage]
            elapsed=(sample['t']-self.stage_start_ms)&0xffffffff
            if elapsed>150 and sample['pwm']!=expected:
                reason='PWM aplicado divergiu do alvo apos 150 ms; possivel timeout/erro, causa nao confirmada.'
            amps=current_amperes(sample['adc'],5,self.metadata['zero_v'],.1)
            if abs(amps)>CURRENT_LIMIT_A:reason=f'Corrente indicada {amps:.3f} A excedeu 1,25 A.'
        if reason:
            Dashboard.stop(self)
            self.failure=reason

    def set_stage(self,index):
        super().set_stage(index)
        self.metadata['eventos'][-1]['duracao_alvo_ms']=self.stage_duration_ms()
        if self.campaign_profile=='limiar':
            self.metadata['patamar_nominal_s']=None
            print(f"Duracao do pulso/pausa: {self.stage_duration_ms()} ms (nao 5 s).",flush=True)

    def stage_duration_ms(self):
        if self.campaign_profile!='limiar':return 5000
        if self.stage in (0,len(self.targets)-1):return 2000
        # Pulsos de partida separados por pausa; manutencao descendente depois.
        if self.stage<=16:return 700 if self.targets[self.stage] else 800
        return 1500 if self.stage==17 else 1000

    def advance(self):
        if self.campaign_profile=='limiar' and self.phase=='sequencia' and not self.failure:
            elapsed=(self.latest_measurement['t']-self.stage_start_ms)&0xffffffff
            if elapsed>=self.stage_duration_ms():
                try:
                    if self.stage+1==len(self.targets):
                        self.finish_run();return
                    self.set_stage(self.stage+1)
                except Exception as error:
                    self.finish_run(str(error));return
        super().advance()

    def finish_run(self,error=None):
        super().finish_run(error)
        self.after(350,self.verify_stop)

    def verify_stop(self):
        if not self.json_path.exists():return
        metadata=json.loads(self.json_path.read_text())
        sample=self.latest_measurement
        verified=bool(sample) and sample['pwm']==0 and time.monotonic()-self.last_telemetry_at<.5
        metadata['pwm_zero_final_verificado']=verified
        metadata['telemetria_apos_stop']=sample
        if not verified:
            metadata['status']='interrompido'
            metadata['motivo']='Nao foi possivel verificar PWM final zero.'
            self.failure=metadata['motivo']
        self.json_path.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta',default='/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0')
    parser.add_argument('--perfil',choices=('mapa','validacao','limiar'),required=True)
    parser.add_argument('--saida',type=Path,required=True)
    parser.add_argument('--autorizar-acionamento',action='store_true')
    parser.add_argument('--inicio-repeticao',type=int,default=1)
    parser.add_argument('--quantidade',type=int,default=5)
    args=parser.parse_args()
    if not args.autorizar_acionamento:parser.error('Acionamento exige --autorizar-acionamento.')
    identity_path=args.saida.parent/'metadados/identidade_firmware.json'
    if not identity_path.exists() or not json.loads(identity_path.read_text()).get('aplicacao_coincide_com_hex_local'):
        parser.error('Leitura previa de firmware compativel nao registrada.')
    if not 1<=args.quantidade<=5 or args.inicio_repeticao<1:parser.error('Quantidade 1..5 e indice inicial positivo.')
    for repetition in range(args.inicio_repeticao,args.inicio_repeticao+args.quantidade):
        name={'mapa':'E06_E08_E10','validacao':'E09','limiar':'E07'}[args.perfil]
        app=CampaignRun(args.porta,args.perfil,args.saida/f'{name}_rep{repetition:02d}',repetition)
        try:app.mainloop()
        finally:app.close()
        if app.failure:raise SystemExit('Campanha interrompida; nenhum limite sera aumentado: '+app.failure)
