# SPDX-FileCopyrightText: 2025 Joe Freeman joe@freemansoft.com
#
# SPDX-License-Identifier: MIT
#

import time
import digitalio
import board
import microcontroller

# Example for blinka that should probably wrok on the device itself
# blink the on pico led using 'microcontroller.pin'
# because 'board.led' is not available on U2IF

# log the board characteristics
# print(dir(board))

# Initialize GPIO to output and set the value HIGH
led = digitalio.DigitalInOut(microcontroller.pin.GP25)
led.direction = digitalio.Direction.OUTPUT


while True:
    time.sleep(1)
    led.value = True
    time.sleep(1)
    led.value = False
