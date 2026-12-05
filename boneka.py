"""Menggambar karakter kartun 2D (gaya kepala bulat besar) dengan kode.
Satu 'sprite' = gambar karakter dengan ekspresi, mulut, kedip, dan langkah tertentu."""
from functools import lru_cache

from PIL import Image, ImageDraw

import karakter

W, H = 400, 720          # ukuran kanvas karakter (kaki di y=690)
S = 3                    # supersampling supaya garis halus
GARIS = "#1A1A1F"


def _gelap(hexwarna, f=0.75):
    h = hexwarna.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


class Pena:
    def __init__(self, d, k):
        self.d = d
        self.k = k

    def _p(self, *xy):
        return [v * self.k for v in xy]

    def elips(self, cx, cy, rx, ry, isi, garis=GARIS, tebal=3):
        self.d.ellipse(self._p(cx - rx, cy - ry, cx + rx, cy + ry), fill=isi,
                       outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def kotak(self, x0, y0, x1, y1, isi, r=20, garis=GARIS, tebal=3):
        self.d.rounded_rectangle(self._p(x0, y0, x1, y1), radius=r * self.k, fill=isi,
                                 outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def poli(self, titik, isi, garis=GARIS, tebal=3):
        pts = [(x * self.k, y * self.k) for x, y in titik]
        self.d.polygon(pts, fill=isi, outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def garis(self, titik, warna=GARIS, tebal=4):
        self.d.line([(x * self.k, y * self.k) for x, y in titik], fill=warna,
                    width=max(1, int(tebal * self.k)), joint="curve")

    def busur(self, x0, y0, x1, y1, a0, a1, warna=GARIS, tebal=4):
        self.d.arc(self._p(x0, y0, x1, y1), a0, a1, fill=warna, width=max(1, int(tebal * self.k)))


# ---------------------------------------------------------------- bagian wajah
def _mata(p, ekspresi, kedip, kacamata):
    kiri, kanan, y = 158, 242, 282
    if kedip and ekspresi not in ("kaget",):
        for x in (kiri, kanan):
            p.garis([(x - 13, y), (x + 13, y)], tebal=5)
    elif ekspresi == "pusing":
        for x in (kiri, kanan):
            p.garis([(x - 12, y - 12), (x + 12, y + 12)], tebal=5)
            p.garis([(x - 12, y + 12), (x + 12, y - 12)], tebal=5)
    elif ekspresi == "senang":
        for x in (kiri, kanan):
            p.busur(x - 15, y - 10, x + 15, y + 14, 200, 340, tebal=5)
    elif ekspresi == "kaget":
        for x in (kiri, kanan):
            p.elips(x, y, 22, 26, "#FFFFFF", tebal=3)
            p.elips(x, y + 2, 6, 6, GARIS, tebal=0)
    elif ekspresi == "takut":
        for x in (kiri, kanan):
            p.elips(x, y + 2, 15, 17, "#FFFFFF", tebal=3)
            p.elips(x, y + 6, 6, 7, GARIS, tebal=0)
    else:
        for x in (kiri, kanan):
            p.elips(x, y, 9, 11, GARIS, tebal=0)

    # alis
    if ekspresi == "marah":
        p.garis([(kiri - 22, y - 38), (kiri + 16, y - 24)], tebal=7)
        p.garis([(kanan + 22, y - 38), (kanan - 16, y - 24)], tebal=7)
    elif ekspresi in ("takut", "sedih"):
        p.garis([(kiri - 20, y - 26), (kiri + 14, y - 40)], tebal=6)
        p.garis([(kanan + 20, y - 26), (kanan - 14, y - 40)], tebal=6)
    elif ekspresi == "kaget":
        p.busur(kiri - 22, y - 62, kiri + 22, y - 32, 200, 340, tebal=6)
        p.busur(kanan - 22, y - 62, kanan + 22, y - 32, 200, 340, tebal=6)

    if kacamata:
        for x in (kiri, kanan):
            p.elips(x, y, 30, 26, None, tebal=5)
        p.garis([(kiri + 30, y), (kanan - 30, y)], tebal=5)


def _mulut(p, ekspresi, buka):
    x, y = 200, 340
    if buka == 2:
        p.elips(x, y + 4, 20, 22, "#5B1A1A", tebal=3)
        p.elips(x, y + 16, 11, 7, "#E86A6A", tebal=0)
    elif buka == 1:
        p.elips(x, y + 2, 15, 11, "#5B1A1A", tebal=3)
    elif ekspresi == "senang":
        p.busur(x - 26, y - 22, x + 26, y + 16, 20, 160, tebal=5)
    elif ekspresi in ("sedih", "takut"):
        p.busur(x - 20, y + 2, x + 20, y + 30, 200, 340, tebal=5)
    elif ekspresi == "kaget":
        p.elips(x, y + 6, 13, 16, "#5B1A1A", tebal=3)
    elif ekspresi == "marah":
        p.garis([(x - 20, y + 10), (x + 20, y + 4)], tebal=5)
    else:
        p.garis([(x - 13, y + 4), (x + 13, y + 4)], tebal=5)


# ---------------------------------------------------------------- tubuh
def _gambar(nama, ekspresi, buka, kedip, langkah, tinggi):
    k = karakter.cari(nama) or karakter.KARAKTER[0]
    r = k["rupa"]
    f = tinggi / H
    kk = f * (S if f <= 1 else 2)  # resolusi gambar sementara (supersampling)
    img = Image.new("RGBA", (int(W * kk), int(H * kk)), (0, 0, 0, 0))
    p = Pena(ImageDraw.Draw(img), kk)
    kulit, rambut = r["kulit"], r["warna_rambut"]
    lebar = 92 if r.get("gendut") else 72
    pocong, gaun = r.get("pocong"), r.get("gaun")

    # --- di belakang badan
    if r["rambut"] in ("panjang", "kunti"):
        bawah = 560 if r["rambut"] == "kunti" else 470
        p.kotak(78, 210, 322, bawah, rambut, r=70)
    if r["rambut"] == "jilbab":
        p.poli([(70, 330), (330, 330), (300, 500), (100, 500)], rambut)
    if r.get("tas"):
        p.kotak(200 - lebar - 16, 430, 200 + lebar + 16, 560, r["tas"], r=24)

    # --- kaki
    if pocong:
        p.kotak(118, 400, 282, 690, r["baju"], r=80)
        p.garis([(124, 600), (276, 600)], "#BDBDBD", 5)
        p.garis([(130, 480), (270, 480)], "#BDBDBD", 5)
    elif gaun:
        p.poli([(140, 410), (260, 410), (300, 660), (100, 660)], r["baju"])
        if r.get("hantu"):  # ujung gaun compang-camping khusus hantu
            for i, x in enumerate(range(104, 300, 28)):
                p.poli([(x, 655), (x + 28, 655), (x + 14, 690 - (i % 2) * 14)], r["baju"], tebal=0)
        else:
            p.kotak(100, 640, 300, 668, _gelap(r["baju"], 0.85), r=10)
    else:
        # celana pendek / rok (kaki digambar terpisah)
        p.kotak(200 - lebar + 10, 540, 200 + lebar - 10, 595, r["celana"], r=14)

    # --- badan
    if not pocong:
        p.kotak(200 - lebar, 395, 200 + lebar, 580 if not gaun else 520,
                r["baju"] if r["rambut"] != "botak" else kulit, r=46)
        if r["rambut"] != "botak" and not gaun:
            p.busur(200 - 46, 372, 200 + 46, 430, 0, 180, _gelap(r["baju"]), 6)  # kerah hoodie

    # --- kepala
    kr = 118
    if r["rambut"] == "jilbab":
        p.elips(200, 270, kr + 16, kr + 16, rambut)
        p.elips(200, 292, 92, 96, kulit)
    elif pocong:
        p.elips(200, 270, kr + 12, kr + 14, r["baju"])
        p.poli([(176, 150), (224, 150), (240, 110), (200, 128), (160, 110)], r["baju"])
        p.elips(200, 290, 88, 92, kulit)
    else:
        if r.get("kuping"):
            for sisi in (-1, 1):
                p.elips(200 + sisi * 120, 270, 34, 46, kulit)
        p.elips(200, 270, kr, kr, kulit)

    # --- rambut / penutup kepala (depan)
    gaya = r["rambut"]
    if gaya == "jabrik":
        duri = [(84, 262), (92, 200), (70, 180), (118, 170), (110, 128), (156, 150), (170, 104),
                (206, 140), (240, 100), (252, 150), (296, 130), (286, 176), (330, 186), (314, 226),
                (318, 268), (284, 214), (232, 200), (170, 206), (122, 222)]
        p.poli(duri, rambut)
    elif gaya in ("pendek", "panjang", "kunti"):
        p.poli([(84, 268), (92, 200), (130, 160), (200, 146), (270, 160), (308, 200), (316, 268),
                (280, 214), (200, 200), (120, 214)], rambut)
        if gaya == "kunti":
            p.poli([(200, 150), (300, 190), (300, 380), (226, 330)], rambut)  # menutupi sebelah mata
    elif gaya == "mangkok":
        p.poli([(82, 262), (90, 196), (140, 156), (200, 146), (260, 156), (310, 196), (318, 262),
                (318, 240), (82, 240)], rambut)
    elif gaya == "sanggul":
        p.elips(200, 140, 40, 34, rambut)
        p.poli([(84, 262), (96, 196), (150, 160), (200, 152), (250, 160), (304, 196), (316, 262),
                (280, 220), (200, 206), (120, 220)], rambut)
    elif gaya == "peci":
        p.kotak(112, 140, 288, 200, rambut, r=10)
    if r.get("helm"):
        p.poli([(78, 250), (90, 180), (150, 140), (250, 140), (310, 180), (322, 250), (200, 226)], r["helm"])
    if r.get("bando"):
        p.busur(96, 156, 304, 300, 200, 340, r["bando"], 12)
    if gaya == "blangkon":  # penutup kepala Jawa
        p.poli([(84, 250), (92, 190), (140, 150), (200, 140), (260, 150), (308, 190), (316, 250),
                (200, 232)], rambut)
        p.garis([(110, 200), (290, 200)], "#C9A227", 5)
        p.garis([(130, 172), (270, 172)], "#C9A227", 4)
        p.elips(296, 236, 22, 18, rambut)
    if r.get("tanduk"):
        for sisi in (-1, 1):
            p.poli([(200 + sisi * 70, 170), (200 + sisi * 112, 70), (200 + sisi * 104, 178)], "#F2E6C9")
    if r.get("mahkota"):
        p.poli([(120, 166), (120, 96), (150, 128), (175, 82), (200, 120), (225, 82), (250, 128),
                (280, 96), (280, 166)], "#F4C430")
        for x in (150, 200, 250):
            p.elips(x, 148, 9, 9, "#D63031", tebal=2)

    _mata(p, ekspresi, kedip, r.get("kacamata"))
    if r.get("kumis"):
        p.poli([(160, 318), (200, 308), (240, 318), (230, 332), (200, 322), (170, 332)], GARIS, tebal=0)
    _mulut(p, ekspresi, buka)
    if r.get("taring"):
        for x in (178, 222):
            p.poli([(x - 9, 344), (x + 9, 344), (x, 372)], "#FFFFFF", tebal=2)
    if ekspresi == "takut":  # keringat
        p.poli([(300, 220), (290, 248), (300, 258), (310, 248)], "#7FD3FF", tebal=2)
    if gaya != "jilbab" and not pocong and ekspresi in ("senang", "malu"):
        for x in (130, 270):
            p.elips(x, 318, 16, 9, "#F08A8A", tebal=0)

    return img.resize((max(1, round(W * f)), int(tinggi)), Image.LANCZOS)


# ================================================================ BAGIAN TUBUH BERGERAK
def _info(nama):
    k = karakter.cari(nama) or karakter.KARAKTER[0]
    r = k["rupa"]
    lebar = 92 if r.get("gendut") else 72
    return k, r, lebar


def punya_kaki(nama):
    r = _info(nama)[1]
    return not (r.get("pocong") or r.get("gaun"))


def punya_lengan(nama):
    return not _info(nama)[1].get("pocong")


@lru_cache(maxsize=60)
def badan(nama, ekspresi, buka, kedip, tinggi):
    """Kepala + badan (tanpa lengan & kaki)."""
    return _gambar(nama, ekspresi, buka, kedip, 1, int(tinggi))


def _kanvas_bagian(ukuran_unit, f):
    kk = f * (S if f <= 1 else 2)
    img = Image.new("RGBA", (int(ukuran_unit * kk), int(ukuran_unit * kk)), (0, 0, 0, 0))
    return img, Pena(ImageDraw.Draw(img), kk), kk


@lru_cache(maxsize=40)
def _lengan_dasar(nama, sisi, tinggi):
    """Lengan menggantung ke bawah, titik putar (bahu) di tengah gambar."""
    k, r, lebar = _info(nama)
    f = tinggi / H
    U = 620                        # kanvas persegi (unit), bahu di (310, 310)
    img, p, kk = _kanvas_bagian(U, f)
    c = U / 2
    baju = r["baju"] if r["rambut"] != "botak" else r["kulit"]
    if sisi == 1 and (r.get("sapu") or r.get("tongkat")):   # benda dipegang tangan kanan
        if r.get("sapu"):
            p.garis([(c + 4, c + 70), (c + 10, c + 280)], "#8D6E63", 9)
            p.poli([(c - 18, c + 262), (c + 34, c + 262), (c + 52, c + 300), (c - 34, c + 300)], "#E6B85C")
        else:
            p.garis([(c + 2, c + 110), (c + 8, c + 270)], "#6D4C41", 10)
    p.kotak(c - 16, c - 12, c + 16, c + 125, _gelap(baju, 0.85), r=16)
    p.elips(c, c + 132, 17, 17, r["kulit"])
    return img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS)


@lru_cache(maxsize=40)
def _kaki_dasar(nama, sisi, tinggi):
    """Kaki lurus ke bawah, titik putar (pinggul) di tengah gambar."""
    k, r, lebar = _info(nama)
    f = tinggi / H
    U = 300
    img, p, kk = _kanvas_bagian(U, f)
    c = U / 2
    p.kotak(c - 9, c - 6, c + 9, c + 116, _gelap(r["celana"], 0.6), r=8, tebal=0)
    p.elips(c + sisi * 6, c + 120, 24, 12, r["sepatu"], tebal=3)
    return img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS)


@lru_cache(maxsize=400)
def _putar(jenis, nama, sisi, tinggi, sudut):
    dasar = (_lengan_dasar if jenis == "lengan" else _kaki_dasar)(nama, sisi, tinggi)
    if sudut == 0:
        return dasar
    return dasar.rotate(sudut, resample=Image.BICUBIC)


def tokoh(nama, ekspresi="normal", buka=0, kedip=False, tinggi=H, pose=None):
    """Gambar tokoh lengkap dengan pose.
    pose: dict sudut derajat {'lk','lr','kk','kr'} (lengan kiri/kanan, kaki kiri/kanan).
    Lengan: 0 = menggantung, 90 = lurus ke samping, 160 = ke atas.
    Kaki: positif = ayun ke kanan layar.
    Hasil: (gambar RGBA, x_kaki, y_kaki) - posisi telapak kaki di dalam gambar."""
    pose = pose or {}
    tinggi = int(tinggi)
    f = tinggi / H
    _, r, lebar = _info(nama)
    pad = int(260 * f)                      # ruang tambahan kiri/kanan/atas untuk lengan terangkat
    b = badan(nama, ekspresi, buka, kedip, tinggi)
    img = Image.new("RGBA", (b.width + 2 * pad, b.height + pad), (0, 0, 0, 0))

    def tempel(sp, ux, uy):           # tempel sprite yang titik putarnya di tengah ke titik (unit)
        img.alpha_composite(sp, (int(pad + ux * f - sp.width / 2), int(pad + uy * f - sp.height / 2)))

    q = lambda v: int(round(v / 3.0) * 3)  # bulatkan sudut supaya cache efektif
    if punya_kaki(nama):
        tempel(_putar("kaki", nama, -1, tinggi, q(pose.get("kk", 0))), 200 - 26, 560)
        tempel(_putar("kaki", nama, 1, tinggi, q(pose.get("kr", 0))), 200 + 26, 560)
    img.alpha_composite(b, (pad, pad))
    if punya_lengan(nama):
        bahu = lebar + 4
        tempel(_putar("lengan", nama, -1, tinggi, -q(pose.get("lk", 0))), 200 - bahu, 420)
        tempel(_putar("lengan", nama, 1, tinggi, q(pose.get("lr", 0))), 200 + bahu, 420)
    return img, pad + int(200 * f), pad + int(690 * f)


EKSPRESI = ("normal", "senang", "takut", "kaget", "marah", "sedih", "pusing")
