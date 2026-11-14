/* Fluxo principal: receber PWM, medir sensores e transmitir uma amostra. */
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <stdio.h>
#include <string.h>

#include "command.h"
#include "config.h"
#include "connection_led.h"
#include "motor.h"
#include "sensors.h"
#include "timebase.h"
#include "uart.h"

#define COMMAND_BUFFER_SIZE 20U
#define TELEMETRY_BUFFER_SIZE 110U
#define MAX_BYTES_PER_LOOP 64U

static char command_buffer[COMMAND_BUFFER_SIZE];
static uint8_t command_length;
static uint8_t discarding_command;
#if RESEARCH_MODE
/* A sobrecorrente fica travada ate reiniciar a placa. */
static uint8_t research_current_trip;
#endif

static void send_firmware_status(void)
{
    char output[80];
#if RESEARCH_MODE
    uint8_t pwm_limit = RESEARCH_MAX_PWM;
    uint8_t current_trip = research_current_trip;
#else
    uint8_t pwm_limit = 255;
    uint8_t current_trip = 0;
#endif
    /* Limites e falha ficam explicitos para o painel. STATUS nao aciona o motor. */
    snprintf_P(output, sizeof(output),
        PSTR("STATUS,1,%u,%u,%u,%d,%d,%lu,%u\n"),
        pwm_limit, RESEARCH_MODE, current_trip, ENCODER_SIGN, MOTOR_DIRECTION,
        (unsigned long)SAMPLE_PERIOD_MS, LINK_TIMEOUT_MS);
    uart_send(output);
}

static void send_encoder_diagnostics(void)
{
    char output[80];
    encoder_diagnostics_t diagnostics = encoder_diagnostics();

    /* Niveis A/B, bordas A/B, transicoes invalidas e pull-ups A/B. */
    snprintf_P(output, sizeof(output),
        PSTR("ENCODER,%u,%u,%u,%u,%u,%u,%u\n"),
        diagnostics.levels_ab & 1U,
        (diagnostics.levels_ab >> 1) & 1U,
        diagnostics.edges_a,
        diagnostics.edges_b,
        diagnostics.invalid_transitions,
        diagnostics.pullups_ab & 1U,
        (diagnostics.pullups_ab >> 1) & 1U);
    uart_send(output);
}

static void execute_command(void)
{
    uint8_t requested_pwm;
    command_buffer[command_length] = '\0';

    if (strcmp(command_buffer, "STATUS") == 0) {
        send_firmware_status();
        return;
    }

    if (strcmp(command_buffer, "DIAG") == 0) {
        /* Diagnostico sempre realizado com a saida do motor desligada. */
        motor_set(0);
        send_encoder_diagnostics();
        return;
    }

    if (strcmp(command_buffer, "PING") == 0) {
        /* Mantem a indicacao de conexao mesmo com o motor parado.
         * Nao renova o timeout de PWM nem altera o acionamento. */
        connection_led_refresh(timebase_ms());
        return;
    }

    if (strcmp(command_buffer, "DISCONNECT") == 0) {
        motor_set(0);
        connection_led_disconnect();
        return;
    }

    if (command_parse(command_buffer, &requested_pwm)) {
#if RESEARCH_MODE
        if (requested_pwm > RESEARCH_MAX_PWM || (requested_pwm > 0 && research_current_trip)) {
            motor_set(0);
            send_firmware_status();
            return;
        }
#endif
        motor_set(requested_pwm);
        connection_led_refresh(timebase_ms());
    } else {
        /* Um comando invalido interrompe o acionamento. */
        motor_set(0);
        connection_led_disconnect();
    }
}

static void receive_commands(void)
{
    char received_byte;

    if (uart_take_error()) {
        motor_set(0);
        connection_led_disconnect();
        command_length = 0;
        discarding_command = 1;
    }

    /* Limitar a leitura permite atender os sensores mesmo com muito trafego. */
    for (uint8_t bytes_read = 0; bytes_read < MAX_BYTES_PER_LOOP; ++bytes_read) {
        if (!uart_read(&received_byte)) {
            break;
        }

        if (received_byte == '\n') {
            if (!discarding_command && command_length > 0) {
                execute_command();
            }
            command_length = 0;
            discarding_command = 0;
            continue;
        }

        if (received_byte == '\r' || discarding_command) {
            continue;
        }

        uint8_t invalid_character = received_byte < 32 || received_byte > 126;
        uint8_t buffer_full = command_length >= COMMAND_BUFFER_SIZE - 1;
        if (invalid_character || buffer_full) {
            motor_set(0);
            connection_led_disconnect();
            /* Ignorar o restante desta linha; a proxima comeca normalmente. */
            discarding_command = 1;
            continue;
        }

        command_buffer[command_length] = received_byte;
        ++command_length;
    }
}

static void send_measurements(uint32_t now_ms, uint32_t elapsed_ms, uint32_t encoder_count, int32_t encoder_delta)
{
    char telemetry_buffer[TELEMETRY_BUFFER_SIZE];
    uint16_t adc_reading = current_adc();
#if RESEARCH_MODE
    if (!research_current_trip && (adc_reading < RESEARCH_ADC_MIN || adc_reading > RESEARCH_ADC_MAX)) {
        research_current_trip = 1;
        motor_set(0);
        send_firmware_status();
    }
#endif

    /* Ordem: identificacao, versao, tempo, intervalo, encoder, delta, ADC, PWM, CPR.
     * PSTR guarda o formato na Flash. No Nano, a RAM disponivel e de apenas 2 KB.
     * O Python converte os inteiros para graus, RPM e amperes. */
    snprintf_P(telemetry_buffer, sizeof(telemetry_buffer),
        PSTR("MOTOR,1,%lu,%lu,%ld,%ld,%u,%u,%lu\n"),
        (unsigned long)now_ms,
        (unsigned long)elapsed_ms,
        (long)(int32_t)encoder_count,
        (long)encoder_delta,
        adc_reading,
        motor_pwm(),
        (unsigned long)ENCODER_CPR);

    uart_send(telemetry_buffer);
}

int main(void)
{
    uint32_t previous_status_ms = (uint32_t)-1000;
    uint32_t previous_sample_ms = 0;
    uint32_t previous_encoder_count = 0;

    cli(); /* Configurar o hardware antes de permitir interrupcoes. */
    connection_led_init();
    motor_init();
    sensors_init();
    uart_init();
    timebase_init();
    sei();

    for (;;) {
        receive_commands();

        uint32_t now_ms = timebase_ms();
        connection_led_update(now_ms);
        if ((uint32_t)(now_ms - previous_status_ms) >= 1000) {
            send_firmware_status();
            previous_status_ms = now_ms;
        }
        /* Subtracao sem sinal tambem funciona quando o relogio volta a zero. */
        uint32_t elapsed_ms = now_ms - previous_sample_ms;
        if (elapsed_ms < SAMPLE_PERIOD_MS) {
            continue;
        }

        uint32_t encoder_count = encoder_snapshot();
        int32_t encoder_delta = (int32_t)(encoder_count - previous_encoder_count);
        previous_sample_ms = now_ms;
        previous_encoder_count = encoder_count;

        send_measurements(now_ms, elapsed_ms, encoder_count, encoder_delta);
    }
}
