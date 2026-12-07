#ifndef SENSORS_H
#define SENSORS_H
#include <stdint.h>
void sensors_init(void);
typedef struct { uint32_t sum; uint16_t n, min, max; } adc_window_t;
adc_window_t adc_snapshot(void);
void encoder_snapshot(uint32_t *count, uint32_t *errors, uint16_t *a, uint16_t *b);
uint8_t encoder_pins(void);
#endif
