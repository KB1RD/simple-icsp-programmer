device_codes = { # Device IDs we expect to see
    0x3121: '16F13113',
    0x3124: '16F13114',
    0x3127: '16F13115',
    0x3122: '16F13123',
    0x3125: '16F13124',
    0x3128: '16F13125',
    0x3123: '16F13143',
    0x3126: '16F13144',
    0x3129: '16F13145'
}
def device(code): return device_codes[code] if code in device_codes else None

# https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/ProgrammingSpecifications/PIC16F13145-Family-Programming-Specification-DS40002500.pdf
T_dly = 0 # Basically zero; Our programmer is kindof slow
T_erab = 20
T_erar = 9
T_pint = 20 # That's the maximum; Currently don't have code to switch to the minimum

class Programmer:
    devname = None
    def __init__(self, connection, allow_unsupported=False):
        self.con = connection
        self.allow_unsupported = allow_unsupported
    
    def loadpc(self, pc): self.con.cmd_withpl(0x80, pc, timedelay=T_dly)
    def bulkerase(self, eeprom=False, flash=False, uid=False, config=False):
        self.con.cmd_withpl(0x18, 0 | (eeprom and 0b0001) | (flash and 0b0010) | (uid and 0b0100) | (config and 0b1000), timedelay=T_erab)
    def rowerase(self, pc=None):
        if not pc is None: self.loadpc(pc)
        self.con.cmd_nopl(0xF0, timedelay=T_erar)
    def loadnvm(self, data, pc=None, increment=True):
        if not pc is None: self.loadpc(pc)
        self.con.cmd_withpl(0x02 if increment else 0x00, data, timedelay=T_dly)
    def readnvm(self, pc=None, increment=True):
        if not pc is None: self.loadpc(pc)
        return self.con.cmd_readpl(0xFE if increment else 0xFC, timedelay=T_dly)
    def incrementpc(self): self.con.cmd_nopl(0xF8, timedelay=T_dly)
    def program_internal(self, pc=None):
        if not pc is None: self.loadpc(pc)
        self.con.cmd_nopl(0xE0, timedelay=T_pint)
    # Externally timed programming not supported; We can't do it with the current serial speed
    
    def begin(self):
        self.con.cmd_start()
        devid = self.readnvm(pc=0x8006, increment=False)
        # My breadboard might be in rough shape
        if self.readnvm() != devid:
            self.con.cmd_stop()
            raise RuntimeError('Device ID is changing; Programmer connection is likely intermittent')
        self.devname = device(devid)
        if self.devname is None and not self.allow_unsupported:
            self.con.cmd_stop()
            raise ValueError(f'Got unsupported device ID {devid}')
    def end(self): self.con.cmd_stop()
    
    def __enter__(self):
        self.begin()
        return self
    def __exit__(self, exc_type, exc_val, exc_tb): self.end()

PROTOCOL = {
    'match': set(['16F131xx', '16F1311x', '16F1312x', '16F1314x', *device_codes.values()]), # Programmer names to accept
    'programmer': Programmer, # The programmer class above... Expects to create with one argument: The ICSP connection
    'uid_words': range(0x8000, 0x8004), # User ID "special" programming words
    'config_words': range(0x8007, 0x800C), # Config "special" programming words
    'config_uid_erase': set([0x8000]) # Rows to erase manually before writing UID/config data
}
