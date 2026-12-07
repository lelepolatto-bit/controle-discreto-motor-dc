"""Validacao da telemetria e conversoes para unidades fisicas.

Linha: MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr
Os nomes curtos do dicionario correspondem aos campos enviados pelo firmware.
"""
import math

UINT32_MAX = 0xFFFFFFFF
INT32_MIN = -0x80000000
INT32_MAX = 0x7FFFFFFF
ADC_MAX = 1023
PWM_MAX = 255


def decode_line(line):
    """Converte uma linha completa em uma amostra; rejeita campos invalidos."""
    fields = line.decode('ascii').strip().split(',')
    version = fields[1] if len(fields) > 1 else ''
    if fields[0] != 'MOTOR' or (version, len(fields)) not in (('1', 9), ('2', 17), ('3', 17), ('4', 18)):
        raise ValueError('Telemetria MOTOR,1 esperada')

    field_names = ('t', 'dt', 'enc', 'delta', 'adc', 'pwm', 'cpr')
    measurement = dict(zip(field_names, map(int, fields[2:9])))
    measurement['mpu_ok'] = None
    if version in ('2', '3', '4'):
        raw = list(map(int, fields[9:17]))
        identity = int(fields[17]) if version == '4' else 0x68
        if identity not in (0, 0x68, 0x70) or (raw[0] == 1 and identity == 0):
            raise ValueError('Identidade MPU invalida')
        measurement['mpu_id'] = identity
        if raw[0] not in (0, 1) or any(not -32768 <= v <= 32767 for v in raw[1:]):
            raise ValueError('MPU fora da faixa')
        measurement['mpu_ok'] = raw[0]
        if raw[0]:
            for key, value in zip(('ax', 'ay', 'az', 'temp', 'gx', 'gy', 'gz'), raw[1:]):
                measurement[key + '_raw'] = value
                measurement[key] = (value / (4096 if version in ('3', '4') else 16384) if key.startswith('a') else
                                    temperature_celsius(value, identity) if key == 'temp' else value / 131)
    validate_measurement(measurement)

    counts_per_revolution = measurement['cpr']
    position_counts = measurement['enc'] % counts_per_revolution
    elapsed_ms = measurement['dt']
    delta_counts = measurement['delta']

    measurement['angle'] = position_counts * 360 / counts_per_revolution
    measurement['rpm'] = delta_counts * 60000 / (elapsed_ms * counts_per_revolution)
    return measurement


def validate_measurement(measurement):
    """Confere os limites dos inteiros e evita divisoes por zero."""
    valid_time = 0 <= measurement['t'] <= UINT32_MAX
    valid_interval = 1 <= measurement['dt'] <= UINT32_MAX
    valid_encoder = INT32_MIN <= measurement['enc'] <= INT32_MAX
    valid_delta = INT32_MIN <= measurement['delta'] <= INT32_MAX
    valid_adc = 0 <= measurement['adc'] <= ADC_MAX
    valid_pwm = 0 <= measurement['pwm'] <= PWM_MAX
    valid_resolution = 1 <= measurement['cpr'] <= UINT32_MAX

    if not all((valid_time, valid_interval, valid_encoder, valid_delta,
                valid_adc, valid_pwm, valid_resolution)):
        raise ValueError('Telemetria fora da faixa')


def signed_current_amperes(adc, vref, zero, sensitivity):
    """Converte para amperes com o sinal da medicao."""
    calibration_is_finite = all(
        math.isfinite(value) for value in (vref, zero, sensitivity)
    )
    if not calibration_is_finite or vref <= 0 or sensitivity <= 0:
        raise ValueError('Vref e sensibilidade devem ser positivas e finitas')

    sensor_voltage = adc * vref / ADC_MAX
    voltage_above_zero = sensor_voltage - zero
    amps = voltage_above_zero / sensitivity
    if not math.isfinite(amps):
        raise ValueError('Conversao de corrente fora da faixa')
    return amps


def current_amperes(adc, vref, zero, sensitivity):
    """Corrente limitada a zero para a visualizacao."""
    return max(0.0, signed_current_amperes(adc, vref, zero, sensitivity))


def decode_vibration(line):
    fields = line.decode('ascii').strip().split(',')
    if (fields[:2], len(fields)) not in ((['VIB', '1'], 12), (['VIB', '2'], 13)):
        raise ValueError('Linha VIB,1 esperada')
    t, seq, ok, *raw = map(int, fields[2:12])
    identity = int(fields[12]) if fields[1] == '2' else 0x68
    if identity not in (0, 0x68, 0x70) or (ok == 1 and identity == 0):
        raise ValueError('Identidade MPU invalida')
    if not (0 <= t <= UINT32_MAX and 0 <= seq <= UINT32_MAX and ok in (0, 1)):
        raise ValueError('Cabecalho VIB fora da faixa')
    if any(not -32768 <= v <= 32767 for v in raw):
        raise ValueError('MPU fora da faixa')
    result = dict(t=t, seq=seq, mpu_ok=ok, mpu_id=identity)
    if ok:
        for k, v in zip(('ax', 'ay', 'az', 'temp', 'gx', 'gy', 'gz'), raw):
            result[k + '_raw'] = v
            result[k] = v / 4096 if k.startswith('a') else temperature_celsius(v, identity) if k == 'temp' else v / 131
        result['saturado'] = int(any(abs(v) >= 32760 for v in raw[:3]))
    return result


def temperature_celsius(raw, identity):
    return raw / 333.87 + 21 if identity == 0x70 else raw / 340 + 36.53
