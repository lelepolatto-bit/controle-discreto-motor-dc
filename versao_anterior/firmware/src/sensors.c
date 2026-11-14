#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "config.h"
#include "sensors.h"
#include "encoder_decode.h"

static volatile uint32_t encoder_count, encoder_errors;
static uint8_t previous_ab;
static volatile uint16_t edges_a, edges_b;
static volatile adc_window_t adc_window = {0, 0, 1023, 0};

static inline void encoder_update(void)
{
    uint8_t ab = (PIND >> PD2) & 3;
    if ((previous_ab ^ ab) == 3) ++encoder_errors;
    encoder_count += encoder_step(previous_ab, ab);
    previous_ab = ab;
}

ISR(INT0_vect) { ++edges_a; encoder_update(); }
ISR(INT1_vect) { ++edges_b; encoder_update(); }

void sensors_init(void)
{
    DDRD &= (uint8_t)~(_BV(DDD2) | _BV(DDD3));
#if ENCODER_PULLUPS
    PORTD |= _BV(PD2) | _BV(PD3);
#else
    PORTD &= (uint8_t)~(_BV(PD2) | _BV(PD3));
#endif
    previous_ab = (PIND >> PD2) & 3;
    EICRA = _BV(ISC00) | _BV(ISC10); /* Qualquer mudanca em INT0 e INT1. */
    EIFR = _BV(INTF0) | _BV(INTF1);
    EIMSK = _BV(INT0) | _BV(INT1);
    DDRC &= (uint8_t)~_BV(DDC0);
    PORTC &= (uint8_t)~_BV(PC0);
    ADMUX = _BV(REFS0); /* AVcc como referencia, ADC0 / A0. */
    ADCSRB = 0;
    DIDR0 = _BV(ADC0D);
    /* Free running: clock ADC 125 kHz, ~9,6 kS/s apos a primeira conversao. */
    ADCSRA = _BV(ADEN) | _BV(ADATE) | _BV(ADIE) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);
    ADCSRA |= _BV(ADSC);
}
ISR(ADC_vect)
{
    uint16_t value = ADC;
    if (adc_window.n == 65535) return;
    adc_window.sum += value;
    ++adc_window.n;
    if (value < adc_window.min) adc_window.min = value;
    if (value > adc_window.max) adc_window.max = value;
}
adc_window_t adc_snapshot(void)
{
    adc_window_t result;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        result = adc_window;
        adc_window.sum = adc_window.n = adc_window.max = 0;
        adc_window.min = 1023;
    }
    return result;
}
void encoder_snapshot(uint32_t *count, uint32_t *errors, uint16_t *a, uint16_t *b)
{
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        *count = encoder_count;
        *errors = encoder_errors;
        *a = edges_a;
        *b = edges_b;
        edges_a = edges_b = 0;
    }
}

uint8_t encoder_pins(void) { return (PIND >> PD2) & 3; }
