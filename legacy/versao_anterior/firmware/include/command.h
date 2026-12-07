#ifndef COMMAND_H
#define COMMAND_H
#include <stdint.h>
enum { CMD_ARM, CMD_SET, CMD_PING, CMD_STOP };
typedef struct { uint8_t type, percent; uint16_t id; } command_t;
uint8_t command_parse(const char *line, command_t *result);
#endif
