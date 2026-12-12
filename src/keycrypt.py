import json
import os
import aesio
import hashlib
from binascii import hexlify, unhexlify


ITERATIONS = 3000
PIN_KEYS = ("up", "down", "left", "right", "a", "b")
STORE_FIELDS = ("PIN_LENGTH", "ITERATIONS", "SALT", "IV", "TAG", "DATA")


def _sha256(data):
    h = hashlib.new("sha256")
    h.update(data)
    return h.digest()


def _hmac_pads(key):
    if len(key) > 64:
        key = _sha256(key)
    key = key + b"\x00" * (64 - len(key))
    return bytes(b ^ 0x36 for b in key), bytes(b ^ 0x5C for b in key)


def _hmac(pads, msg):
    ipad, opad = pads
    return _sha256(opad + _sha256(ipad + msg))


def _pbkdf2(password, salt, iterations):
    pads = _hmac_pads(password)
    u = _hmac(pads, salt + b"\x00\x00\x00\x01")
    acc = int.from_bytes(u, "big")
    for _ in range(iterations - 1):
        u = _hmac(pads, u)
        acc ^= int.from_bytes(u, "big")
    return acc.to_bytes(32, "big")


def _keys(pin, salt, iterations):
    master = _pbkdf2(",".join(pin).encode(), salt, iterations)
    return _sha256(master + b"enc"), _sha256(master + b"mac")


def _same(a, b):
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0


def encrypt(pin, entries, iterations=ITERATIONS):
    salt = os.urandom(16)
    iv = os.urandom(16)
    enc_key, mac_key = _keys(pin, salt, iterations)

    plain = json.dumps(entries).encode()
    pad = 16 - len(plain) % 16
    plain = plain + bytes([pad]) * pad
    data = bytearray(len(plain))
    aesio.AES(enc_key, aesio.MODE_CBC, iv).encrypt_into(plain, data)
    tag = _hmac(_hmac_pads(mac_key), iv + data)

    return (
        "# entries.py - encrypted; created from init.json\n"
        "PIN_LENGTH = %d\n"
        "ITERATIONS = %d\n"
        "SALT = %r\n"
        "IV = %r\n"
        "TAG = %r\n"
        "DATA = %r\n"
    ) % (len(pin), iterations, hexlify(salt).decode(), hexlify(iv).decode(),
         hexlify(tag).decode(), hexlify(data).decode())


def decrypt(pin, store):
    salt, iv = unhexlify(store.SALT), unhexlify(store.IV)
    data = unhexlify(store.DATA)
    enc_key, mac_key = _keys(pin, salt, store.ITERATIONS)
    if not _same(_hmac(_hmac_pads(mac_key), iv + data), unhexlify(store.TAG)):
        return None
    plain = bytearray(len(data))
    aesio.AES(enc_key, aesio.MODE_CBC, iv).decrypt_into(data, plain)
    plain = bytes(plain[:-plain[-1]])
    return json.loads(plain)
