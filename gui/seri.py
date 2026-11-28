"""ESP32 ile seri haberlesme. Okuma ayri bir is parcaciginda yapilir, sonuclar Qt sinyalleriyle gelir."""
import threading

import serial
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal

BAUD = 460800  # include/config.h -> SERI_BAUD ile ayni olmali

# D,zaman_ms,hedef,aci,hiz,sol,sag,P,I,D,durum,ariza,hz,taban_gaz
ALANLAR = ("t", "hedef", "aci", "hiz", "sol", "sag", "p", "i", "d", "durum", "ariza", "hz", "gaz")
TAMSAYI = {"t", "durum", "ariza", "hz"}


class SeriBaglanti(QObject):
    telemetri = Signal(dict)
    kazanc = Signal(float, float, float)
    cevap = Signal(str, bool, str)     # komut, basarili, neden
    bilgi = Signal(str)
    koptu = Signal(str)

    def __init__(self):
        super().__init__()
        self._port = None
        self._is = None
        self._calisiyor = False
        self._yazma_kilidi = threading.Lock()

    @staticmethod
    def portlar():
        return [(p.device, p.description) for p in serial.tools.list_ports.comports()]

    @property
    def bagli(self):
        return self._port is not None and self._port.is_open

    def baglan(self, ad):
        self._port = serial.Serial(ad, BAUD, timeout=0.1, write_timeout=0.2)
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
            except serial.SerialException:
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
                veri = self._port.read(self._port.in_waiting or 1)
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
            elif tur == "I":
                self.bilgi.emit(satir[2:])
        except ValueError:
            pass  # bozuk satir (acilis sirasinda olabilir)
