#ifndef CONTROL_H
#define CONTROL_H
#include <stdint.h>

enum { FAULT_NONE = 0, FAULT_LINK = 1, FAULT_SERIAL = 2 };
typedef struct {
    uint16_t lease_ms, ramp_acc;
    uint8_t enabled, percent, target, pwm, fault;
} control_t;
void control_stop(volatile control_t *s, uint8_t fault);
void control_arm(volatile control_t *s);
uint8_t control_set(volatile control_t *s, uint8_t percent);
void control_keepalive(volatile control_t *s);
void control_tick(volatile control_t *s);
#endif
