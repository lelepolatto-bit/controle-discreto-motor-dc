#ifndef CONFIG_H
#define CONFIG_H

/* Configuracao geral do Nano. Pinagem centralizada em pins.h. */
#define SERIAL_BAUD 115200UL
#ifndef SAMPLE_PERIOD_MS
#define SAMPLE_PERIOD_MS 50UL
#endif
#ifndef LINK_TIMEOUT_MS
#define LINK_TIMEOUT_MS 1000U
#endif

/* Limites adicionais usados apenas pelo ambiente nano_pesquisa.
 * ADC 487..539 corresponde aproximadamente a +/-1,27 A perto do zero ADC 513.
 * Sao limites nominais do software, nao protecao eletrica independente. */
#ifndef RESEARCH_MODE
#define RESEARCH_MODE 0
#endif
#ifndef RESEARCH_ORIGINAL_DIRECTION
#define RESEARCH_ORIGINAL_DIRECTION 0
#endif
#define RESEARCH_MAX_PWM 110U
#define RESEARCH_ADC_MIN 487U
#define RESEARCH_ADC_MAX 539U

/* Encoder NPN open collector: habilitar pull-ups internos em A e B.
 * Manter em 1 para a ligacao atual, que depende desses pull-ups. */
#define ENCODER_PULLUPS 1

/* 360 pulsos por canal, contando as quatro transicoes da quadratura. */
#define ENCODER_CPR 1440UL

#endif
