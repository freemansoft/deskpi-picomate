# SPDX-FileCopyrightText: 2026 Joe Freeman
#
# SPDX-License-Identifier: MIT
"""Interleave I2C sensor reads with Unicorn HAT NeoPixel frames on a Raspberry
Pi Pico running u2if firmware, mounted on a DeskPi PicoMate.

Each round draws one Unicorn HAT frame, then reads the PicoMate's I2C1 sensors.
NeoPixel data goes over the USB serial (CDC) port and its command and
completion report over HID; I2C goes over HID only. The test checks that the
two don't disturb each other:

    LSM6DS3TR (0x6A)  WHO_AM_I must read 0x6A; at rest, |acceleration| must be
                      close to 1 g
    MMC5603   (0x30)  product ID must match; the field must be finite and of
                      a plausible size
    SHT30     (0x44)  serial number must match the one read at the start;
                      temperature and humidity must be plausible indoor values
    LTR-381RGB (0x53) part ID must read 0xC2; every raw color channel must fit
                      the 18-bit resolution the driver sets

The SHT30 doesn't show up in u2if's busio.I2C.scan(): the scan writes three
zero bytes to each address, and the SHT3x NACKs bytes that aren't a valid
command. This test talks to it at 0x44 directly.

Wiring: the sensors are on the PicoMate's I2C1 (GP14 SDA, GP15 SCL), which
u2if supports in place. The Unicorn HAT is on GP2 (connector 2) with its own
5V supply, its ground joined to the PicoMate's.

Keep the board still while it runs. It reports any I2C errors and any reading
that fails a check, then turns the LEDs off.

Requires: pip install adafruit-circuitpython-neopixel adafruit-circuitpython-lsm6ds
          adafruit-circuitpython-mmc56x3 adafruit-circuitpython-sht31d
          adafruit-circuitpython-register, and this repo's lib/ltr381rgb.py
          (found automatically in the lib/ folder next to this script)
Blinka uses u2if only when BLINKA_U2IF is set; in PowerShell: $env:BLINKA_U2IF = 1
"""

import argparse
import math
import os
import sys
import time

import adafruit_mmc56x3
import board
import busio
import neopixel
from adafruit_lsm6ds.lsm6ds3trc import LSM6DS3TRC
from adafruit_sht31d import SHT31D

# ltr381rgb isn't on PyPI; this repo keeps it in lib/ next to this script
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
from ltr381rgb import LTR381RGB  # pylint: disable=wrong-import-position

# pylint: disable=no-member  # GPxx pins exist only on the Pico / U2IF board module

PIXEL_PIN = board.GP2
GRID = 8
BRIGHTNESS = 0.15

IMU_ADDRESS = 0x6A
IMU_WHO_AM_I = 0x0F
MAG_ADDRESS = 0x30
MAG_PRODUCT_ID = 0x39
MAG_EXPECTED_ID = adafruit_mmc56x3._MMC5603_CHIP_ID  # pylint: disable=protected-access

GRAVITY = 9.80665
ACCEL_TOLERANCE = 1.5  # m/s^2 either side of 1 g, with the board at rest
FIELD_RANGE = (5.0, 500.0)  # microtesla; the Earth's field is about 25-65
LIGHT_ADDRESS = 0x53
LIGHT_PART_ID = 0x06
LIGHT_EXPECTED_ID = 0xC2
LIGHT_MAX_RAW = (1 << 18) - 1  # the driver sets 18-bit resolution
TEMPERATURE_RANGE = (0.0, 50.0)  # Celsius, indoors
HUMIDITY_RANGE = (5.0, 95.0)  # percent relative humidity


def xy(x, y):
    """Map (x, y) to the Unicorn HAT's zig-zag LED index."""
    if y % 2 == 0:
        return y * GRID + (GRID - 1 - x)
    return y * GRID + x


def wheel(pos):
    """Return an (r, g, b) color for a position 0-255 on a color wheel."""
    pos = int(pos) % 256
    if pos < 85:
        return (255 - pos * 3, pos * 3, 0)
    if pos < 170:
        pos -= 85
        return (0, 255 - pos * 3, pos * 3)
    pos -= 170
    return (pos * 3, 0, 255 - pos * 3)


def draw_frame(pixels, frame):
    """Fill the HAT with one frame of a diagonal rainbow."""
    for y in range(GRID):
        for x in range(GRID):
            pixels[xy(x, y)] = wheel((x + y) * 16 + frame * 12)


def read_register(i2c, address, register):
    """Read one byte from a register, holding the bus lock."""
    while not i2c.try_lock():
        pass
    try:
        result = bytearray(1)
        i2c.writeto_then_readfrom(address, bytes([register]), result)
        return result[0]
    finally:
        i2c.unlock()


def check_round(i2c, imu, mag, sht, sht_serial, light):  # pylint: disable=too-many-arguments,too-many-locals
    """Read every sensor once.

    Returns (problems, |acceleration|, |field|, (temperature, humidity),
    raw green light);
    problems is empty when every check passes.
    """
    problems = []
    who = read_register(i2c, IMU_ADDRESS, IMU_WHO_AM_I)
    if who != IMU_ADDRESS:
        problems.append(f"IMU WHO_AM_I {who:#04x}")
    accel = imu.acceleration
    size = math.sqrt(sum(a * a for a in accel))
    if abs(size - GRAVITY) > ACCEL_TOLERANCE:
        problems.append(f"|accel| {size:.2f} m/s^2")
    imu.gyro  # pylint: disable=pointless-statement  # exercise the read only
    product = read_register(i2c, MAG_ADDRESS, MAG_PRODUCT_ID)
    if product != MAG_EXPECTED_ID:
        problems.append(f"MMC5603 product ID {product:#04x}")
    field = mag.magnetic
    strength = math.sqrt(sum(f * f for f in field))
    if not math.isfinite(strength) or not FIELD_RANGE[0] <= strength <= FIELD_RANGE[1]:
        problems.append(f"|field| {strength:.1f} uT")
    serial = sht.serial_number
    if serial != sht_serial:
        problems.append(f"SHT30 serial {serial:#010x}")
    temperature = sht.temperature
    humidity = sht.relative_humidity
    if not TEMPERATURE_RANGE[0] <= temperature <= TEMPERATURE_RANGE[1]:
        problems.append(f"temperature {temperature:.1f} C")
    if not HUMIDITY_RANGE[0] <= humidity <= HUMIDITY_RANGE[1]:
        problems.append(f"humidity {humidity:.1f} %")
    part = read_register(i2c, LIGHT_ADDRESS, LIGHT_PART_ID)
    if part != LIGHT_EXPECTED_ID:
        problems.append(f"LTR-381RGB part ID {part:#04x}")
    raw = light.raw_data  # (ir, green, red, blue)
    if any(not 0 <= value <= LIGHT_MAX_RAW for value in raw):
        problems.append(f"LTR-381RGB raw {raw}")
    return problems, size, strength, (temperature, humidity), raw[1]


def main():
    """Alternate HAT frames and sensor reads, then report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rounds", type=int, default=200, help="rounds to run")
    rounds = parser.parse_args().rounds

    pixels = neopixel.NeoPixel(
        PIXEL_PIN, GRID * GRID, brightness=BRIGHTNESS, auto_write=False
    )
    i2c1 = busio.I2C(scl=board.GP15, sda=board.GP14)
    imu = LSM6DS3TRC(i2c1)
    mag = adafruit_mmc56x3.MMC5603(i2c1)
    sht = SHT31D(i2c1)
    sht_serial = sht.serial_number
    print(f"SHT30 serial number {sht_serial:#010x}")
    light = LTR381RGB(i2c1)
    light.mode = "ALS"
    light.enable()

    hat_ms = []
    i2c_ms = []
    bad_rounds = []
    errors = []
    accel_sizes = []
    field_sizes = []
    climate = []
    greens = []
    try:
        for frame in range(rounds):
            draw_frame(pixels, frame)
            start = time.perf_counter()
            pixels.show()
            hat_ms.append((time.perf_counter() - start) * 1000)

            start = time.perf_counter()
            try:
                problems, size, strength, reading, green = check_round(
                    i2c1, imu, mag, sht, sht_serial, light
                )
            except (OSError, RuntimeError) as err:
                errors.append((frame, repr(err)))
                continue
            i2c_ms.append((time.perf_counter() - start) * 1000)
            accel_sizes.append(size)
            field_sizes.append(strength)
            climate.append(reading)
            greens.append(green)
            if problems:
                bad_rounds.append((frame, problems))
    except KeyboardInterrupt:
        pass
    finally:
        pixels.fill((0, 0, 0))
        pixels.show()
        pixels.deinit()
        i2c1.deinit()

    done = len(hat_ms)
    print(f"rounds: {done}")
    if hat_ms:
        print(f"Unicorn HAT frame: avg {sum(hat_ms) / len(hat_ms):.1f} ms")
    if i2c_ms:
        print(f"I2C sensor reads:  avg {sum(i2c_ms) / len(i2c_ms):.1f} ms per round")
    if accel_sizes:
        print(
            f"|accel| {min(accel_sizes):.2f} to {max(accel_sizes):.2f} m/s^2; "
            f"|field| {min(field_sizes):.1f} to {max(field_sizes):.1f} uT"
        )
        temps = [t for t, _ in climate]
        hums = [h for _, h in climate]
        print(
            f"temperature {min(temps):.1f} to {max(temps):.1f} C; "
            f"humidity {min(hums):.1f} to {max(hums):.1f} %"
        )
        print(f"raw green light {min(greens)} to {max(greens)}")
    print(f"I2C errors: {len(errors)}")
    for frame, err in errors[:10]:
        print(f"  round {frame}: {err}")
    print(f"rounds failing a check: {len(bad_rounds)}")
    for frame, problems in bad_rounds[:10]:
        print(f"  round {frame}: {', '.join(problems)}")
    print("PASS" if done and not errors and not bad_rounds else "FAIL")
    print("LEDs off")


if __name__ == "__main__":
    main()
