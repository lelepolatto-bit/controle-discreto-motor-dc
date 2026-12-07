#include <avr/io.h>
#include <util/atomic.h>
#include "motor.h"

static volatile control_t state;

static void apply_output(void)
{
    if (!state.enabled || state.pwm == 0) {
        /* Desconectar OC0B garante zero real, sem pulso residual em OCR0B=0. */
        TCCR0A &= (uint8_t)~_BV(COM0B1);
        PORTD &= (uint8_t)~_BV(PD5);
        PORTB &= (uint8_t)~(_BV(PB0) | _BV(PB1));
        OCR0B = 0;
    } else {
        PORTB = (PORTB & (uint8_t)~_BV(PB1)) | _BV(PB0);
        OCR0B = state.pwm;
        TCCR0A |= _BV(COM0B1);
    }
}
void motor_init(void)
{
    PORTD &= (uint8_t)~_BV(PD5);
    PORTB &= (uint8_t)~(_BV(PB0) | _BV(PB1));
    DDRD |= _BV(DDD5);
    DDRB |= _BV(DDB0) | _BV(DDB1);
    /* Timer0 Fast PWM 8 bits, /64: 976,5625 Hz em D5 / OC0B. */
    TCCR0A = _BV(WGM01) | _BV(WGM00);
    TCCR0B = _BV(CS01) | _BV(CS00);
    TIMSK0 = 0;
    control_stop(&state, FAULT_NONE);
    apply_output();
}
void motor_tick_isr(void)
{
    uint8_t previous = state.pwm;
    control_tick(&state);
    if (previous != state.pwm) apply_output();
}
void motor_stop(uint8_t fault)
{
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        control_stop(&state, fault);
        apply_output();
    }
}
void motor_arm(void)
{
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        control_arm(&state);
        apply_output();
    }
}
uint8_t motor_set(uint8_t percent)
{
    uint8_t ok;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { ok = control_set(&state, percent); }
    return ok;
}
void motor_keepalive(void)
{
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { control_keepalive(&state); }
}
control_t motor_snapshot(void)
{
    control_t result;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { result = state; }
    return result;
}
