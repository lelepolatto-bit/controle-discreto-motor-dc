#include "control.h"
#include "config.h"

void control_set(volatile control_t *state, uint8_t pwm)
{
    state->pwm = pwm;

    if (pwm > 0) {
        state->timeout_remaining_ms = LINK_TIMEOUT_MS;
    } else {
        state->timeout_remaining_ms = 0;
    }
}

void control_tick(volatile control_t *state)
{
    if (state->timeout_remaining_ms == 0) {
        return;
    }

    --state->timeout_remaining_ms;
    if (state->timeout_remaining_ms == 0) {
        state->pwm = 0;
    }
}
