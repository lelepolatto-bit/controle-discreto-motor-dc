#ifndef SENSORS_H
#define SENSORS_H

#include <stdint.h>

void sensors_init(void);

/* Contagem acumulada x4 desde que a placa foi ligada. Leitura atomica. */
uint32_t encoder_snapshot(void);

/* Contadores de diagnostico de 16 bits; voltam a zero apos 65535 eventos. */
typedef struct {
    uint16_t edges_a;
    uint16_t edges_b;
    uint16_t invalid_transitions;
    uint8_t levels_ab;
    uint8_t pullups_ab;
} encoder_diagnostics_t;

encoder_diagnostics_t encoder_diagnostics(void);

/* Media de oito leituras de A0, em unidades ADC (0 a 1023). */
uint16_t current_adc(void);

#endif
