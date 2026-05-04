import sys
from icspcon import ICSPCon
import protocols

def usage():
    print('Usage: memdump.py <device> <address> [length]\n\nAddress and length in hexadecimal')
    sys.exit(-1)

if not len(sys.argv) in [3, 4]: usage()

protocol = protocols.lookup(sys.argv[1])
start = int(sys.argv[2], 16)
length = int(sys.argv[3], 16) if len(sys.argv) == 4 else 1

if protocol is None:
    print(f'Unknown protocol {sys.argv[1]}. Available protocols:')
    print(', '.join(protocols.list()))
    sys.exit(-1)

programmer = protocol['programmer']
    

with ICSPCon('/dev/ttyUSB0') as con:
    with programmer(con) as prog:
        print(f'Connected to a PIC{prog.devname}')
        print()
        prog.loadpc(start)
        for i in range(0, length):
            data = prog.readnvm(increment=True)
            print(f'{data:04x}')
