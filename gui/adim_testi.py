"""Otomatik adim testi: 0 -> +A -> 0 -> -A -> 0 ve her gecis icin asim, yerlesme suresi, kalici hata."""
from __future__ import annotations
from dataclasses import dataclass

YERLESME_BANDI = 0.05   # adim buyuklugunun %5'i
BAND_MIN_DERECE = 0.5   # band en az +-0.5 derece
KALICI_PENCERE_S = 1.0  # kalici hata: her basamagin son 1 saniyesinin ortalamasi
ILK_BEKLEME_S = 2.0     # test basinda 0 derecede bekleme


@dataclass
class Sonuc:
    gecis: str
    asim_yuzde: float
    yerlesme_s: float | None   # None: basamak suresince yerlesmedi
    kalici_hata: float


class AdimTesti:
    def __init__(self, genlik=15.0, bekleme_s=4.0, yonler=(1, -1)):
        """yonler=(1, -1): 0 -> +A -> 0 -> -A -> 0.  yonler=(1,): 0 -> +A -> 0."""
        self.genlik = genlik
        self.bekleme = bekleme_s
        hedefler = [0.0]
        for y in yonler:
            hedefler += [y * genlik, 0.0]
        sureler = [ILK_BEKLEME_S] + [bekleme_s] * (len(hedefler) - 1)
        # (baslangic_s, hedef) basamaklari
        self.basamaklar, t = [], 0.0
        for h, s in zip(hedefler, sureler):
            self.basamaklar.append((t, h))
            t += s
        self.toplam_s = t
        self.t0 = None
        self.ornekler = []     # (t_s, aci)
        self.bitti = False

    def ilerleme(self):
        if self.t0 is None or not self.ornekler:
            return 0.0
        return min(1.0, self.ornekler[-1][0] / self.toplam_s)

    def ornek(self, t_ms, aci):
        """Her telemetride cagrilir. Gonderilmesi gereken hedef aciyi dondurur."""
        if self.t0 is None:
            self.t0 = t_ms
        t = (t_ms - self.t0) / 1000.0
        self.ornekler.append((t, aci))
        if t >= self.toplam_s:
            self.bitti = True
            return 0.0
        hedef = 0.0
        for bas, h in self.basamaklar:
            if t >= bas:
                hedef = h
        return hedef

    def sonuclar(self):
        liste = []
        for k in range(1, len(self.basamaklar)):
            bas, hedef = self.basamaklar[k]
            onceki = self.basamaklar[k - 1][1]
            son = self.basamaklar[k + 1][0] if k + 1 < len(self.basamaklar) else self.toplam_s
            pencere = [(t - bas, a) for t, a in self.ornekler if bas <= t < son]
            if not pencere:
                continue
            adim = hedef - onceki
            yon = 1 if adim > 0 else -1
            # asim: hedefi adim yonunde ne kadar gecti
            en_fazla = max((a - hedef) * yon for _, a in pencere)
            asim = max(0.0, en_fazla) / abs(adim) * 100
            # yerlesme: banda son kez girdigi an
            band = max(YERLESME_BANDI * abs(adim), BAND_MIN_DERECE)
            disarida = [t for t, a in pencere if abs(a - hedef) > band]
            if not disarida:
                yerlesme = 0.0
            elif disarida[-1] >= pencere[-1][0]:
                yerlesme = None
            else:
                yerlesme = disarida[-1]
            sure = son - bas
            kuyruk = [a for t, a in pencere if t >= sure - KALICI_PENCERE_S]
            kalici = hedef - sum(kuyruk) / len(kuyruk)
            liste.append(Sonuc(f"{onceki:+.0f}° → {hedef:+.0f}°", asim, yerlesme, kalici))
        return liste
