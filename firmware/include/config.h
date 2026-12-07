#ifndef CONFIG_H
#define CONFIG_H

/* Configuracao geral do Nano. Pinagem centralizada em pins.h. */
#define SERIAL_BAUD 500000UL
#define VIBRATION_PERIOD_MS 2UL
#define SAMPLE_PERIOD_MS 50UL
#define LINK_TIMEOUT_MS 1000U

/* Encoder NPN open collector: habilitar pull-ups internos em A e B.
 * Manter em 1 para a ligacao atual, que depende desses pull-ups. */
#define ENCODER_PULLUPS 1

/* 360 pulsos por canal, contando as quatro transicoes da quadratura. */
#define ENCODER_CPR 1440UL

#endif
