# Simple ICSP Programmer

A simple low-voltage [ICSP]() programmer for PIC MCUs.

Currently supports the PIC16F13xx series, but can relatively easily be ported to other MCUs. **I don't have time to maintain this independently, and it's not very well tested. Expect to do some tinkering to get it to work.** There are two (kindof three) parts to the project:

## Arduino Connector (`icsp_arduino/`)

Unlike other programmer software I found, this implements a "dumb" programmer... The Arduino side "translates" serial into ICSP, but does not implement programming logic. The ICSP bit-banging code is very roughly based on [this software](https://github.com/Rex--/arduino-icsp). I chose it as a base because somebody's already tested it, in theory. I got the basic ICSP commands to work first try (I modified it to read out the device ID; the programming portion itself is for a different chip). It's also much simpler than other programmers I've seen (including my code), so easier to modify.

This part of the programmer should work with every PIC chip with one (kindof major) exception: The top of the [16F13145 programming manual](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/ProgrammingSpecifications/PIC16F13145-Family-Programming-Specification-DS40002500.pdf) says:
> To enter Low-Voltage Programming (LVP) mode, the Most Significant bit (MSb) of the Most Significant nibble must be shifted in first. This differs from entering the key sequence on some other device families.

**This code will only successfully enter programming mode on devices with this note; I need to code a workaround, probably by adding bits to the "mode" command, but I want a chip to test with first.**

The following is from the top of the `.ino` file and describes the serial protocol:
Example serial codes line by line. Lines MUST be separated with a newline (hex 0A). Not a CR, not a CRLF; Just a newline '\n'

Test connection to the programmer: (not to the PIC, just to the Arduino)
```
T
```
Result
```
T
```

Enable checksums and test your connection:
```
M01
T;54
```
Result:
```
M01
T
```

Connect to a PIC and read out the device ID, then close connection:
```
S
P00808006
R00FE
s
```
Result on a PIC16F13145:
```
S
P00808006
R00FE3129
s
```
3129 is the word readout at address 0x8006 for a PIC16F13145

### Electrical Connections
Compatible with pretty much any Arduino-compatible product AFAIK. Just needs power (with a voltage your PIC is compatible with) and 3 I/O pins. I used a knockoff Arduino Mega, but the original code was written for an Uno, so I'm sure it would work with an Uno.

Tested with a PIC16F13145.

```
VDD           <->  5V  <- Switch to the logic level of your MCU; If you have a 3.3V Arduino, use 3.3V!
VSS           <->  GND
RA0/ICSPDAT   <->  12
RA1/ICSPCLK   <->  11
MCLR/VPP/RA3  <->  10
```

For the example code,
```
RC2  <->  330 ohm resistor  <->  LED  <->  VSS
```

## Python Client `client/`

This is the software that talks to the programmer on the Arduino. `icspcon.py` implements the serial protocol, while the ICSP programming protocol is implemented by a device-specific file in `client/protocols/`. So, to add another chip support, copy the file I made for the 16F13145 and modify it accordingly (see the programming manual for your device). For a really simple example that just prints out the device ID, see the bottom of `icspcon.py` -- That manually reads a word from the device ID area of my 16F13145.

For some reason, I'm having trouble getting the Python code to connect to the Arduino on startup -- It doesn't seem to respond immediately. What's worked is to open the Arduino IDE and open the serial monitor once. Sometimes I issue a "T" command to test my connection (115200 baud, and line endings set to newline). With serial montior now closed, execute my ICSP command (program, memdump, or one of my other test scripts) and Ctrl+C to quit it a few times. After several tries, the connection usually works. Once this is done the connection will continue to work until I re-plug the Arduino or reset it. So my guess it it's something weird with the Arduino software, but maybe I messed something up.

### `memdump.py`
Dumps the memory from your device. It's a good example if you want to see how the APIs are supposed to work. That's about it:
```
Usage: memdump.py <device> <address> [length]

Address and length in hexadecimal
```

Example Usage:
```
$ python3 client/memdump.py 16f131xx 0000 0020
Connected to a PIC16F13145

2805
3fff
3fff
3fff
0009
018b
0141
0196
0197
0198
0199
019a
019b
019c
019d
0145
3064
008d
0140
019a
017d
01a0
017d
3008
00a1
0140
30fb
0094
3004
068e
2025
281c
```

### `program.py`
Programs your PIC with a hex file.
```
Usage: program.py <device> <hexfile>
```
Here's an example of using it with the example blink code (also included):

```
$ python3 client/program.py pic16f13145 BlinkASM.X/dist/default/production/BlinkASM.X.production.hex 
Warning: Missing user ID word at 0x8001
Warning: Missing user ID word at 0x8002
Warning: Missing user ID word at 0x8003
Addresses to be written:
0000  2805 3FFF 3FFF 3FFF 0009 018B 0141 0196 0197 0198 0199 019A 019B 019C 019D 0145 3064 008D 0140 019A 017D 01A0 017D 3008 00A1 0140 30FB 0094 3004 068E 2025 281C 
0020  30FF 00A0 0BA0 2822 0008 30FF 00A1 2020 0BA1 2827 0008 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 3FFF 

Will write rows 0x0000, 0x0020
User ID words: 8000=1234, 8001=3FFF, 8002=3FFF, 8003=3FFF
Config words: 8007=3F8F, 8008=3FFF, 8009=3F9F, 800A=3FFF, 800B=3FFF


Connected to a PIC16F13145
Erasing memory... done
Row 0 (addr 0x0000):
    Erasing... done
    Loading NVM... done
    Programming... done
    Verifying... done
Row 1 (addr 0x0020):
    Erasing... done
    Loading NVM... done
    Programming... done
    Verifying... done

Erasing UID/config row... done

User ID:
    Loading NVM... done
    Programming... done
    Verifying... done

Configuration:
    Config 8007=3F8F
        Loading NVM... done
        Programming... done
        Verifying... done
    Config 8008=3FFF
        Loading NVM... done
        Programming... done
        Verifying... done
    Config 8009=3F9F
        Loading NVM... done
        Programming... done
        Verifying... done
    Config 800A=3FFF
        Loading NVM... done
        Programming... done
        Verifying... done
    Config 800B=3FFF
        Loading NVM... done
        Programming... done
        Verifying... done
```

## LED Blink Assembly MPLAB Example `BlinkASM.X`
An example written in Microchip's MPLAB that blinks a light on RC2 on a PIC16F13145. Included for illustrative purposes.

Notably, I included the build product files. One of these days I might modify `gputils` to add 16F13145 support, then have a fully OSS toolchain for PIC programming, and wouldn't need 10 gigs of slop to blink a light.

