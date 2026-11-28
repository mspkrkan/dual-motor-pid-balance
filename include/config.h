#pragma once
// ---------- Pin plani (baglanti semasi ile ayni) ----------
#define PIN_ESC_SOL   25
#define PIN_ESC_SAG   26
#define PIN_SDA       21
#define PIN_SCL       22

// ---------- Seri haberlesme ----------
#define SERI_BAUD     460800 // arayuz ile ayni olmali (gui/seri.py)
#define TELEMETRI_HZ  50     // ESP32 -> bilgisayar veri hizi

// ---------- ESC ----------
#define ESC_MIN_US    1000   // durma
#define ESC_MAX_US    2000   // tam gaz
#define ESC_HZ        50     // ESC sinyal frekansi. ESC'n destekliyorsa 400'e cikarilabilir.
#define GAZ_SINIR     0.70f  // 3S: yazilimda en fazla %70
#define GAZ_MAX_YUZDE (GAZ_SINIR * 100.0f)
#define GAZ_RAMPA     40.0f  // taban gaz en fazla bu kadar %/s degisir (ani sicrama olmasin)
#define ROLANTI_ESIK  1.0f   // taban gaz bunun altindaysa motorlar duruk, PID calismaz
#define TEST_GAZ_MAX  20.0f  // test modunda (pervanesiz) en fazla gaz %

// ---------- MPU6050 ----------
#define MPU_ADDR      0x68   // AD0 bos
#define DONGU_HZ      250    // kontrol dongusu frekansi
#define FILTRE_A      0.98f  // tamamlayici filtre: gyro agirligi
#define IMU_HATA_LIMIT 10    // ard arda bu kadar okuma hatasi -> ARIZA (IMU yok)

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
