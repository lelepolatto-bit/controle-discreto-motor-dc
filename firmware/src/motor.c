/* Ponte H L298N. Consulte a pinagem em pins.h. */
#include <avr/io.h>
#include <util/atomic.h>
#include "control.h"
#include "config.h"
#include "motor.h"
#include "pins.h"

static volatile control_t state;


static void apply_motor_output(void)
{
    if (state.pwm == 0) {
        /* Desconectar OC0B e manter D5 baixo evita pulsos residuais no zero. */
        TCCR0A &= (uint8_t)~_BV(COM0B1);
        L298N_ENA_PORT &= (uint8_t)~_BV(L298N_ENA_BIT);
        L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
        L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
        OCR0B = 0;
    } else {
#if RESEARCH_MODE && RESEARCH_ORIGINAL_DIRECTION
        /* Comparacao no sentido da versao inicial; apenas ambiente de pesquisa. */
        L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
        L298N_IN1_PORT |= _BV(L298N_IN1_BIT);
#else
        /* Sentido preservado da alteracao local: D8 / IN1 baixo e D9 / IN2 alto. */
        L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
        L298N_IN2_PORT |= _BV(L298N_IN2_BIT);
#endif
        OCR0B = state.pwm;
        TCCR0A |= _BV(COM0B1);
    }
}

void motor_init(void)
{
    L298N_ENA_PORT &= (uint8_t)~_BV(L298N_ENA_BIT);
    L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
    L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
    L298N_ENA_DDR |= _BV(L298N_ENA_BIT);
    L298N_IN1_DDR |= _BV(L298N_IN1_BIT);
    L298N_IN2_DDR |= _BV(L298N_IN2_BIT);
    /* D5 / OC0B, Fast PWM 8 bits, /64: aproximadamente 977 Hz. */
    TCCR0A = _BV(WGM01) | _BV(WGM00);
    TCCR0B = _BV(CS01) | _BV(CS00);
    TIMSK0 = 0;
    motor_set(0);
}

void motor_set(uint8_t pwm)
{
    /* O ATmega e de 8 bits: proteger o estado de 16 bits contra interrupcoes. */
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        control_set(&state, pwm);
        apply_motor_output();
    }
}

uint8_t motor_pwm(void)
{
    return state.pwm;
}

void motor_tick_isr(void)
{
    uint8_t previous_pwm = state.pwm;
    control_tick(&state);
    if (previous_pwm != state.pwm) {
        apply_motor_output();
    }
}
