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
    if len(fields) != 9 or fields[:2] != ['MOTOR', '1']:
        raise ValueError('Telemetria MOTOR,1 esperada')

    field_names = ('t', 'dt', 'enc', 'delta', 'adc', 'pwm', 'cpr')
    measurement = dict(zip(field_names, map(int, fields[2:])))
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


def current_amperes(adc, vref, zero, sensitivity):
    """I = (tensao medida - tensao sem corrente) / sensibilidade em V/A."""
    calibration_is_finite = all(
        math.isfinite(value) for value in (vref, zero, sensitivity)
    )
    if not calibration_is_finite or vref <= 0 or sensitivity <= 0:
        raise ValueError('Vref e sensibilidade devem ser positivas e finitas')

    sensor_voltage = adc * vref / ADC_MAX
    voltage_above_zero = sensor_voltage - zero
    return voltage_above_zero / sensitivity


def decode_firmware_status(line):
    """Configuracao/falha enviada pelo Nano; nao altera o formato do CSV."""
    fields = line.decode('ascii').strip().split(',')
    if len(fields) != 9 or fields[:2] != ['STATUS', '1']:
        raise ValueError('STATUS,1 esperado')
    names = ('pwm_max', 'research', 'current_trip', 'encoder_sign',
             'motor_direction', 'sample_ms', 'timeout_ms')
    status = dict(zip(names, map(int, fields[2:])))
    if not (1 <= status['pwm_max'] <= 255
            and status['research'] in (0, 1) and status['current_trip'] in (0, 1)
            and status['encoder_sign'] in (-1, 1) and status['motor_direction'] in (-1, 1)
            and 1 <= status['sample_ms'] <= UINT32_MAX
            and 1 <= status['timeout_ms'] <= 65535):
        raise ValueError('Configuracao do firmware invalida')
    return status
