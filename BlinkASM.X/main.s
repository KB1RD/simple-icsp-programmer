; Add this line in the project properties box "pic-as Global Options -> Additional options": 
;
;   -Wa,-a -Wl,-DCODE=2,-pResetVec=0h,-pISR_Vec=4h
;
    PROCESSOR 16F13145
    PAGEWIDTH 132
    RADIX dec

#include <xc.inc>
    
    ; Config generated with the MCC, then translated to assembly
    ; For some reason, they haven't ported MCC to assembly
    ; But, ngl, I like cleaning up the slop it generates; This code is much more efficient
    ; CONFIG1
    CONFIG FEXTOSC = ECH	    ; External Oscillator mode selection bits->EC (external clock) above 16 MHz
    CONFIG RSTOSC = HFINTOSC_32MHz  ; Power-up default value for COSC bits->HFINTOSC (32 MHz)
    CONFIG CLKOUTEN = OFF	    ; Clock Out Enable bit->CLKOUT function is disabled; i/o or oscillator function on OSC2
    CONFIG CSWEN = ON		    ; Clock Switch Enable bit->Writing to NOSC and NDIV is allowed
    CONFIG VDDAR = HI		    ; VDD Range Analog Calibration Selection bit->Internal analog systems are calibrated for operation between VDD = 2.3 - 5.5V
    CONFIG FCMEN = ON		    ; Fail-Safe Clock Monitor Enable bit->Fail-Safe Clock Monitor enabled

    ; CONFIG2
    CONFIG MCLRE = EXTMCLR	    ; Master Clear Enable bit->If LVP = 0, MCLR pin is MCLR; If LVP = 1, RA3 pin function is MCLR
    CONFIG PWRTS = PWRT_OFF	    ; Power-up Timer Selection bits->PWRT is disabled
    CONFIG DACAUTOEN = OFF	    ; DAC Buffer Automatic Range Select Enable bit->DAC Buffer reference range is determined by the REFRNG bit
    CONFIG LPBOREN = OFF	    ; Low-Power BOR enable bit->ULPBOR disabled
    CONFIG BOREN = ON		    ; Brown-out reset enable bits->Brown-out Reset enabled, SBOREN bit is ignored
    CONFIG BORV = LO		    ; Brown-out Reset Voltage Selection->Brown-out Reset Voltage (VBOR) set to 1.9V
    CONFIG PPS1WAY = ON		    ; Peripheral Pin Select one-way control->The PPSLOCKED bit can be cleared and set only once after an unlocking sequence is executed; once PPSLOCKED is set, all future changes to PPS registers are prevented
    CONFIG STVREN = ON		    ; Stack Overflow/Underflow Reset Enable bit->Stack Overflow or Underflow will cause a reset

    ; CONFIG3
    CONFIG WDTCPS = WDTCPS_31	    ; WDT Period Select bits->Divider ratio 1:65536; software control of WDTPS
    CONFIG WDTE = OFF		    ; WDT operating mode->WDT Disabled, SEN is ignored
    CONFIG WDTCWS = WDTCWS_7	    ; WDT Window Select bits->window always open (100%); software control; keyed access not required
    CONFIG WDTCCS = SC		    ; WDT input clock selector->Software Control

    ; CONFIG4
    CONFIG BBSIZE = BB512	    ; Boot Block Size Selection bits->512 words boot block size
    CONFIG BBEN = OFF		    ; Boot Block Enable bit->Boot Block disabled
    CONFIG SAFEN = OFF		    ; Storage Area Flash (SAF) Enable bit->SAF disabled
    CONFIG WRTAPP = OFF		    ; Application Block Write Protection bit->Application Block is NOT write-protected
    CONFIG WRTB = OFF		    ; Boot Block Write Protection bit->Boot Block is NOT write-protected
    CONFIG WRTC = OFF		    ; Configuration Register Write Protection bit->Configuration Register is NOT write-protected
    CONFIG WRTSAF = OFF		    ; Storage Area Flash (SAF) Write Protection bit->SAF is NOT write-protected
    CONFIG LVP = ON		    ; Low Voltage Programming Enable bit->Low Voltage programming enabled. MCLR/Vpp pin function is MCLR. MCLRE Configuration bit is ignored

    ; CONFIG5
    CONFIG CP = OFF		    ; UserNVM Program memory code protection bit->Program Flash Memory code protection is disabled

    PSECT ResetVec,class=CODE,delta=2
    global ResetVector
ResetVector:
    goto Start
    
    PSECT ISR_Vec,class=CODE,delta=2
    global ISR
ISR:
    retfie

    PSECT code
Start:
    clrf INTCON		; Disable interrupts
    banksel PIE0	; Clear interrupt sources
    clrf PIE0
    clrf PIE1
    clrf PIE2
    clrf PIE3
    clrf PIE4
    clrf PIE5
    clrf PIE6
    clrf PIE7
    
    banksel OSCCON1	; Setup 32 MHz operation
    movlw 0x64		; (NOSC=HFINTOSC,NDIV=16)
    movwf OSCCON1
    
    banksel LATC	; Set up I/O on port C
    clrf LATC
    banksel ANSELC
    clrf ANSELC
    banksel WPUC
    movlw 0b00001000	; Weak pull up on RC3
    movwf WPUC
    banksel PORTC
    movlw 0b11111011	; RC2 as output
    movwf TRISC
    
Loop:
    movlw 0b00000100
    xorwf PORTC
    call Delay65536
    goto Loop
    
Delay128:
    movlw 0xFF
    movwf 0x20
Delay128_Loop:
    decfsz 0x20, 1
    goto Delay128_Loop
    return
Delay65536:
    movlw 0xFF
    movwf 0x21
Delay65536_Loop:
    call Delay128
    decfsz 0x21, 1
    goto Delay65536_Loop
    return
