"""Piloto único de 26/11. Execute somente com a bancada nas condições do ensaio."""
from datetime import datetime
from pathlib import Path
from statistics import median
import sys
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from app import Dashboard, RAW_DIR, filedialog


def main():
    app = Dashboard()
    app.port.set('/dev/ttyUSB0')
    app.connect_button.invoke()
    for var in app.calibration.values():
        var.set('')
    path = RAW_DIR / datetime.now().strftime('piloto_painel_%Y%m%d_%H%M%S_%f.csv')
    state = 'conexao'
    began = monotonic()
    baseline = []
    previous_t = None
    first_count = None
    moved = False
    reason = ''
    offset = None
    last_pwm = None

    def cycle():
        nonlocal state, began, previous_t, first_count, moved, reason, offset, last_pwm
        now = monotonic()
        elapsed = now - began
        m = app.latest_measurement
        try:
            if state == 'conexao':
                if m and m['pwm'] == 0:
                    with patch.object(filedialog, 'asksaveasfilename', return_value=str(path)):
                        app.record_button.invoke()
                    if app.recorder is None:
                        raise RuntimeError(app.recording_status.get())
                    app.recorder.event('protocolo_piloto', pwm=50, pulso_maximo_ms=200,
                                       fonte_a_informada=3, limite_delta_adc=20, limite_rpm_indicado=300,
                                       corte_sem_contagem_ms=130, limite_silencio_ms=100,
                                       limite_duracao_repouso_s=3, carga_informada='sem carga externa')
                    print(path, flush=True)
                    state, began = 'repouso', now
                elif elapsed > 8:
                    raise RuntimeError('Sem telemetria de repouso')
            elif app.recorder is None or m is None:
                raise RuntimeError('Gravação ou telemetria interrompida')
            elif state == 'repouso':
                if now - app.last_telemetry_at > .1 or m['pwm'] or m['delta']:
                    raise RuntimeError('Repouso instável antes do pulso')
                if m['t'] != previous_t:
                    baseline.append(m['adc'])
                if elapsed >= 3:
                    if len(baseline) < 50 or max(baseline)-min(baseline) > 10:
                        raise RuntimeError('Base de ADC insuficiente ou instável')
                    offset = median(baseline)
                    first_count = m['enc']
                    app.recorder.event('inicio_pulso', adc_referencia=offset, ultimo_t_arduino_ms=m['t'])
                    app.pwm.set(50)
                    app.start_button.invoke()
                    if not app.running:
                        raise RuntimeError('Painel não iniciou')
                    app.send('PWM,50')
                    app.last_command_at = monotonic()
                    state, began = 'pulso', app.last_command_at
            elif state == 'pulso':
                moved |= m['enc'] != first_count
                if m['pwm'] not in (0,50) or not app.running:
                    reason = 'estado_inesperado'
                elif now - app.last_telemetry_at > .1:
                    reason = 'silencio_telemetria'
                elif abs(m['adc'] - offset) >= 20:
                    reason = 'desvio_adc'
                elif abs(m['rpm']) >= 300:
                    reason = 'limite_rpm_indicado'
                elif elapsed >= .130 and not moved:
                    reason = 'sem_movimento'
                elif elapsed >= .185:
                    reason = 'fim_pulso'
                if reason:
                    app.stop()
                    if app.recorder is None:
                        raise RuntimeError('Falha ao enviar parada')
                    app.recorder.event('parada', motivo=reason, duracao_comando_ms=round(elapsed*1000,1),
                                       ultimo_t_arduino_ms=m['t'])
                    state, began = 'desaceleracao', now
            elif state == 'desaceleracao':
                if m['pwm'] and elapsed > .1:
                    app.stop()
                if elapsed >= 5 and m['pwm'] == 0 and m['delta'] == 0:
                    app.stop_recording(reason='fim_piloto')
                    print('Finalizado', reason, m, flush=True)
                    app.close()
                    return
                if elapsed > 10:
                    raise RuntimeError('Parada sem confirmação estável no prazo')
            if m:
                previous_t = m['t']
                last_pwm = m['pwm']
            app.after(5, cycle)
        except Exception as error:
            app.stop()
            app.stop_recording(reason='interrupcao: ' + str(error))
            print('Interrompido', error, last_pwm, flush=True)
            app.close()

    app.after(50,cycle)
    app.mainloop()


if __name__ == '__main__':
    main()
