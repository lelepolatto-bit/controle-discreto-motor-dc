#ifndef MPU6050_H
#define MPU6050_H
#include <stdint.h>
/* ax, ay, az, temperatura, gx, gy, gz; unidades brutas do sensor. */
void mpu6050_init(void);
uint8_t mpu6050_read(int16_t values[7]);
/* Diagnostico com motor parado: endereco, ACK/ID e niveis SDA/SCL. */
void mpu6050_diagnostics(void);
uint8_t mpu6050_identity(void);
#endif
