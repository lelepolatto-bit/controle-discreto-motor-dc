/* UART com buffers circulares: o programa principal nao espera cada byte sair.
 * Os tamanhos sao potencias de dois; a mascara faz o indice voltar ao inicio. */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <string.h>
#include "config.h"
#include "uart.h"

#define UART_DIVISOR ((F_CPU + 4UL * SERIAL_BAUD) / (8UL * SERIAL_BAUD) - 1UL)
#define RX_SIZE 64U
#define TX_SIZE 128U
static volatile char receive_buffer[RX_SIZE];
static char transmit_buffer[TX_SIZE];
static volatile uint8_t receive_write_index;
static volatile uint8_t receive_read_index;
static volatile uint8_t receive_error;
static volatile uint16_t transmit_write_index;
static volatile uint16_t transmit_read_index;

void uart_init(void)
{
    UCSR0B = 0;
    UCSR0A = _BV(U2X0); /* Velocidade dupla para aproximar 115200 baud. */
    UBRR0H = (uint8_t)(UART_DIVISOR >> 8);
    UBRR0L = (uint8_t)UART_DIVISOR;
    UCSR0C = _BV(UCSZ01) | _BV(UCSZ00); /* 8 bits, sem paridade, 1 stop. */
    UCSR0B = _BV(TXEN0) | _BV(RXEN0) | _BV(RXCIE0);
}

ISR(USART_RX_vect)
{
    uint8_t status = UCSR0A;
    char received_byte = UDR0;
    uint8_t next_write_index = (receive_write_index + 1U) & (RX_SIZE - 1U);
    if ((status & (_BV(FE0) | _BV(DOR0) | _BV(UPE0))) || next_write_index == receive_read_index) {
        receive_error = 1;
        return;
    }
    receive_buffer[receive_write_index] = received_byte;
    receive_write_index = next_write_index;
}

ISR(USART_UDRE_vect)
{
    if (transmit_read_index == transmit_write_index) {
        UCSR0B &= (uint8_t)~_BV(UDRIE0);
    } else {
        UDR0 = transmit_buffer[transmit_read_index];
        transmit_read_index = (transmit_read_index + 1U) & (TX_SIZE - 1U);
    }
}

uint8_t uart_read(char *received_byte)
{
    if (receive_read_index == receive_write_index) {
        return 0;
    }
    *received_byte = receive_buffer[receive_read_index];
    receive_read_index = (receive_read_index + 1U) & (RX_SIZE - 1U);
    return 1;
}

uint8_t uart_take_error(void)
{
    uint8_t error;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        error = receive_error;
        receive_error = 0;
        if (error) {
            receive_read_index = receive_write_index;
        }
    }
    return error;
}

uint8_t uart_send(const char *text)
{
    uint16_t write_index;
    uint16_t read_index;
    uint16_t length = strlen(text);
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        write_index = transmit_write_index;
        read_index = transmit_read_index;
    }

    uint16_t free_space = (read_index - write_index - 1U) & (TX_SIZE - 1U);
    if (length > free_space) {
        return 0;
    }
    /* Copia com IRQs ativas; publica a nova cabeca apenas apos a linha completa. */
    for (uint16_t i = 0; i < length; ++i) {
        transmit_buffer[write_index] = text[i];
        write_index = (write_index + 1U) & (TX_SIZE - 1U);
    }
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        transmit_write_index = write_index;
        UCSR0B |= _BV(UDRIE0);
    }
    return 1;
}
