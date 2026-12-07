#ifndef CONNECTION_LED_H
#define CONNECTION_LED_H

#include <stdint.h>

/* LED L aceso enquanto chegam comandos validos do painel. */
void connection_led_init(void);
void connection_led_refresh(uint32_t now_ms);
void connection_led_disconnect(void);
void connection_led_update(uint32_t now_ms);

#endif
