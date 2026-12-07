#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "timebase.h"
#include "motor.h"

#if F_CPU != 16000000UL

#error "A base de tempo exige clock de 16 MHz."
#endif
static volatile uint32_t ticks_ms;

void timebase_init(void)
{
    /* Timer1 CTC /64, 250 contagens = 1 ms. OC1A/B desconectados (D9 e GPIO). */
    TCCR1A = 0;
    TCCR1B = 0;
    TCNT1 = 0;
    OCR1A = 249;
    ticks_ms = 0;
    TIFR1 = _BV(OCF1A);
    TIMSK1 = _BV(OCIE1A);
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);
}

ISR(TIMER1_COMPA_vect)
{
    ++ticks_ms;
    motor_tick_isr(); /* Timeout independente do processamento serial. */
}

uint32_t timebase_ms(void)
{
    uint32_t snapshot;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        snapshot = ticks_ms;
    }
    return snapshot;
}
