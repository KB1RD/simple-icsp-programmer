from .pic16f131xx import PROTOCOL as pic16f131xx

PROTOCOLS = {}

def register(protocol):
    for name in protocol['match']:
        PROTOCOLS[name.lower()] = protocol
        PROTOCOLS['pic'+name.lower()] = protocol

def lookup(name):
    if name.lower() in PROTOCOLS: return PROTOCOLS[name.lower()]
    else: return None

def list(): return filter(lambda v: not v.startswith('pic'), PROTOCOLS.keys())

register(pic16f131xx)
