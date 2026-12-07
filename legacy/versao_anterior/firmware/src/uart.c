#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <string.h>
#include "config.h"
#include "uart.h"

#define UART_DIVISOR ((F_CPU + 4UL * SERIAL_BAUD) / (8UL * SERIAL_BAUD) - 1UL)
#define RX_SIZE 64U
#define TX_SIZE 512U
static volatile char rx[RX_SIZE];
static char tx[TX_SIZE];
static volatile uint8_t rx_head, rx_tail, rx_error;
static volatile uint16_t tx_head, tx_tail;
void uart_init(void)
{
    UCSR0B = 0;
    UCSR0A = _BV(U2X0);
    UBRR0H = (uint8_t)(UART_DIVISOR >> 8);
    UBRR0L = (uint8_t)UART_DIVISOR;
    UCSR0C = _BV(UCSZ01) | _BV(UCSZ00);
    UCSR0B = _BV(TXEN0) | _BV(RXEN0) | _BV(RXCIE0);
}
ISR(USART_RX_vect)
{
    uint8_t status = UCSR0A;
    char value = UDR0;
    uint8_t next = (rx_head + 1U) & (RX_SIZE - 1U);
    if ((status & (_BV(FE0) | _BV(DOR0) | _BV(UPE0))) || next == rx_tail) {
        rx_error = 1;
        return;
    }
    rx[rx_head] = value;
    rx_head = next;
}
ISR(USART_UDRE_vect)
{
    if (tx_tail == tx_head) UCSR0B &= (uint8_t)~_BV(UDRIE0);
    else {
        UDR0 = tx[tx_tail];
        tx_tail = (tx_tail + 1U) & (TX_SIZE - 1U);
    }
}
uint8_t uart_read(char *value)
{
    if (rx_tail == rx_head) return 0;
    *value = rx[rx_tail];
    rx_tail = (rx_tail + 1U) & (RX_SIZE - 1U);
    return 1;
}
uint8_t uart_take_error(void)
{
    uint8_t error;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        error = rx_error;
        rx_error = 0;
        if (error) rx_tail = rx_head;
    }
    return error;
}
uint8_t uart_send(const char *text)
{
    uint16_t head, tail, length = strlen(text);
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { head = tx_head; tail = tx_tail; }
    if (length > ((tail - head - 1U) & (TX_SIZE - 1U))) return 0;
    /* Copia com IRQs ativas; publica a nova cabeca apenas apos a linha completa. */
    for (uint16_t i = 0; i < length; ++i) {
        tx[head] = text[i];
        head = (head + 1U) & (TX_SIZE - 1U);
    }
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        tx_head = head;
        UCSR0B |= _BV(UDRIE0);
    }
    return 1;
}
