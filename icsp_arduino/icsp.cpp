#include "icsp.h"

#include <Arduino.h>

void icsp_pins_out(void) {
  pinMode(ICSP_PIN_DAT, OUTPUT);
  pinMode(ICSP_PIN_CLK, OUTPUT);
  pinMode(ICSP_PIN_MCLR, OUTPUT);
}

void icsp_pins_in(void) {
  pinMode(ICSP_PIN_DAT, INPUT);
  pinMode(ICSP_PIN_CLK, INPUT);
  pinMode(ICSP_PIN_MCLR, INPUT);
}

void icsp_pins_low(void) {
  digitalWrite(ICSP_PIN_DAT, LOW);
  digitalWrite(ICSP_PIN_CLK, LOW);
  digitalWrite(ICSP_PIN_MCLR, LOW);
}

#define CLK_HIGH()  digitalWrite(ICSP_PIN_CLK, HIGH); delay(ICSP_DELAY_CLK)
#define CLK_LOW()   digitalWrite(ICSP_PIN_CLK, LOW); delay(ICSP_DELAY_CLK)
#define CLK_CYCLE() CLK_HIGH(); CLK_LOW()

// Clocks out a byte MSb first
void icsp_byte_out(char data) {
  for (int i=7; i >= 0; i--) {
    // Set DAT to data bit
    digitalWrite(ICSP_PIN_DAT, ((data>>i)&1));
    // Cycle clock
    CLK_CYCLE();
  }
}

// Clock out a 16-bit payload MSb first, with 7 start/1 stop bits (0's)
void icsp_payload_out(int data) {
  // Clock out 1 start + 6 padding bits 
  digitalWrite(ICSP_PIN_DAT, LOW); // Use 0's as padding
  for (int i=0; i < 7; i++) {
    CLK_CYCLE();
  }
  
  // Clock out 16-bit data MSb first
  for (int i=15; i >= 0; i--) {
    // Set DAT to data bit
    digitalWrite(ICSP_PIN_DAT, ((data>>i)&1));
    CLK_CYCLE();
  }
  
  // Clock out stop bit
  digitalWrite(ICSP_PIN_DAT, LOW);
  CLK_CYCLE();
}

// Clocks in 24 bits, returns the a 16-bit payload
int icsp_payload_in(void) {
  // Set DAT pin to input
  pinMode(ICSP_PIN_DAT, INPUT);
  
  int ret = 0;

  // 7 start bits
  for (int i=0; i < 7; i++) {
    CLK_CYCLE();
  }

  // 16-bit payload
  for (int i=15; i >=0; i--) {
    digitalWrite(ICSP_PIN_CLK, HIGH);
    delay(ICSP_DELAY_CLK);
    ret |= digitalRead(ICSP_PIN_DAT) << i;
    digitalWrite(ICSP_PIN_CLK, LOW);
    delay(ICSP_DELAY_CLK);
  }

  // Stop bit
  CLK_CYCLE();
  
  // Sack DAT pin back to output
  pinMode(ICSP_PIN_DAT, OUTPUT);

  return ret;
}

void icsp_begin(void) {
  char startup_seq[] = {'M', 'C', 'H', 'P'};

  // Set pins to outputs in a low state.
  icsp_pins_out();
  icsp_pins_low();

  delay(1);
  for (int i=0; i < 4; i++) { // Start with the most significant byte
    // Shift out the character MSb first
    icsp_byte_out(startup_seq[i]);
  }
}

void icsp_end(void) {
  // Set MCLR high
//  digitalWrite(ICSP_PIN_MCLR, HIGH);

//  delay(1);

  // Tristate pins
  icsp_pins_in();
}
