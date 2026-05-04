import sys
import math
from intelhex import IntelHex # IntelHex16bit doesn't properly support slices
from icspcon import ICSPCon
import protocols

def usage():
    print('Usage: program.py <device> <hexfile>')
    sys.exit(-1)

def remap_segment(segment):
    """ Returns the row range of a segment. Rounds up and down to capture the whole data """
    (bottom, top) = segment
    # Ensure we have 16 bits everywhere
    if bottom & 0x1 or top & 0x1:
        raise ValueError('Segments misaligned from words; Invalid program')
    (bottom, top) = (bottom >> 1, top >> 1)
    return (math.floor(bottom/32), math.ceil(top/32))

def print_hex_rows(ih):
    """ Prints a hex dump of the IntelHex object provided row-wise """
    row_segments = [remap_segment(s) for s in ih.segments()]
    last_segment = None
    for (bottom, top) in row_segments:
        for segment in range(bottom, top):
            if not last_segment is None and segment > last_segment+1: print('...')
            
            print(f'{segment*32:04X}  ', end='')
            for word in range(segment*32, (segment+1)*32):
                print(f'{ih[word*2+1]:02X}{ih[word*2]:02X} ', end='')
            print()
            
            last_segment = segment

def intelhex_assignment_format(ih):
    addresses = set([a >> 1 for a in ih.addresses()])
    return ", ".join([f'{a:4X}={ih[a*2+1]:2X}{ih[a*2]:2X}' for a in sorted(addresses)])

def intelhex_contains(ih, addr):
    """ Workaround for IntelHex not having any mechanism to test if an address is included in the PyPi release... """
    if addr < 0: raise TypeError('Address should be >= 0.')
    return addr in ih._buf
def intelhex_slice(ih, mn, mx):
    """ IntelHex slices don't work either. I should fork this library and fix this shit ngl """
    return [ih[i] for i in range(mn, mx)]

# ---------- Argument Parsing ---------- #
if not len(sys.argv) in [3]: usage()

protocol = protocols.lookup(sys.argv[1])
ih = IntelHex()
ih.loadhex(sys.argv[2])

if protocol is None:
    print(f'Unknown protocol {sys.argv[1]}. Available protocols:')
    print(', '.join(protocols.list()))
    sys.exit(-1)

programmer = protocol['programmer']

# ---------- Memory Formatting ---------- #
# Split out config words (need special treatment)
ih_config = IntelHex()
for word in protocol['config_words']:
    if not intelhex_contains(ih, word*2) or not intelhex_contains(ih, word*2 + 1):
        print(f'Error: Missing configuration word at 0x{word:4X}')
        sys.exit(-1)
    ih_config[word*2:(word+1)*2] = intelhex_slice(ih, word*2, (word+1)*2)
    del ih[word*2:(word+1)*2]

# Split out user ID words (need special treatment)
ih_uid = IntelHex()
ih[0x10000] = 0x34
ih[0x10001] = 0x12
for word in protocol['uid_words']:
    if not intelhex_contains(ih, word*2) or not intelhex_contains(ih, word*2 + 1):
        print(f'Warning: Missing user ID word at 0x{word:4X}')
        ih_uid[word*2:(word+1)*2] = [0xff, 0x3f]
        continue
    ih_uid[word*2:(word+1)*2] = intelhex_slice(ih, word*2, (word+1)*2)
    del ih[word*2:(word+1)*2]

# Find all the rows we're using
row_segments = [remap_segment(s) for s in ih.segments()]
blank_prog = IntelHex()
for (bottom, top) in row_segments:
    blank_prog[bottom*32*2:top*32*2] = [0xff, 0x3f] * 32 * (top-bottom)
ih.merge(blank_prog, overlap='ignore')

print('Addresses to be written:')
print_hex_rows(ih)

row_segments = [remap_segment(s) for s in ih.segments()]
rows = [r for s in row_segments for r in range(*s)]
rows_hex = [f'0x{r*32:04X}' for r in rows]
print()
print(f'Will write rows {", ".join(rows_hex)}')
print(f'User ID words: {intelhex_assignment_format(ih_uid)}')
print(f'Config words: {intelhex_assignment_format(ih_config)}')
print()
print()

# ---------- Programming ---------- #
with ICSPCon('/dev/ttyUSB0') as con:
    with programmer(con) as prog:
        print(f'Connected to a PIC{prog.devname}')
        print('Erasing memory... ', end='', flush=True)
        prog.bulkerase(eeprom=True, flash=True, uid=True, config=True)
        print('done')
        
        for row in rows:
            print(f'Row {row} (addr 0x{row*32:04X}):')
            print('    Erasing... ', end='', flush=True)
            prog.rowerase(pc=row*32)
            print('done')
            
            print('    Loading NVM... ', end='', flush=True)
            for addr in range(row*32, (row+1)*32):
                prog.loadnvm(ih[addr*2] + (ih[addr*2 + 1] << 8), increment=True)
            print('done')
            
            print('    Programming... ', end='', flush=True)
            prog.program_internal(pc=row*32)
            print('done')
            
            print('    Verifying... ', end='', flush=True)
            prog.loadpc(row*32)
            for addr in range(row*32, (row+1)*32):
                expected = ih[addr*2] + (ih[addr*2 + 1] << 8)
                actual = prog.readnvm(increment=True)
                assert(expected == actual)
            print('done')
        
        print()
        print('Erasing UID/config row... ', end='', flush=True)
        for addr in protocol['config_uid_erase']:
            prog.rowerase(pc=addr)
        print('done')
        print()
        
        print('User ID:')
        print('    Loading NVM... ', end='', flush=True)
        prog.loadpc(protocol['uid_words'].start)
        for addr in protocol['uid_words']:
            prog.loadnvm(ih_uid[addr*2] + (ih_uid[addr*2 + 1] << 8), increment=True)
        print('done')
        
        print('    Programming... ', end='', flush=True)
        prog.program_internal(pc=protocol['uid_words'].start)
        print('done')
        
        print('    Verifying... ', end='', flush=True)
        prog.loadpc(protocol['uid_words'].start)
        for addr in protocol['uid_words']:
            expected = ih_uid[addr*2] + (ih_uid[addr*2 + 1] << 8)
            actual = prog.readnvm(increment=True)
            assert(expected == actual)
        print('done')
        print()
        
        print('Configuration:')
        for addr in protocol['config_words']:
            value = ih_config[addr*2] + (ih_config[addr*2 + 1] << 8)
            print(f'    Config {addr:4X}={value:4X}')
            
            print('        Loading NVM... ', end='', flush=True)
            prog.loadnvm(value, pc=addr, increment=False)
            print('done')
            
            print('        Programming... ', end='', flush=True)
            prog.program_internal()
            print('done')
            
            print('        Verifying... ', end='', flush=True)
            assert(value == prog.readnvm(pc=addr, increment=True))
            print('done')

