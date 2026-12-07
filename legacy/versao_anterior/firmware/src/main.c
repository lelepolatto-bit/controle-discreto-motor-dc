#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <stdio.h>
#include "config.h"
#include "timebase.h"
#include "uart.h"
#include "motor.h"
#include "sensors.h"
#include "command.h"

static char output[384];
static uint32_t dropped;

static void emit(int length)
{
    if (length < 0 || length >= (int)sizeof(output) || !uart_send(output)) ++dropped;
}
static void execute(const char *line)
{
    command_t cmd = {0};
    uint8_t ok = command_parse(line, &cmd);
    const char *code = "invalid";
    if (ok) {
        switch (cmd.type) {
        case CMD_ARM: motor_arm(); code = "armed"; break;
        case CMD_STOP: motor_stop(FAULT_NONE); code = "stopped"; break;
        case CMD_PING: motor_keepalive(); code = "pong"; break;
        case CMD_SET:
            ok = motor_set(cmd.percent);
            code = ok ? "set" : "disarmed";
            break;
        }
    }
    emit(snprintf_P(output, sizeof(output),
        PSTR("{\"type\":\"ack\",\"id\":%u,\"ok\":%u,\"code\":\"%s\"}\n"),
        cmd.id, ok, code));
}
int main(void)
{
    uint32_t last_sample = 0, last_hello = (uint32_t)-1000;
    uint32_t total_edges_a = 0, total_edges_b = 0;
    uint32_t sequence = 0, previous_count = 0, late = 0;
    char line[40];
    uint8_t line_len = 0, discard_line = 0;

    cli();
    motor_init();
    sensors_init();
    uart_init();
    timebase_init();
    sei();

    for (;;) {
        uint32_t now = timebase_ms();
        if (uart_take_error()) {
            motor_stop(FAULT_SERIAL);
            line_len = 0;
            discard_line = 1;
        }
        char value;
        /* Limite de trabalho por iteracao para nao monopolizar a aquisicao. */
        for (uint8_t budget = 0; budget < 64 && uart_read(&value); ++budget) {
            if (value == '\n') {
                if (!discard_line && line_len) { line[line_len] = '\0'; execute(line); }
                line_len = discard_line = 0;
            } else if (value != '\r' && !discard_line) {
                if (value < 32 || value > 126 || line_len >= sizeof(line) - 1) {
                    motor_stop(FAULT_SERIAL);
                    discard_line = 1;
                } else line[line_len++] = value;
            }
        }

        now = timebase_ms();
        uint32_t dt = now - last_sample;
        if (dt >= SAMPLE_PERIOD_MS) {
            last_sample = now;
            if (dt > SAMPLE_PERIOD_MS) ++late;
            uint32_t count, errors;
            uint16_t edges_a, edges_b;
            encoder_snapshot(&count, &errors, &edges_a, &edges_b);
            total_edges_a += edges_a;
            total_edges_b += edges_b;
            int32_t delta = (int32_t)(count - previous_count);
            previous_count = count;
            control_t s = motor_snapshot();
            adc_window_t adc = adc_snapshot();
            /* Campos curtos limitam o uso da UART a 50 amostras/s. */
            emit(snprintf_P(output, sizeof(output),
                PSTR("{\"type\":\"data\",\"seq\":%lu,\"t\":%lu,\"dt\":%lu,\"enc\":%ld,\"de\":%ld,"
                     "\"adc\":%u,\"lo\":%u,\"hi\":%u,\"n\":%u,\"pwm\":%u,\"ref\":%u,"
                     "\"on\":%u,\"fault\":%u,\"ee\":%lu,\"drop\":%lu,\"late\":%lu}\n"),
                (unsigned long)sequence++, (unsigned long)now, (unsigned long)dt,
                (long)(int32_t)count, (long)delta,
                adc.n ? (unsigned int)((adc.sum + adc.n / 2) / adc.n) : 0U,
                adc.n ? adc.min : 0U, adc.max, adc.n, s.pwm, s.percent,
                s.enabled, s.fault, (unsigned long)errors,
                (unsigned long)dropped, (unsigned long)late));
        }
        if ((uint32_t)(now - last_hello) >= 1000) {
            last_hello = now;
            uint8_t pins = encoder_pins();
            emit(snprintf_P(output, sizeof(output),
                PSTR("{\"type\":\"hello\",\"device\":\"motor_controle\",\"protocol\":2,"
                     "\"pwm_max\":%u,\"ramp_ms\":%u,\"sample_ms\":%lu,\"enc_a\":%u,\"enc_b\":%u,"
                     "\"edges_a\":%lu,\"edges_b\":%lu,\"encoder_cpr\":1440}\n"),
                PWM_MAX, RAMP_MS, SAMPLE_PERIOD_MS, pins & 1U, (pins >> 1) & 1U,
                (unsigned long)total_edges_a, (unsigned long)total_edges_b));
        }
    }
}
