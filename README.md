# emonHP2 - Heat Pump Monitoring

**The emonHP2 is now in production with the first units likely available in the OpenEnergyMonitor shop towards the end of March 2027.**

## About emonHP2

The first emonHP, sold since 2022, supplies much of the data on [HeatpumpMonitor.org](https://heatpumpmonitor.org). It started as an emonBase, moved to the emonPi2 in July 2024, and since February 2025 has been a Raspberry Pi 4 with the [emonHP mini interface board](https://github.com/openenergymonitor/emonhp_v1). It works well, but the interface board only handles the display, button, DHW input, temperature sensors and radio. In every version, the two buses that carry the important readings, M-Bus from the heat meter and Modbus (RS485) from the electricity meters, have gone through separate USB readers plugged into the Pi.

emonHP2 brings those interfaces onto one board. We're aiming to improve on the first version in these ways:

- **M-Bus and RS485 on the board.** emonHP2 has its own M-Bus master (boost supply, current sensing and receive circuit) and an RS485 transceiver with surge protection. With no external USB readers or extension cables, the installation is much neater and there are fewer USB cables that could be dislodged.
- **Fixed serial ports.** The buses connect to the Pi's hardware UARTs (`/dev/ttyAMA3` for Modbus, `/dev/ttyAMA5` or `/dev/ttyAMA4` for M-Bus), not to USB adapters. This removes the `ttyUSB`/`ttyACM` renumbering and by-id pinning that the first version sometimes needed.
- **M-Bus fault handling.** An onboard STM32 microcontroller controls M-Bus power. It detects overcurrent (for example, a shorted or miswired bus), switches the bus off, flashes a fault LED and sends an interrupt to the Pi, so wiring faults are visible instead of just showing up as missing heat data.
- **A supervisor for the Pi.** The same microcontroller shows a splash screen while the Pi boots, runs a watchdog, and can shut the system down safely and cut power to the Pi. Its [Rust firmware](https://github.com/openenergymonitor/emonhp-rs) is open source and can be flashed from the Pi over the 40-pin header, so no external programmer is needed.
- **Same ecosystem.** It keeps the DHW status input, two OneWire temperature inputs (with ESD protection), OLED display, push button, RFM69 radio and USB-C power, and it still runs emonSD, emonHub and Emoncms, reporting to the same My Heatpump dashboards.

emonHP2 requires a Raspberry Pi 4 or 5, which have the extra UARTs it uses.

## Introduction

_emonHP2_ is a system for monitoring heat pump operation. It is designed to work with [OpenEnergyMonitor](https://openenergymonitor.org), but can be used as a standalone system.

The system provides the following interfaces:

- MBUS
- RS485
- DHW status input and two OneWire (DS18B20 temperature) inputs
- USB-C power
- 40-pin Raspberry Pi header
- OLED I2C display
- RFM69CW RF transceiver

The board uses an STM32C031K6U microcontroller.

![emonHP2 PCB, top view with connections labelled](renders/top-annotated.png)

Signal inputs are 3.3 V logic. See [Raspberry Pi GPIO usage](#raspberry-pi-gpio-usage) for the full header pinout.

## Getting started

### Getting a board

- Purchase a heat pump monitoring system from the [OpenEnergyMonitor Shop](https://shop.openenergymonitor.com/)
- Build your own!
  - With [KiCad](https://www.kicad.org/) installed, run `./generate.py` in the `pcb` directory (tested on Linux and macOS only) to generate manufacturing files (KiCad PCB, Gerbers, BoM).
  - Run `./render.sh` in the `pcb` directory to regenerate the 3D renders in `renders/` (plan and angled views of the top and bottom, plus the labelled top view above).

### emonHP2

> [!NOTE]
Setting up as an integrated emonHP system requires a Raspberry Pi 4 or 5. These expose extra UART ports on the 40-pin header which are not available on older versions.

Connect the Raspberry Pi to the 40-pin header. Connect your devices, and then supply power on the USB-C connector.

> [!WARNING]
Power must only be applied to the emonHP's USB-C port. The emonHP2 cannot be powered from the Raspberry Pi.

### Connections

- DHW Status: Signal 1 input - GPIO27 - Pin 13
- OneWire (DS18B20): Signal 2 input - GPIO22 - Pin 15*
- OneWire (DS18B20): Signal 3 input - GPIO0 - Pin 27*

### Raspberry Pi GPIO usage

| Pin | GPIO | Function |
|----:|------|----------|
| 2, 4 | 5V | 5 V supply **to** the Pi, from the emonHP USB-C |
| 3 | GPIO2 | I²C SDA (OLED header) |
| 5 | GPIO3 | I²C SCL (OLED header) |
| 7 | GPIO4 | UART3 TX → RS-485 |
| 29 | GPIO5 | UART3 RX ← RS-485 |
| 26 | GPIO7 | UART3 RTS, RS-485 driver enable |
| 32 | GPIO12 | UART5 TX → M-Bus |
| 33 | GPIO13 | UART5 RX ← M-Bus |
| 8 | GPIO14 | UART0 TX → STM32 |
| 10 | GPIO15 | UART0 RX ← STM32 |
| 12 | GPIO18 | Interrupt from STM32 |
| 18 | GPIO24 | STM32 reset |
| 36 | GPIO16 | STM32 SWDIO |
| 38 | GPIO20 | STM32 SWCLK |
| 11 | GPIO17 | Push button |
| 13 | GPIO27 | Signal 1 input (DHW status) |
| 15 | GPIO22 | Signal 2 input (OneWire) |
| 27 | GPIO0 | Signal 3 input (OneWire) |
| 19 | GPIO10 | RFM69 MOSI (SPI0) |
| 21 | GPIO9 | RFM69 MISO (SPI0) |
| 23 | GPIO11 | RFM69 SCK (SPI0) |
| 16 | GPIO23 | RFM69 chip select |
| 22 | GPIO25 | RFM69 IRQ |
| 24 | GPIO8 | RFM69 reset |

All GND pins are connected. Pins 1, 17, 28, 31, 35, 37 and 40 are not connected.

### Firmware & Raspberry Pi Setup

The firmware for the onboard microcontroller can be found on [GitHub](https://github.com/openenergymonitor/emonhp-rs).

\* Add `dtoverlay=w1-gpio,gpiopin=22` and `dtoverlay=w1-gpio,gpiopin=0` to `/boot/firmware/config.txt` to enable OneWire on both inputs. Linux combines them, so sensors on either input appear together under `/sys/bus/w1/devices/` and software does not need to know which physical input a sensor is on.

 - Push button - GPIO17 - pin11: set `push_btn = Button(17, pull_up=True, bounce_time=0.1, hold_time=5)` in `emonPiLCD2.py`

## Acknowledgements

- Glyn Hudson and Trystan Lea at [OpenEnergyMonitor](https://openenergymonitor.org)
