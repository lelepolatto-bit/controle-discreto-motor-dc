#ifndef MOTOR_H
#define MOTOR_H
#include "control.h"
void motor_init(void);
void motor_tick_isr(void);
void motor_stop(uint8_t fault);
void motor_arm(void);
uint8_t motor_set(uint8_t percent);
void motor_keepalive(void);
control_t motor_snapshot(void);
#endif
