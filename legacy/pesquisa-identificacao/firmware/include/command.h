#ifndef COMMAND_H
#define COMMAND_H

#include <stdint.h>

/* Retorna 1 somente para STOP ou PWM,0..255 completos. */
uint8_t command_parse(const char *line, uint8_t *pwm);

#endif
