#pragma once
// ---------- Pin plani (baglanti semasi ile ayni) ----------
#define PIN_ESC_SOL   25
#define PIN_ESC_SAG   26
#define PIN_SDA       21
#define PIN_SCL       22

// ---------- Pil gerilimi (pil + -> 100k -> PIN_PIL -> 22k -> GND) ----------
#define PIL_OLCUM     1      // 0: bolucu takili degil
#define PIN_PIL       34     // ADC1 olmali: WiFi acikken ADC2 pinleri okunamaz
#define PIL_UST_KOHM  100.0f // pil + ile PIN_PIL arasi
#define PIL_ALT_KOHM  22.0f  // PIN_PIL ile GND arasi (3S'de bile pin 2,3 V'u gecmez)
#define PIL_KAL       1.000f // multimetreyle karsilastirip ince ayar: gercek / okunan

// ---------- Seri haberlesme ----------
#define SERI_BAUD     460800 // arayuz ile ayni olmali (gui/seri.py)
#define TELEMETRI_HZ  50     // ESP32 -> bilgisayar veri hizi

// ---------- Kablosuz (ESP32 kendi WiFi agini acar, arayuz 192.168.4.1:WIFI_PORT'a baglanir) ----------
#define WIFI_ETKIN    1      // 0: yalnizca USB
#define WIFI_KANAL    6
#define WIFI_PORT     3333   // arayuz ile ayni olmali (gui/seri.py)
#define WIFI_AD       "PID-Denge"
#define WIFI_SIFRE    "9rj3sh32nh" // en az 8 karakter (WPA2)

// ---------- ESC ----------
#define ESC_MIN_US    1000   // durma
#define ESC_MAX_US    2000   // tam gaz
#define ESC_HZ        400    // ESC sinyal frekansi (50 Hz = 20 ms gecikme; 400 Hz = 2,5 ms)
#define GAZ_SINIR     0.70f  // 3S: yazilimda en fazla %70
#define GAZ_MAX_YUZDE (GAZ_SINIR * 100.0f)
#define GAZ_RAMPA     40.0f  // taban gaz en fazla bu kadar %/s degisir (ani sicrama olmasin)
#define ROLANTI_ESIK  1.0f   // taban gaz bunun altindaysa motorlar duruk, PID calismaz
#define TEST_GAZ_MAX  20.0f  // test modunda (pervanesiz) en fazla gaz %
#define ESC_KAL_SURE_MS 60000 // ESC kalibrasyonu en fazla bu kadar acik kalir, sonra sinyal en dusuge iner

// ---------- MPU6050 ----------
#define MPU_ADDR      0x68   // AD0 bos
#define DONGU_HZ      250    // kontrol dongusu frekansi
#define FILTRE_A      0.98f  // tamamlayici filtre: gyro agirligi
#define IMU_HATA_LIMIT 10    // ard arda bu kadar okuma hatasi -> ARIZA (IMU yok)

// ---------- MPU6050 montaj yonu ----------
// MONTAJ_B: kolun pivot ekseni kartin X ekseni boyunca (ilk kullanilan yon).
// MONTAJ_A: kart, ustten bakinca Z ekseni etrafinda 90 derece dondurulmus; pivot ekseni kartin Y ekseni boyunca.
#define MONTAJ_A      0
#define MONTAJ_B      1
#define IMU_MONTAJ    MONTAJ_A
// Kart 90 derece hangi yone dondurulduyse aci isareti ona gore degisir. Kolun SAG tarafi
// asagi inince aci Montaj B'deki ile ayni isarette degilse -1 yap. (Aci ve gyro birlikte cevrilir.)
#define IMU_ACI_YON   1

// ---------- PID ----------
#define HEDEF_SINIR   15.0f  // hedef aci +-15 derece
#define PID_CIKIS_SINIR 30.0f // PID duzeltmesi en fazla +-%30
#define I_SINIR       15.0f  // integral terimi en fazla +-%15 (windup onleme)
#define KARISIM_YON   1      // aci artinca yanlis motor hizlaniyorsa -1 yap
#define KP_VARSAYILAN 0.50f
#define KI_VARSAYILAN 0.00f
#define KD_VARSAYILAN 0.10f

// ---------- Guvenlik ----------
#define SINYAL_ZAMAN_ASIMI_MS 300  // bu surede "buradayim" gelmezse motorlar durur
#define ACI_SINIR     35.0f        // aci bunu gecerse otomatik DISARM (ARIZA)
