# CircuitPython code for the DeskPi PicoMate

The simplest way to run any of these demos is to copy them to the Pico under the name main.py.  CircuitPython will immediately run any file called main.py whenever it is updated.

## Prerequeisites

1. A PicoMate _if you can find one_
2. A [Pico RP2040](https://circuitpython.org/board/raspberry_pi_pico/) or [Pico 2 RP2040W](https://circuitpython.org/board/raspberry_pi_pico_w/) running Adafruit CircuitPython. A Pico 2 should also work.
3. The Adafruit provided library assicated with the version of CircuitPython
4. A terminal window that can connnect to a serial port to see the log output

## i2C connections on the PicoMate

The PicoMate uses two I2C buses in its default un-clipped configuration. The sample code assumes this configuration.

* I2C0 for the OLED
* I2C1 for the other for the sensors.

## pc gadget usage - Adafruit Blinka and U2IF

Some of the samples can be as Blinka host python code when the Pico 2040 on the PicoMate is loaded with [U2IF peripheral firmware](https://github.com/adafruit/u2if). Firmware is **not** available for the RP2350 Pico 2.

### Host Python / Adafruit Blinka software installation

Blinka is a set of CircuitPython libraries that lets you run CircuitPython on a laptop or desktop that communicates over a link to a CircuitPython device

Install the adafruit libraries on your host python environment.

```bash
# setting up windows environment for Blinka
pip3 install hidapi
pip3 install adafruit-blinka
```

If its been a while you may wish to update

```bash
# setting up windows environment for Blinka
pip3 install --upgrade hidapi
pip3 install --upgrade adafruit-blinka
```

### U2IF environment setup on the host

Some of these can be run on the host against a 2040 running U2IF firmware.  You'll need to tell Adafruit Blinka you are using U2IF.

If you are using Blinka then it is **mandatory** that you set a variable to tell it which BLINKA driver to use.  That depends on the target device.  For our use case with a pico 2040 on the deskmate

* Linux `export BLINKA_U2IF=1`
* Powershell `$env:BLINKA_U2IF=1`

### Gratuitous over sharing about Blinka

The same code would run outside the Pico2040 environment using an MCP2221 port expander

* Linux `export BLINKA_MCP2221=1`
* Powershell `$env:BLINKA_MCP2221=1`
