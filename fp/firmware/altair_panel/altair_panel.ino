// Altair 8800 clone front panel: ATmega328P (16 MHz, Arduino "Uno" settings) that shows the bus on an 8-digit VFD.
//
// It reads five 74LS165s over SPI (U31 A0-A7, U32 A8-A15, U33 DI0-DI7, U34 status, U35 panel state), and the rails:
// +8 V, +12 V and -12 V on ADC0-2 (dividers on the panel) and the +8 V current from the backplane's INA219 (I2C 0x40).
// The AUX switch picks what the VFD shows: UP = next page, DOWN = previous page.
//   page 0  address and data in hex          "0010  3E"
//   page 1  address and data in octal        "020 076" (low address byte and data; the Altair way)
//   page 2  status: the active status bits   "M1 MEMR" etc., or "RUN" / "STOP"
//   page 3  +8 V rail volts and amps         "8.02 3.2A"
//   page 4  +12 V and -12 V                  "12.1-11.9"
// VFD: an 8-digit module with a PT6302-type driver (DIN, CLK, CS, RST, EN), as the common "8-MD-06INKM" clock module.
// If your module has a different controller, only vfdInit() and vfdShow() need changing.
// Program it through J4 (ISP) or, with the Arduino bootloader, through J5 (5 V FTDI cable).
#include <SPI.h>
#include <Wire.h>

const uint8_t PIN_AUX_UP = 2, PIN_AUX_DN = 3, PIN_VFD_BUSY = 6, PIN_VFD_EN = 7;
const uint8_t PIN_VFD_RST = 8, PIN_SR_LOAD = 9, PIN_VFD_CS = 10;
const uint8_t INA219 = 0x40;
const float R_SHUNT = 0.0091;          // the backplane: 10 mOhm in parallel with the breakout's 0.1 Ohm

struct Bus { uint16_t addr; uint8_t data, status, panel; } bus;
uint8_t page = 0;
const uint8_t PAGES = 5;

// ------------------------------------------------------------------ the shift registers
// Load (SH/LD low) takes a snapshot; then 40 bits come out, U31's H input first (U31 is nearest MISO).
uint8_t reverse8(uint8_t b) { b = (b & 0xF0) >> 4 | (b & 0x0F) << 4; b = (b & 0xCC) >> 2 | (b & 0x33) << 2; return (b & 0xAA) >> 1 | (b & 0x55) << 1; }
void readBus() {
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE2));   // sample on the falling edge; the 165 shifts on the rising one
  digitalWrite(PIN_SR_LOAD, LOW); delayMicroseconds(1); digitalWrite(PIN_SR_LOAD, HIGH);
  uint8_t b[5];
  for (uint8_t i = 0; i < 5; i++) b[i] = SPI.transfer(0);   // MSB first: H..A = bit 7..0 of each register
  SPI.endTransaction();
  bus.addr = b[0] | (uint16_t)b[1] << 8;
  bus.data = b[2]; bus.status = b[3]; bus.panel = b[4];
}

// ------------------------------------------------------------------ the VFD (PT6302: LSB first, CS low per command)
void vfdCmd(const uint8_t *bytes, uint8_t n) {
  SPI.beginTransaction(SPISettings(500000, LSBFIRST, SPI_MODE3));
  digitalWrite(PIN_VFD_CS, LOW); delayMicroseconds(1);
  for (uint8_t i = 0; i < n; i++) { SPI.transfer(bytes[i]); delayMicroseconds(1); }
  digitalWrite(PIN_VFD_CS, HIGH); SPI.endTransaction(); delayMicroseconds(5);
}
void vfdInit() {
  digitalWrite(PIN_VFD_EN, HIGH);
  digitalWrite(PIN_VFD_RST, LOW); delay(5); digitalWrite(PIN_VFD_RST, HIGH); delay(5);
  const uint8_t digits[] = {0xE0, 0x07};      // display timing: 8 digits
  const uint8_t bright[] = {0xE4, 0xC0};      // brightness (0-255)
  vfdCmd(digits, 2); vfdCmd(bright, 2);
}
void vfdShow(const char *s) {                 // 8 characters, left to right
  uint8_t cmd[9]; cmd[0] = 0x20;              // write characters from digit 0
  for (uint8_t i = 0; i < 8; i++) cmd[1 + i] = s[i] ? s[i] : ' ';
  vfdCmd(cmd, 9);
  const uint8_t on[] = {0xE8}; vfdCmd(on, 1);
}

// ------------------------------------------------------------------ the rails
float adcVolts(uint8_t ch) { long s = 0; for (uint8_t i = 0; i < 8; i++) s += analogRead(ch); return s / 8.0 * 5.0 / 1023.0; }
float rail8() { return adcVolts(0) * 2.0; }                                    // 10k + 10k
float rail12() { return adcVolts(1) * 3.0; }                                   // 20k over 10k
float railN12() { return (adcVolts(2) * 34.7 - 5.0 * 30.0) / 4.7; }             // 30k to the rail, 4.7k up to +5 V
int16_t inaRead(uint8_t reg) {
  Wire.beginTransmission(INA219); Wire.write(reg); if (Wire.endTransmission() != 0) return 0x7FFF;
  Wire.requestFrom(INA219, (uint8_t)2); if (Wire.available() < 2) return 0x7FFF;
  return (int16_t)((Wire.read() << 8) | Wire.read());
}
float amps8() { int16_t v = inaRead(0x01); return v == 0x7FFF ? NAN : v * 10e-6 / R_SHUNT; }   // shunt voltage, 10 uV steps

// ------------------------------------------------------------------ pages
char buf[12];
void fmtVolts(char *d, float v, uint8_t width) { dtostrf(v, width, 1, d); }
void showPage() {
  memset(buf, ' ', 8); buf[8] = 0;
  switch (page) {
    case 0: snprintf(buf, sizeof buf, "%04X  %02X", bus.addr, bus.data); break;
    case 1: snprintf(buf, sizeof buf, "%03o %03o", bus.addr & 0xFF, bus.data); break;
    case 2: {
      static const char *names[] = {"INTA", "WO", "STAK", "HLTA", "OUT", "M1", "INP", "MEMR"};
      bool running = bus.panel & 0x10;           // U35 E input: RUN
      if (running) { strcpy(buf, "  RUN   "); break; }
      // the two most telling bits: M1 and the cycle type
      const char *a = (bus.status & 0x20) ? "M1" : "  ";
      const char *b = (bus.status & 0x80) ? "MEMR" : (bus.status & 0x40) ? "INP" : (bus.status & 0x10) ? "OUT" : (bus.status & 0x08) ? "HLTA" : "WR";
      snprintf(buf, sizeof buf, "%-2s %-5s", a, b); (void)names; break;
    }
    case 3: {
      float v = rail8(), a = amps8(); char vs[6], as[6];
      dtostrf(v, 4, 2, vs);
      if (isnan(a)) strcpy(as, " --"); else dtostrf(a, 3, 1, as);
      snprintf(buf, sizeof buf, "%s %sA", vs, as); break;
    }
    case 4: {
      char p[6], n[6]; dtostrf(rail12(), 4, 1, p); dtostrf(railN12(), 5, 1, n);
      snprintf(buf, sizeof buf, "%s%s", p, n); break;
    }
  }
  vfdShow(buf);
}

// ------------------------------------------------------------------ the AUX switch (momentary, to ground)
bool lastUp = true, lastDn = true; unsigned long lastChange = 0;
void pollAux() {
  bool up = digitalRead(PIN_AUX_UP), dn = digitalRead(PIN_AUX_DN);
  if (millis() - lastChange > 30) {
    if (!up && lastUp) { page = (page + 1) % PAGES; lastChange = millis(); }
    if (!dn && lastDn) { page = (page + PAGES - 1) % PAGES; lastChange = millis(); }
  }
  lastUp = up; lastDn = dn;
}

void setup() {
  pinMode(PIN_AUX_UP, INPUT_PULLUP); pinMode(PIN_AUX_DN, INPUT_PULLUP);
  pinMode(PIN_SR_LOAD, OUTPUT); digitalWrite(PIN_SR_LOAD, HIGH);
  pinMode(PIN_VFD_CS, OUTPUT); digitalWrite(PIN_VFD_CS, HIGH);
  pinMode(PIN_VFD_RST, OUTPUT); pinMode(PIN_VFD_EN, OUTPUT); pinMode(PIN_VFD_BUSY, INPUT);
  analogReference(DEFAULT);
  SPI.begin(); Wire.begin();
  Serial.begin(115200);
  vfdInit();
}

unsigned long lastShow = 0;
void loop() {
  pollAux();
  if (millis() - lastShow >= 50) {           // 20 updates a second
    lastShow = millis();
    readBus(); showPage();
  }
  if (Serial.available()) {                   // 'd' dumps the snapshot and the rails over the serial port
    if (Serial.read() == 'd') {
      Serial.print(F("A=")); Serial.print(bus.addr, HEX); Serial.print(F(" D=")); Serial.print(bus.data, HEX);
      Serial.print(F(" ST=")); Serial.print(bus.status, BIN); Serial.print(F(" PNL=")); Serial.print(bus.panel, BIN);
      Serial.print(F(" 8V=")); Serial.print(rail8()); Serial.print(F(" I=")); Serial.print(amps8());
      Serial.print(F(" 12V=")); Serial.print(rail12()); Serial.print(F(" -12V=")); Serial.println(railN12());
    }
  }
}
