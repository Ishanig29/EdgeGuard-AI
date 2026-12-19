// EdgeGuard ESP32 firmware (Arduino core).
// STATUS: UNVERIFIED - not compiled or flashed in the build environment (no ESP32 or toolchain available).
//
// Protocol on UART2 @115200 8N1 (RX=GPIO16, TX=GPIO17):
//   host -> ESP32 : "ALERT,<class>,<severity>\n"
//   ESP32 -> host : "ACK\n"
// Outputs: buzzer GPIO25, red LED GPIO26, orange LED GPIO27.
// Peripheral examples: I2C bus scan (SDA=21, SCL=22); SPI bus init with CS on GPIO5 (no device driver).

#include <Wire.h>
#include <SPI.h>

const int PIN_BUZZER = 25;
const int PIN_LED_RED = 26;
const int PIN_LED_ORANGE = 27;
const int PIN_SPI_CS = 5;

String rxLine;
unsigned long alertUntil = 0;

void scanI2C() {
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.printf("I2C device at 0x%02X\n", addr);
    }
  }
}

void handleLine(const String& msg) {
  if (!msg.startsWith("ALERT,")) return;
  int comma = msg.indexOf(',', 6);
  if (comma < 0) return;
  String cls = msg.substring(6, comma);
  String sev = msg.substring(comma + 1);
  bool high = (sev == "high" || sev == "critical");

  digitalWrite(PIN_LED_RED, HIGH);
  digitalWrite(PIN_LED_ORANGE, high ? HIGH : LOW);
  digitalWrite(PIN_BUZZER, HIGH);
  alertUntil = millis() + (high ? 3000UL : 1000UL);

  Serial.printf("alert class=%s severity=%s\n", cls.c_str(), sev.c_str());
  Serial2.print("ACK\n");
}

void setup() {
  Serial.begin(115200);                        // USB debug console
  Serial2.begin(115200, SERIAL_8N1, 16, 17);   // link to host
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_LED_ORANGE, OUTPUT);
  Wire.begin(21, 22);
  scanI2C();
  SPI.begin(18, 19, 23, PIN_SPI_CS);           // SCK, MISO, MOSI, CS
  pinMode(PIN_SPI_CS, OUTPUT);
  digitalWrite(PIN_SPI_CS, HIGH);
}

void loop() {
  while (Serial2.available()) {
    char c = (char)Serial2.read();
    if (c == '\n') {
      rxLine.trim();
      handleLine(rxLine);
      rxLine = "";
    } else if (rxLine.length() < 120) {
      rxLine += c;
    }
  }
  if (alertUntil && millis() > alertUntil) {
    digitalWrite(PIN_BUZZER, LOW);
    digitalWrite(PIN_LED_RED, LOW);
    digitalWrite(PIN_LED_ORANGE, LOW);
    alertUntil = 0;
  }
}
