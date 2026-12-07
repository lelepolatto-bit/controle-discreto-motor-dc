/* Comandos aceitos: STOP ou PWM,<numero de 0 a 255>. */
#include <string.h>

#include "command.h"

uint8_t command_parse(const char *line, uint8_t *pwm)
{
    if (strcmp(line, "STOP") == 0) {
        *pwm = 0;
        return 1;
    }

    if (strncmp(line, "PWM,", 4) != 0) {
        return 0;
    }

    const char *digit = line + 4; /* Pular o prefixo "PWM,". */
    uint16_t parsed_pwm = 0;
    if (*digit == '\0') {
        return 0;
    }

    while (*digit != '\0') {
        if (*digit < '0' || *digit > '9') {
            return 0;
        }

        parsed_pwm = parsed_pwm * 10 + (*digit - '0');
        if (parsed_pwm > 255) {
            return 0;
        }
        ++digit;
    }

    *pwm = (uint8_t)parsed_pwm;
    return 1;
}
