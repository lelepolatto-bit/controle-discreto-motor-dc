/* TWI em A4/SDA e A5/SCL, 400 kHz. Pull-ups externos para 3,3 V.
 * Esperas limitadas: sensor ausente nao bloqueia comandos ou timeout do motor. */
#include <avr/io.h>
#include <util/twi.h>
#include "timebase.h"
#include "mpu6050.h"
#include "uart.h"
#include <avr/pgmspace.h>
#include <stdio.h>
static uint8_t ready;
static uint8_t identity;
uint8_t mpu6050_identity(void) { return identity; }
static uint8_t address = 0x68;
static uint8_t attempted;
static uint32_t last_attempt;
static uint32_t ready_at;
static uint8_t wait_status(uint8_t expected)
{
    uint32_t start = timebase_ms();
    while (!(TWCR & _BV(TWINT))) {
        if ((uint32_t)(timebase_ms() - start) >= 2) return 0;
    }
    return TW_STATUS == expected;
}
static uint8_t start(uint8_t address, uint8_t repeated)
{
    TWCR = _BV(TWINT) | _BV(TWSTA) | _BV(TWEN);
    if (!wait_status(repeated ? TW_REP_START : TW_START)) return 0;
    TWDR = address;
    TWCR = _BV(TWINT) | _BV(TWEN);
    return wait_status((address & 1) ? TW_MR_SLA_ACK : TW_MT_SLA_ACK);
}
static void stop(void)
{
    TWCR = _BV(TWINT) | _BV(TWSTO) | _BV(TWEN);
    uint32_t begin = timebase_ms();
    while (TWCR & _BV(TWSTO)) {
        if ((uint32_t)(timebase_ms() - begin) >= 2) break;
    }
    TWCR = 0;
    TWCR = _BV(TWEN);
}
static uint8_t send(uint8_t value)
{
    TWDR = value;
    TWCR = _BV(TWINT) | _BV(TWEN);
    return wait_status(TW_MT_DATA_ACK);
}
static uint8_t write_register(uint8_t reg, uint8_t value)
{
    uint8_t ok = start(address << 1, 0) && send(reg) && send(value);
    stop();
    return ok;
}
static uint8_t read_registers(uint8_t reg, uint8_t *data, uint8_t size)
{
    uint8_t ok = start(address << 1, 0) && send(reg) && start((address << 1) | 1, 1);
    for (uint8_t i = 0; ok && i < size; ++i) {
        uint8_t ack = i + 1 < size;
        TWCR = _BV(TWINT) | _BV(TWEN) | (ack ? _BV(TWEA) : 0);
        ok = wait_status(ack ? TW_MR_DATA_ACK : TW_MR_DATA_NACK);
        data[i] = TWDR;
    }
    stop();
    return ok;
}
void mpu6050_init(void)
{
    DDRC &= (uint8_t)~(_BV(PC4) | _BV(PC5));
    PORTC &= (uint8_t)~(_BV(PC4) | _BV(PC5));
    TWSR = 0;
    TWBR = (F_CPU / 400000UL - 16) / 2;
    TWCR = _BV(TWEN);
    ready = 0;
}
uint8_t mpu6050_read(int16_t values[7])
{
    uint8_t data[14];
    if (!ready) {
        uint8_t id;
        uint32_t now = timebase_ms();
        if (attempted && (uint32_t)(now - last_attempt) < 1000) return 0;
        attempted = 1;
        last_attempt = now;
        address = 0x68;
        if (!read_registers(0x75, &id, 1) || (id != 0x68 && id != 0x70)) {
            address = 0x69;
            if (!read_registers(0x75, &id, 1) || (id != 0x68 && id != 0x70)) return 0;
        }
        identity = id;
        /* PLL X, todos eixos ativos; filtro accel ~94 Hz; atualizacao interna 1 kHz; +/-250 dps e +/-8g. */
        if (!(write_register(0x6B, 1) && write_register(0x6C, 0) &&
              write_register(0x1A, 2) && write_register(0x19, 0) &&
              write_register(0x1B, 0) && write_register(0x1C, 0x10))) return 0;
        if (id == 0x70 && !write_register(0x1D, 2)) return 0; /* MPU6500: ~92 Hz */
        ready = 1;
        ready_at = timebase_ms();
        return 0;
    }
    if ((uint32_t)(timebase_ms() - ready_at) < 100) return 0;
    if (!read_registers(0x3B, data, 14)) { ready = 0; return 0; }
    for (uint8_t i = 0; i < 7; ++i)
        values[i] = (int16_t)(((uint16_t)data[2*i] << 8) | data[2*i+1]);
    return 1;
}

void mpu6050_diagnostics(void)
{
    uint8_t saved_address = address;
    uint8_t saved_speed = TWBR;
    char output[70];
    for (uint8_t speed = 0; speed < 2; ++speed) {
        TWBR = speed ? (F_CPU / 100000UL - 16) / 2 : saved_speed;
        for (uint8_t probe = 0x68; probe <= 0x69; ++probe) {
            uint8_t id = 0;
            address = probe;
            uint8_t ok = read_registers(0x75, &id, 1);
            snprintf_P(output, sizeof(output), PSTR("MPUDIAG,%u,%u,%u,%u,%u\n"),
                speed ? 100 : 400, probe, ok, id, (PINC >> PC4) & 3U);
            uart_send(output);
        }
    }
    address = saved_address;
    TWBR = saved_speed;
}
