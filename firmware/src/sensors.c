#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "config.h"
#include "sensors.h"
#include "encoder_decode.h"
#include "pins.h"

#define ADC_SAMPLE_COUNT 8U

/* volatile: o valor muda dentro das interrupcoes do encoder. */
static volatile uint32_t encoder_count;
static uint8_t previous_ab;
static volatile uint16_t encoder_edges_a;
static volatile uint16_t encoder_edges_b;
static volatile uint16_t encoder_invalid_transitions;

static inline uint8_t encoder_read_ab(void)
{
    /* Uma unica leitura captura A e B no mesmo instante.
     * A decodificacao espera A no bit 0 e B no bit 1. */
    uint8_t input_levels = ENCODER_INPUT;
    uint8_t channel_a = (input_levels >> ENCODER_A_BIT) & 1U;
    uint8_t channel_b = (input_levels >> ENCODER_B_BIT) & 1U;
    return channel_a | (channel_b << 1);
}

static inline void encoder_update(void)
{
    uint8_t current_ab = encoder_read_ab();
    if ((previous_ab ^ current_ab) == 3U) {
        ++encoder_invalid_transitions;
    }
    encoder_count += encoder_step(previous_ab, current_ab);
    previous_ab = current_ab;
}

/* Qualquer mudanca em A ou B atualiza a contagem de quadratura. */
ISR(INT0_vect)
{
    ++encoder_edges_a;
    encoder_update();
}

ISR(INT1_vect)
{
    ++encoder_edges_b;
    encoder_update();
}

void sensors_init(void)
{
    /* D2 / INT0 = encoder A (branco); D3 / INT1 = encoder B (verde). */
    ENCODER_DDR &= (uint8_t)~(_BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT));
#if ENCODER_PULLUPS
    /* NPN open collector: PORT em 1, com DDR em 0, ativa o pull-up
     * interno de cada canal. O transistor do encoder leva o sinal a zero. */
    ENCODER_PORT |= _BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT);
#else
    ENCODER_PORT &= (uint8_t)~(_BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT));
#endif
    previous_ab = encoder_read_ab();
    EICRA = _BV(ISC00) | _BV(ISC10);
    EIFR = _BV(INTF0) | _BV(INTF1);
    EIMSK = _BV(INT0) | _BV(INT1);
    /* A0 = sensor de corrente; ADC com referencia AVcc e clock /128. */
    CURRENT_SENSOR_DDR &= (uint8_t)~_BV(CURRENT_SENSOR_BIT);
    CURRENT_SENSOR_PORT &= (uint8_t)~_BV(CURRENT_SENSOR_BIT);
    ADMUX = _BV(REFS0) | CURRENT_SENSOR_ADC_CHANNEL;
    ADCSRB = 0;
    DIDR0 = _BV(CURRENT_SENSOR_ADC_DIDR_BIT);
    ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);
}

uint32_t encoder_snapshot(void)
{
    uint32_t count_snapshot;
    /* A leitura dos quatro bytes deve acontecer sem uma interrupcao no meio. */
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        count_snapshot = encoder_count;
    }
    return count_snapshot;
}

encoder_diagnostics_t encoder_diagnostics(void)
{
    encoder_diagnostics_t diagnostics;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        diagnostics.edges_a = encoder_edges_a;
        diagnostics.edges_b = encoder_edges_b;
        diagnostics.invalid_transitions = encoder_invalid_transitions;
        diagnostics.levels_ab = encoder_read_ab();
        uint8_t pullup_register = ENCODER_PORT;
        diagnostics.pullups_ab = ((pullup_register >> ENCODER_A_BIT) & 1U)
                              | (((pullup_register >> ENCODER_B_BIT) & 1U) << 1);
    }
    return diagnostics;
}

uint16_t current_adc(void)
{
    uint16_t adc_sum = 0;
    /* Media de 8 leituras; interrupcoes do encoder continuam ativas. */
    for (uint8_t sample = 0; sample < ADC_SAMPLE_COUNT; ++sample) {
        ADCSRA |= _BV(ADSC);
        while (ADCSRA & _BV(ADSC)) {
            /* Esperar a conversao terminar; o encoder continua sendo atendido. */
        }
        adc_sum += ADC;
    }
    /* Somar metade do divisor faz o arredondamento para o inteiro mais proximo. */
    return (adc_sum + ADC_SAMPLE_COUNT / 2) / ADC_SAMPLE_COUNT;
}
