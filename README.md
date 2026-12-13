# Pico Pass

![pico_pass.gif](https://marianpekar.com/uploads/pico_pass.gif)

A universal hardware credentials manager for the [Raspberry Pi Pico 2](https://www.raspberrypi.com/products/raspberry-pi-pico-2/) with the [Waveshare 0.96-inch LCD module](https://www.waveshare.com/pico-lcd-0.96.htm), built on [CircuitPython 11](https://github.com/adafruit/circuitpython/releases/tag/11.0.0) with [Adafruit libraries](https://github.com/adafruit/Adafruit_CircuitPython_Bundle/releases/tag/20261212).

The device acts as a USB keyboard, so it works anywhere a keyboard does (lock screen, BitLocker, BIOS). It types using the US keyboard layout, so the host must be set to a US layout, otherwise some characters will come out wrong. If you want to change keyboard layout, replace `KeyboardLayoutUS` in `code.py`.

Credentials are never stored on the device in plain text. You provide an `init.json` file; on the first boot this file is processed, an `entries.py` file with your records encrypted using a key derived from your PIN is created, and `init.json` is overwritten and deleted.

The device starts locked, and credentials are decrypted only when the user enters the correct PIN. If a wrong PIN is entered, the device gives the user the finger (`.(~-~).!.`). You can change the kaomojis and messages in `code.py`; look for the `unlock` function. When you enter maintenance mode (plug the device in while holding the A button), `entries.py` is deleted, so you have to provide `init.json` again.

This won't stop a determined attacker. Anyone holding the device can copy the encrypted file off it through the Pico's BOOTSEL mode and try PINs offline. Each extra key multiplies the work by 6. A 13-key PIN takes up to about a week to guess on a typical PC, but under an hour on one high-end GPU. On that GPU, a 16-key PIN takes up to about 9 days and an 18-key PIN up to about a year. Choose a length that gives you enough time to change your passwords if you lose the device.

The device locks itself after five minutes of inactivity; to change this, look for the `AUTO_LOCK_NS` line in `code.py`. To toggle autolock, hold the joystick pressed for 5 seconds (a short press locks the device). The screen turns off after 30 seconds of inactivity; to change this, look for `SCREEN_OFF_NS` in `code.py`.

## Installation

1. Clone this repository:

```sh
git clone git@github.com:marianpekar/pico-pass.git
```

2. Set your PIN and provide one or more entries through an `init.json` file in the `src` directory. The PIN can use the `up`, `down`, `left`, `right`, `a` and `b` keys; `user` is optional.

```sh
vim ./pico-pass/src/init.json
```

Write you JSON based on the following example.

```json
{
    "pin": ["b", "a", "b", "a", "a", "b", "b", "a", "left", "left", "up", "down", "right", "right", "left", "left"],
    "entries": [
        {"name": "sudo", "user": "me", "password": "1234"},
        {"name": "sshkey", "user": "", "password": "heslo"}
    ]
}
```

4. Plug the device in while holding the BOOTSEL button on the Raspberry Pi, mount it as `RP2350` and deploy the CircuitPython `.uf2` file:

```sh
cp ./pico-pass/circuitpython/*.uf2 /run/media/<your username>/RP2350/
```

5. The device reboots on its own and should then mount as `CIRCUITPY`. Deploy the entire content of the `src` directory, including `lib`:

```sh
cp -r ./pico-pass/src/* /run/media/<your username>/CIRCUITPY/
```

6. The device should restart itself, and the following message should appear on the LCD:

```text
init.json found
\(^-^)/
replug device to start
```

6. Replug the device again. From now on, the `CIRCUITPY` drive is hidden unless you start the device in maintenance mode. Enter your PIN (the joystick press clears it) and enjoy typing your credentials with a few button presses: move between entries with the joystick, press A to type the user name and B to type the password followed by Enter.

7. Use `wipe.py` to delete `init.json` from your PC. Normal remove leaves the data recoverable on disk, so `wipe.py` overwrites the file before removing it.

```sh
python pico-pass/wipe.py ./pico-pass/src/init.json
```

## Troubleshooting

If something goes wrong, unplug the device, hold A and plug it in again, mount `CIRCUITPY` and look for hints in the `init_error.txt` file.

## Project Structure

```text
pico-pass/
├── circuitpython/
│   └── adafruit-circuitpython-…-11.0.0.uf2     # CircuitPython firmware
└── src/
    ├── boot.py                     runs at power-up: enables the USB keyboard, hides the drive unless A key is held
    │                               turns init.json into entries.py, wipes entries.py in maintenance mode
    ├── code.py                     main program
    ├── keycrypt.py                 PBKDF2-HMAC-SHA256 key derivation, AES-256-CBC encryption with HMAC-SHA256
    ├── init.json*                  your PIN and entries (you create it; deleted from device after the first boot)
    ├── entries.py*                 encrypted entries (generated on the device)
    └── lib/                        Adafruit libraries
        ├── adafruit_display_text/
        ├── adafruit_hid/
        └── adafruit_st7735r.mpy
```

*) not part of this repository
