#pragma once
// Arayuz haberlesmesi: USB seri port ve (WIFI_ETKIN ise) ESP32'nin actigi WiFi agi uzerinden TCP.
// Iki kanal ayni metin protokolunu tasir. Agin islerini ayri bir gorev (cekirdek 0) yapar;
// kontrol dongusu WiFi yuzunden hicbir zaman beklemez: dolu tamponda telemetri satiri atilir.
#include <Arduino.h>

void iletisimBaslat();
// Bir satir yazar (printf bicimi, sonunda '\n' olmali): seri porta ve bagli WiFi istemcisine.
void yaz(const char *bicim, ...) __attribute__((format(printf, 1, 2)));
// Seri porttan ya da WiFi'dan gelen bir komut satiri varsa 'cikis'a kopyalar ve true doner.
bool komutAl(char *cikis, size_t boy);
