#pragma once
#include <Arduino.h>

// MPU6050'yi baslatir. Sensor yanit verirse true.
bool imuBaslat();

// Tek olcum: ivmeden hesaplanan roll (derece) ve gyro hizi (derece/s, ofset cikarilmis).
bool imuOku(float &ivmeRoll, float &hiz);

// Hareketsizken ~1 s olcum alir: gyro ofsetini ayarlar, ortalama ivme roll'unu dondurur.
// Sensor okunamazsa veya duzenek hareket ediyorsa false.
bool imuKalibre(float &ortRoll);

float imuGyroOfset();
void imuGyroOfsetAyarla(float ofs);

// config.h'deki montaj yonu + isaret. Kayitli kalibrasyon baska montajda yapildiysa kullanilmaz.
uint8_t imuMontajKodu();
