#include <string.h>
#include "command.h"
static uint8_t number(const char **cursor, uint16_t *result)
{
    uint32_t value = 0;
    const char *s = *cursor;
    if (*s < '0' || *s > '9') return 0;
    do {
        value = value * 10 + (*s++ - '0');
        if (value > 65535) return 0;
    } while (*s >= '0' && *s <= '9');
    *result = value;
    *cursor = s;
    return 1;
}
uint8_t command_parse(const char *line, command_t *result)
{
    const char *s;
    if (strncmp(line, "ARM ", 4) == 0) { result->type = CMD_ARM; s = line + 4; }
    else if (strncmp(line, "SET ", 4) == 0) { result->type = CMD_SET; s = line + 4; }
    else if (strncmp(line, "PING ", 5) == 0) { result->type = CMD_PING; s = line + 5; }
    else if (strncmp(line, "STOP ", 5) == 0) { result->type = CMD_STOP; s = line + 5; }
    else return 0;
    if (!number(&s, &result->id) || !result->id) return 0;
    result->percent = 0;
    if (result->type == CMD_SET) {
        uint16_t percent;
        if (*s++ != ' ' || !number(&s, &percent) || percent > 100) return 0;
        result->percent = percent;
    }
    return *s == '\0';
}
