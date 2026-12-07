#include "control.h"
#include "config.h"

void control_stop(volatile control_t *s, uint8_t fault)
{
    s->enabled = s->percent = s->target = s->pwm = 0;
    s->lease_ms = s->ramp_acc = 0;
    s->fault = fault;
}
void control_arm(volatile control_t *s)
{
    control_stop(s, FAULT_NONE);
    s->enabled = 1;
    s->lease_ms = LINK_TIMEOUT_MS;
}
uint8_t control_set(volatile control_t *s, uint8_t percent)
{
    if (!s->enabled || percent > 100) return 0;
    s->percent = percent;
    s->target = ((uint16_t)percent * PWM_MAX + 50U) / 100U;
    s->lease_ms = LINK_TIMEOUT_MS;
    return 1;
}
void control_keepalive(volatile control_t *s)
{
    if (s->enabled) s->lease_ms = LINK_TIMEOUT_MS;
}
void control_tick(volatile control_t *s)
{
    if (!s->enabled) return;
    if (s->lease_ms == 0 || --s->lease_ms == 0) {
        control_stop(s, FAULT_LINK);
        return;
    }
    if (s->pwm == s->target) {
        s->ramp_acc = 0;
        return;
    }
    /* Taxa fixa: 0 -> PWM_MAX em RAMP_MS, inclusive durante mudancas de alvo. */
    s->ramp_acc += PWM_MAX;
    if (s->ramp_acc >= RAMP_MS) {
        s->ramp_acc -= RAMP_MS;
        if (s->pwm < s->target) ++s->pwm;
        else --s->pwm;
    }
}
