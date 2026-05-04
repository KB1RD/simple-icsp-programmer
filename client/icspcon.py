import serial
import time
import struct
import functools

class HexNibble:
    def __init__(self, n): self.n = int(n) & 0xF
    def __str__(self): return str(self.n)
    def __repr__(self): return f'HexNibble({repr(self.n)})'
    def __bytes__(self): return f'{self.n:01X}'.encode('ASCII')
class HexUint8:
    def __init__(self, n): self.n = int(n) & 0xFF
    def __str__(self): return str(self.n)
    def __repr__(self): return f'HexUint8({repr(self.n)})'
    def __bytes__(self): return f'{self.n:02X}'.encode('ASCII')
class HexUint16:
    def __init__(self, n): self.n = int(n) & 0xFFFF
    def __str__(self): return str(self.n)
    def __repr__(self): return f'HexUint16({repr(self.n)})'
    def __bytes__(self): return f'{self.n:04X}'.encode('ASCII')

def hexnibble2num(codepoint):
    if codepoint >= (b'0'[0]) and codepoint <= (b'9'[0]): return codepoint - (b'0'[0]) + 0
    elif codepoint >= (b'a'[0]) and codepoint <= (b'f'[0]): return codepoint - (b'a'[0]) + 10
    elif codepoint >= (b'A'[0]) and codepoint <= (b'F'[0]): return codepoint - (b'A'[0]) + 10
    else: raise ValueError(f'Invalid hex codepoint {codepoint}')
def hex2num(data):
    try:
        return functools.reduce(lambda r, v: (r << 4) + hexnibble2num(v), data, 0)
    except ValueError as e:
        raise ValueError(f'Invalid hex data {repr(data)}')

class ICSPCon:
    def __init__(self, port, baudrate=115200, use_checksum=True):
        self.serial = serial.Serial(
            port,
            baudrate=baudrate,
            timeout=5
        )
        self.use_checksum = use_checksum
    def open(self):
        self.reset()
        self.cmd_mode(0x1 if self.use_checksum else 0x0)
    def close(self):
        self.serial.close()
    def reset(self):
        self.serial.write(b'\n')
        self.serial.flush()
        # Sleep for the time needed to transmit the whole max buffer size
        # This is based on the max buffer size in the current version of my code
        time.sleep(32*10.0 / self.serial.baudrate)
        self.serial.read_all()
        self.serial.reset_input_buffer()
    
    def __enter__(self):
        self.open()
        return self
    def __exit__(self, exc_type, exc_val, exc_tb): self.close()
    
    def raw_cmd(self, cmd, *args, override_checksum=None, parse_args = None):
        payload = b''.join([bytes(cmd), *[bytes(arg) for arg in args]])
        add_checksum = self.use_checksum if override_checksum is None else override_checksum
        
        self.serial.write(payload)
        if add_checksum:
            checksum = functools.reduce(lambda a, b: int(a+b) & 0xFF, payload)
            self.serial.write(b';')
            self.serial.write(bytes(HexUint8(checksum)))
        self.serial.write(b'\n')
        self.serial.flush()
        
        res = self.serial.read_until(b'\n')
        if not len(res) or not res[-1] == 0xA:
            raise RuntimeError('Read timed out')
        if res[0] == 0x45: # "E"
            raise RuntimeError(res.decode('ASCII'))
        if len(res) < len(payload) or res[0:len(payload)] != payload:
            raise RuntimeError(f'Bad command echo; Expected {repr(payload)}, got {repr(res)}')
        
        res = res[len(payload):].strip()
        if parse_args is None: return res
        
        if not sum(parse_args) == len(res):
            raise RuntimeError(f'Bad response length; Expected length of {sum(parse_args)} hex nibbles, response was {repr(res)}')
        slices = functools.reduce(lambda r, v: [*r, slice(r[-1].stop,r[-1].stop+v) if len(r) else slice(0,v)], parse_args, [])
        res_sliced = [hex2num(res[s]) for s in slices]
        return res_sliced
    
    def cmd_mode(self, mode): self.raw_cmd(b'M', bytes(HexUint8(mode)), override_checksum=False, parse_args=tuple())
    def cmd_test_connection(self): self.raw_cmd(b'T', parse_args=tuple())
    def cmd_start(self): self.raw_cmd(b'S', parse_args=tuple())
    def cmd_stop(self): self.raw_cmd(b's', parse_args=tuple())
    def cmd_nopl(self, code, timedelay=0):
        self.raw_cmd(b'N', HexUint8(timedelay), HexUint8(code), parse_args=tuple())
    def cmd_withpl(self, code, payload, timedelay=0):
        self.raw_cmd(b'P', HexUint8(timedelay), HexUint8(code), HexUint16(payload), parse_args=tuple())
    def cmd_readpl(self, code, timedelay=0):
        return self.raw_cmd(b'R', HexUint8(timedelay), HexUint8(code), parse_args=(4,))[0]

if __name__ == '__main__':
    con = ICSPCon('/dev/ttyUSB0')
    con.open()
    con.cmd_start()
    con.cmd_withpl(0x80, 0x8006)
    print(con.cmd_readpl(0xFE))
    con.cmd_stop()
    con.close()
