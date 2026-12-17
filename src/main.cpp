// Iki motorlu PID test duzenegi: MPU6050 roll olcumu, PID, ESC surme ve arayuz haberlesmesi.
// Protokol ayrintisi: README.md
#include <Arduino.h>
#include <Preferences.h>
#include "config.h"
#include "imu.h"
#include "esc.h"
#include "iletisim.h"

enum Durum : uint8_t { KILITLI = 0, AKTIF = 1, ARIZA = 2, TEST = 3, ESC_KAL = 4 };
enum Ariza : uint8_t { A_YOK = 0, A_IMU = 1, A_BAGLANTI = 2, A_ACI = 3 };

static Preferences pref;

static Durum durum = KILITLI;
static Ariza ariza = A_YOK;

static float kp = KP_VARSAYILAN, ki = KI_VARSAYILAN, kd = KD_VARSAYILAN;
static bool kalibrasyonGecerli = false;
static float seviyeOfs = 0;              // yatay sifir ofseti (kalibrasyonla kaydedilir)
static float aci = 0, hiz = 0;
static bool aciHazir = false;
static uint8_t imuHataSay = 0;

static float hedef = 0;                  // derece
static float gazIstek = 0, tabanGaz = 0; // % (tabanGaz rampali)
static float pT = 0, iT = 0, dT = 0;     // PID katkilari, %
static float mSol = 0, mSag = 0;         // motor komutu, %
static char testMotor = 0;               // 'L', 'R' veya 0
static uint32_t escKalUs = ESC_MIN_US;   // ESC kalibrasyonunda iki ESC'ye giden ham sinyal
static uint32_t escKalBasla = 0;
static float testGaz = 0;

static bool escTamam = false;
static uint32_t sonSinyalMs = 0;
static uint32_t tPrev = 0, donguSay = 0, hzBasla = 0, olculenHz = 0;

// ---------------------------------------------------------------- motorlar
static uint32_t yuzdeUs(float yuzde) {
  return ESC_MIN_US + (uint32_t)((ESC_MAX_US - ESC_MIN_US) * yuzde / 100.0f);
}
static void motorYaz(float sol, float sag) {
  mSol = constrain(sol, 0.0f, GAZ_MAX_YUZDE);
  mSag = constrain(sag, 0.0f, GAZ_MAX_YUZDE);
  escYaz(yuzdeUs(mSol), yuzdeUs(mSag));
}
static void motorDurdur() { motorYaz(0, 0); }

// ---------------------------------------------------------------- durum
static void hepsiniSifirla() {
  motorDurdur();
  gazIstek = tabanGaz = 0; hedef = 0; testMotor = 0; testGaz = 0;
  pT = iT = dT = 0;
}
static void arizaVer(Ariza a) {
  hepsiniSifirla();
  durum = ARIZA; ariza = a;
  static const char *ad[] = {"", "IMU yok", "Baglanti koptu", "Aci siniri asildi"};
  yaz("I,ARIZA: %s\n", ad[a]);
}
static bool imuSaglam() { return aciHazir && imuHataSay == 0; }

static void kazancGonder() { yaz("G,%.4f,%.4f,%.4f\n", kp, ki, kd); }
static void cevap(const char *k, const char *neden = nullptr) {
  if (neden) yaz("A,%s,HATA,%s\n", k, neden); else yaz("A,%s,OK\n", k);
}

// ---------------------------------------------------------------- komutlar
static void komutIsle(char *s) {
  sonSinyalMs = millis();                       // her gecerli satir "buradayim" sayilir
  char *k = strtok(s, " ");
  if (!k) return;
  char *a1 = strtok(nullptr, " "), *a2 = strtok(nullptr, " "), *a3 = strtok(nullptr, " ");

  if (!strcmp(k, "H")) return;

  if (!strcmp(k, "STOP") || !strcmp(k, "DISARM")) {
    if (durum == ARIZA && !(ariza == A_IMU && !imuSaglam())) ariza = A_YOK;  // ariza temizlenir
    if (durum != ARIZA || ariza == A_YOK) durum = KILITLI;
    hepsiniSifirla();
    return cevap(k, durum == ARIZA ? "IMU hala yok" : nullptr);
  }
  if (!strcmp(k, "ARM")) {
    if (durum != KILITLI)          return cevap(k, "once DISARM");
    if (gazIstek > 0 || tabanGaz > 0) return cevap(k, "gaz %0 olmali");
    if (!imuSaglam())              return cevap(k, "IMU okunmuyor");
    if (!escTamam)                 return cevap(k, "ESC sinyali yok");
    if (fabsf(aci) > ACI_SINIR)    return cevap(k, "aci sinir disinda");
    pT = iT = dT = 0; hedef = 0;
    durum = AKTIF;
    return cevap(k);
  }
  if (!strcmp(k, "THR") && a1) {
    if (durum != AKTIF) return cevap(k, "AKTIF degil");
    gazIstek = constrain(atof(a1), 0.0f, GAZ_MAX_YUZDE);
    return;                                     // sik gonderilir, cevap yok
  }
  if (!strcmp(k, "SET") && a1) {
    hedef = constrain(atof(a1), -HEDEF_SINIR, HEDEF_SINIR);
    return;
  }
  if (!strcmp(k, "PID") && a3) {
    float p = atof(a1), i = atof(a2), d = atof(a3);
    if (!(p >= 0 && i >= 0 && d >= 0 && p < 100 && i < 100 && d < 100)) return cevap(k, "gecersiz deger");
    kp = p; ki = i; kd = d;
    kazancGonder();
    return cevap(k);
  }
  if (!strcmp(k, "SAVE")) {
    pref.putFloat("kp", kp); pref.putFloat("ki", ki); pref.putFloat("kd", kd);
    return cevap(k);
  }
  if (!strcmp(k, "GET")) { kazancGonder(); return; }
  if (!strcmp(k, "CAL")) {
    if (durum != KILITLI && durum != ARIZA) return cevap(k, "once DISARM");
    hepsiniSifirla();
    float ort;
    if (!imuBaslat())     return cevap(k, "MPU6050 yanit vermiyor");
    if (!imuKalibre(ort)) return cevap(k, "duzenek hareketli veya sensor okunmuyor");
    seviyeOfs = ort;
    pref.putFloat("ofs", seviyeOfs); pref.putFloat("gofs", imuGyroOfset());
    pref.putUChar("montaj", imuMontajKodu());   // kalibrasyon bu montaj yonune ait
    aciHazir = false; imuHataSay = 0;           // filtre yeniden baslar
    if (durum == ARIZA && ariza == A_IMU) { durum = KILITLI; ariza = A_YOK; }
    tPrev = micros();
    return cevap(k);
  }
  if (!strcmp(k, "TEST") && a1) {
    if (durum != KILITLI && durum != TEST) return cevap(k, "sadece KILITLI iken");
    if (!escTamam) return cevap(k, "ESC sinyali yok");
    char m = a1[0];
    float g = a2 ? constrain(atof(a2), 0.0f, TEST_GAZ_MAX) : 0;
    if ((m != 'L' && m != 'R') || g <= 0) { durum = KILITLI; hepsiniSifirla(); return cevap(k); }
    testMotor = m; testGaz = g; durum = TEST;
    return cevap(k);
  }
  if (!strcmp(k, "ESCCAL") && a1) {
    // ESC gaz araligi kalibrasyonu. Sira: MAX (ESC'ler enerjisizken) -> enerji ver, bip -> MIN -> BITIR.
    if (!strcmp(a1, "MAX")) {
      if (durum != KILITLI) return cevap(k, "sadece KILITLI iken");
      if (!escTamam)        return cevap(k, "ESC sinyali yok");
      hepsiniSifirla();
      durum = ESC_KAL; escKalUs = ESC_MAX_US; escKalBasla = millis();
      return cevap(k);
    }
    if (durum != ESC_KAL) return cevap(k, "kalibrasyon baslamadi");
    if (!strcmp(a1, "MIN")) { escKalUs = ESC_MIN_US; return cevap(k); }
    durum = KILITLI; hepsiniSifirla();          // BITIR veya baska bir sey: en dusuk sinyal, kilitli
    return cevap(k);
  }
  cevap(k, "bilinmeyen komut");
}

static void komutlariOku() {
  char satir[64];
  while (komutAl(satir, sizeof(satir))) komutIsle(satir);
}

// ---------------------------------------------------------------- kurulum
void setup() {
  iletisimBaslat();

  escTamam = escBaslat(PIN_ESC_SOL, PIN_ESC_SAG, ESC_HZ, ESC_MIN_US);
#if PIL_OLCUM
  analogSetPinAttenuation(PIN_PIL, ADC_11db);   // 0-3,1 V aralik
#endif

  pref.begin("pidfc", false);
  kp = pref.getFloat("kp", KP_VARSAYILAN);
  ki = pref.getFloat("ki", KI_VARSAYILAN);
  kd = pref.getFloat("kd", KD_VARSAYILAN);
  // Kayitli kalibrasyon baska bir montaj yonunde yapildiysa gecersizdir
  kalibrasyonGecerli = pref.getUChar("montaj", 255) == imuMontajKodu();
  seviyeOfs = kalibrasyonGecerli ? pref.getFloat("ofs", 0) : 0;

  delay(200);
  yaz("I,PID test duzenegi basliyor\n");
  if (!escTamam) yaz("I,HATA: ESC sinyali baslatilamadi\n");
  if (!kalibrasyonGecerli)
    yaz("I,Montaj yonu degisti veya kalibrasyon yok: kol yatayken IMU kalibrasyonu yapin\n");
  float ort;
  if (!imuBaslat()) {
    arizaVer(A_IMU);
  } else if (!imuKalibre(ort)) {                // acilista sadece gyro ofseti alinir
    imuGyroOfsetAyarla(kalibrasyonGecerli ? pref.getFloat("gofs", 0) : 0);
    yaz("I,Gyro kalibrasyonu yapilamadi (hareket?), kayitli ofset kullaniliyor\n");
  }
  kazancGonder();
  tPrev = micros(); hzBasla = millis();
}

// ---------------------------------------------------------------- ana dongu
void loop() {
  komutlariOku();

  if ((durum == AKTIF || durum == TEST || durum == ESC_KAL) && millis() - sonSinyalMs > SINYAL_ZAMAN_ASIMI_MS)
    arizaVer(A_BAGLANTI);
  if (durum == ESC_KAL && millis() - escKalBasla > ESC_KAL_SURE_MS) {   // unutulursa
    durum = KILITLI; hepsiniSifirla();
    yaz("I,ESC kalibrasyonu zaman asimi: sinyal en dusuge alindi\n");
  }

  const uint32_t periyot = 1000000UL / DONGU_HZ;
  uint32_t t = micros();
  if (t - tPrev < periyot) return;
  float dt = (t - tPrev) * 1e-6f; tPrev = t;
  if (dt > 0.05f) dt = 0.05f;
  donguSay++;

  // --- olcum
  float ivmeRoll, h;
  if (imuOku(ivmeRoll, h)) {
    imuHataSay = 0;
    ivmeRoll -= seviyeOfs; hiz = h;
    if (!aciHazir) { aci = ivmeRoll; aciHazir = true; }
    else aci = FILTRE_A * (aci + hiz * dt) + (1 - FILTRE_A) * ivmeRoll;
  } else if (imuHataSay < 255 && ++imuHataSay == IMU_HATA_LIMIT) {
    aciHazir = false;
    arizaVer(A_IMU);
  }

  // --- kontrol
  if (durum == AKTIF) {
    float adim = GAZ_RAMPA * dt;                // taban gaz rampasi
    tabanGaz += constrain(gazIstek - tabanGaz, -adim, adim);

    if (fabsf(aci) > ACI_SINIR) {
      arizaVer(A_ACI);
    } else if (tabanGaz < ROLANTI_ESIK) {
      motorDurdur(); pT = iT = dT = 0;
    } else {
      float e = hedef - aci;
      pT = kp * e;
      iT = constrain(iT + ki * e * dt, -I_SINIR, I_SINIR);
      dT = -kd * hiz;                           // olcum uzerinden turev: hedef degisince sicrama yok
      float u = constrain(pT + iT + dT, -PID_CIKIS_SINIR, PID_CIKIS_SINIR);
      motorYaz(tabanGaz - KARISIM_YON * u, tabanGaz + KARISIM_YON * u);
    }
  } else if (durum == TEST) {
    motorYaz(testMotor == 'L' ? testGaz : 0, testMotor == 'R' ? testGaz : 0);
  } else if (durum == ESC_KAL) {
    escYaz(escKalUs, escKalUs);                 // %70 siniri bilerek atlanir: ESC'ye tam araligi ogretiyoruz
    mSol = mSag = (escKalUs - ESC_MIN_US) * 100.0f / (ESC_MAX_US - ESC_MIN_US);
  } else {
    motorDurdur();
  }

  // --- telemetri
  if (millis() - hzBasla >= 1000) { olculenHz = donguSay; donguSay = 0; hzBasla += 1000; }
  static uint8_t say = 0;
  if (++say >= DONGU_HZ / TELEMETRI_HZ) {
    say = 0;
    // D,zaman_ms,hedef,aci,hiz,sol,sag,P,I,D,durum,ariza,hz,taban_gaz
    yaz("D,%lu,%.2f,%.2f,%.1f,%.1f,%.1f,%.2f,%.2f,%.2f,%u,%u,%lu,%.1f\n",
                  (unsigned long)millis(), hedef, aci, hiz, mSol, mSag, pT, iT, dT,
                  durum, ariza, (unsigned long)olculenHz, tabanGaz);
#if PIL_OLCUM
    // B,pil_volt: saniyede 2 kez, suzulmus
    static float pilV = -1; static uint8_t pilSay = 0;
    float v = analogReadMilliVolts(PIN_PIL) * 0.001f * (PIL_UST_KOHM + PIL_ALT_KOHM) / PIL_ALT_KOHM * PIL_KAL;
    pilV = pilV < 0 ? v : pilV + 0.1f * (v - pilV);  // ~0,2 s zaman sabiti
    if (++pilSay >= TELEMETRI_HZ / 2) { pilSay = 0; yaz("B,%.2f\n", pilV); }
#endif
  }
}
