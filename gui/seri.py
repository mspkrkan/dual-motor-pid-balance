"""ESP32 ile haberlesme: USB seri port ya da ESP32'nin WiFi agi uzerinden TCP.
Okuma ayri bir is parcaciginda yapilir, sonuclar Qt sinyalleriyle gelir."""
import socket
import threading

import serial
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal

BAUD = 460800  # include/config.h -> SERI_BAUD ile ayni olmali

# ESP32 kendi agini acar (include/config.h -> WIFI_PORT, ag adi include/wifi_gizli.h)
WIFI_AG = "PID-Denge"
WIFI_ADRES = ("192.168.4.1", 3333)
WIFI = "wifi"  # port listesinde WiFi seceneginin anahtari


class _Tcp:
    """Seri portun kullanilan kismiyla ayni arayuz: oku / write / close."""

    def __init__(self, adres):
        self._s = socket.create_connection(adres, timeout=3)
        self._s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # komutlar beklemeden gitsin
        self._s.settimeout(0.3)
        self.is_open = True

    def oku(self):
        try:
            veri = self._s.recv(4096)
        except socket.timeout:
            return b""
        if not veri:
            raise OSError("ESP32 baglantiyi kapatti")
        return veri

    def write(self, veri):
        self._s.sendall(veri)

    def close(self):
        self.is_open = False
        self._s.close()


class _Seri(serial.Serial):
    def oku(self):
        return self.read(self.in_waiting or 1)


def port_secenekleri():
    """(gorunen ad, anahtar) listesi: once USB portlari, en sonda WiFi."""
    usb = sorted(serial.tools.list_ports.comports(), key=lambda p: "usb" not in p.device.lower())
    return [(p.device.replace("/dev/", ""), p.device) for p in usb] + [(f"WiFi · {WIFI_AG}", WIFI)]


def gorunen_ad(anahtar):
    return f"WiFi · {WIFI_AG}" if anahtar == WIFI else anahtar.replace("/dev/", "")


# D,zaman_ms,hedef,aci,hiz,sol,sag,P,I,D,durum,ariza,hz,taban_gaz
ALANLAR = ("t", "hedef", "aci", "hiz", "sol", "sag", "p", "i", "d", "durum", "ariza", "hz", "gaz")
TAMSAYI = {"t", "durum", "ariza", "hz"}


class SeriBaglanti(QObject):
    telemetri = Signal(dict)
    kazanc = Signal(float, float, float)
    pil = Signal(float)                # volt
    cevap = Signal(str, bool, str)     # komut, basarili, neden
    bilgi = Signal(str)
    koptu = Signal(str)

    def __init__(self):
        super().__init__()
        self._port = None
        self._is = None
        self._calisiyor = False
        self._yazma_kilidi = threading.Lock()

    @property
    def bagli(self):
        return self._port is not None and self._port.is_open

    @property
    def kablosuz(self):
        return isinstance(self._port, _Tcp)

    def baglan(self, ad):
        self._port = _Tcp(WIFI_ADRES) if ad == WIFI else _Seri(ad, BAUD, timeout=0.1, write_timeout=0.2)
        self._calisiyor = True
        self._is = threading.Thread(target=self._oku, daemon=True)
        self._is.start()

    def kes(self):
        self._calisiyor = False
        if self._is:
            self._is.join(timeout=1)
        if self._port:
            try:
                self._port.close()
            except (serial.SerialException, OSError):
                pass
        self._port = None

    def gonder(self, satir):
        if not self.bagli:
            return False
        try:
            with self._yazma_kilidi:
                self._port.write((satir + "\n").encode())
            return True
        except (serial.SerialException, OSError) as e:
            self._kopma(str(e))
            return False

    def _kopma(self, neden):
        if self._calisiyor:
            self._calisiyor = False
            self.koptu.emit(neden)

    def _oku(self):
        tampon = b""
        while self._calisiyor:
            try:
                veri = self._port.oku()
            except (serial.SerialException, OSError, TypeError) as e:
                self._kopma(str(e))
                return
            tampon += veri
            while b"\n" in tampon:
                satir, tampon = tampon.split(b"\n", 1)
                self._isle(satir.decode(errors="replace").strip())
            if len(tampon) > 4096:
                tampon = b""

    def _isle(self, satir):
        parca = satir.split(",")
        tur = parca[0]
        try:
            if tur == "D" and len(parca) == len(ALANLAR) + 1:
                self.telemetri.emit({ad: (int(v) if ad in TAMSAYI else float(v))
                                     for ad, v in zip(ALANLAR, parca[1:])})
            elif tur == "G" and len(parca) == 4:
                self.kazanc.emit(float(parca[1]), float(parca[2]), float(parca[3]))
            elif tur == "A" and len(parca) >= 3:
                self.cevap.emit(parca[1], parca[2] == "OK", ",".join(parca[3:]))
            elif tur == "B" and len(parca) == 2:
                self.pil.emit(float(parca[1]))
            elif tur == "I":
                self.bilgi.emit(satir[2:])
        except ValueError:
            pass  # bozuk satir (acilis sirasinda olabilir)
