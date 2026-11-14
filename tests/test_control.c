#include <assert.h>
#include "control.h"
#include "command.h"
#include "config.h"
#include "encoder_decode.h"
int main(void)
{
    control_t s = {0};
    uint8_t pwm;
    assert(command_parse("PWM,255", &pwm) && pwm == 255);
    assert(command_parse("STOP", &pwm) && pwm == 0);
    const char *bad[] = {"PWM,256", "PWM,-1", "PWM,", "PWM,20x", "PWM,65536", "SET 1 100"};
    for (unsigned i = 0; i < sizeof(bad)/sizeof(*bad); ++i) assert(!command_parse(bad[i], &pwm));
    control_set(&s, 255);
    assert(s.pwm == 255); /* Sem rampa. */
    for (unsigned i = 0; i < LINK_TIMEOUT_MS - 1; ++i) control_tick(&s);
    assert(s.pwm == 255);
    control_set(&s, 80); /* Renova o prazo. */
    for (unsigned i = 0; i < LINK_TIMEOUT_MS; ++i) control_tick(&s);
    assert(s.pwm == 0);
    control_set(&s, 255); control_set(&s, 0); assert(s.pwm == 0);
    assert(encoder_step(0, 3) == 0);
    assert(encoder_step(0, 2) + encoder_step(2, 3) + encoder_step(3, 1) + encoder_step(1, 0) == 4);
    assert(encoder_signed_step(0, 2) + encoder_signed_step(2, 3) + encoder_signed_step(3, 1) + encoder_signed_step(1, 0) == 4 * ENCODER_SIGN);
    return 0;
}
