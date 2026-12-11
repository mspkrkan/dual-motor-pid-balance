#include "iletisim.h"
#include <stdarg.h>
#include <WiFi.h>
#include <freertos/message_buffer.h>
#include "config.h"

static const size_t SATIR_MAX = 160;

#if WIFI_ETKIN
static MessageBufferHandle_t giden = nullptr;   // dongu -> ag gorevi (telemetri, cevaplar)
static MessageBufferHandle_t gelen = nullptr;   // ag gorevi -> dongu (komutlar)
static WiFiServer sunucu(WIFI_PORT);
static volatile bool istemciVar = false;

// Ag gorevi: tek istemci kabul eder (yeni gelen eskisinin yerini alir), komut satirlarini
// 'gelen'e koyar, 'giden'deki satirlari toplu halde istemciye yazar.
static void agGorevi(void *) {
  WiFiClient istemci;
  char satir[64]; uint8_t n = 0; bool tasti = false;
  static char paket[1024];

  for (;;) {
    if (sunucu.hasClient()) {
      WiFiClient yeni = sunucu.accept();
      if (istemci) istemci.stop();
      istemci = yeni;
      istemci.setNoDelay(true);
      n = 0; tasti = false;
      while (xMessageBufferReceive(giden, paket, sizeof(paket), 0)) {}   // eski birikmis satirlar
      istemciVar = true;
    }
    if (istemciVar && !istemci.connected()) {
      istemci.stop();
      istemciVar = false;                       // komut gelmez -> dongudeki bekci motorlari durdurur
    }

    while (istemciVar && istemci.available()) {
      char c = istemci.read();
      if (c == '\n' || c == '\r') {
        if (n && !tasti) xMessageBufferSend(gelen, satir, n, 0);
        n = 0; tasti = false;
      } else if (n < sizeof(satir) - 1) satir[n++] = c;   // komutAl tamponuna sigsin
      else tasti = true;                        // cok uzun satir: at
    }

    // Bekleyen satirlari tek pakette gonder (2 ms'de bir uyanir)
    size_t dolu = xMessageBufferReceive(giden, paket, sizeof(paket), pdMS_TO_TICKS(2));
    while (dolu && dolu + SATIR_MAX <= sizeof(paket)) {
      size_t m = xMessageBufferReceive(giden, paket + dolu, sizeof(paket) - dolu, 0);
      if (!m) break;
      dolu += m;
    }
    if (dolu && istemciVar) istemci.write((const uint8_t *)paket, dolu);
  }
}
#endif

void iletisimBaslat() {
  Serial.setTxBufferSize(1024);
  Serial.begin(SERI_BAUD);
#if WIFI_ETKIN
  giden = xMessageBufferCreate(4096);
  gelen = xMessageBufferCreate(512);
  WiFi.mode(WIFI_AP);
  WiFi.softAP(WIFI_AD, WIFI_SIFRE, WIFI_KANAL, 0, 1);   // ayni anda tek cihaz baglanabilir
  WiFi.setSleep(false);                                  // guc tasarrufu gecikmeyi artirir
  sunucu.begin();
  sunucu.setNoDelay(true);
  xTaskCreatePinnedToCore(agGorevi, "ag", 4096, nullptr, 1, nullptr, 0);   // dongu cekirdek 1'de
#endif
}

void yaz(const char *bicim, ...) {
  char s[SATIR_MAX];
  va_list ap;
  va_start(ap, bicim);
  int n = vsnprintf(s, sizeof(s), bicim, ap);
  va_end(ap);
  if (n <= 0) return;
  if (n >= (int)sizeof(s)) n = sizeof(s) - 1;
  Serial.write((const uint8_t *)s, n);
#if WIFI_ETKIN
  if (istemciVar) xMessageBufferSend(giden, s, n, 0);    // yer yoksa beklemeden atilir
#endif
}

bool komutAl(char *cikis, size_t boy) {
  static char satir[64]; static uint8_t n = 0; static bool tasti = false;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      bool tamam = n && !tasti;
      if (tamam) { satir[n] = 0; strlcpy(cikis, satir, boy); }
      n = 0; tasti = false;
      if (tamam) return true;
    } else if (n < sizeof(satir) - 1) satir[n++] = c;
    else tasti = true;                          // cok uzun satir: at
  }
#if WIFI_ETKIN
  size_t m = xMessageBufferReceive(gelen, cikis, boy - 1, 0);
  if (m) { cikis[m] = 0; return true; }
#endif
  return false;
}
