#ifndef UART_H
#define UART_H

#include <stdint.h>

void uart_init(void);

/* Retorna 1 se havia um byte disponivel; escreve esse byte em value. */
uint8_t uart_read(char *value);

/* Retorna e limpa o indicador de erro de recepcao. */
uint8_t uart_take_error(void);

/* Enfileira uma linha; retorna 0 se nao houver espaco. Nao bloqueia. */
uint8_t uart_send(const char *text);

#endif
