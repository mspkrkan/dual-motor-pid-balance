"""PID Yer Istasyonu. Calistirma: gui/calistir.command"""
import csv
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import pyqtgraph as pg
import serial
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QButtonGroup, QCheckBox, QComboBox,
                               QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

import tema as T
from adim_testi import AdimTesti
from bilesenler import GazSurgusu, Joystick, PilSimgesi, SayiKarti, YatisGostergesi, kart, mono, soluk
from seri import ALANLAR, BAUD, WIFI, WIFI_AG, SeriBaglanti, gorunen_ad, port_secenekleri

# Bu sinirlar include/config.h ile ayni. Asil denetim ESP32 tarafinda yapilir.
GAZ_MAX = 70
HEDEF_SINIR = 15
TEST_GAZ_MAX = 20
ACI_SINIR = 35

TELEMETRI_HZ = 50
EN_UZUN_PENCERE_S = 30
SINYAL_MS = 100         # "buradayim" sinyali araligi (saniyede 10)
VERI_YOK_S = 0.5
OK_HIZI = 30.0          # klavye oklariyla hedef aci degisim hizi, derece/s
# LiPo hucre gerilimi -> kalan yuzde (dinlenme degerleri; yuk altinda gerilim duser, yuzde de dusuk gorunur)
LIPO_EGRI = ((3.27, 0), (3.61, 5), (3.69, 10), (3.71, 15), (3.73, 20), (3.75, 25), (3.77, 30), (3.79, 35),
             (3.80, 40), (3.82, 45), (3.84, 50), (3.85, 55), (3.87, 60), (3.91, 65), (3.95, 70), (3.98, 75),
             (4.02, 80), (4.08, 85), (4.11, 90), (4.15, 95), (4.20, 100))
PIL_YOK_V = 5.0         # bunun alti: pil takili degil (yalnizca USB)
PIL_ZAYIF_YUZDE = 20
KAYIT_DIZINI = Path(__file__).resolve().parent.parent / "kayitlar"

KILITLI, AKTIF, ARIZA_D, TEST, ESC_KAL = 0, 1, 2, 3, 4
DURUM = {None: "BAĞLI DEĞİL", KILITLI: "KİLİTLİ", AKTIF: "AKTİF", ARIZA_D: "ARIZA", TEST: "TEST",
         ESC_KAL: "ESC KAL."}
DURUM_ACIKLAMA = {None: "karta bağlanın", KILITLI: "motorlar kapalı", AKTIF: "kontrol döngüsü çalışıyor",
                  TEST: "motor testi", ESC_KAL: "ESC gaz kalibrasyonu"}
ARIZA = {0: "", 1: "IMU yok", 2: "bağlantı koptu", 3: "açı sınırı aşıldı (±35°)"}
# durum: (yazi, kenar, zemin)
DURUM_RENK = {None: ("#94a3b8", "#334155", "#151a21"), KILITLI: ("#cbd5e1", "#334155", "#151a21"),
              AKTIF: (T.YESIL_ACIK, "#166534", "#0d2016"), ARIZA_D: (T.KIRMIZI_ACIK, "#b91c1c", "#2a0f12"),
              TEST: (T.AMBER, "#b45309", "#271a07"), ESC_KAL: (T.AMBER, "#b45309", "#271a07")}

KOMUT_AD = {"ARM": "Kilit açıldı", "DISARM": "Kilitlendi", "STOP": "Acil durdurma", "PID": "PID uygulandı",
            "SAVE": "Karta kaydedildi", "CAL": "IMU kalibrasyonu", "TEST": "Motor testi", "THR": "Gaz",
            "ESCCAL": "ESC kalibrasyonu"}
NEDEN = {"kalibrasyon baslamadi": "kalibrasyon başlamadı", "once DISARM": "önce kilitleyin", "gaz %0 olmali": "taban gaz %0 olmalı",
         "IMU okunmuyor": "IMU okunmuyor", "aci sinir disinda": "açı ±35° dışında",
         "ESC sinyali yok": "ESC sinyali yok", "AKTIF degil": "kilit açık değil",
         "IMU hala yok": "IMU hâlâ okunmuyor", "sadece KILITLI iken": "yalnızca KİLİTLİ iken",
         "gecersiz deger": "geçersiz değer", "MPU6050 yanit vermiyor": "MPU6050 yanıt vermiyor",
         "duzenek hareketli veya sensor okunmuyor": "düzenek hareketli veya sensör okunmuyor"}


def pil_durumu(volt):
    """(hucre sayisi, kalan %) ya da pil takili degilse None. 2S en fazla 8,4 V; 3S en az ~9 V."""
    if volt < PIL_YOK_V:
        return None
    hucre = 3 if volt > 8.8 else 2
    v = volt / hucre
    if v <= LIPO_EGRI[0][0]:
        return hucre, 0.0
    for (v0, y0), (v1, y1) in zip(LIPO_EGRI, LIPO_EGRI[1:]):
        if v <= v1:
            return hucre, y0 + (y1 - y0) * (v - v0) / (v1 - v0)
    return hucre, 100.0


def _sayi(v, basamak, isaret=False):
    """Turkce ondalik virgul; -0,0 yerine 0,0."""
    v = round(v, basamak) + 0.0
    s = f"{v:+.{basamak}f}" if isaret and v != 0 else f"{v:.{basamak}f}"
    return s.replace(".", ",")


def _renkli_dugme(yazi, kenar, zemin, boyut=15):
    return (f"QPushButton{{background:{zemin};border:1px solid {kenar};color:{yazi};font-size:{boyut}px;"
            f"font-weight:700;border-radius:8px;padding:8px 12px}}"
            f"QPushButton:hover{{border-color:{yazi}}}"
            f"QPushButton:disabled{{background:{T.KART};border-color:#1c222a;color:#4b5563}}")


class PortKutusu(QComboBox):
    """Acilinca port listesini yeniler."""

    def showPopup(self):
        secili = self.currentData()
        self.clear()
        for ad, anahtar in port_secenekleri():
            self.addItem(ad, anahtar)
        if secili:
            i = self.findData(secili)
            if i >= 0:
                self.setCurrentIndex(i)
        super().showPopup()


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PID Yer İstasyonu")
        self.resize(1440, 940)
        self.setMinimumSize(1280, 820)

        self.seri = SeriBaglanti()
        self.seri.telemetri.connect(self._telemetri)
        self.seri.kazanc.connect(self._kazanc_geldi)
        self.seri.pil.connect(self._pil_geldi)
        self.seri.cevap.connect(self._cevap)
        self.seri.bilgi.connect(lambda s: self._log(f"ESP32: {s}"))
        self.seri.koptu.connect(self._koptu)

        self.durum = None
        self.ariza = 0
        self.son = {}
        self.son_veri = None
        self.pil_v = None
        self.pil_uyarildi = False
        self.kazanclar = (None, None, None)
        self.tampon = deque(maxlen=EN_UZUN_PENCERE_S * TELEMETRI_HZ + 50)
        self.pencere_s = 10
        self.duraklat = False
        self.kayit = None
        self.kayit_basla = None
        self.adim = None
        self.adim_hedef = None
        self.ok_yon = 0

        pg.setConfigOptions(antialias=True, background=T.KART, foreground=T.SOLUK)
        govde = QWidget()
        govde.setObjectName("govde")
        ana = QVBoxLayout(govde)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(0)
        ana.addWidget(self._ust_bar())
        icerik = QHBoxLayout()
        icerik.setContentsMargins(20, 18, 20, 18)
        icerik.setSpacing(16)
        icerik.addWidget(self._sol_sutun())
        icerik.addWidget(self._orta_sutun(), 1)
        icerik.addWidget(self._sag_sutun())
        ana.addLayout(icerik, 1)
        self.setCentralWidget(govde)

        self._zamanlayici(SINYAL_MS, self._sinyal_gonder)
        self._zamanlayici(33, self._ekrani_yenile)
        self._zamanlayici(200, self._sayilari_yenile)
        self._zamanlayici(20, self._ok_adimi)
        self._zamanlayici(250, self._durum_denetle)

        self._port_listesini_doldur()
        self._pid_eslesme_guncelle()
        self._pencere_sec(10)
        self._kontrolleri_guncelle()
        QApplication.instance().installEventFilter(self)

    def _zamanlayici(self, ms, fn):
        t = QTimer(self)
        t.timeout.connect(fn)
        t.start(ms)

    # ================================================================ ust cubuk
    def _ust_bar(self):
        bar = QFrame()
        bar.setObjectName("ustbar")
        bar.setFixedHeight(76)
        h = QHBoxLayout(bar)
        h.setContentsMargins(22, 12, 20, 12)
        h.setSpacing(20)

        baslik = QLabel("PID Yer İstasyonu")
        baslik.setStyleSheet("font-size:16px;font-weight:700")
        h.addWidget(baslik)

        # baglanti hapi
        hap = QFrame()
        hap.setObjectName("hap")
        hap.setStyleSheet(f"QFrame#hap{{background:{T.KART};border:1px solid {T.KENAR};border-radius:10px}}")
        hh = QHBoxLayout(hap)
        hh.setContentsMargins(12, 6, 8, 6)
        hh.setSpacing(10)
        self.baglanti_nokta = QLabel()
        self.baglanti_nokta.setFixedSize(8, 8)
        self.port_kutu = PortKutusu()
        self.port_kutu.setMinimumWidth(170)
        self.port_kutu.setStyleSheet("padding:4px 8px;font-size:13px")
        self.port_yazi = mono("", 13)
        self.baglanti_yazi = QLabel()
        self.baglanti_yazi.setObjectName("soluk")
        self.baglan_btn = QPushButton("Bağlan")
        self.baglan_btn.setObjectName("kucuk")
        self.baglan_btn.setFocusPolicy(Qt.NoFocus)
        self.baglan_btn.clicked.connect(self._baglan_tikla)
        for w in (self.baglanti_nokta, self.port_kutu, self.port_yazi, self.baglanti_yazi, self.baglan_btn):
            hh.addWidget(w)
        h.addWidget(hap)

        # pil hapi
        self.pil_hap = QFrame()
        self.pil_hap.setObjectName("pilHap")
        self.pil_hap.setFixedWidth(190)          # durum degisince yanindakiler kaymasin
        ph = QHBoxLayout(self.pil_hap)
        ph.setContentsMargins(12, 6, 14, 6)
        ph.setSpacing(10)
        self.pil_simge = PilSimgesi()
        self.pil_yuzde = mono("—", 15)
        self.pil_ayrinti = QLabel()
        self.pil_ayrinti.setObjectName("soluk")
        for w in (self.pil_simge, self.pil_yuzde, self.pil_ayrinti):
            ph.addWidget(w)
        h.addWidget(self.pil_hap)

        # istatistikler
        self.ist = {}
        for ad, baslik in (("dongu", "Döngü"), ("kalp", "Kalp atışı"), ("kayip", "Paket kaybı")):
            v = QVBoxLayout()
            v.setSpacing(2)
            b = QLabel(baslik)
            b.setObjectName("soluk")
            d = mono("—", 13)
            v.addWidget(b)
            v.addWidget(d)
            h.addLayout(v)
            self.ist[ad] = d
        h.addStretch()

        # durum hapi
        self.durum_hap = QFrame()
        self.durum_hap.setObjectName("durumHap")
        self.durum_hap.setFixedHeight(46)
        dh = QHBoxLayout(self.durum_hap)
        dh.setContentsMargins(16, 0, 18, 0)
        dh.setSpacing(10)
        self.durum_nokta = QLabel()
        self.durum_nokta.setFixedSize(10, 10)
        self.durum_ad = QLabel()
        self.durum_aciklama = QLabel()
        for w in (self.durum_nokta, self.durum_ad, self.durum_aciklama):
            dh.addWidget(w)
        h.addWidget(self.durum_hap)

        # acil durdur
        self.stop_btn = QPushButton()
        self.stop_btn.setFixedHeight(50)
        self.stop_btn.setMinimumWidth(250)
        self.stop_btn.setFocusPolicy(Qt.NoFocus)
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setToolTip("Acil durdur (boşluk tuşu)")
        self.stop_btn.setStyleSheet(f"QPushButton{{background:#dc2626;border:2px solid {T.KIRMIZI_ACIK};"
                                    f"border-radius:10px}}QPushButton:hover{{background:#b91c1c}}"
                                    f"QPushButton:pressed{{background:#7f1d1d}}")
        sh = QHBoxLayout(self.stop_btn)
        sh.setContentsMargins(18, 0, 14, 0)
        y1 = QLabel("ACİL DURDUR")
        y1.setStyleSheet("color:white;font-size:17px;font-weight:800;letter-spacing:1px")
        y2 = QLabel("BOŞLUK")
        y2.setStyleSheet(f"color:white;font-family:{T.MONO};font-size:10px;font-weight:700;"
                         "border:1px solid rgba(255,255,255,0.55);border-radius:4px;padding:2px 6px")
        y2.setFixedHeight(20)
        for w in (y1, y2):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        sh.addWidget(y1)
        sh.addStretch()
        sh.addWidget(y2)
        self.stop_btn.clicked.connect(self.acil_durdur)
        h.addWidget(self.stop_btn)
        return bar

    # ================================================================ sol sutun
    def _sol_sutun(self):
        w = QWidget()
        w.setFixedWidth(290)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        f, k, _ = kart("UÇUŞ", "Kilit: gaz %0 iken")
        self.arm_btn = QPushButton()
        self.arm_btn.setFixedHeight(48)
        self.arm_btn.setFocusPolicy(Qt.NoFocus)
        self.arm_btn.clicked.connect(self._arm_tikla)
        k.addWidget(self.arm_btn)
        k.addSpacing(4)

        h = QHBoxLayout()
        h.addWidget(QLabel("Taban gaz"))
        h.addStretch()
        self.gaz_deger = mono("%0", 18)
        h.addWidget(self.gaz_deger)
        k.addLayout(h)
        self.gaz = GazSurgusu(GAZ_MAX)
        self.gaz.degisti.connect(self._gaz_degisti)
        k.addWidget(self.gaz)

        h = QHBoxLayout()
        h.addWidget(QLabel("Hedef açı"))
        h.addStretch()
        self.hedef_deger = mono("0,0°", 18, renk=T.TURUNCU)
        h.addWidget(self.hedef_deger)
        k.addLayout(h)
        self.joy = Joystick(HEDEF_SINIR)
        self.joy.degisti.connect(self._hedef_degisti)
        k.addWidget(self.joy)
        k.addWidget(soluk("← →  basılı tut · bırakınca 0°"))
        v.addWidget(f)

        f, k, _ = kart("YATIŞ GÖSTERGESİ")
        self.gosterge = YatisGostergesi()
        k.addWidget(self.gosterge, 1)
        h = QHBoxLayout()
        a = QLabel(f'<span style="color:#f1f5f9">━</span>  Ölçülen')
        a.setObjectName("soluk")
        b = QLabel(f'<span style="color:{T.TURUNCU}">- - -</span>  Hedef')
        b.setObjectName("soluk")
        h.addWidget(a)
        h.addStretch()
        h.addWidget(b)
        k.addLayout(h)
        v.addWidget(f)
        v.addStretch()
        return w

    # ================================================================ orta sutun
    def _grafik(self, eksenli=True):
        p = pg.PlotWidget()
        p.setBackground(T.KART)
        pi = p.getPlotItem()
        pi.setMenuEnabled(False)
        pi.hideButtons()
        p.setMouseEnabled(x=False, y=False)
        if eksenli:
            yazi = QFont(T.MONO)
            yazi.setPointSize(10)
            for ad in ("left", "bottom"):
                ax = pi.getAxis(ad)
                ax.setPen(pg.mkPen(T.KENAR))
                ax.setTextPen(pg.mkPen(T.SOLUK))
                ax.setStyle(tickFont=yazi)
                ax.enableAutoSIPrefix(False)
            pi.getAxis("left").setWidth(38)
            pi.showGrid(x=True, y=True, alpha=0.08)
        else:
            pi.hideAxis("left")
            pi.hideAxis("bottom")
        return p

    def _orta_sutun(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        satir = QHBoxLayout()
        satir.setSpacing(12)
        self.kartlar = {}
        for ad, baslik, renk in (("aci", "Ölçülen açı", T.MAVI), ("hedef", "Hedef açı", T.TURUNCU),
                                 ("hata", "Hata", "#94a3b8"), ("hiz", "Açısal hız", T.MOR),
                                 ("sol", "Sol motor", T.CAMGOBEGI), ("sag", "Sağ motor", T.PEMBE)):
            self.kartlar[ad] = SayiKarti(baslik, renk)
            satir.addWidget(self.kartlar[ad])
        v.addLayout(satir)

        # buyuk aci grafigi
        f, k, _ = kart(bosluk=(16, 14, 16, 10))
        h = QHBoxLayout()
        b = QLabel("Yatış açısı")
        b.setStyleSheet("font-size:14px;font-weight:700")
        h.addWidget(b)
        h.addSpacing(14)
        for isaret, ad, renk in (("━", "Ölçülen", T.MAVI), ("- - -", "Hedef", T.TURUNCU)):
            l = QLabel(f'<span style="color:{renk}">{isaret}</span>  {ad}')
            l.setObjectName("soluk")
            h.addWidget(l)
            h.addSpacing(8)
        h.addStretch()
        secici = QFrame()
        secici.setObjectName("secici")
        secici.setStyleSheet(f"QFrame#secici{{background:{T.GIRDI};border-radius:8px}}"
                             f"QPushButton{{background:transparent;border:none;padding:5px 10px;color:{T.SOLUK};"
                             f"font-family:{T.MONO};font-size:12px}}"
                             f"QPushButton:checked{{background:#252e3a;color:{T.YAZI};border-radius:6px}}")
        sh = QHBoxLayout(secici)
        sh.setContentsMargins(3, 3, 3, 3)
        sh.setSpacing(2)
        self.pencere_grubu = QButtonGroup(self)
        for s in (5, 10, 30):
            d = QPushButton(f"{s} s")
            d.setCheckable(True)
            d.setFocusPolicy(Qt.NoFocus)
            d.clicked.connect(lambda _=False, s=s: self._pencere_sec(s))
            self.pencere_grubu.addButton(d, s)
            sh.addWidget(d)
        h.addWidget(secici)
        self.duraklat_btn = QPushButton("II")
        self.duraklat_btn.setCheckable(True)
        self.duraklat_btn.setFixedSize(36, 32)
        self.duraklat_btn.setFocusPolicy(Qt.NoFocus)
        self.duraklat_btn.setToolTip("Grafiği dondur / devam ettir")
        self.duraklat_btn.setStyleSheet("padding:0")
        self.duraklat_btn.toggled.connect(self._duraklat)
        h.addWidget(self.duraklat_btn)
        k.addLayout(h)

        self.aci_grafik = self._grafik()
        pi = self.aci_grafik.getPlotItem()
        for alt, ust in ((ACI_SINIR, 400), (-400, -ACI_SINIR)):
            pi.addItem(pg.LinearRegionItem(values=(alt, ust), orientation="horizontal", movable=False,
                                           brush=pg.mkBrush(239, 68, 68, 32), pen=pg.mkPen(None)))
        pi.addLine(y=0, pen=pg.mkPen("#2f3843", width=1))
        self.egriler = {
            "hedef": pi.plot(pen=pg.mkPen(T.TURUNCU, width=2, style=Qt.DashLine)),
            "aci": pi.plot(pen=pg.mkPen(T.MAVI, width=2)),
        }
        pi.getAxis("left").setTickSpacing(20, 10)
        k.addWidget(self.aci_grafik, 1)
        not_ = QLabel("Kırmızı bant: ±35° otomatik kilit sınırı")
        not_.setStyleSheet(f"color:{T.KIRMIZI_ACIK};font-size:11px")
        k.addWidget(not_)
        v.addWidget(f, 1)

        # kucuk grafikler
        satir = QHBoxLayout()
        satir.setSpacing(12)
        self.kucuk, self.kucuk_alt, self.kapali_yazi = {}, {}, {}
        for ad, baslik, egriler, aralik in (
                ("hiz", "Açısal hız", [("hiz", T.MOR)], (-100, 100)),
                ("motor", "Motor komutları", [("sol", T.CAMGOBEGI), ("sag", T.PEMBE)], (0, GAZ_MAX)),
                ("pid", "PID katkıları", [("p", T.MAVI), ("i", T.YESIL_ACIK), ("d", T.SARI)], (-10, 10))):
            f, k, _ = kart(bosluk=(14, 12, 14, 8))
            h = QHBoxLayout()
            b = QLabel(baslik)
            b.setStyleSheet("font-size:13px;font-weight:700")
            h.addWidget(b)
            h.addStretch()
            alt = QLabel()
            alt.setObjectName("soluk")
            alt.setTextFormat(Qt.RichText)
            h.addWidget(alt)
            k.addLayout(h)
            g = self._grafik(eksenli=False)
            g.setFixedHeight(110)
            gp = g.getPlotItem()
            gp.setYRange(*aralik, padding=0.05)
            if aralik[0] < 0:
                gp.addLine(y=0, pen=pg.mkPen("#2f3843", width=1))
            for e_ad, renk in egriler:
                self.egriler[e_ad] = gp.plot(pen=pg.mkPen(renk, width=1.6))
            if ad in ("motor", "pid"):
                t = pg.TextItem("motorlar kapalı" if ad == "motor" else "yalnızca AKTİF + gaz varken",
                                color=T.SOLUK2, anchor=(0.5, 0.5))
                yazi = QFont()
                yazi.setPointSize(11)
                t.setFont(yazi)
                gp.addItem(t)
                self.kapali_yazi[ad] = t
            k.addWidget(g)
            self.kucuk[ad] = g
            self.kucuk_alt[ad] = alt
            satir.addWidget(f)
        renkli = lambda r, m: f'<span style="color:{r}">{m}</span>'
        self.kucuk_alt["hiz"].setText("°/s · ±100")
        self.kucuk_alt["motor"].setText(f"{renkli(T.CAMGOBEGI, 'Sol')} · {renkli(T.PEMBE, 'Sağ')} · %0–70")
        self.kucuk_alt["pid"].setText(f"{renkli(T.MAVI, 'P')} · {renkli(T.YESIL_ACIK, 'I')} · "
                                      f"{renkli(T.SARI, 'D')}")
        v.addLayout(satir)
        return w

    # ================================================================ sag sutun
    def _sag_sutun(self):
        w = QWidget()
        w.setFixedWidth(310)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        f, k, _ = kart(bosluk=(12, 6, 12, 14))
        sekmeler = QTabWidget()
        sekmeler.tabBar().setExpanding(True)
        sekmeler.tabBar().setDrawBase(False)
        sekmeler.setFocusPolicy(Qt.NoFocus)
        sekmeler.addTab(self._pid_sekmesi(), "PID")
        sekmeler.addTab(self._adim_sekmesi(), "Adım testi")
        sekmeler.addTab(self._motor_sekmesi(), "Motor")
        sekmeler.addTab(self._imu_sekmesi(), "IMU")
        k.addWidget(sekmeler)
        v.addWidget(f)

        # son adim testi
        f, k, self.adim_baslik_sag = kart("SON ADIM TESTİ", "—")
        self.adim_baslik_sag.setStyleSheet(f"font-family:{T.MONO};font-size:12px;color:{T.SOLUK}")
        h = QHBoxLayout()
        h.setSpacing(8)
        self.adim_ozet = {}
        for ad, baslik in (("asim", "Aşım"), ("yer", "Yerleşme"), ("kalici", "Kalıcı hata")):
            kutu = QFrame()
            kutu.setObjectName("ozet")
            kutu.setStyleSheet(f"QFrame#ozet{{background:{T.GIRDI};border-radius:8px}}")
            kv = QVBoxLayout(kutu)
            kv.setContentsMargins(10, 8, 10, 8)
            kv.setSpacing(2)
            b = QLabel(baslik)
            b.setStyleSheet(f"color:{T.SOLUK};font-size:11px")
            d = mono("—", 15)
            kv.addWidget(b)
            kv.addWidget(d)
            h.addWidget(kutu)
            self.adim_ozet[ad] = d
        k.addLayout(h)
        h = QHBoxLayout()
        self.test_arti = QPushButton("Test +15°")
        self.test_eksi = QPushButton("Test −15°")
        for d, yon in ((self.test_arti, (1,)), (self.test_eksi, (-1,))):
            d.setFocusPolicy(Qt.NoFocus)
            d.setMinimumHeight(40)
            d.clicked.connect(lambda _=False, yon=yon: self._adim_tikla(yon))
            h.addWidget(d)
        k.addLayout(h)
        v.addWidget(f)

        # kayit + gunluk
        f, k, _ = kart()
        h = QHBoxLayout()
        self.kayit_btn = QPushButton("●  Kayda başla")
        self.kayit_btn.setFocusPolicy(Qt.NoFocus)
        self.kayit_btn.clicked.connect(self._kayit_tikla)
        h.addWidget(self.kayit_btn)
        h.addStretch()
        self.kayit_yazi = QLabel("CSV")
        self.kayit_yazi.setObjectName("soluk")
        h.addWidget(self.kayit_yazi)
        k.addLayout(h)
        self.gunluk = QPlainTextEdit()
        self.gunluk.setReadOnly(True)
        self.gunluk.setMaximumBlockCount(500)
        self.gunluk.setFocusPolicy(Qt.NoFocus)
        k.addWidget(self.gunluk, 1)
        v.addWidget(f, 1)
        return w

    def _sekme_govdesi(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 14, 4, 0)
        v.setSpacing(10)
        return w, v

    def _pid_sekmesi(self):
        w, v = self._sekme_govdesi()
        izgara = QGridLayout()
        izgara.setHorizontalSpacing(8)
        izgara.setVerticalSpacing(10)
        self.kazanc_kutulari = []
        for satir, (ad, renk, adim) in enumerate((("Kp", T.MAVI, 0.05), ("Ki", T.YESIL_ACIK, 0.01),
                                                   ("Kd", T.SARI, 0.01))):
            l = mono(ad, 14, renk=renk)
            l.setFixedWidth(30)
            k = QDoubleSpinBox()
            k.setRange(0, 50)
            k.setDecimals(3)
            k.setSingleStep(adim)
            k.setButtonSymbols(QAbstractSpinBox.NoButtons)
            k.setMinimumHeight(40)
            k.valueChanged.connect(self._pid_eslesme_guncelle)
            eksi, arti = QPushButton("−"), QPushButton("+")
            for d, fn in ((eksi, k.stepDown), (arti, k.stepUp)):
                d.setFixedSize(40, 40)
                d.setAutoRepeat(True)
                d.setFocusPolicy(Qt.NoFocus)
                d.setStyleSheet("font-size:18px;padding:0")
                d.clicked.connect(fn)
            izgara.addWidget(l, satir, 0)
            izgara.addWidget(k, satir, 1)
            izgara.addWidget(eksi, satir, 2)
            izgara.addWidget(arti, satir, 3)
            self.kazanc_kutulari.append(k)
        self.kp, self.ki, self.kd = self.kazanc_kutulari
        v.addLayout(izgara)
        h = QHBoxLayout()
        self.uygula_btn = QPushButton("Uygula")
        self.uygula_btn.setObjectName("birincil")
        self.uygula_btn.clicked.connect(self._pid_uygula)
        self.kaydet_btn = QPushButton("Karta kaydet")
        self.kaydet_btn.clicked.connect(self._pid_kaydet)
        for d in (self.uygula_btn, self.kaydet_btn):
            d.setMinimumHeight(42)
            d.setFocusPolicy(Qt.NoFocus)
            h.addWidget(d)
        v.addLayout(h)
        self.eslesme = QLabel()
        self.eslesme.setWordWrap(True)
        v.addWidget(self.eslesme)
        v.addStretch()
        return w

    def _adim_sekmesi(self):
        w, v = self._sekme_govdesi()
        h = QHBoxLayout()
        h.addWidget(QLabel("Basamak süresi"))
        h.addStretch()
        self.bekleme = QDoubleSpinBox()
        self.bekleme.setRange(2, 15)
        self.bekleme.setValue(4)
        self.bekleme.setDecimals(1)
        self.bekleme.setSuffix(" s")
        self.bekleme.setFixedWidth(90)
        h.addWidget(self.bekleme)
        v.addLayout(h)
        self.tam_test_btn = QPushButton()
        self.tam_test_btn.setFocusPolicy(Qt.NoFocus)
        self.tam_test_btn.clicked.connect(lambda: self._adim_tikla((1, -1)))
        v.addWidget(self.tam_test_btn)
        self.adim_ilerleme = QProgressBar()
        self.adim_ilerleme.setRange(0, 100)
        self.adim_ilerleme.setFixedHeight(8)
        v.addWidget(self.adim_ilerleme)
        self.adim_tablo = QTableWidget(4, 4)
        self.adim_tablo.setHorizontalHeaderLabels(["Geçiş", "Aşım", "Yerl. s", "Kalıcı °"])
        self.adim_tablo.verticalHeader().setVisible(False)
        self.adim_tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.adim_tablo.setEditTriggers(QTableWidget.NoEditTriggers)
        self.adim_tablo.setFocusPolicy(Qt.NoFocus)
        self.adim_tablo.setFixedHeight(146)
        v.addWidget(self.adim_tablo)
        v.addWidget(soluk("Kol havada dengedeyken başlatın. Yerleşme bandı: adımın %5'i; "
                          "kalıcı hata: basamağın son 1 s ortalaması."))
        v.addStretch()
        return w

    def _motor_sekmesi(self):
        w, v = self._sekme_govdesi()
        uyari = QLabel("Bu test yalnızca pervaneler SÖKÜLÜYKEN yapılır.")
        uyari.setWordWrap(True)
        uyari.setStyleSheet(f"color:{T.AMBER};font-weight:600")
        v.addWidget(uyari)
        self.pervane_chk = QCheckBox("Pervaneler söküldü")
        self.pervane_chk.setFocusPolicy(Qt.NoFocus)
        self.pervane_chk.toggled.connect(self._kontrolleri_guncelle)
        v.addWidget(self.pervane_chk)
        h = QHBoxLayout()
        h.addWidget(QLabel("Test gazı"))
        h.addStretch()
        self.test_gaz = QDoubleSpinBox()
        self.test_gaz.setRange(1, TEST_GAZ_MAX)
        self.test_gaz.setValue(8)
        self.test_gaz.setDecimals(0)
        self.test_gaz.setPrefix("%")
        self.test_gaz.setFixedWidth(90)
        h.addWidget(self.test_gaz)
        v.addLayout(h)
        h = QHBoxLayout()
        self.test_sol = QPushButton("Sol motor")
        self.test_sag = QPushButton("Sağ motor")
        for d, m in ((self.test_sol, "L"), (self.test_sag, "R")):
            d.setMinimumHeight(44)
            d.setFocusPolicy(Qt.NoFocus)
            d.pressed.connect(lambda m=m: self.seri.gonder(f"TEST {m} {self.test_gaz.value():.0f}"))
            d.released.connect(lambda: self.seri.gonder("TEST 0"))
            h.addWidget(d)
        v.addLayout(h)
        v.addWidget(soluk("Düğme basılı tutulduğu sürece motor döner. Doğru motorun ve doğru yönün "
                          f"döndüğünü kontrol edin. En fazla %{TEST_GAZ_MAX}."))
        v.addSpacing(6)
        self.esc_kal_btn = QPushButton("ESC gaz kalibrasyonu")
        self.esc_kal_btn.setMinimumHeight(40)
        self.esc_kal_btn.setFocusPolicy(Qt.NoFocus)
        self.esc_kal_btn.clicked.connect(self._esc_kalibrasyonu)
        v.addWidget(self.esc_kal_btn)
        v.addWidget(soluk("ESC'lere 1000–2000 µs aralığını öğretir; motor düşük gazda dönmeye başlamıyorsa "
                          "yapılır. İki ESC birlikte kalibre edilir."))
        v.addStretch()
        return w

    def _imu_sekmesi(self):
        w, v = self._sekme_govdesi()
        self.cal_btn = QPushButton("IMU kalibrasyonu yap")
        self.cal_btn.setMinimumHeight(44)
        self.cal_btn.setFocusPolicy(Qt.NoFocus)
        self.cal_btn.clicked.connect(self._kalibre_et)
        v.addWidget(self.cal_btn)
        v.addWidget(soluk("Kolu yatay ve hareketsiz tutun (~1 s). Gyro ofseti ölçülür ve bu konum yeni 0° "
                          "kabul edilir. Değerler karta kaydedilir."))
        v.addStretch()
        return w

    # ================================================================ durum ve etkinlik
    def _kontrolleri_guncelle(self):
        bagli = self.seri.bagli
        d = self.durum if bagli else None
        aktif = d == AKTIF

        notr = ("#e2e8f0", "#475569", "#1b222b")
        metin, renk = {None: ("KİLİDİ AÇ", None), KILITLI: ("KİLİDİ AÇ", (T.YESIL_ACIK, "#166534", "#0d2016")),
                       AKTIF: ("KİLİTLE", notr), ARIZA_D: ("ARIZAYI SIFIRLA", (T.AMBER, "#b45309", "#271a07")),
                       TEST: ("KİLİTLE", notr), ESC_KAL: ("KİLİTLE", notr)}[d]
        self.arm_btn.setText(metin)
        self.arm_btn.setEnabled(d is not None)
        self.arm_btn.setStyleSheet(_renkli_dugme(*(renk or ("#4b5563", "#1c222a", T.KART))))

        self.gaz.setEnabled(aktif)
        if not aktif and self.gaz.deger:
            self.gaz.ayarla(0, yay=False)
            self.gaz_deger.setText("%0")
        self.joy.setEnabled(aktif and self.adim is None)
        if not self.joy.isEnabled() and self.adim is None:
            self.joy.sifirla_sessiz()
            self.hedef_deger.setText("0,0°")
        for k in self.kazanc_kutulari:
            k.setEnabled(bagli)
        for b in (self.uygula_btn, self.kaydet_btn):
            b.setEnabled(bagli)
        self.cal_btn.setEnabled(d in (KILITLI, ARIZA_D))
        test_acik = d in (KILITLI, TEST) and self.pervane_chk.isChecked()
        self.test_sol.setEnabled(test_acik)
        self.test_sag.setEnabled(test_acik)
        self.esc_kal_btn.setEnabled(d == KILITLI and self.pervane_chk.isChecked())
        calisiyor = self.adim is not None
        for b, metin in ((self.test_arti, "Test +15°"), (self.test_eksi, "Test −15°"),
                         (self.tam_test_btn, "Tam test: 0 → +15 → 0 → −15 → 0")):
            b.setEnabled(aktif or calisiyor)
            b.setText("İptal" if calisiyor else metin)
        self.kayit_btn.setEnabled(bagli or self.kayit is not None)
        self.kapali_yazi["motor"].setVisible(d not in (AKTIF, TEST, ESC_KAL))

        # baglanti hapi
        self.port_kutu.setVisible(not bagli)
        self.port_yazi.setVisible(bagli)
        self.baglanti_yazi.setText("· bağlı" if self.seri.kablosuz else f"· {BAUD} · bağlı")
        self.baglanti_yazi.setVisible(bagli)
        self.baglan_btn.setText("Kes" if bagli else "Bağlan")
        self.baglanti_nokta.setStyleSheet(f"background:{T.YESIL if bagli else '#475569'};border-radius:4px")

        # durum hapi
        yazi, kenar, zemin = DURUM_RENK[d]
        self.durum_hap.setStyleSheet(f"QFrame#durumHap{{background:{zemin};border:1px solid {kenar};"
                                     f"border-radius:12px}}")
        self.durum_nokta.setStyleSheet(f"background:{yazi};border-radius:5px")
        self.durum_ad.setText(DURUM[d])
        self.durum_ad.setStyleSheet(f"font-size:16px;font-weight:800;letter-spacing:1px;color:{yazi}")
        acik = ARIZA.get(self.ariza, "") if d == ARIZA_D else DURUM_ACIKLAMA.get(d, "")
        self.durum_aciklama.setText(acik)
        self.durum_aciklama.setStyleSheet(f"color:{yazi if d == ARIZA_D else '#cbd5e1'};font-size:12px")

    def _durum_degisti(self, durum, ariza):
        onceki = self.durum
        self.durum, self.ariza = durum, ariza
        if durum == ARIZA_D:
            self._log(f"ARIZA — {ARIZA.get(ariza, ariza)}", T.KIRMIZI_ACIK)
            QApplication.beep()
        elif onceki is not None:
            self._log(f"{DURUM[durum]} — {DURUM_ACIKLAMA.get(durum, '')}", T.MAVI)
        if self.adim and durum != AKTIF:
            self._adim_durdur("Adım testi iptal edildi (AKTİF durumdan çıkıldı)")
        self._kontrolleri_guncelle()

    # ================================================================ baglanti
    def _port_listesini_doldur(self):
        self.port_kutu.clear()
        for ad, anahtar in port_secenekleri():
            self.port_kutu.addItem(ad, anahtar)

    def _baglan_tikla(self):
        if self.seri.bagli:
            self.seri.gonder("STOP")
            self.seri.kes()
            self._baglanti_kapandi("Bağlantı kesildi")
            return
        port = self.port_kutu.currentData()
        if not port:
            self._port_listesini_doldur()
            port = self.port_kutu.currentData()
            if not port:
                return
        try:
            self.seri.baglan(port)
        except (serial.SerialException, OSError) as e:
            if port == WIFI:
                ipucu = (f"Bilgisayarın WiFi ağı olarak \"{WIFI_AG}\" seçili mi ve ESP32 açık mı?")
            else:
                ipucu = "Seri monitör açıksa kapatın."
            QMessageBox.warning(self, "Bağlanamadı", f"{gorunen_ad(port)} açılamadı:\n{e}\n\n{ipucu}")
            return
        self.port_yazi.setText(gorunen_ad(port))
        self.tampon.clear()
        self.son, self.son_veri, self.durum = {}, None, None
        self.pil_v, self.pil_uyarildi = None, False
        self._log(f"{gorunen_ad(port)} bağlandı", T.YESIL_ACIK)
        QTimer.singleShot(1500, lambda: self.seri.gonder("GET"))
        self._kontrolleri_guncelle()

    def _koptu(self, neden):
        self.seri.kes()
        self._baglanti_kapandi(f"Bağlantı koptu: {neden}")

    def _baglanti_kapandi(self, mesaj):
        self._log(mesaj, T.KIRMIZI_ACIK)
        if self.adim:
            self._adim_durdur("Adım testi iptal edildi")
        self.durum = None
        self._kontrolleri_guncelle()

    def _sinyal_gonder(self):
        if self.seri.bagli:
            self.seri.gonder("H")

    def _durum_denetle(self):
        bagli = self.seri.bagli
        canli = bagli and self.son_veri is not None and time.monotonic() - self.son_veri < VERI_YOK_S
        normal = f"font-family:{T.MONO};font-size:13px;font-weight:700;"
        self.ist["dongu"].setStyleSheet(normal + (f"color:{T.KIRMIZI_ACIK};" if bagli and not canli else ""))
        if not bagli:
            for d in self.ist.values():
                d.setText("—")
        elif not canli:
            self.ist["dongu"].setText("veri yok")
        else:
            yas = (time.monotonic() - self.son_veri) * 1000
            self.ist["dongu"].setText(f"{self.son['hz']} Hz")
            self.ist["kalp"].setText(f"{1000 // SINYAL_MS} Hz · {yas:.0f} ms")
            self.ist["kayip"].setText(f"%{_sayi(self._paket_kaybi(), 1)}")
        self._pil_goster(canli)
        if self.kayit is not None:
            sure = int(time.monotonic() - self.kayit_basla)
            self.kayit_btn.setText(f"●  Kayıt · {sure // 60:02d}:{sure % 60:02d}")
            self.kayit_yazi.setText(f"CSV · {len(self.kayit)} satır")

    def _pil_geldi(self, volt):
        self.pil_v = round(volt, 2)
        durum = pil_durumu(volt)
        zayif = durum is not None and durum[1] < PIL_ZAYIF_YUZDE
        if zayif and not self.pil_uyarildi:
            self._log(f"Pil zayıf: %{durum[1]:.0f} ({_sayi(volt, 2)} V). Şarj edin.", T.AMBER)
        self.pil_uyarildi = zayif or (self.pil_uyarildi and durum is not None and durum[1] < PIL_ZAYIF_YUZDE + 5)

    def _pil_goster(self, canli):
        durum = pil_durumu(self.pil_v) if canli and self.pil_v is not None else None
        kenar = T.KENAR
        if durum is None:
            self.pil_simge.ayarla(None, T.SOLUK)
            self.pil_yuzde.setText("—")
            self.pil_yuzde.setStyleSheet(f"font-family:{T.MONO};font-size:15px;font-weight:700;color:#64748b")
            self.pil_ayrinti.setText("pil takılı değil" if canli and self.pil_v is not None else "pil")
        else:
            hucre, yuzde = durum
            renk = T.KIRMIZI_ACIK if yuzde < PIL_ZAYIF_YUZDE else T.AMBER if yuzde < 40 else T.YESIL_ACIK
            if yuzde < PIL_ZAYIF_YUZDE:
                kenar = "#7f1d1d"
            self.pil_simge.ayarla(yuzde, renk)
            self.pil_yuzde.setText(f"%{yuzde:.0f}")
            self.pil_yuzde.setStyleSheet(f"font-family:{T.MONO};font-size:15px;font-weight:700;color:{renk}")
            self.pil_ayrinti.setText(f"{_sayi(self.pil_v, 2)} V · {hucre}S")
        self.pil_hap.setStyleSheet(f"QFrame#pilHap{{background:{T.KART};border:1px solid {kenar};border-radius:10px}}")

    def _paket_kaybi(self):
        """Son 10 s'de beklenen (50/s) ve gelen satir sayisindan."""
        if len(self.tampon) < 10:
            return 0.0
        son_t = self.tampon[-1][0]
        pencere = [r[0] for r in self.tampon if r[0] >= son_t - 10000]
        beklenen = (pencere[-1] - pencere[0]) / (1000 / TELEMETRI_HZ) + 1
        return max(0.0, (1 - len(pencere) / beklenen) * 100)

    # ================================================================ gelen veri
    def _telemetri(self, d):
        if self.tampon and d["t"] < self.tampon[-1][0]:
            self.tampon.clear()
            self._log("ESP32 yeniden başladı", T.AMBER)
        self.son, self.son_veri = d, time.monotonic()
        self.tampon.append((d["t"], d["hedef"], d["aci"], d["hiz"], d["sol"], d["sag"], d["p"], d["i"], d["d"]))
        if self.kayit is not None:
            self.kayit.append([d[k] for k in ALANLAR] + list(self.kazanclar) + [self.pil_v])
        if d["durum"] != self.durum or (d["durum"] == ARIZA_D and d["ariza"] != self.ariza):
            self._durum_degisti(d["durum"], d["ariza"])
        if self.adim:
            hedef = self.adim.ornek(d["t"], d["aci"])
            if hedef != self.adim_hedef:
                self.adim_hedef = hedef
                self.seri.gonder(f"SET {hedef:.1f}")
            self.adim_ilerleme.setValue(int(self.adim.ilerleme() * 100))
            if self.adim.bitti:
                self._adim_bitti()

    def _kazanc_geldi(self, kp, ki, kd):
        self.kazanclar = (kp, ki, kd)
        for kutu, deger in zip(self.kazanc_kutulari, self.kazanclar):
            kutu.blockSignals(True)
            kutu.setValue(deger)
            kutu.blockSignals(False)
        self._pid_eslesme_guncelle()

    def _pid_eslesme_guncelle(self):
        if self.kazanclar[0] is None:
            metin, yazi, zemin, kenar = "Karttaki değerler henüz okunmadı", T.SOLUK, T.GIRDI, T.KENAR
        elif all(abs(k.value() - v) < 5e-4 for k, v in zip(self.kazanc_kutulari, self.kazanclar)):
            metin, yazi, zemin, kenar = "Karttaki değerlerle eşleşiyor", T.YESIL_ACIK, "#0d2016", "#166534"
        else:
            metin, yazi, zemin, kenar = "Uygulanmamış değişiklik var", T.AMBER, "#271a07", "#b45309"
        self.eslesme.setText(metin)
        self.eslesme.setStyleSheet(f"background:{zemin};border:1px solid {kenar};border-radius:8px;"
                                   f"padding:8px 10px;color:{yazi};font-size:12px")

    def _cevap(self, komut, basarili, neden):
        ad = KOMUT_AD.get(komut, komut)
        if basarili:
            if komut == "PID":
                kp, ki, kd = self.kazanclar
                self._log(f"PID uygulandı {_sayi(kp, 2)} / {_sayi(ki, 2)} / {_sayi(kd, 2)}", T.YESIL_ACIK)
            elif komut != "TEST":
                self._log(ad, T.YESIL_ACIK)
        else:
            self._log(f"{ad} başarısız: {NEDEN.get(neden, neden)}", T.KIRMIZI_ACIK)
            if komut == "CAL":
                QMessageBox.warning(self, "Kalibrasyon başarısız", NEDEN.get(neden, neden))

    # ================================================================ ekran
    def _sayilari_yenile(self):
        d = self.son
        if not d or not self.tampon or not self.seri.bagli:
            return
        son = list(self.tampon)[-10:]                       # son 0.2 s ortalamasi: titremesin
        ort = lambda k: sum(r[k] for r in son) / len(son)
        aci, hiz = ort(2), ort(3)
        k = self.kartlar
        k["aci"].ayarla(_sayi(aci, 1, True), "°")
        k["hedef"].ayarla(_sayi(d["hedef"], 1, True), "°")
        k["hata"].ayarla(_sayi(d["hedef"] - aci, 1, True), "°")
        k["hiz"].ayarla(_sayi(hiz, 1, True), "°/s")
        k["sol"].ayarla(f"{d['sol']:.0f}", once="%")
        k["sag"].ayarla(f"{d['sag']:.0f}", once="%")
        self.kapali_yazi["pid"].setVisible(not (self.durum == AKTIF and d["gaz"] >= 1))

    def _pencere_sec(self, s):
        self.pencere_s = s
        self.pencere_grubu.button(s).setChecked(True)
        adim = {5: 1, 10: 2, 30: 5}[s]
        tikler = [(-t, "şimdi" if t == 0 else (f"-{t} s" if t == s else f"-{t}")) for t in range(s, -1, -adim)]
        self.aci_grafik.getPlotItem().getAxis("bottom").setTicks([tikler, []])
        for g in [self.aci_grafik] + list(self.kucuk.values()):
            g.getPlotItem().setXRange(-s * 1.05, s * 0.05, padding=0)
        for ad, t in self.kapali_yazi.items():
            t.setPos(-s / 2, GAZ_MAX / 2 if ad == "motor" else 5)
        self._ekrani_yenile(zorla=True)

    def _duraklat(self, acik):
        self.duraklat = acik
        self.duraklat_btn.setText("▶" if acik else "II")

    def _ekrani_yenile(self, zorla=False):
        d = self.son
        if d and self.seri.bagli:
            self.gosterge.ayarla(d["aci"], d["hedef"])
        else:
            self.gosterge.ayarla(0, 0, gecerli=False)
        if self.duraklat and not zorla:
            return
        if not self.tampon:
            for e in self.egriler.values():
                e.setData([], [])
            return
        a = np.asarray(self.tampon, dtype=float)
        x = (a[:, 0] - a[-1, 0]) / 1000.0
        gorunur = x >= -self.pencere_s - 0.5
        a, x = a[gorunur], x[gorunur]
        for k, ad in enumerate(("hedef", "aci", "hiz", "sol", "sag", "p", "i", "d"), start=1):
            self.egriler[ad].setData(x, a[:, k])
        # eksenler sabit; veri tasarsa genisler
        tepe = float(np.abs(a[:, [1, 2]]).max())
        sinir = min(180.0, max(40.0, 20 * np.ceil(tepe / 20)))
        pi = self.aci_grafik.getPlotItem()
        if abs(pi.viewRange()[1][1] - sinir) > 1e-6:
            pi.setYRange(-sinir, sinir, padding=0)
        for ad, sutunlar, en_az, adim in (("hiz", [3], 100, 50), ("pid", [6, 7, 8], 10, 10)):
            tepe = float(np.abs(a[:, sutunlar]).max())
            sinir = max(en_az, adim * np.ceil(tepe / adim))
            if getattr(self, f"_sinir_{ad}", None) != sinir:
                setattr(self, f"_sinir_{ad}", sinir)
                self.kucuk[ad].getPlotItem().setYRange(-sinir, sinir, padding=0.05)
                if ad == "hiz":
                    self.kucuk_alt["hiz"].setText(f"°/s · ±{sinir:.0f}")

    def _log(self, metin, renk=None):
        zaman = datetime.now().strftime("%H:%M:%S")
        self.gunluk.appendHtml(f'<span style="color:{T.SOLUK2}">{zaman}</span>&nbsp; '
                               f'<span style="color:{renk or "#c9d1d9"}">{metin}</span>')

    # ================================================================ komutlar
    def acil_durdur(self):
        if self.adim:
            self._adim_durdur("Adım testi iptal edildi")
        if self.seri.bagli:
            self.seri.gonder("STOP")
        self.ok_yon = 0
        self._log("ACİL DURDUR", T.KIRMIZI_ACIK)
        self._kontrolleri_guncelle()

    def _arm_tikla(self):
        self.seri.gonder("ARM" if self.durum == KILITLI else "DISARM")

    def _gaz_degisti(self, v):
        self.gaz_deger.setText(f"%{v}")
        if self.durum == AKTIF:
            self.seri.gonder(f"THR {v}")

    def _hedef_degisti(self, v):
        self.hedef_deger.setText(f"{_sayi(v, 1, True)}°")
        if self.durum == AKTIF and self.adim is None:
            self.seri.gonder(f"SET {v:.1f}")

    def _ok_adimi(self):
        if self.ok_yon and self.joy.isEnabled():
            self.joy.ayarla(self.joy.deger + self.ok_yon * OK_HIZI * 0.02)

    def _pid_satiri(self):
        return f"PID {self.kp.value():.4f} {self.ki.value():.4f} {self.kd.value():.4f}"

    def _pid_uygula(self):
        self.seri.gonder(self._pid_satiri())

    def _pid_kaydet(self):
        self.seri.gonder(self._pid_satiri())
        self.seri.gonder("SAVE")

    def _kalibre_et(self):
        c = QMessageBox.question(self, "IMU kalibrasyonu",
                                 "Kolu YATAY konumda ve HAREKETSİZ tutun.\n"
                                 "Bu konum yeni 0° kabul edilecek. Devam edilsin mi?")
        if c == QMessageBox.Yes:
            self.seri.gonder("CAL")
            self._log("IMU kalibrasyonu yapılıyor (~1 s)…")

    def _sor(self, baslik, metin, tamam, iptal=True):
        k = QMessageBox(self)
        k.setWindowTitle(baslik)
        k.setText(metin)
        d = k.addButton(tamam, QMessageBox.AcceptRole)
        if iptal:
            k.addButton("İptal", QMessageBox.RejectRole)
        k.exec()
        return k.clickedButton() is d

    def _durum_bekle(self, istenen, sure_s):
        bitis = time.monotonic() + sure_s
        while time.monotonic() < bitis:
            QApplication.processEvents()
            if self.durum == istenen:
                return True
            time.sleep(0.02)
        return False

    def _esc_kalibrasyonu(self):
        """ESC gaz araligi kalibrasyonu: enerjisizken tam gaz -> enerji ver, iki bip -> en dusuk -> onay bibi."""
        if self.durum != KILITLI:
            return
        if not self._sor("ESC kalibrasyonu (1/3)",
                         "Pervaneler SÖKÜLÜ olmalı.\n\n"
                         "Şimdi ESC'lerin enerjisini KESİN: güç kaynağını kapatın veya T-plug'ı çıkarın. "
                         "ESP32 USB'ye bağlı kalsın.\n\n"
                         "Bir sonraki adımda ESP32 TAM GAZ sinyali verecek. ESC'lerde enerji varken devam ederseniz "
                         "motorlar tam devirde döner.",
                         "Enerji kesildi, devam"):
            return
        self.seri.gonder("ESCCAL MAX")
        if not self._durum_bekle(ESC_KAL, 1.5):
            self._log("ESC kalibrasyonu başlamadı", T.KIRMIZI_ACIK)
            return
        self._log("ESC kalibrasyonu: tam gaz sinyali veriliyor", T.AMBER)
        if not self._sor("ESC kalibrasyonu (2/3)",
                         "ESP32 şu an TAM GAZ sinyali veriyor.\n\n"
                         "Şimdi ESC'lere enerji verin. ESC'ler açılış sesini, ardından yaklaşık 2 saniye içinde "
                         "İKİ KISA BİP çalacak: tam gaz değeri kaydedildi.\n\n"
                         "İki bipi duyar duymaz Devam'a basın. Uzun beklerseniz ESC kendi ayar menüsüne girebilir; "
                         "o durumda İptal'e basıp ESC'lerin enerjisini kesin.",
                         "İki bipi duydum, devam"):
            self.seri.gonder("ESCCAL BITIR")
            self._log("ESC kalibrasyonu iptal edildi; sinyal en düşükte", T.AMBER)
            return
        self.seri.gonder("ESCCAL MIN")
        self._sor("ESC kalibrasyonu (3/3)",
                  "ESP32 şimdi EN DÜŞÜK sinyali veriyor.\n\n"
                  "ESC'ler hücre sayısı kadar bip ve ardından uzun bir onay bibi çalmalı. Kalibrasyon tamam.\n\n"
                  "Bitir'e basın, sonra Motor testinde motorların %1–5 civarında dönmeye başladığını kontrol edin.",
                  "Bitir", iptal=False)
        self.seri.gonder("ESCCAL BITIR")
        self._log("ESC kalibrasyonu bitti", T.YESIL_ACIK)

    # ================================================================ adim testi
    def _adim_tikla(self, yonler):
        if self.adim:
            self._adim_durdur("Adım testi iptal edildi")
            return
        if self.durum != AKTIF:
            return
        if self.son.get("gaz", 0) < 1:
            QMessageBox.information(self, "Adım testi", "Önce taban gazı verin; kol havada dengede olmalı.")
            return
        self.adim = AdimTesti(HEDEF_SINIR, self.bekleme.value(), yonler)
        self.adim_hedef = None
        self.joy.ayarla(0)
        self.adim_tablo.clearContents()
        self.adim_ilerleme.setValue(0)
        for d in self.adim_ozet.values():
            d.setText("…")
        self._log(f"Adım testi başladı ({self.adim.toplam_s:.0f} s)", T.MAVI)
        self._kontrolleri_guncelle()

    def _adim_durdur(self, mesaj):
        self.adim = None
        self.adim_hedef = None
        if self.seri.bagli:
            self.seri.gonder("SET 0")
        for d in self.adim_ozet.values():
            if d.text() == "…":
                d.setText("—")
        self._log(mesaj, T.AMBER)
        self._kontrolleri_guncelle()

    def _adim_bitti(self):
        sonuclar = self.adim.sonuclar()
        self.adim = None
        self.adim_hedef = None
        self.seri.gonder("SET 0")
        self.adim_ilerleme.setValue(100)
        self.adim_tablo.clearContents()
        for r, s in enumerate(sonuclar[:4]):
            yer = "—" if s.yerlesme_s is None else _sayi(s.yerlesme_s, 2)
            for c, metin in enumerate((s.gecis.replace("° → ", "→").replace("°", ""),
                                       f"%{_sayi(s.asim_yuzde, 1)}", yer, _sayi(s.kalici_hata, 2, True))):
                hucre = QTableWidgetItem(metin)
                hucre.setTextAlignment(Qt.AlignCenter)
                self.adim_tablo.setItem(r, c, hucre)
        if sonuclar:
            s = sonuclar[0]     # 0'dan disari giden ilk adim
            self.adim_baslik_sag.setText(s.gecis)
            self.adim_ozet["asim"].setText(f"%{s.asim_yuzde:.0f}")
            self.adim_ozet["yer"].setText("yok" if s.yerlesme_s is None else f"{_sayi(s.yerlesme_s, 1)} s")
            self.adim_ozet["kalici"].setText(f"{_sayi(s.kalici_hata, 1, True)}°")
        self._log("Adım testi bitti: " + "; ".join(
            f"{s.gecis} aşım %{_sayi(s.asim_yuzde, 1)}" for s in sonuclar), T.YESIL_ACIK)
        self._kontrolleri_guncelle()

    # ================================================================ kayit
    def _kayit_tikla(self):
        if self.kayit is None:
            self.kayit = []
            self.kayit_basla = time.monotonic()
            self.kayit_btn.setStyleSheet(_renkli_dugme(T.KIRMIZI_ACIK, "#7f1d1d", "#2a0f12", 13))
            self._log("Kayıt başladı")
            self._durum_denetle()
            return
        veri, self.kayit = self.kayit, None
        self.kayit_btn.setText("●  Kayda başla")
        self.kayit_btn.setStyleSheet("")
        self.kayit_yazi.setText("CSV")
        self._kontrolleri_guncelle()
        if not veri:
            return
        KAYIT_DIZINI.mkdir(exist_ok=True)
        oneri = KAYIT_DIZINI / f"kayit_{datetime.now():%Y%m%d_%H%M%S}.csv"
        yol, _ = QFileDialog.getSaveFileName(self, "Kaydı CSV olarak kaydet", str(oneri), "CSV (*.csv)")
        if not yol:
            self._log("Kayıt kaydedilmedi", T.AMBER)
            return
        with open(yol, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["zaman_ms", "hedef_derece", "aci_derece", "hiz_derece_s", "sol_motor_yuzde",
                        "sag_motor_yuzde", "P", "I", "D", "durum", "ariza", "dongu_hz", "taban_gaz_yuzde",
                        "Kp", "Ki", "Kd", "pil_volt"])
            w.writerows(veri)
        self._log(f"Kaydedildi: {Path(yol).name} ({len(veri)} satır)", T.YESIL_ACIK)

    # ================================================================ klavye
    def eventFilter(self, nesne, olay):
        tur = olay.type()
        if tur in (QEvent.KeyPress, QEvent.KeyRelease):
            tus = olay.key()
            if tus == Qt.Key_Space:
                if tur == QEvent.KeyPress and not olay.isAutoRepeat():
                    self.acil_durdur()
                return True
            if tus in (Qt.Key_Left, Qt.Key_Right):
                if isinstance(QApplication.focusWidget(), (QAbstractSpinBox, QLineEdit)):
                    return False
                if not olay.isAutoRepeat():
                    yon = -1 if tus == Qt.Key_Left else 1
                    if tur == QEvent.KeyPress:
                        self.ok_yon = yon
                    elif self.ok_yon == yon:
                        self.ok_yon = 0
                        if self.joy.isEnabled():
                            self.joy.ayarla(0)
                return True
        return super().eventFilter(nesne, olay)

    def closeEvent(self, e):
        if self.seri.bagli:
            self.seri.gonder("STOP")
            self.seri.kes()
        super().closeEvent(e)


def uygulama():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(T.koyu_palet())     # macOS acik/karanlik ayarindan bagimsiz
    app.setStyleSheet(T.QSS)
    return app


def main():
    app = uygulama()
    p = AnaPencere()
    p.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
