import board
import digitalio
import os
import storage
import usb_cdc
import usb_hid

key_a = digitalio.DigitalInOut(board.GP15)
key_a.switch_to_input(pull=digitalio.Pull.UP)
maintenance = not key_a.value
key_a.deinit()

usb_hid.enable((usb_hid.Device.KEYBOARD,), boot_device=1)

if not maintenance:
    storage.disable_usb_drive()
    usb_cdc.disable()


def exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def wipe(path):
    size = os.stat(path)[6]
    junk = b"\xff" * 512
    with open(path, "r+b") as f:
        while size > 0:
            f.write(junk[:min(size, 512)])
            size -= 512
        f.flush()
    os.sync()
    os.remove(path)
    os.sync()


def check_pin(pin, pin_keys):
    if not isinstance(pin, list):
        raise ValueError("pin must be a list")
    for key in pin:
        if key not in pin_keys:
            raise ValueError("invalid pin key: %r" % key)


def check_entries(entries):
    if not isinstance(entries, list):
        raise ValueError("entries must be a list")
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            raise ValueError("entry %d is not an object" % (i + 1))
        name = e.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("entry %d has no name" % (i + 1))
        for field in ("user", "password"):
            value = e.get(field, "")
            if not isinstance(value, str):
                raise ValueError("entry %d (%s): %s must be a string" % (i + 1, name, field))
            for c in value:
                if not 32 <= ord(c) < 127:
                    raise ValueError("entry %d (%s): %s has a character that can't be typed "
                                     "(printable ASCII only)" % (i + 1, name, field))


def init():
    import json
    import keycrypt

    with open("/init.json") as f:
        cfg = json.load(f)
    pin = cfg["pin"]
    entries = cfg["entries"]
    cfg = None
    check_pin(pin, keycrypt.PIN_KEYS)
    check_entries(entries)

    text = keycrypt.encrypt(pin, entries)

    store = {}
    exec(text, store)
    store = type("Store", (), store)
    if keycrypt.decrypt(pin, store) != entries:
        raise ValueError("decrypt check failed")

    if exists("/entries.py"):
        wipe("/entries.py")
    with open("/entries.py", "w") as f:
        f.write(text)
    os.sync()


if not maintenance and exists("/init.json"):
    storage.remount("/", readonly=False)
    try:
        if exists("/init_error.txt"):
            os.remove("/init_error.txt")
        try:
            init()
        except Exception as e:
            with open("/init_error.txt", "w") as f:
                f.write("init.json failed: %s: %s\n" % (type(e).__name__, e))
            os.sync()
        wipe("/init.json")
    finally:
        storage.remount("/", readonly=True)

if maintenance and exists("/entries.py"):
    try:
        storage.remount("/", readonly=False)
        wipe("/entries.py")
    except Exception:
        storage.disable_usb_drive()
        usb_cdc.disable()
    finally:
        storage.remount("/", readonly=True)
