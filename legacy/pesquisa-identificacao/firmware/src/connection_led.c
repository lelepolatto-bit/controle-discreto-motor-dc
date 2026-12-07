#include "config.h"
#include "connection_led.h"
#include "pins.h"

static uint8_t connection_active;
static uint32_t last_command_ms;

void connection_led_init(void)
{
    CONNECTION_LED_PORT &= (uint8_t)~_BV(CONNECTION_LED_BIT);
    CONNECTION_LED_DDR |= _BV(CONNECTION_LED_BIT);
    connection_active = 0;
}

void connection_led_refresh(uint32_t now_ms)
{
    last_command_ms = now_ms;
    connection_active = 1;
    CONNECTION_LED_PORT |= _BV(CONNECTION_LED_BIT);
}

void connection_led_disconnect(void)
{
    connection_active = 0;
    CONNECTION_LED_PORT &= (uint8_t)~_BV(CONNECTION_LED_BIT);
}

void connection_led_update(uint32_t now_ms)
{
    /* O USB pode cair sem enviar DISCONNECT; nesse caso, usar o timeout. */
    if (connection_active && (uint32_t)(now_ms - last_command_ms) >= LINK_TIMEOUT_MS) {
        connection_led_disconnect();
    }
}
