# SPDX-FileCopyrightText: 2025 Joe Freeman joe@freemansoft.com
#
# SPDX-License-Identifier: MIT
#
# SPI SH1106 128x64 monochrome OLED display on SPI1
# Tested with the Inland 1.3" OLED Display Module (monochrome, SH1106, SPI)
# using ROW_OFFSET = 0 and COL_OFFSET = 2
# Works on CircuitPython on the Pico and on a host with Blinka + U2IF firmware
#
# This is an external display. The PicoMate's bundled display is wired to GP16/GP17,
# which the U2IF firmware doesn't support, so it can't be used from Blinka without moving it.
#
# Wiring - SPI1
#   GP10  SCK   (SPI1 clock - this is what selects SPI1 on U2IF)
#   GP11  MOSI  (SPI1 TX)  display SDA / DIN
#   GP12  MISO  (SPI1 RX)  not used by the display
#   GP13  CS    chip select
#   GP01  DC    data / command
#   GP00  RES   reset - can be tied to 3.3V instead, set RESET_PIN = None
#
# Reset
#   Wiring RES to a GPIO (RESET_PIN) is recommended. The program pulses it low at
#   startup, so the display always starts from a clean state.
#   If RES is tied to 3.3V the display never gets a clean reset, and the first run
#   after power up can come up shifted vertically. Two workarounds cover that case:
#   - CS is driven high before SPI starts, so pin setup noise isn't read as data
#   - two NOP commands are sent before the init sequence to flush partial commands
#   Both are harmless when RES is wired, so they stay in either way.
#
# Some boards save a pin by using the MISO pin as DC,
# since a display never sends data back over SPI.
# This example doesn't do that. MISO stays assigned to SPI1 and DC uses its own GPIO (GP01).
#
# The SH1106 is not supported by adafruit_ssd1306. It only does page addressing
# and its 132 column RAM puts a 128 wide panel at column offset 2.
# This file includes a small framebuf based SH1106 driver so it has no extra dependencies.
#
# Requires
# adafruit_bus_device
# adafruit_framebuf
# font5x8.bin  in the current directory or in lib/
#
# Blinka on the host requires BLINKA_U2IF=1 in the environment

"""SH1106 128x64 SPI OLED demo for SPI1 on the DeskPi PicoMate (CircuitPython or Blinka U2IF)"""

import os
import time

import adafruit_framebuf
import board
import busio
import digitalio
from adafruit_bus_device import spi_device

# log the board characteristics
# print(dir(board))

# pylint: disable=no-member  # GPxx pins exist only on the Pico / U2IF board module

WIDTH = 128
HEIGHT = 64

SPI_CLOCK_PIN = board.GP10
SPI_MOSI_PIN = board.GP11
SPI_MISO_PIN = board.GP12
CS_PIN = board.GP13
DC_PIN = board.GP1
RESET_PIN = board.GP0  # set to None if RES is tied to 3.3V instead of a GPIO
# Moves the image up this many pixel rows, wrapping around at 64.
# If the image is shifted down N rows set this to N. If that makes it worse use 64 - N
ROW_OFFSET = 0
# Some 128 wide SH1106 panels need 0 here instead of 2
COL_OFFSET = 2


# pylint: disable=invalid-name,abstract-method
class SH1106_SPI(adafruit_framebuf.FrameBuffer):
    """Minimal SH1106 SPI driver built on adafruit_framebuf"""

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        width,
        height,
        spi,
        dc,
        cs,
        reset=None,
        *,
        baudrate=4000000,
        col_offset=2,
        row_offset=0,
    ):
        self.pages = height // 8
        self.col_offset = col_offset
        self.row_offset = row_offset
        self.buffer = bytearray(self.pages * width)
        super().__init__(self.buffer, width, height, buf_format=adafruit_framebuf.MVLSB)

        self.dc = dc
        self.dc.switch_to_output(value=False)
        self.reset = reset
        self.spi_device = spi_device.SPIDevice(spi, cs, baudrate=baudrate, polarity=0, phase=0)

        if self.reset:
            self.reset.switch_to_output(value=True)
            time.sleep(0.001)
            self.reset.value = False
            time.sleep(0.01)
            self.reset.value = True
            time.sleep(0.01)

        self.init_display()

    def write_cmd(self, *cmds):
        """Send one or more command bytes in a single SPI transaction"""
        self.dc.value = False
        with self.spi_device as spi:
            spi.write(bytes(cmds))

    def write_data(self, buf):
        """Send display RAM data"""
        self.dc.value = True
        with self.spi_device as spi:
            spi.write(buf)

    def init_display(self):
        """SH1106 power up sequence"""
        # NOPs flush any half received command left over from power up noise.
        # RES is tied high on some modules so the chip never gets a clean reset.
        self.write_cmd(0xE3)
        self.write_cmd(0xE3)
        self.write_cmd(
            0xAE,  # display off
            0xD5, 0x80,  # clock divide / oscillator
            0xA8, self.height - 1,  # multiplex ratio
            0xD3, 0x00,  # display offset
            0x40 | (self.row_offset & 0x3F),  # start line - moves the image vertically
            0xAD, 0x8B,  # DC-DC converter on
            0xA1,  # segment remap - flip horizontally
            0xC8,  # COM scan direction - flip vertically
            0xDA, 0x12,  # COM pins hardware config
            0x81, 0x80,  # contrast
            0xD9, 0x22,  # precharge period
            0xDB, 0x35,  # VCOM deselect level
            0xA4,  # display follows RAM
            0xA6,  # normal - not inverted
        )
        self.fill(0)
        self.show()
        self.write_cmd(0xAF)  # display on

    def contrast(self, value):
        """Set contrast 0-255"""
        self.write_cmd(0x81, value & 0xFF)

    def invert(self, invert):
        """Invert all pixels"""
        self.write_cmd(0xA7 if invert else 0xA6)

    def poweroff(self):
        """Turn the display off"""
        self.write_cmd(0xAE)

    def poweron(self):
        """Turn the display on"""
        self.write_cmd(0xAF)

    def show(self):
        """Push the framebuffer to the display one page (8 rows) at a time"""
        col = self.col_offset
        for page in range(self.pages):
            self.write_cmd(0xB0 | page, 0x00 | (col & 0x0F), 0x10 | (col >> 4))
            start = page * self.width
            self.write_data(self.buffer[start : start + self.width])


def find_font(name="font5x8.bin"):
    """framebuf loads the font relative to the current directory.
    Look in the usual places so this runs from the device root, circuit_python/ or the repo root"""
    for path in (name, "lib/" + name, "circuit_python/lib/" + name):
        try:
            os.stat(path)
            return path
        except OSError:
            pass
    raise OSError("Can't find " + name + " - copy it next to this program or into lib/")


FONT = find_font()

# Drive CS high (deselected) before SPI starts. Otherwise CS floats after power up
# and the display can latch clock noise from the SPI pin setup as data,
# which garbles the init commands and shows up as a vertically shifted image.
cs_io = digitalio.DigitalInOut(CS_PIN)
cs_io.switch_to_output(value=True)
dc_io = digitalio.DigitalInOut(DC_PIN)
dc_io.switch_to_output(value=False)

# SPI1 is selected by using GP10 as the clock pin
spi1 = busio.SPI(clock=SPI_CLOCK_PIN, MOSI=SPI_MOSI_PIN, MISO=SPI_MISO_PIN)
reset_io = digitalio.DigitalInOut(RESET_PIN) if RESET_PIN else None  # pylint: disable=invalid-name

display = SH1106_SPI(
    WIDTH, HEIGHT, spi1, dc_io, cs_io, reset_io, col_offset=COL_OFFSET, row_offset=ROW_OFFSET
)


def display_text(message, line):
    """Draw a line of text on one of the eight 8 pixel rows"""
    display.text(message, 0, (line % 8) * 8, 1, font_name=FONT)


counter = 0
while True:
    display.fill(0)
    display.rect(0, 0, WIDTH, HEIGHT, 1)
    display_text(" SH1106 on SPI1", 1)
    display_text(" DeskPi Picomate", 3)
    display_text(" count: " + str(counter), 5)
    # bouncing bar along the bottom
    x = 2 + (counter * 4) % (WIDTH - 20)
    display.rect(x, HEIGHT - 10, 16, 6, 1, fill=True)
    display.show()
    counter += 1
    time.sleep(0.1)
