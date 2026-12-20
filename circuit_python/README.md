# CircuitPython code for the DeskPi PicoMate

The simplest way to run any of these demos is to copy them to the Pico under the name main.py. CircuitPython will immediately run any file called main.py whenever it is updated.

## Prerequeisites

1. A PicoMate _if you can find one_
2. A [Pico RP2040](https://circuitpython.org/board/raspberry_pi_pico/) or [Pico W RP2040](https://circuitpython.org/board/raspberry_pi_pico_w/) running Adafruit CircuitPython. A [Pico 2 RP2350](https://circuitpython.org/board/raspberry_pi_pico2/) should also work.
3. The Adafruit provided library assicated with the version of CircuitPython
4. A terminal window that can connnect to a serial port to see the log output

## copying the programs

Copy the desired program over to be the `code.py` and install any required libraries onto the device when it is mounted as something like `CIRCUITPY`. The environment will reload and run `code.py` as soon as the copy ends

## i2C connections on the PicoMate

The PicoMate uses two I2C buses in its default un-clipped configuration. The sample code assumes this configuration.

- I2C0 for the OLED
- I2C1 for the other for the sensors.

## pc gadget usage - Adafruit Blinka and U2IF

Some of the samples can be run as Blinka host python code when the Pico on the PicoMate is loaded with [U2IF peripheral firmware](https://github.com/adafruit/u2if). This works with an RP2040 Pico, and with an RP2350 Pico 2 once U2IF has Pico 2 support.

### Pico 2 (RP2350) and U2IF

Pico 2 support is in [adafruit/u2if#32](https://github.com/adafruit/u2if/pull/32). Until it is merged and released, build the firmware yourself from that PR's branch with `-DBOARD=PICO2`, or download `u2if_pico2.uf2` from the `firmware_uf2s` artifact of [this CI run](https://github.com/freemansoft/adafruit-u2if/actions/runs/50568653437). Downloading an artifact needs a GitHub login, and GitHub deletes artifacts after 90 days.

- The Pico 2 uses the same pins and the same USB VID/PID as the Pico. Blinka sees it as a `PICO_U2IF` board, so nothing changes on the host. The USB product name is "Pico 2 U2IF".
- The NeoPixel + I2C sensor test ([blinka_u2if_i2c_unicornhat.py](blinka_u2if_i2c_unicornhat.py)) and the SPI display ([spi_sh1106_oled_display.py](spi_sh1106_oled_display.py)) pass on a Pico 2 in a PicoMate with 0 I2C errors in 100 rounds. Benchmarked against a Pico on the same U2IF build and Blinka, the Pico 2 is as fast or slightly faster: the same HID round trips (about 2.2 ms) and NeoPixel rate (about 153 frames/s), and about 6% faster on a 115,200-byte SPI write.
- RP2350 erratum E9: once a pin has been high, its internal pull-down can't pull it low. Use an external pull-down (8.2 kΩ or less) for an input that needs one. Pull-ups work normally.
- Use the plain Pico 2, not the Pico 2 W. Its wireless chip uses GP23-GP25 and GP29.

Read the notes in [requirements.txt](../requirements.txt) to find out which I2C sensors work.

### Host Python / Adafruit Blinka software installation

Blinka is a set of CircuitPython libraries that lets you run CircuitPython on a laptop or desktop that communicates over a link to a CircuitPython device

Install the adafruit libraries on your host python environment. Create a .venv virtual environment in the project

```bash
# setting up python environment for Blinka
pip3 install -r requirements.txt
```

If its been a while you may wish to update

```bash
# setting up python environment for Blinka
pip3 install --upgrade -r requirements.txt
```

### U2IF hardwired I2C0 misalignment

| I2C  | PicoMate (SDA/SCL) | U2IF (SDA/SCL) | Impact     | Attached | Connector |
| ---- | ------------------ | -------------- | ---------- | -------- | --------- |
| I2C0 | GP16/GP17          | GP04/GP05      | Cannot Use | Display  | 7         |
| I2C1 | GP14/GP15          | GP14/GP15      | Can Use    | Sensors  | 6         |

[Connector Map](https://deskpi.com/cdn/shop/products/DP-0012-1_18b4e1d3-c17d-4961-95e7-2b7d245308f3.jpg?v=1670480907)

To use the display with Blinka you'd have to break off the display and plug it into connector 3

- GP04/GP05 is connector 3 on the pico island connector map - unused - the place the display needs to be plugged in.
- GP16/GP17 is connector 7 on the pico island connector map - the default bus for the display
- GP14/GP15 is connector 6 on the pico island connector map - the default bus for the sensors

### U2IF SPI

All of the connectors have 2 GPIO. Two connectors would be required for 4 GPIO for SPI

| SPI  | PicoMate | U2IF (CLK/MOSI/MISO/CS1/CS2).  | DC   | Impact  | Attached | Connector (CS1) |
| ---- | -------- | ------------------------------ | ---- | ------- | -------- | --------------- |
| SPI1 | N/A      | GP10 GP11 GP12 GP13 ----       | GP01 | Can Use | N/A      | 1,4,5           |
| SPI0 | N/A      | GP18 GP19 ~~GP16~~ GP17 GP20 - | GP16 | I2C0    | N/A      | 7,8             |

GP01 is just a choice as it is available on my Pico board.
GP16 should be MISO but that isn't used for display so they retasked to GP16

### External SPI display for U2IF

The display bundled with the PicoMate can't be used with U2IF where it is mounted. It is wired to GP16/GP17, and the U2IF firmware only drives its buses on fixed pins (see the I2C0 table above). An external display on U2IF's SPI1 pins avoids clipping off and moving the bundled one.

[spi_sh1106_oled_display.py](spi_sh1106_oled_display.py) drives an Inland 1.3" 128x64 monochrome SH1106 OLED module on SPI1. It runs both on the Pico under CircuitPython and on the host with Blinka + U2IF.

| Display pin | Pico pin | Notes                                    |
| ----------- | -------- | ---------------------------------------- |
| SCK / CLK   | GP10     | SPI1 clock - selects SPI1 on U2IF        |
| SDA / DIN   | GP11     | SPI1 MOSI                                |
| -           | GP12     | SPI1 MISO - not used by the display      |
| CS          | GP13     | chip select                              |
| DC          | GP01     | data / command                           |
| RES         | GP00     | reset - can tie to 3.3V, see below       |

RES can be tied to 3.3V with `RESET_PIN = None`, but then the display gets no clean reset. It can come up shifted vertically on the first run after power up. Wiring RES to GP00 lets the program reset the display on every start.

Some boards save a pin by using the MISO pin as DC, since a display never sends data back over SPI. This example doesn't do that: MISO stays assigned to SPI1 and DC has its own GPIO.

`adafruit_ssd1306` doesn't support the SH1106, so the program includes a small `adafruit_framebuf` based driver. The Inland module needs `ROW_OFFSET = 0` and `COL_OFFSET = 2`. Other SH1106 panels may need different values.

### U2IF environment setup on the host

Some of these can be run on the host against a Pico or Pico 2 running U2IF firmware. You'll need to tell Adafruit Blinka you are using U2IF as the target device.

Connect only one U2IF board at a time. Blinka opens the first one it finds, so with two connected it may talk to the wrong one.

If you are using Blinka then it is **mandatory** that you set a variable to tell it which BLINKA driver to use. That depends on the target device. For our use case with a Pico or Pico 2 on the PicoMate

- Linux `export BLINKA_U2IF=1`
- Powershell `$env:BLINKA_U2IF=1`
