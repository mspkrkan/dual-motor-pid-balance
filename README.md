# PID_Drone_FC
Iki motorlu PID test duzenegi - ESP32 + MPU6050 + 2x ESC/A2212.

## Durum
- Adim 1: MPU6050 okuma - donanimda dogrulandi.
- Adim 2: Arayuz + ESP32 haberlesme, PID, guvenlik - yazildi, platform gelince donanimda test edilecek.

## Arayuz
`gui/calistir.command` dosyasina cift tiklayin. Ilk calistirmada Python ortami `~/.venvs/pid_drone_fc`
klasorune kurulur. Ortam bilerek projenin DISINDA: Masaustu iCloud ile eslendigi icin iCloud `.venv`
icindeki dosyalari gizli isaretliyor ve Qt acilmiyor. Anaconda Python'u da kullanilmaz (qt.conf cakismasi).

Seri monitor ile arayuz ayni anda acik olamaz (port mesgul olur).

## Ilk deneme sirasi (pervaneler SOKULU)
1. Kodu yukle, arayuzden baglan. Durum KILITLI, aci degerleri akmali.
2. Kol yatayken "IMU kalibrasyonu yap".
3. Test modu: her motoru tek tek dondur, dogru motor mu ve yonu dogru mu kontrol et.
4. ARM, gazi biraz ver, kolu elle eg: kalkan tarafin motoru yavaslamali, alcalan tarafinki hizlanmali.
   Tersiyse `include/config.h` icinde `KARISIM_YON` degerini -1 yap.
5. Ancak bundan sonra pervaneleri tak.

## Protokol (USB seri, 460800 baud, satir sonu \n)
ESP32 -> bilgisayar
- `D,zaman_ms,hedef,aci,hiz,sol,sag,P,I,D,durum,ariza,dongu_hz,taban_gaz` (50 Hz)
  - durum: 0 KILITLI, 1 AKTIF, 2 ARIZA, 3 TEST
  - ariza: 0 yok, 1 IMU yok, 2 baglanti koptu, 3 aci siniri asildi
- `G,kp,ki,kd` kazanclar
- `A,komut,OK` veya `A,komut,HATA,neden` komut cevabi
- `I,metin` bilgi

Bilgisayar -> ESP32
| Komut | Anlami |
|---|---|
| `H` | buradayim sinyali (saniyede 10). 300 ms gelmezse motorlar durur |
| `ARM` / `DISARM` / `STOP` | ARM sadece gaz %0 iken. DISARM/STOP ariza durumunu da temizler |
| `THR x` | taban gaz %, 0-70 (ESP32 tarafinda 40 %/s rampa) |
| `SET x` | hedef aci, -15..+15 derece |
| `PID kp ki kd` | kazanclari uygula |
| `SAVE` / `GET` | kazanclari karta kaydet / oku |
| `CAL` | gyro ofseti + yatay sifir, karta kaydedilir |
| `TEST L x` / `TEST R x` / `TEST 0` | pervanesiz motor testi, en fazla %20 |

Guvenlik ESP32 tarafinda: sinyal kesilirse, aci +-35 dereceyi gecerse veya IMU okunamazsa motorlar durur ve ARIZA'ya gecilir.
