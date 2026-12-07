#ifndef MOTOR_H
#define MOTOR_H

#include <stdint.h>

void motor_init(void);

/* PWM direto (0 a 255); zero desliga PWM e as duas entradas de direcao. */
void motor_set(uint8_t pwm);
uint8_t motor_pwm(void);

/* Chamado exclusivamente pela interrupcao do relogio de 1 ms. */
void motor_tick_isr(void);

#endif
