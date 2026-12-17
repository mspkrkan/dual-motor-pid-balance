"""Arayuzun ozel cizilen parcalari: kart, sayi karti, gaz surgusu, joystick, yatis gostergesi."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

import tema as T


def kart(baslik=None, sag_metin=None, bosluk=(16, 14, 16, 14)):
    """Yuvarlak koseli kart. (cerceve, icerik_duzeni, sag_etiket) dondurur."""
    f = QFrame()
    f.setObjectName("kart")
    v = QVBoxLayout(f)
    v.setContentsMargins(*bosluk)
    v.setSpacing(10)
    sag = None
    if baslik is not None:
        h = QHBoxLayout()
        b = QLabel(baslik)
        b.setObjectName("kartBaslik")
        h.addWidget(b)
        h.addStretch()
        if sag_metin is not None:
            sag = QLabel(sag_metin)
            sag.setObjectName("soluk")
            h.addWidget(sag)
        v.addLayout(h)
    return f, v, sag


def soluk(metin):
    l = QLabel(metin)
    l.setObjectName("soluk")
    l.setWordWrap(True)
    return l


def mono(metin="", boyut=13, kalin=True, renk=None):
    l = QLabel(metin)
    l.setStyleSheet(f"font-family:{T.MONO};font-size:{boyut}px;font-weight:{700 if kalin else 400};"
                    + (f"color:{renk};" if renk else ""))
    return l


class SayiKarti(QFrame):
    """Ust siradaki kucuk deger kartlari."""

    def __init__(self, ad, renk):
        super().__init__()
        self.setObjectName("kart")
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(4)
        h = QHBoxLayout()
        h.setSpacing(6)
        nokta = QLabel()
        nokta.setFixedSize(8, 8)
        nokta.setStyleSheet(f"background:{renk};border-radius:2px")
        h.addWidget(nokta)
        b = QLabel(ad)
        b.setObjectName("soluk")
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        self.deger = QLabel("—")
        self.deger.setTextFormat(Qt.RichText)
        self.deger.setStyleSheet(f"font-family:{T.MONO};font-size:22px;font-weight:700")
        v.addWidget(self.deger)

    def ayarla(self, sayi, birim="", once=""):
        b = f'<span style="font-size:12px;color:{T.SOLUK}">{birim}</span>' if birim else ""
        self.deger.setText(f"{once}{sayi}{b}")


class GazSurgusu(QWidget):
    """0-100 olcekli gaz surgusu; ust sinirin ustu tarali kirmizi, surgu sinirda durur."""
    degisti = Signal(int)

    def __init__(self, sinir=70):
        super().__init__()
        self.sinir = sinir
        self.deger = 0
        self._surukle = False
        self.setFixedHeight(48)
        self.setFocusPolicy(Qt.NoFocus)

    def ayarla(self, v, yay=True):
        v = int(max(0, min(self.sinir, round(v))))
        if v != self.deger:
            self.deger = v
            self.update()
            if yay:
                self.degisti.emit(v)

    def _x(self, yuzde):
        p = 10
        return p + yuzde / 100 * (self.width() - 2 * p)

    def _yuzde(self, x):
        p = 10
        return (x - p) / (self.width() - 2 * p) * 100

    def mousePressEvent(self, e):
        self._surukle = True
        self.ayarla(self._yuzde(e.position().x()))

    def mouseMoveEvent(self, e):
        if self._surukle:
            self.ayarla(self._yuzde(e.position().x()))

    def mouseReleaseEvent(self, e):
        self._surukle = False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        acik = self.isEnabled()
        y = 12
        x0, xs, x1, xv = self._x(0), self._x(self.sinir), self._x(100), self._x(self.deger)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#252d38"))
        p.drawRoundedRect(QRectF(x0, y - 3, xs - x0, 6), 3, 3)
        tarali = QBrush(QColor(T.KIRMIZI if acik else "#4b5563"), Qt.BDiagPattern)
        p.setBrush(QColor("#2a1416" if acik else "#1b2028"))
        p.drawRoundedRect(QRectF(xs, y - 5, x1 - xs, 10), 3, 3)
        p.setBrush(tarali)
        p.drawRoundedRect(QRectF(xs, y - 5, x1 - xs, 10), 3, 3)
        p.setBrush(QColor(T.MAVI if acik else "#475569"))
        p.drawRoundedRect(QRectF(x0, y - 3, xv - x0, 6), 3, 3)
        p.setBrush(QColor("#f1f5f9" if acik else "#64748b"))
        p.setPen(QPen(QColor(T.KART), 2))
        p.drawEllipse(QPointF(xv, y), 10, 10)
        f = QFont(T.MONO)
        f.setPointSize(10)
        p.setFont(f)
        for yuzde, metin in ((0, "0"), (self.sinir / 2, f"{self.sinir // 2}"), (self.sinir, f"{self.sinir} sınır"),
                             (100, "100")):
            x = self._x(yuzde)
            p.setPen(QColor(T.KIRMIZI_ACIK if yuzde == self.sinir else T.SOLUK))
            hiza = Qt.AlignLeft if yuzde == 0 else Qt.AlignRight if yuzde == 100 else Qt.AlignHCenter
            kutu = QRectF(x - 40, y + 16, 80, 16)
            if yuzde == 0:
                kutu = QRectF(x - 2, y + 16, 80, 16)
            elif yuzde == 100:
                kutu = QRectF(x - 78, y + 16, 80, 16)
            p.drawText(kutu, hiza | Qt.AlignVCenter, metin)


class Joystick(QWidget):
    """Yatay sanal joystick: surukle, birakinca 0'a doner."""
    degisti = Signal(float)

    def __init__(self, sinir=15.0):
        super().__init__()
        self.sinir = sinir
        self.deger = 0.0
        self._surukle = False
        self.setFixedHeight(66)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.OpenHandCursor)

    def ayarla(self, v):
        v = round(max(-self.sinir, min(self.sinir, v)), 1)
        if v != self.deger:
            self.deger = v
            self.update()
            self.degisti.emit(v)

    def sifirla_sessiz(self):
        self.deger = 0.0
        self.update()

    def _x(self, v):
        p = 22
        return p + (v + self.sinir) / (2 * self.sinir) * (self.width() - 2 * p)

    def _d(self, x):
        p = 22
        return (x - p) / (self.width() - 2 * p) * 2 * self.sinir - self.sinir

    def mousePressEvent(self, e):
        self._surukle = True
        self.ayarla(self._d(e.position().x()))

    def mouseMoveEvent(self, e):
        if self._surukle:
            self.ayarla(self._d(e.position().x()))

    def mouseReleaseEvent(self, e):
        self._surukle = False
        self.ayarla(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        acik = self.isEnabled()
        w = self.width()
        y = 22
        p.setPen(QPen(QColor(T.KENAR), 1))
        p.setBrush(QColor(T.GIRDI))
        p.drawRoundedRect(QRectF(1, 1, w - 2, 42), 21, 21)
        x0, xk = self._x(0), self._x(self.deger)
        p.setPen(QPen(QColor("#334155"), 2))
        p.drawLine(QPointF(x0, y - 11), QPointF(x0, y + 11))
        p.setPen(QPen(QColor("#7c4a24" if acik else "#334155"), 4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x0, y), QPointF(xk, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T.TURUNCU if acik else "#475569"))
        p.drawEllipse(QPointF(xk, y), 16, 16)
        f = QFont(T.MONO)
        f.setPointSize(10)
        p.setFont(f)
        p.setPen(QColor(T.SOLUK))
        s = int(self.sinir)
        p.drawText(QRectF(0, 48, 60, 16), Qt.AlignLeft | Qt.AlignVCenter, f"-{s}°")
        p.drawText(QRectF(x0 - 20, 48, 40, 16), Qt.AlignCenter, "0")
        p.drawText(QRectF(w - 60, 48, 60, 16), Qt.AlignRight | Qt.AlignVCenter, f"+{s}°")


class YatisGostergesi(QWidget):
    """Tahterevalli seklinde kol gostergesi: duz cizgi olculen aci, kesikli cizgi hedef."""

    def __init__(self):
        super().__init__()
        self.aci = 0.0
        self.hedef = 0.0
        self.gecerli = False
        self.setMinimumHeight(170)

    def ayarla(self, aci, hedef, gecerli=True):
        if (aci, hedef, gecerli) != (self.aci, self.hedef, self.gecerli):
            self.aci, self.hedef, self.gecerli = aci, hedef, gecerli
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = min(w * 0.36, h * 0.62)
        cx, cy = w / 2, h * 0.70
        # yay ve tepe isareti
        p.setPen(QPen(QColor("#2a323d"), 10, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 0, 180 * 16)
        p.setPen(QPen(QColor("#3b4553"), 2))
        p.drawLine(QPointF(cx, cy - r - 8), QPointF(cx, cy - r + 6))
        # ayak
        yol = QPainterPath()
        yol.moveTo(cx, cy)
        yol.lineTo(cx - 14, cy + r * 0.48)
        yol.lineTo(cx + 14, cy + r * 0.48)
        yol.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3a4250"))
        p.drawPath(yol)

        def kol(aci, kalem, uc_renk=None):
            a = math.radians(-aci)          # pozitif aci: sag taraf yukari
            dx, dy = math.cos(a) * r * 1.1, math.sin(a) * r * 1.1
            p.setPen(kalem)
            p.drawLine(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
            if uc_renk:
                p.setPen(QPen(QColor(uc_renk), kalem.widthF() + 2, Qt.SolidLine, Qt.FlatCap))
                for s in (-1, 1):
                    p.drawLine(QPointF(cx + s * dx, cy + s * dy), QPointF(cx + s * dx * 0.86, cy + s * dy * 0.86))

        kol(self.hedef, QPen(QColor(T.TURUNCU), 2, Qt.DashLine, Qt.FlatCap))
        if self.gecerli:
            kol(self.aci, QPen(QColor("#f1f5f9"), 6, Qt.SolidLine, Qt.FlatCap), T.MAVI)
        p.setPen(QPen(QColor(T.KART), 2))
        p.setBrush(QColor("#f1f5f9"))
        p.drawEllipse(QPointF(cx, cy), 7, 7)


class PilSimgesi(QWidget):
    """Doluluga gore dolan ve renk degistiren pil cizimi. yuzde None ise bos/soluk cizilir."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 18)
        self.yuzde = None
        self.renk = T.SOLUK

    def ayarla(self, yuzde, renk):
        if (yuzde, renk) != (self.yuzde, self.renk):
            self.yuzde, self.renk = yuzde, renk
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        govde = QRectF(1, 1, 28, 16)
        p.setPen(QPen(QColor(self.renk if self.yuzde is not None else "#475569"), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(govde, 3.5, 3.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.renk if self.yuzde is not None else "#475569"))
        p.drawRoundedRect(QRectF(30.5, 6, 2.5, 6), 1, 1)            # kutup
        if self.yuzde is not None:
            dolu = max(0.0, min(100.0, self.yuzde)) / 100 * 24
            if dolu > 0.5:
                p.drawRoundedRect(QRectF(3, 3, dolu, 12), 2, 2)
