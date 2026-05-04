// This sketch implents a bit-banged ICSP programmer for use with PIC micros.
// Original code developed by https://github.com/Rex--/arduino-icsp
// Modified by KB1RD for new serial protocol and support for other MCUs
// Original code was for the PIC16LF1919x series, but I'm using this with a PIC16F13145.
// AFAIK, the Arduino side of things should work with any PIC MCU in low-voltage mode
// But, the Python side (on the PC) will be different

#include "icsp.h"

/**
 * Example serial codes line by line. Lines MUST be separated with a newline (hex 0A). Not a CR, not a CRLF; Just a newline '\n'
 *
 * Test connection to the programmer: (not to the PIC, just to the Arduino)
 * ```
 * T
 * ```
 * Result
 * ```
 * T
 * ```
 *
 * Enable checksums and test your connection:
 * ```
 * M01
 * T;54
 * ```
 * Result:
 * ```
 * M01
 * T
 * ```
 *
 * Connect to a PIC and read out the device ID, then close connection:
 * ```
 * S
 * P00808006
 * R00FE
 * s
 * ```
 * Result on a PIC16F13145:
 * ```
 * S
 * P00808006
 * R00FE3129
 * s
 * ```
 * 3129 is the word readout at address 0x8006 for a PIC16F13145
 *
 */

// Checksums are added by summing all characters in a line (w/o the \n) and appending this value as ASCII-encoded hex after a semicolon (before the \n)
// Ex, a connection test command is:
// "T\n"
// A connection test command with a checksum is:
// "T;54\n"
// The semicolon is chosen to prevent the checksum from being confused with an argument in an improperly-formatted command with checksums turned off

#define LED_PIN 13
#define SERIAL_BAUD 115200 // It's worth noting this baud rate is much, much faster than the ICSP clocks specified in icsp.h; Rate limit is ICSP
#define SERIAL_TIMEOUT 5000 // 5s timeout

// Arguments are passed as human-readable hexadecimal
// Hence, argument length is specified in nibbles
// It's worth noting that all commands are specified here use letters after F to prevent from being mixed up with hex
// So, they can't be confused with arguments in a garbled text stream adding a bit of error detection
#define CMD_TEST    'T' // Test connection; No args
#define CMD_MODE    'M' // Mode command; 2nibble mode byte; Bit zero enables checksum checking, others are unused; Command does not have checksum
#define CMD_BEGIN   'S' // Start programming; No args
#define CMD_END     's' // Stop programming; No args
#define CMD_NOPL    'N' // Command with no payload; 2nibble Time Delay, 2nibble 8-bit Command Code
#define CMD_WITHPL  'P' // Command with a payload; 2nibble Time Delay, 2nibble 8-bit Command Code, 4nibble Payload
#define CMD_READPL  'R' // Command with no payload; 2nibble Time Delay, 2nibble 8-bit Command Code; Returns an additional 4nibble Payload

#define ERR_UNKNOWN_CMD  "ECMD"  // Unknown command
#define ERR_BAD_CKSM     "ECKSM" // Bad checksum
#define ERR_ARG_COUNT    "EARGS" // Wrong argument count
#define ERR_BAD_DATA     "EBAD"  // Bad/invalid data in arguments
#define ERR_PROG_MODE    "EPROG" // Wrong programming state; Need to start/stop current program

// Mode bits for config data
// Mode must be set with a mode command
// Worth noting that checksums are never added to mode commands. Example to turn on/off checksums
// "M01\n" <- Checksums on
// "T;54\n" <- Command with checksums
// "M00\n" <- Checksums off
// "T\n" <- Command w/o checksums
#define MODE_CHECKSUM 0b1 << 0

// Variables to hold command args and data
const size_t CMD_BYTES_MAX = 16;
static char cmd_data[CMD_BYTES_MAX];

static byte mode = 0x00;
static bool is_programming = false;

char parse_hex_nibble(char b) {
  if (b >= '0' && b <= '9') {
    return b - '0';
  } else if (b >= 'a' && b <= 'f') {
    return (b - 'a') + 0xA;
  } else if (b >= 'A' && b <= 'F') {
    return (b - 'A') + 0xA;
  } else {
    return -1;
  }
}
int parse_hex_int(const char* bytes, int len) {
  int ret = 0;
  char nibble;
  while (len > 0) {
    nibble = parse_hex_nibble(*bytes);
    if (nibble < 0) { return -1; }
    ret <<= 4;
    ret |= nibble & 0xF;
    bytes++;
    len--;
  }
  return ret;
}

// Validate a checksum stored as 8 bits of hex in the last two characters of buf
bool validate_checksum(const char* buf, size_t avail) {
  // Must have at least the checksum bytes
  if (avail < 3) {
    return false;
  }
  avail -= 2;
  // Parse the checksum bytes into a single char
  int checksum = parse_hex_int(buf + avail, 2);
  if (checksum < 0) {
    return false;
  }
  avail -= 1;
  if (buf[avail] != ';') {
    return false;
  }
  // Compute the checksum of the rest of the buffer
  char checksum_computed = 0;
  for (int i = 0; i < avail; i++) {
    checksum_computed += buf[i];
  }
  return ((char)checksum) == checksum_computed;
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  Serial.setTimeout(SERIAL_TIMEOUT); // 5sec timeout

  while (!Serial) {}

  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
}

void loop() {
  while (!Serial.available()) {}
  int avail = Serial.readBytesUntil('\n', cmd_data, CMD_BYTES_MAX);
  
  // Do nothing on newline; \n can be used to reset terminal after error
  if (!avail) { return; }
  const char cmd = cmd_data[0];
      
  if (cmd == CMD_MODE) {
    if (avail != 3) {
      Serial.println(ERR_ARG_COUNT);
      return;
    }
    int mode_tmp = parse_hex_int(cmd_data + 1, 2);
    if (mode_tmp < 0) {
      Serial.println(ERR_BAD_DATA);
      return;
    }
    mode = (char)mode_tmp;
    // Echo
    Serial.write((const uint8_t*)cmd_data, 3);
    Serial.println();
    return;
  }
  
  // Validate checksums if we're checking checksums
  if (mode & MODE_CHECKSUM) {
    if (validate_checksum(cmd_data, avail)) {
      avail -= 3;
    } else {
      Serial.println(ERR_BAD_CKSM);
      return;
    }
  }
  
  int delay_time, proc_cmd, payload;
  switch (cmd) {
    case CMD_TEST: // Test connection
      if (avail != 1) {
        Serial.println(ERR_ARG_COUNT);
        return;
      }
      Serial.println("T");
      return;
      
    case 'S': // Start programming
      if (avail != 1) {
        Serial.println(ERR_ARG_COUNT);
        return;
      }
      if (is_programming) {
        Serial.println(ERR_PROG_MODE);
        return;
      }
      is_programming = true;
      icsp_begin();
      digitalWrite(LED_PIN, HIGH);
      Serial.println("S");
      return;
      
    case 's': // Stop programming
      if (avail != 1) {
        Serial.println(ERR_ARG_COUNT);
        return;
      }
      if (!is_programming) {
        Serial.println(ERR_PROG_MODE);
        return;
      }
      is_programming = false;
      icsp_end();
      digitalWrite(LED_PIN, LOW);
      Serial.println("s");
      return;
      
    case CMD_NOPL: // No-payload command
    case CMD_WITHPL: // Payload command
    case CMD_READPL: // Read payload command
      if (!is_programming) {
        Serial.println(ERR_PROG_MODE);
        return;
      }
      if ((avail != 5 && cmd != CMD_WITHPL) || (avail != 9 && cmd == CMD_WITHPL)) {
        Serial.println(ERR_ARG_COUNT);
        return;
      }
      delay_time = parse_hex_int(cmd_data + 1, 2);
      if (delay_time < 0) {
        Serial.println(ERR_BAD_DATA);
        return;
      }
      proc_cmd = parse_hex_int(cmd_data + 3, 2);
      if (proc_cmd < 0) {
        Serial.println(ERR_BAD_DATA);
        return;
      }
      if (cmd == CMD_WITHPL) { // Read our payload here if we have one
        payload = parse_hex_int(cmd_data + 5, 4);
        if (proc_cmd < 0) {
          Serial.println(ERR_BAD_DATA);
          return;
        }
      }
      
      // Send the command code
      icsp_byte_out((char)proc_cmd);
      if (cmd == CMD_WITHPL) { // Send payload if requested
        icsp_payload_out(payload);
      } else if (cmd == CMD_READPL) { // Read a payload back if requested
        payload = icsp_payload_in();
      }
      delay(delay_time); // Delay by specified number of ms
      
      // Echo command bytes with payload (possibly the newly received payload)
      Serial.write((const uint8_t*)cmd_data, 5);
      if (cmd != CMD_NOPL) {
        for (int i = 3; i >= 0; i--) {
          Serial.print((payload >> (i * 4)) & 0xF, HEX);
        }
      }
      Serial.println();
      return;
    
    default:
      Serial.println(ERR_UNKNOWN_CMD);
      return;
  }
}
