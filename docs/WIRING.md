# Hardware wiring (UNVERIFIED - not tested on hardware)

| Function | ESP32 pin | Notes |
|---|---|---|
| UART RX (from host) | GPIO16 | USB-serial adapter TX → GPIO16 |
| UART TX (to host) | GPIO17 | USB-serial adapter RX ← GPIO17 |
| Common ground | GND | Share ground with the adapter |
| Buzzer | GPIO25 | Active buzzer via transistor/MOSFET if current >12 mA |
| Red LED | GPIO26 | Through 220 Ω resistor to GND |
| Orange LED | GPIO27 | Through 220 Ω resistor to GND |
| I2C SDA | GPIO21 | Pull-ups 4.7 kΩ to 3.3 V if module lacks them |
| I2C SCL | GPIO22 | |
| SPI SCK / MISO / MOSI | GPIO18 / 19 / 23 | Example bus init only |
| SPI CS | GPIO5 | Example device select |

Host side: set `EDGEGUARD_MODE=serial` and `EDGEGUARD_SERIAL_PORT=/dev/ttyUSB0` (or `COM3`), and `pip install pyserial`.
Upload firmware with Arduino IDE or `arduino-cli` (ESP32 core). Do not claim hardware operation until you have verified it yourself.
