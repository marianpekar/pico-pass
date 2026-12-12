import gc
import os
import time
import board
import busio
import displayio
import keypad
import terminalio
import usb_hid
from fourwire import FourWire
from adafruit_st7735r import ST7735R
from adafruit_display_text import label
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS

import keycrypt

try:
    import entries as store  # encrypted; written by boot.py from init.json
except ImportError:
    store = None


displayio.release_displays()
spi = busio.SPI(clock=board.GP10, MOSI=board.GP11)
bus = FourWire(spi, command=board.GP8, chip_select=board.GP9, reset=board.GP12, baudrate=24_000_000)
display = ST7735R(bus, width=160, height=80, colstart=26, rowstart=1, rotation=90, invert=True, bgr=True, backlight_pin=board.GP13)

group = displayio.Group()
top = label.Label(terminalio.FONT, text="", color=0x888888, x=4, y=7)
mid = label.Label(terminalio.FONT, text="", color=0xFFFFFF, scale=2, x=4, y=30)
bot = label.Label(terminalio.FONT, text="", color=0x00BFFF, x=4, y=52)
hint = label.Label(terminalio.FONT, text="", color=0x555555, x=4, y=71)
for item in (top, mid, bot, hint):
    group.append(item)
display.root_group = group

BUTTONS = ("up", "down", "left", "right", "enter", "a", "b")
PINS = (board.GP2, board.GP18, board.GP16, board.GP20, board.GP3,
        board.GP15, board.GP17)
keys = keypad.Keys(PINS, value_when_pressed=False, pull=True)

kbd = Keyboard(usb_hid.devices)
layout = KeyboardLayoutUS(kbd)

NS = 1_000_000_000
AUTO_LOCK_NS = 300 * NS
SCREEN_OFF_NS = 30 * NS
TOGGLE_HOLD_NS = 5 * NS

try:
    os.stat("/init.json")
    pending_init = True
except OSError:
    pending_init = False

ready = store is not None and all(hasattr(store, f) for f in keycrypt.STORE_FIELDS)
PIN_LENGTH = store.PIN_LENGTH if ready else 0

ENTRIES = []
locked = True
pin_buf = []
idx = 0
last_activity = time.monotonic_ns()
ignore = set()
screen_on = True
autolock = True
enter_down = None
countdown_shown = None


def show(t="", m="", b="", h=""):
    top.text = t
    mid.text = m[:13]
    bot.text = b[:26]
    hint.text = h[:26]


def draw():
    if pending_init:
        show("init.json found", "\\(^-^)/", "replug device to start")
    elif not ready:
        show("", "no entries" if store is None else "bad store", "add init.json", "")
    elif locked:
        show("LOCKED", "*" * len(pin_buf), "", "enter PIN")
    elif not ENTRIES:
        show(status_line(""), "no entries", "", "")
    else:
        e = ENTRIES[idx]
        show(status_line("%d/%d" % (idx + 1, len(ENTRIES))), e["name"],
             e.get("user", ""), "A:user  B:pass")


def autolock_in():
    left = max(0, AUTO_LOCK_NS - (time.monotonic_ns() - last_activity)) // 1_000_000_000
    return "%d:%02d" % (left // 60, left % 60)


def status_line(left):
    right = f"autolock on ({autolock_in()})" if autolock else "autolock off"
    return left + " " * max(1, 26 - len(left) - len(right)) + right


def drain():
    keys.events.clear()
    keys.reset()
    ignore.clear()
    time.sleep(0.05)
    while True:
        ev = keys.events.get()
        if not ev:
            break
        if ev.pressed:
            ignore.add(BUTTONS[ev.key_number])


def flash(msg, secs=0.6):
    show("", msg)
    time.sleep(secs)
    drain()
    draw()


def unlock(pin):
    global locked, ENTRIES, idx
    show("lemme check", ".(~-~).", "unlocking...")
    decrypted = keycrypt.decrypt(pin, store)
    if decrypted is None:
        show("nope", ".(~-~).!.", "wrong PIN")
        time.sleep(2.0)
        drain()
        return
    show("yay!", "\\(^-^)/", "unlocked")
    time.sleep(1.2)
    drain()
    ENTRIES = decrypted
    idx = min(idx, max(len(ENTRIES) - 1, 0))
    locked = False


def lock():
    global locked, pin_buf, ENTRIES, enter_down, autolock
    locked = True
    autolock = True
    enter_down = None
    pin_buf = []
    ENTRIES = []
    gc.collect()
    draw()
    set_screen(False)


def set_screen(on):
    global screen_on
    screen_on = on
    display.brightness = 1.0 if on else 0.0


draw()

while True:
    now = time.monotonic_ns()
    idle = now - last_activity

    if autolock and not locked and idle > AUTO_LOCK_NS:
        lock()

    if screen_on and idle > SCREEN_OFF_NS:
        set_screen(False)

    if enter_down is not None and now - enter_down >= TOGGLE_HOLD_NS:
        enter_down = None
        ignore.add("enter")
        autolock = not autolock
        last_activity = now
        flash("autolock on" if autolock else "autolock off", 1.0)

    if autolock and not locked and screen_on:
        t = autolock_in()
        if t != countdown_shown:
            countdown_shown = t
            draw()

    ev = keys.events.get()
    if not ev:
        time.sleep(0.01)
        continue

    button = BUTTONS[ev.key_number]
    last_activity = now

    if ev.pressed:
        if not screen_on:
            set_screen(True)
            ignore.add(button)
            continue

        if not ready or pending_init:
            continue

        if locked:
            ignore.add(button)
            if button == "enter":
                pin_buf = []
            elif button in keycrypt.PIN_KEYS:
                pin_buf.append(button)
                if len(pin_buf) == PIN_LENGTH:
                    unlock(pin_buf)
                    pin_buf = []
                    last_activity = time.monotonic_ns()
            draw()
            continue

        if button == "enter":
            enter_down = now
            continue
        if not ENTRIES:
            continue
        if button in ("up", "left"):
            idx = (idx - 1) % len(ENTRIES)
            draw()
        elif button in ("down", "right"):
            idx = (idx + 1) % len(ENTRIES)
            draw()

    else:
        if button in ignore:
            ignore.discard(button)
            continue
        if button == "enter":
            if enter_down is not None:
                enter_down = None
                lock()
            continue
        if locked or not ENTRIES:
            continue
        e = ENTRIES[idx]
        if button == "a":
            layout.write(e.get("user", ""))
            flash("user sent")
        elif button == "b":
            layout.write(e.get("password", ""))
            kbd.send(Keycode.ENTER)
            flash("pass sent")
