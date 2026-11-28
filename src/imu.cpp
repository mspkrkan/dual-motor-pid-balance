#include "imu.h"
#include <Wire.h>
#include "config.h"

static float gyroOfs = 0;
static bool wireHazir = false;

static bool yaz(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool hamOku(int16_t &ax, int16_t &ay, int16_t &az, int16_t &gx) {
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)MPU_ADDR, 14) != 14) return false;
  ax = Wire.read() << 8 | Wire.read(); ay = Wire.read() << 8 | Wire.read(); az = Wire.read() << 8 | Wire.read();
  Wire.read(); Wire.read();                       // sicaklik
  gx = Wire.read() << 8 | Wire.read(); Wire.read(); Wire.read(); Wire.read(); Wire.read();
  return true;
}

bool imuBaslat() {
  if (!wireHazir) { Wire.begin(PIN_SDA, PIN_SCL, 400000); Wire.setTimeOut(5); wireHazir = true; }
  return yaz(0x6B, 0x00)    // uyandir
      && yaz(0x1B, 0x08)    // gyro +-500 dps
      && yaz(0x1C, 0x00)    // ivme +-2 g
      && yaz(0x1A, 0x03);   // DLPF ~44 Hz
}

bool imuOku(float &ivmeRoll, float &hiz) {
  int16_t ax, ay, az, gx;
  if (!hamOku(ax, ay, az, gx)) return false;
  hiz = (gx - gyroOfs) / 65.5f;                          // derece/s
  ivmeRoll = atan2f((float)ay, (float)az) * RAD_TO_DEG;  // pivot ekseni = kart X ekseni varsayimi
  return true;
}

bool imuKalibre(float &ortRoll) {
  int16_t ax, ay, az, gx, gMin = INT16_MAX, gMax = INT16_MIN;
  long gToplam = 0; double rToplam = 0; int n = 0;
  for (int i = 0; i < 500; i++) {
    if (hamOku(ax, ay, az, gx)) {
      gToplam += gx; rToplam += atan2f((float)ay, (float)az) * RAD_TO_DEG; n++;
      if (gx < gMin) gMin = gx;
      if (gx > gMax) gMax = gx;
    }
    delay(2);
  }
  if (n < 400) return false;                 // sensor okunamiyor
  if (gMax - gMin > 3 * 65.5f) return false; // +-3 dps'den fazla oynama: duzenek hareketli
  gyroOfs = (float)gToplam / n;
  ortRoll = rToplam / n;
  return true;
}

float imuGyroOfset() { return gyroOfs; }
void imuGyroOfsetAyarla(float ofs) { gyroOfs = ofs; }
