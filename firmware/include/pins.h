#ifndef PINS_H
#define PINS_H

#include <avr/io.h>

/* Pinagem do Arduino Nano / ATmega328P.
 * DDR: configura entrada (0) ou saida (1).
 * PORT: escreve na saida ou habilita o pull-up de uma entrada.
 * PIN: le o nivel logico de uma entrada.
 * BIT: posicao do pino dentro do registrador; use _BV(BIT) como mascara.
 *
 * Os numeros D5, D8, etc. sao os nomes na placa. Em C puro usamos os
 * registradores e bits abaixo, em vez da numeracao do framework Arduino.
 */

/* BTS7960 / IBT-2: RPWM = D5 / PD5 / OC0B (Timer0). */
#define BTS7960_RPWM_DDR  DDRD
#define BTS7960_RPWM_PORT PORTD
#define BTS7960_RPWM_BIT  PD5

/* BTS7960 / IBT-2: LPWM = D6 / PD6 / OC0A (Timer0). */
#define BTS7960_LPWM_DDR  DDRD
#define BTS7960_LPWM_PORT PORTD
#define BTS7960_LPWM_BIT  PD6

/* Enables ativos em nivel alto: R_EN = D8, L_EN = D9. */
#define BTS7960_R_EN_DDR  DDRB
#define BTS7960_R_EN_PORT PORTB
#define BTS7960_R_EN_BIT  PB0

#define BTS7960_L_EN_DDR  DDRB
#define BTS7960_L_EN_PORT PORTB
#define BTS7960_L_EN_BIT  PB1

/* Encoder: A (branco) = D2 / PD2 / INT0; B (verde) = D3 / PD3 / INT1.
 * Saidas NPN open collector: A e B precisam de pull-up.
 * ENCODER_PULLUPS = 1 em config.h habilita os dois pull-ups internos.
 * Os dois canais pertencem ao mesmo PORTD e sao lidos juntos.
 * As interrupcoes externas em sensors.c exigem esta ligacao D2/D3.
 */
#define ENCODER_DDR   DDRD
#define ENCODER_PORT  PORTD
#define ENCODER_INPUT PIND
#define ENCODER_A_BIT PD2
#define ENCODER_B_BIT PD3

/* Sensor de corrente HW-872A/B/C: saida analogica = A0 / PC0 / ADC0.
 * Ao mudar a entrada analogica, ajuste o bit, o canal e o bit DIDR juntos.
 */
#define CURRENT_SENSOR_DDR         DDRC
#define CURRENT_SENSOR_PORT        PORTC
#define CURRENT_SENSOR_BIT         PC0
#define CURRENT_SENSOR_ADC_CHANNEL 0U
#define CURRENT_SENSOR_ADC_DIDR_BIT ADC0D

/* LED L integrado ao Nano: D13 / PB5, ativo em nivel alto. */
#define CONNECTION_LED_DDR  DDRB
#define CONNECTION_LED_PORT PORTB
#define CONNECTION_LED_BIT  PB5

#endif
