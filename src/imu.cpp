#include "imu.h"
#include <Wire.h>
#include "config.h"

#if IMU_MONTAJ != MONTAJ_A && IMU_MONTAJ != MONTAJ_B
#error "IMU_MONTAJ, MONTAJ_A veya MONTAJ_B olmali (include/config.h)"
#endif
#if IMU_ACI_YON != 1 && IMU_ACI_YON != -1
#error "IMU_ACI_YON 1 veya -1 olmali (include/config.h)"
#endif

struct Ham { int16_t ax, ay, az, gx, gy; };

static float gyroOfs = 0;   // secili gyro ekseninin ham ofseti
static bool wireHazir = false;

static bool yaz(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool hamOku(Ham &h) {
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)MPU_ADDR, 14) != 14) return false;
  h.ax = Wire.read() << 8 | Wire.read(); h.ay = Wire.read() << 8 | Wire.read(); h.az = Wire.read() << 8 | Wire.read();
  Wire.read(); Wire.read();                       // sicaklik
  h.gx = Wire.read() << 8 | Wire.read(); h.gy = Wire.read() << 8 | Wire.read();
  Wire.read(); Wire.read();                       // gz
  return true;
}

// Pivot eksenine gore ivmeden aci. Kart eksen etrafinda theta kadar donunce olculen ivme:
//   X ekseni etrafinda: (0, g sin, g cos)   -> theta = atan2(ay, az),  hiz = gx
//   Y ekseni etrafinda: (-g sin, 0, g cos)  -> theta = atan2(-ax, az), hiz = gy
// Boylece ivme acisi ile gyro hizi ayni isarette kalir (tamamlayici filtre icin sart).
static float ivmeAci(const Ham &h) {
#if IMU_MONTAJ == MONTAJ_A
  float a = atan2f(-(float)h.ax, (float)h.az);
#else
  float a = atan2f((float)h.ay, (float)h.az);
#endif
  return IMU_ACI_YON * a * RAD_TO_DEG;
}

static int16_t gyroHam(const Ham &h) {
#if IMU_MONTAJ == MONTAJ_A
  return h.gy;
#else
  return h.gx;
#endif
}

bool imuBaslat() {
  if (!wireHazir) { Wire.begin(PIN_SDA, PIN_SCL, 400000); Wire.setTimeOut(5); wireHazir = true; }
  return yaz(0x6B, 0x00)    // uyandir
      && yaz(0x1B, 0x08)    // gyro +-500 dps
      && yaz(0x1C, 0x00)    // ivme +-2 g
      && yaz(0x1A, 0x03);   // DLPF ~44 Hz
}

bool imuOku(float &ivmeRoll, float &hiz) {
  Ham h;
  if (!hamOku(h)) return false;
  hiz = IMU_ACI_YON * (gyroHam(h) - gyroOfs) / 65.5f;   // derece/s
  ivmeRoll = ivmeAci(h);
  return true;
}

bool imuKalibre(float &ortRoll) {
  Ham h;
  int16_t gMin = INT16_MAX, gMax = INT16_MIN;
  long gToplam = 0; double rToplam = 0; int n = 0;
  for (int i = 0; i < 500; i++) {
    if (hamOku(h)) {
      int16_t g = gyroHam(h);
      gToplam += g; rToplam += ivmeAci(h); n++;
      if (g < gMin) gMin = g;
      if (g > gMax) gMax = g;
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

uint8_t imuMontajKodu() { return IMU_MONTAJ * 2 + (IMU_ACI_YON < 0 ? 1 : 0); }
