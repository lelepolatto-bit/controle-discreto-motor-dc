#ifndef ENCODER_DECODE_H
#define ENCODER_DECODE_H

#include <stdint.h>
#include "config.h"

/* A ocupa o bit 0; B ocupa o bit 1. Cada combinacao AB vai de 0 a 3.
 * A tabela retorna +1 ou -1 por transicao valida, conforme o sentido.
 * Sem mudanca ou com os dois bits mudando juntos, retorna zero. */
static inline int8_t encoder_step(uint8_t previous_ab, uint8_t current_ab)
{
    /* Colunas: AB atual. Linhas: AB anterior. */
    static const int8_t steps[16] = {
         0, -1,  1,  0,
         1,  0,  0, -1,
        -1,  0,  0,  1,
         0,  1, -1,  0
    };

    return steps[(previous_ab << 2) | current_ab];
}

/* Ajusta somente a convencao de leitura, sem inverter a ponte H. */
static inline int8_t encoder_signed_step(uint8_t previous_ab, uint8_t current_ab)
{
    return ENCODER_SIGN * encoder_step(previous_ab, current_ab);
}

#endif
