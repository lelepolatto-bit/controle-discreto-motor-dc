#include <assert.h>
#include <stdio.h>
#include "control.h"
#include "command.h"
#include "config.h"
#include "encoder_decode.h"

int main(void)
{
    const uint8_t forward[] = {0, 1, 3, 2, 0};
    int count = 0;
    for (unsigned i = 1; i < 5; ++i) count += encoder_step(forward[i-1], forward[i]);
    assert(count == -4);
    for (unsigned i = 4; i > 0; --i) count += encoder_step(forward[i], forward[i-1]);
    assert(count == 0);
    assert(encoder_step(0, 3) == 0 && encoder_step(3, 0) == 0);
    control_t s = {0};
    assert(!control_set(&s, 100));
    control_arm(&s);
    assert(!control_set(&s, 101));
    assert(control_set(&s, 100));
    for (unsigned t = 1; t <= RAMP_MS; ++t) {
        if (t % 200 == 0) control_keepalive(&s);
        control_tick(&s);
        assert(s.pwm == t * PWM_MAX / RAMP_MS);
        assert(s.pwm <= PWM_MAX && s.enabled);
    }
    assert(s.pwm == PWM_MAX);
    assert(control_set(&s, 50));
    for (unsigned t = 1; t <= 2500; ++t) {
        if (t % 200 == 0) control_keepalive(&s);
        control_tick(&s);
    }
    assert(s.pwm == (PWM_MAX + 1) / 2);
    control_keepalive(&s);
    for (unsigned t = 1; t < LINK_TIMEOUT_MS; ++t) control_tick(&s);
    assert(s.enabled);
    control_tick(&s);
    assert(!s.enabled && !s.pwm && s.fault == FAULT_LINK);
    control_keepalive(&s);
    assert(!s.enabled); /* Heartbeat nao rearma. */
    assert(!control_set(&s, 50));
    control_arm(&s);
    assert(!s.pwm && !s.fault && !s.percent);
    control_set(&s, 100);
    for (unsigned t = 0; t < 500; ++t) control_tick(&s);
    assert(s.pwm > 0);
    control_stop(&s, FAULT_SERIAL);
    assert(!s.pwm && !s.enabled && s.fault == FAULT_SERIAL);
    command_t cmd;
    assert(command_parse("ARM 1", &cmd) && cmd.type == CMD_ARM && cmd.id == 1);
    assert(command_parse("SET 65535 100", &cmd) && cmd.percent == 100);
    assert(command_parse("SET 2 0", &cmd) && cmd.percent == 0);
    assert(command_parse("STOP 3", &cmd) && cmd.type == CMD_STOP);
    assert(command_parse("PING 4", &cmd) && cmd.type == CMD_PING);
    const char *bad[] = {"", "ARM", "ARM 0", "ARM -1", "ARM 65536", "SET 1", "SET 1 -1",
        "SET 1 101", "SET 1 50.5", "SET 1 50 garbage", "SET 1 50 ", "PID 1", "STOP 1 3",
        "SET 99999999999999999999 0", "ARM 1\n"};
    for (unsigned i = 0; i < sizeof(bad)/sizeof(*bad); ++i) assert(!command_parse(bad[i], &cmd));
    puts("OK: limite PWM, rampa, timeout, parada, rearme e parser de comandos.");
}
