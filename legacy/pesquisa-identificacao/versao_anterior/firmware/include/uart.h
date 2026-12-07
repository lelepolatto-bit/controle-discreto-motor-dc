#ifndef UART_H
#define UART_H
#include <stdint.h>
void uart_init(void);
uint8_t uart_read(char *value);
uint8_t uart_take_error(void);
uint8_t uart_send(const char *text);
#endif
