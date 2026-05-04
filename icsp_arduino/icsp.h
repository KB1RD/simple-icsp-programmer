#pragma once

// Pin configuration for ICSP
#define ICSP_PIN_DAT 12
#define ICSP_PIN_CLK 11
#define ICSP_PIN_MCLR 10

// Delay configuration for ICSP
#define ICSP_DELAY_CLK 1
#define ICSP_DELAY_DLY 3

void icsp_pins_out(void);
void icsp_pins_in(void);
void icsp_pins_low(void);

void icsp_begin(void);
void icsp_end(void);

// Clocks out a byte MSb first
void icsp_byte_out(char data);
// Clock out a 16-bit payload MSb first, with 7 start/1 stop bits (0's)
void icsp_payload_out(int data);
// Clocks in 24 bits, returns the a 16-bit payload
int icsp_payload_in(void);
