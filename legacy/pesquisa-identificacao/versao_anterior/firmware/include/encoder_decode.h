#ifndef ENCODER_DECODE_H
#define ENCODER_DECODE_H
#include <stdint.h>

/* Bits: A no bit 0 e B no bit 1; transicao simultanea nao conta movimento. */
static inline int8_t encoder_step(uint8_t previous, uint8_t current)
{
    static const int8_t steps[16] = {
        0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0
    };
    return steps[(previous << 2) | current];
}
#endif
