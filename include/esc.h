#pragma once
#include <Arduino.h>

// ESC sinyali MCPWM donanimiyla uretilir. Yazma beklemez: yeni deger bir sonraki periyot basinda uygulanir.
// (ESP32Servo/LEDC her yazista bir periyot bekledigi icin 50 Hz'de dongu 25 Hz'e dusuyordu.)
bool escBaslat(int pinSol, int pinSag, uint32_t hz, uint32_t baslangicUs);
void escYaz(uint32_t solUs, uint32_t sagUs);
