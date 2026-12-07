#ifndef CONTROL_H
#define CONTROL_H

#include <stdint.h>

/* Estado compartilhado entre o programa principal e a interrupcao de 1 ms. */
typedef struct {
    uint16_t timeout_remaining_ms;
    uint8_t pwm;
} control_t;

/* Aplica PWM direto e renova o prazo de comunicacao. Nao implementa PID. */
void control_set(volatile control_t *state, uint8_t pwm);

/* Chamar uma vez a cada milissegundo. Ao expirar o prazo, zera o PWM. */
void control_tick(volatile control_t *state);

#endif
