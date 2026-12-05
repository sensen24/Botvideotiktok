"""Perpustakaan 100+ tempat Indonesia untuk latar cadangan (digambar dengan kode, tanpa AI).
Tempat dipilih otomatis dari kode + deskripsi latar di naskah (kata kunci Indonesia & Inggris).

Cara menambah tempat: tambahkan satu baris di TOKO, ALAM, atau DALAM di bawah."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config

FONT = f"{config.FONT_DIR}/DejaVuSans-Bold.ttf"
_font_cache = {}


def _font(uk):
    if uk not in _font_cache:
        _font_cache[uk] = ImageFont.truetype(FONT, uk)
    return _font_cache[uk]


def _w(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3])


def _hex(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(h, str) else h


class K:
    """Kanvas gambar + alat bantu."""

    def __init__(self, img, rnd, malam, seram, langit):
        self.img, self.rnd = img, rnd
        self.d = ImageDraw.Draw(img, "RGBA")
        self.W, self.H = img.size
        self.tanah = int(self.H * 0.80)
        self.malam, self.seram, self.langit = malam, seram, langit

    # ---------------------------------------------------------------- dasar
    def grad(self, y0, y1, a, b, x0=0, x1=None):
        x1 = self.W if x1 is None else x1
        for y in range(int(y0), int(y1)):
            t = (y - y0) / max(1, y1 - y0)
            self.d.line([(x0, y), (x1, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))

    LANGIT = {"malam": ((8, 12, 30), (34, 42, 70)), "senja": ((70, 50, 110), (245, 150, 90)),
              "siang": ((90, 150, 215), (195, 220, 240)), "mendung": ((80, 86, 96), (150, 156, 164)),
              "subuh": ((40, 60, 100), (200, 170, 160))}

    def langit_bukit(self, bukit=None, garis=0.55):
        d, r = self.d, self.rnd
        self.grad(0, self.tanah, *self.LANGIT.get(self.langit, self.LANGIT["malam"]))
        if self.langit == "siang":
            for _ in range(5):
                cx, cy = r.randint(0, self.W), r.randint(100, int(self.H * 0.3))
                for j in range(5):
                    rr = r.randint(50, 90)
                    d.ellipse([cx + j * 50 - rr, cy - rr * 0.6, cx + j * 50 + rr, cy + rr * 0.6], fill=(255, 255, 255, 200))
        elif self.langit in ("malam", "subuh"):
            for _ in range(70):
                x, y = r.randint(0, self.W), r.randint(0, int(self.H * 0.4))
                d.ellipse([x, y, x + 3, y + 3], fill=(255, 255, 240, r.randint(90, 220)))
        if self.langit == "senja":
            d.ellipse([self.W * 0.6, self.tanah - 520, self.W * 0.6 + 180, self.tanah - 340], fill=(255, 200, 120))
        wb = bukit or ((20, 34, 40) if self.malam else (70, 120, 80))
        for i in range(3):
            yb = int(self.H * (garis + i * 0.06))
            pts = [(0, self.H)] + [(x, yb - int(60 * math.sin(x / 300 + i * 2) + r.randint(0, 40)))
                                   for x in range(0, self.W + 60, 60)] + [(self.W, self.H)]
            d.polygon(pts, fill=_w(wb, 0.6 + 0.15 * i))

    def tanah_jalan(self, a=None, b=None, aspal=False):
        if aspal:
            a, b = ((44, 44, 48), (24, 24, 26)) if self.malam else ((96, 96, 100), (70, 70, 74))
        a = a or ((52, 46, 40) if self.malam else (150, 125, 95))
        b = b or ((30, 26, 24) if self.malam else (110, 90, 70))
        self.grad(self.tanah, self.H, a, b)
        d = self.d
        if aspal:
            d.rectangle([0, self.tanah, self.W, self.tanah + 30], fill=(150, 150, 150))   # trotoar
            for x in range(0, self.W, 200):   # marka jalan
                d.rectangle([x, self.tanah + 260, x + 110, self.tanah + 276], fill=(240, 240, 240, 200))
        for _ in range(40):
            x, y = self.rnd.randint(0, self.W), self.rnd.randint(self.tanah + 10, self.H)
            d.line([(x, y), (x + self.rnd.randint(-40, 40), y + self.rnd.randint(-6, 6))], fill=(0, 0, 0, 50), width=2)

    def daun(self, cx, cy, rx, ry, dasar, n=260, uk=26):
        d, r = self.d, self.rnd
        for lapis in range(3):
            for _ in range(n // 3):
                a = r.random() * 2 * math.pi
                rr = math.sqrt(r.random())
                x, y = cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr
                t = 0.55 + 0.25 * lapis + 0.17 * (-(x - cx) / rx - (y - cy) / ry) + r.uniform(-0.08, 0.08)
                c = _w(dasar, max(0.35, min(1.45, t)))
                ang, L = r.uniform(0, 6.28), uk * r.uniform(0.7, 1.25)
                ux, uy = math.cos(ang), math.sin(ang)
                px, py = -uy, ux
                d.polygon([(x, y), (x + ux * L * .5 + px * L * .28, y + uy * L * .5 + py * L * .28),
                           (x + ux * L, y + uy * L), (x + ux * L * .5 - px * L * .28, y + uy * L * .5 - py * L * .28)], fill=c)

    def pohon(self, x, tinggi=700, lebar=260, dasar=None, batang=(78, 62, 46)):
        dasar = dasar or ((26, 52, 32) if self.malam else (50, 115, 55))
        self.d.line([(x, self.tanah + 10), (x + self.rnd.randint(-20, 20), self.tanah - tinggi * 0.75)], fill=batang, width=34)
        for _ in range(4):
            self.daun(x + self.rnd.randint(-lebar // 2, lebar // 2), self.tanah - tinggi + self.rnd.randint(-60, 120),
                      lebar * 0.6, lebar * 0.4, dasar, n=220, uk=28)

    def kelapa(self, x, tinggi=760):
        d = self.d
        top = self.tanah - tinggi
        pts = [(x + math.sin(t / 10 * 2) * 40, self.tanah - tinggi * t / 10) for t in range(11)]
        for j in range(10):
            d.line([pts[j], pts[j + 1]], fill=(110, 90, 66), width=int(34 - j * 1.5))
        tx, ty = pts[-1]
        dasar = (40, 100, 40) if not self.malam else (22, 50, 28)
        for a in range(11):
            ang = a * 2 * math.pi / 11
            for t_ in range(16):
                t = t_ / 16
                bx, by = tx + math.cos(ang) * 300 * t, ty + math.sin(ang) * 150 * t + t * t * 150
                for s in (-1, 1):
                    d.line([(bx, by), (bx + s * 26 * math.sin(ang + 1.5), by + 34)], fill=_w(dasar, 0.85 + 0.3 * (a % 2)), width=4)
        _ = top

    def lampu_jalan(self, x):
        d = self.d
        d.line([(x, self.tanah), (x, self.tanah - 820)], fill=(70, 70, 74), width=14)
        d.line([(x, self.tanah - 820), (x + 120, self.tanah - 840)], fill=(70, 70, 74), width=10)
        d.ellipse([x + 100, self.tanah - 850, x + 160, self.tanah - 820], fill=(255, 220, 140) if self.malam else (210, 210, 200))

    def mobil(self, x, warna=(200, 200, 205), angkot=False):
        d, y = self.d, self.tanah + 150
        warna = (40, 140, 220) if angkot else warna
        d.rounded_rectangle([x, y - 200, x + 520, y], radius=40, fill=warna)
        d.rounded_rectangle([x + 60, y - 330 if angkot else y - 300, x + 440, y - 190], radius=40, fill=_w(warna, 0.95))
        for i in range(3 if angkot else 2):
            wx = x + 90 + i * (120 if angkot else 170)
            d.rectangle([wx, y - (310 if angkot else 280), wx + (100 if angkot else 150), y - 210], fill=(60, 80, 100))
        for wx in (x + 110, x + 410):
            d.ellipse([wx - 55, y - 55, wx + 55, y + 55], fill=(25, 25, 25))
            d.ellipse([wx - 24, y - 24, wx + 24, y + 24], fill=(160, 160, 160))
        if angkot:
            d.text((x + 150, y - 160), "ANGKOT 05", fill=(255, 255, 255), font=_font(34))

    def motor(self, x, warna=(200, 40, 40)):
        d, y = self.d, self.tanah + 60
        for wx in (x, x + 190):
            d.ellipse([wx - 44, y - 44, wx + 44, y + 44], fill=(25, 25, 25))
            d.ellipse([wx - 20, y - 20, wx + 20, y + 20], fill=(150, 150, 150))
        d.polygon([(x + 10, y - 40), (x + 150, y - 50), (x + 200, y - 20), (x + 60, y - 10)], fill=warna)
        d.rounded_rectangle([x + 40, y - 80, x + 150, y - 50], radius=14, fill=(30, 30, 30))
        d.line([(x + 170, y - 50), (x + 200, y - 120)], fill=(40, 40, 40), width=10)
        d.line([(x + 180, y - 120), (x + 240, y - 120)], fill=(40, 40, 40), width=8)

    def gerobak(self, x, teks="BAKSO"):
        d, y = self.d, self.tanah + 40
        d.rectangle([x, y - 300, x + 340, y - 60], fill=(250, 250, 245), outline=(120, 90, 60), width=6)
        d.rectangle([x + 20, y - 280, x + 320, y - 200], fill=(70, 160, 200, 120))
        d.text((x + 50, y - 180), teks, fill=(200, 30, 30), font=_font(48))
        d.rectangle([x - 20, y - 330, x + 360, y - 300], fill=(200, 60, 40))
        for wx in (x + 60, x + 280):
            d.ellipse([wx - 40, y - 80, wx + 40, y], fill=(40, 40, 40))
        d.ellipse([x + 200, y - 380, x + 290, y - 300], fill=(180, 180, 186))   # dandang

    def papan(self, x, y, w, teks, warna=(30, 80, 160), warna_teks=(255, 255, 255), uk=None):
        uk = uk or max(26, min(64, int(w / max(4, len(teks)) * 1.5)))
        tw = self.d.textlength(teks, font=_font(uk))
        h = uk + 30
        self.d.rectangle([x, y, x + w, y + h], fill=warna, outline=_w(warna, 0.6), width=4)
        self.d.text((x + (w - tw) / 2, y + 14), teks, fill=warna_teks, font=_font(uk))
        if self.malam:   # papan nama menyala
            self.d.rectangle([x - 6, y - 6, x + w + 6, y + h + 6], outline=(255, 255, 200, 60), width=6)

    # ---------------------------------------------------------------- bangunan generik
    def fasad(self, x, w, h, dinding, atap="genteng", teks=None, warna_papan=(30, 80, 160),
              pintu="kayu", isi=None, lantai=1, kanopi=None, kubah=None):
        d, r = self.d, self.rnd
        dw = _hex(dinding)
        y1 = self.tanah
        y0 = y1 - h
        self.grad(y0, y1, _w(dw, 0.8), dw, x, x + w)
        for _ in range(12):   # tekstur dinding
            nx, ny = r.randint(int(x), int(x + w) - 20), r.randint(int(y0), int(y1) - 20)
            d.line([(nx, ny), (nx + r.randint(-25, 25), ny + r.randint(6, 26))], fill=_w(dw, 0.82), width=2)
        d.rectangle([x, y1 - 26, x + w, y1], fill=_w(dw, 0.55))
        if atap == "genteng":
            ta = min(h * 0.42, 330)
            at = (122, 59, 42)
            d.polygon([(x - 50, y0), (x + w + 50, y0), (x + w * 0.82, y0 - ta), (x + w * 0.18, y0 - ta)], fill=at)
            for i in range(1, 8):
                yy = y0 - ta * i / 8
                d.line([(x - 50 + (w * 0.18 + 50) * i / 8, yy), (x + w + 50 - (w * 0.18 + 50) * i / 8, yy)], fill=_w(at, 0.7), width=4)
            for j in range(0, int(w) + 100, 30):
                d.line([(x - 50 + j, y0), (x - 50 + j + (w / 2 - j) * 0.18, y0 - ta)], fill=_w(at, 0.8), width=2)
        elif atap == "seng":
            d.polygon([(x - 40, y0), (x + w + 40, y0), (x + w - 20, y0 - 120), (x + 20, y0 - 120)], fill=(110, 120, 130))
            for j in range(0, int(w) + 80, 36):
                d.line([(x - 40 + j, y0), (x - 20 + j * 0.95, y0 - 120)], fill=(80, 90, 100), width=3)
        elif atap == "datar":
            d.rectangle([x - 20, y0 - 40, x + w + 20, y0], fill=_w(dw, 0.7))
        if kubah:   # kubah di atas bubungan
            yk = y0 - (min(h * 0.42, 330) if atap == "genteng" else 40)
            d.rectangle([x + w / 2 - w * 0.18, yk - 60, x + w / 2 + w * 0.18, yk + 4], fill=_w(dw, 0.95))
            d.pieslice([x + w / 2 - w * 0.2, yk - 60 - w * 0.3, x + w / 2 + w * 0.2, yk - 60 + w * 0.1], 180, 360, fill=_hex(kubah))
            d.line([(x + w / 2, yk - 60 - w * 0.1), (x + w / 2, yk - 60 - w * 0.2)], fill=(200, 170, 60), width=8)
        # lantai atas: jendela berderet
        tinggi_lt = h / lantai
        for lt in range(1, lantai):
            yy = y0 + tinggi_lt * (lantai - lt - 1) + tinggi_lt * 0.25
            for i in range(max(2, int(w / 220))):
                wx = x + 40 + i * (w - 80) / max(2, int(w / 220))
                self.jendela(wx, yy, 150, tinggi_lt * 0.5)
        # lantai dasar
        dasar_y = y1 - tinggi_lt
        if teks:
            self.papan(x + w * 0.08, dasar_y + 10, w * 0.84, teks, warna_papan)
        py = dasar_y + tinggi_lt * 0.32
        if pintu == "rolling":
            d.rectangle([x + w * 0.1, py, x + w * 0.9, y1 - 26], fill=(150, 150, 156))
            for yy in range(int(py), int(y1 - 26), 14):
                d.line([(x + w * 0.1, yy), (x + w * 0.9, yy)], fill=(120, 120, 126), width=3)
            d.rectangle([x + w * 0.1, py, x + w * 0.9, py + (y1 - py) * 0.45], fill=(40, 34, 30))   # setengah terbuka
        elif pintu == "kaca":
            kaca = (255, 235, 180) if self.malam else (150, 190, 210)
            d.rectangle([x + w * 0.08, py, x + w * 0.92, y1 - 26], fill=kaca, outline=(60, 60, 64), width=8)
            for i in range(1, 4):
                d.line([(x + w * 0.08 + w * 0.84 * i / 4, py), (x + w * 0.08 + w * 0.84 * i / 4, y1 - 26)], fill=(60, 60, 64), width=6)
            d.polygon([(x + w * 0.15, y1 - 60), (x + w * 0.3, py + 20), (x + w * 0.36, py + 20), (x + w * 0.21, y1 - 60)], fill=(255, 255, 255, 60))
        elif pintu == "lengkung":
            for i in range(max(1, int(w / 200))):
                ax = x + 40 + i * 200
                d.rectangle([ax, py + 60, ax + 120, y1 - 26], fill=(60, 90, 70))
                d.pieslice([ax, py, ax + 120, py + 120], 180, 360, fill=(60, 90, 70))
        else:   # pintu kayu + jendela
            pw = min(200, w * 0.22)
            d.rectangle([x + w / 2 - pw / 2, py, x + w / 2 + pw / 2, y1 - 26], fill=(104, 68, 38), outline=(60, 40, 24), width=6)
            self.jendela(x + w * 0.1, py + 20, min(180, w * 0.22), (y1 - py) * 0.5)
            self.jendela(x + w * 0.9 - min(180, w * 0.22), py + 20, min(180, w * 0.22), (y1 - py) * 0.5)
        if kanopi:
            kc = _hex(kanopi)
            d.polygon([(x - 10, py - 10), (x + w + 10, py - 10), (x + w + 50, py + 70), (x - 50, py + 70)], fill=kc)
            for j in range(0, int(w) + 100, 60):
                d.polygon([(x - 50 + j, py + 70), (x - 20 + j, py + 70), (x - 35 + j, py + 92)], fill=_w(kc, 0.8))
        for item in (isi or []):
            ISI[item](self, x, w, y1)

    def jendela(self, x, y, w, h):
        d = self.d
        nyala = self.malam and self.rnd.random() < 0.5
        d.rectangle([x - 8, y - 8, x + w + 8, y + h + 8], fill=(70, 50, 30))
        d.rectangle([x, y, x + w, y + h], fill=(240, 200, 110) if nyala else ((30, 36, 50) if self.malam else (140, 180, 205)))
        d.line([(x + w / 2, y), (x + w / 2, y + h)], fill=(70, 50, 30), width=5)
        d.line([(x, y + h / 2), (x + w, y + h / 2)], fill=(70, 50, 30), width=5)

    # ---------------------------------------------------------------- ruangan
    def ruang(self, dinding=(210, 200, 170), lantai=(190, 175, 150), ubin=True):
        d = self.d
        dw = _hex(dinding)
        if self.seram:
            dw = _w(dw, 0.55)
        self.lt = int(self.H * 0.74)
        self.grad(0, self.lt, dw, _w(dw, 0.8))
        la = _hex(lantai)
        if self.seram:
            la = _w(la, 0.6)
        self.grad(self.lt, self.H, la, _w(la, 0.85))
        if ubin:
            tx, ty = self.W / 2, self.lt - 700
            for i in range(-14, 15):
                xb = self.W / 2 + i * 150
                d.line([(tx + (xb - tx) * (self.lt - ty) / (self.H - ty), self.lt), (xb, self.H)], fill=_w(la, 0.75) + (150,), width=3)
            for j in range(1, 10):
                y = self.lt + (self.H - self.lt) * (j / 9) ** 1.8
                d.line([(0, y), (self.W, y)], fill=_w(la, 0.75) + (150,), width=3)
        d.rectangle([0, self.lt - 30, self.W, self.lt], fill=_w(dw, 0.45))
        r = self.rnd
        for _ in range(2):   # bingkai foto / lukisan pemandangan
            fx, fy = r.randint(80, self.W - 300), r.randint(int(self.H * 0.1), int(self.H * 0.3))
            d.rectangle([fx, fy, fx + 220, fy + 160], fill=(120, 90, 50))
            d.rectangle([fx + 14, fy + 14, fx + 206, fy + 146], fill=(150, 190, 210))
            d.polygon([(fx + 14, fy + 146), (fx + 90, fy + 60), (fx + 160, fy + 146)], fill=(70, 120, 70))
        cx = r.randint(100, self.W - 200)   # kalender dinding
        d.rectangle([cx, self.H * 0.36, cx + 130, self.H * 0.36 + 170], fill=(240, 236, 226))
        d.rectangle([cx, self.H * 0.36, cx + 130, self.H * 0.36 + 40], fill=(200, 40, 40))
        for i in range(4):
            for j in range(5):
                d.rectangle([cx + 10 + j * 24, self.H * 0.36 + 54 + i * 26, cx + 26 + j * 24, self.H * 0.36 + 70 + i * 26], fill=(90, 90, 90))
        d.rectangle([self.W - 160, self.H * 0.42, self.W - 120, self.H * 0.42 + 60], fill=(240, 240, 240), outline=(150, 150, 150), width=3)  # stop kontak
        bx = int(self.W * 0.5)
        d.line([(bx, 0), (bx, int(self.H * 0.08))], fill=(20, 20, 20), width=4)
        d.ellipse([bx - 24, int(self.H * 0.08), bx + 24, int(self.H * 0.08) + 50], fill=(255, 220, 140))


# ==================================================================== ISI (properti)
def _rak_barang(k, x, w, y1, n=4):
    d = k.d
    for i in range(n):
        yy = y1 - 120 - i * 110
        d.rectangle([x, yy, x + w, yy + 12], fill=(120, 90, 60))
        for j in range(int(w / 40)):
            c = k.rnd.choice(((220, 50, 40), (250, 200, 40), (40, 100, 190), (40, 150, 80), (240, 240, 240), (240, 130, 40)))
            hh = k.rnd.randint(50, 90)
            d.rectangle([x + 6 + j * 40, yy - hh, x + 36 + j * 40, yy], fill=c, outline=_w(c, 0.6), width=2)


ISI = {
    "etalase_obat": lambda k, x, w, y1: _rak_barang(k, x + w * 0.15, w * 0.7, y1 - 20, 3),
    "barang": lambda k, x, w, y1: _rak_barang(k, x + w * 0.12, w * 0.76, y1 - 20, 4),
    "ban": lambda k, x, w, y1: [k.d.ellipse([x + 40 + i * 90, y1 - 140 - (i % 2) * 70, x + 120 + i * 90, y1 - 60 - (i % 2) * 70],
                                            outline=(25, 25, 25), width=22) for i in range(int(w / 100))],
    "motor": lambda k, x, w, y1: k.motor(x + w * 0.5),
    "gerobak": lambda k, x, w, y1: k.gerobak(x + w * 0.6),
    "meja_makan": lambda k, x, w, y1: [k.d.rectangle([x + 40 + i * 260, y1 - 150, x + 240 + i * 260, y1 - 130], fill=(150, 104, 60))
                                       for i in range(int(w / 280))],
    "pot": lambda k, x, w, y1: [k.daun(x + p, y1 - 90, 40, 34, (40, 110, 50), n=60, uk=18) for p in (30, w - 30)],
    "bendera": lambda k, x, w, y1: (k.d.line([(x + w + 120, y1), (x + w + 120, y1 - 900)], fill=(190, 190, 190), width=10),
                                    k.d.rectangle([x + w + 125, y1 - 890, x + w + 300, y1 - 835], fill=(220, 30, 40)),
                                    k.d.rectangle([x + w + 125, y1 - 835, x + w + 300, y1 - 780], fill=(250, 250, 250))),
    "salib": lambda k, x, w, y1: (k.d.rectangle([x + w / 2 - 10, y1 - k.H * 0.6 - 160, x + w / 2 + 10, y1 - k.H * 0.6], fill=(240, 240, 240)),
                                  k.d.rectangle([x + w / 2 - 60, y1 - k.H * 0.6 - 120, x + w / 2 + 60, y1 - k.H * 0.6 - 100], fill=(240, 240, 240))),
    "lampion": lambda k, x, w, y1: [k.d.ellipse([x + 30 + i * 120, y1 - 560, x + 100 + i * 120, y1 - 480], fill=(220, 30, 30), outline=(240, 200, 60), width=4)
                                    for i in range(int(w / 130))],
    "pompa_bensin": lambda k, x, w, y1: [(k.d.rectangle([x + 80 + i * 300, y1 - 300, x + 200 + i * 300, y1], fill=(220, 30, 40)),
                                          k.d.rectangle([x + 100 + i * 300, y1 - 270, x + 180 + i * 300, y1 - 200], fill=(240, 240, 240)))
                                         for i in range(int(w / 320))],
    "kardus": lambda k, x, w, y1: [k.d.rectangle([x + 40 + i * 110, y1 - 100 - (i % 3) * 90, x + 140 + i * 110, y1 - (i % 3) * 90],
                                                 fill=(190, 150, 100), outline=(130, 100, 60), width=3) for i in range(int(w / 120))],
    "cerobong": lambda k, x, w, y1: [k.d.rectangle([x + w * p, y1 - k.H * 0.55, x + w * p + 70, y1 - 300], fill=(150, 80, 60)) for p in (0.2, 0.7)],
    "kereta": lambda k, x, w, y1: k.d.rectangle([x - 200, y1 - 330, x + w + 200, y1 - 60], fill=(230, 120, 40), outline=(90, 50, 20), width=6),
    "bianglala": lambda k, x, w, y1: [k.d.ellipse([x + w / 2 - 380, y1 - 1100, x + w / 2 + 380, y1 - 340], outline=(240, 200, 60), width=10)] +
    [k.d.ellipse([x + w / 2 + math.cos(a) * 380 - 30, y1 - 720 + math.sin(a) * 380 - 30, x + w / 2 + math.cos(a) * 380 + 30,
                  y1 - 720 + math.sin(a) * 380 + 30], fill=k.rnd.choice(((220, 40, 40), (40, 120, 220), (40, 180, 90))))
     for a in [i * 0.628 for i in range(10)]],
}

# ==================================================================== TOKO & BANGUNAN (luar)
# (kata kunci, teks papan, warna dinding, warna papan, pintu, isi, atap, lantai, kanopi, kubah)
TOKO = [
    (("apotek", "pharmacy"), "APOTEK SEHAT", "#E8F0EA", (30, 140, 80), "kaca", ["etalase_obat"], "datar", 1, None, None),
    (("bengkel", "workshop", "garage"), "BENGKEL MOTOR JAYA", "#C9C2B0", (220, 120, 20), "rolling", ["ban", "motor"], "seng", 1, None, None),
    (("minimarket", "indomaret", "alfamart", "convenience"), "MINIMARKET 24 JAM", "#F4F4F2", (200, 30, 30), "kaca", ["barang"], "datar", 1, "#1E50A0", None),
    (("salon", "beauty"), "SALON CANTIK", "#F6D6E0", (200, 60, 120), "kaca", ["pot"], "datar", 1, "#E05A90", None),
    (("kelontong", "toko sembako", "grocery"), "TOKO KELONTONG MAKMUR", "#E8D8B0", (40, 90, 170), "rolling", ["barang"], "genteng", 1, None, None),
    (("toko emas", "jewelry", "emas"), "TOKO EMAS SINAR", "#F8F0D8", (180, 140, 30), "kaca", [], "datar", 1, "#B08A20", None),
    (("laundry", "binatu"), "LAUNDRY KILAT", "#D8EEF8", (30, 130, 200), "kaca", [], "datar", 1, "#30A0E0", None),
    (("konter", "pulsa", "hp", "phone shop"), "KONTER PULSA & HP", "#F4F4F4", (230, 90, 20), "kaca", ["barang"], "datar", 1, None, None),
    (("padang", "rumah makan", "restaurant", "rm "), "RUMAH MAKAN PADANG", "#F2E2C0", (200, 40, 30), "kaca", ["meja_makan"], "genteng", 1, "#C0302A", None),
    (("bakso", "mie ayam", "noodle"), "BAKSO PAK KUMIS", "#F0E6D0", (200, 40, 30), "kayu", ["gerobak", "meja_makan"], "seng", 1, None, None),
    (("martabak", "terang bulan"), "MARTABAK BANGKA", "#F4E4B0", (120, 40, 140), "kayu", ["gerobak"], "seng", 1, None, None),
    (("kantor polisi", "polsek", "polres", "police"), "POLSEK SUKAMAJU", "#D8DCE4", (30, 50, 90), "kaca", ["bendera"], "genteng", 1, None, None),
    (("balai desa", "kantor desa", "kelurahan", "village office"), "BALAI DESA SUKAMAJU", "#F0EEE4", (30, 100, 60), "kayu", ["bendera"], "genteng", 1, None, None),
    (("kantor pos", "post office"), "KANTOR POS", "#F6F0E0", (230, 120, 20), "kaca", [], "genteng", 1, None, None),
    (("bank", "atm"), "BANK RAKYAT", "#EEF2F6", (20, 60, 140), "kaca", ["pot"], "datar", 2, None, None),
    (("puskesmas", "health center"), "PUSKESMAS SUKAMAJU", "#EAF4EE", (30, 150, 90), "kaca", ["pot"], "genteng", 1, None, None),
    (("klinik", "clinic", "dokter"), "KLINIK PRATAMA", "#F2F6F8", (40, 150, 170), "kaca", [], "datar", 1, None, None),
    (("rumah sakit", "hospital", "rsud"), "RSUD SUKAMAJU", "#F4F6F8", (200, 30, 40), "kaca", [], "datar", 3, None, None),
    (("hotel",), "HOTEL MELATI", "#EAE0D0", (120, 40, 60), "kaca", ["pot"], "datar", 3, None, None),
    (("losmen", "penginapan", "guest house", "homestay"), "PENGINAPAN MAWAR", "#E0D8C8", (120, 60, 40), "kayu", ["pot"], "genteng", 2, None, None),
    (("smp", "junior high"), "SMP NEGERI 1", "#F2EEE4", (30, 80, 160), "kayu", ["bendera"], "genteng", 2, None, None),
    (("sma", "smk", "high school"), "SMA NEGERI 3", "#F2EEE4", (120, 120, 130), "kayu", ["bendera"], "genteng", 2, None, None),
    (("tk", "paud", "kindergarten"), "TK PELANGI", "#FFE8A0", (230, 80, 120), "kayu", ["pot"], "genteng", 1, "#40A0E0", None),
    (("kampus", "universitas", "university", "kuliah"), "UNIVERSITAS NUSANTARA", "#E8E8EC", (40, 40, 120), "kaca", ["pot"], "datar", 3, None, None),
    (("terminal", "bus station"), "TERMINAL BUS", "#D8D8D0", (30, 90, 150), "lengkung", ["gerobak"], "seng", 1, None, None),
    (("stasiun", "train station"), "STASIUN SUKAMAJU", "#F0EAD8", (40, 60, 120), "lengkung", ["kereta"], "genteng", 1, None, None),
    (("spbu", "pom bensin", "gas station", "pertamina"), "SPBU 34.123", "#F4F4F4", (220, 30, 40), "kaca", ["pompa_bensin"], "datar", 1, "#E02030", None),
    (("pabrik", "factory"), "PT MAJU JAYA", "#B8BCC0", (80, 80, 90), "rolling", ["cerobong", "kardus"], "seng", 2, None, None),
    (("gudang", "warehouse"), "GUDANG", "#A8A090", (90, 80, 60), "rolling", ["kardus"], "seng", 1, None, None),
    (("toko bangunan", "material", "hardware"), "TOKO BANGUNAN SENTOSA", "#D0C8B0", (230, 150, 20), "rolling", ["kardus"], "seng", 1, None, None),
    (("butik", "toko baju", "clothing", "distro"), "BUTIK MODE", "#F4E6EC", (40, 40, 40), "kaca", ["barang"], "datar", 1, "#202020", None),
    (("toko roti", "bakery", "kue"), "TOKO ROTI ENAK", "#F8E6C8", (170, 100, 40), "kaca", ["barang"], "datar", 1, "#C07830", None),
    (("warnet", "internet cafe", "game center"), "WARNET GAMER", "#2A2A36", (40, 200, 120), "kaca", [], "datar", 1, None, None),
    (("pangkas", "barbershop", "cukur"), "PANGKAS RAMBUT", "#E8EEF4", (200, 30, 30), "kaca", ["pot"], "datar", 1, "#2050C0", None),
    (("rental ps", "playstation"), "RENTAL PS", "#303048", (60, 120, 240), "kaca", [], "datar", 1, None, None),
    (("fotokopi", "fotocopy", "percetakan", "print"), "FOTOKOPI & ATK", "#F0F0E8", (30, 120, 200), "kaca", ["barang"], "datar", 1, None, None),
    (("kantor camat", "kecamatan"), "KANTOR CAMAT", "#F2F0E6", (30, 100, 60), "kayu", ["bendera"], "genteng", 2, None, None),
    (("gereja", "church"), "GEREJA KASIH", "#F4F0E8", (90, 60, 40), "lengkung", ["salib"], "genteng", 2, None, None),
    (("klenteng", "vihara", "temple china"), "KLENTENG", "#C83020", (200, 160, 40), "lengkung", ["lampion"], "genteng", 1, None, None),
    (("pura", "balinese temple"), "PURA DESA", "#B88A60", (120, 70, 40), "lengkung", ["pot"], "genteng", 1, None, None),
    (("rumah duka", "funeral"), "RUMAH DUKA", "#E8E8E8", (40, 40, 40), "kayu", ["pot"], "genteng", 1, None, None),
    (("kafe", "cafe", "coffee", "kedai kopi"), "KOPI SENJA", "#3A2A22", (200, 150, 80), "kaca", ["pot", "meja_makan"], "datar", 1, "#5A3A2A", None),
    (("toko mainan", "toy"), "TOKO MAINAN CERIA", "#FFF0B0", (220, 60, 160), "kaca", ["barang"], "datar", 1, "#30B0E0", None),
    (("toko bunga", "florist"), "TOKO BUNGA", "#F4E8F0", (200, 80, 120), "kaca", ["pot"], "datar", 1, "#40A060", None),
    (("bioskop", "cinema"), "BIOSKOP RAKYAT", "#302030", (230, 190, 40), "kaca", [], "datar", 2, None, None),
    (("mall", "plaza", "shopping"), "PLAZA SUKAMAJU", "#E4E8EE", (30, 30, 30), "kaca", ["pot"], "datar", 3, None, None),
    (("kantor", "office"), "KANTOR PT SEJAHTERA", "#D8E0EA", (40, 60, 100), "kaca", ["pot"], "datar", 3, None, None),
    (("bandara", "airport"), "BANDARA", "#E8EEF2", (30, 90, 160), "kaca", [], "datar", 2, None, None),
    (("pertamini", "bensin eceran"), "PERTAMINI", "#E8D8B0", (220, 30, 40), "kayu", ["pompa_bensin"], "seng", 1, None, None),
    (("kos", "boarding house", "kost"), "KOS PUTRA BU SRI", "#E6DCC6", (40, 80, 150), "kayu", ["motor"], "genteng", 2, None, None),
    (("rumah mewah", "mansion", "rumah gedongan"), None, "#F4F2EC", (0, 0, 0), "kaca", ["pot"], "genteng", 2, None, None),
    (("pesantren", "pondok"), "PONDOK PESANTREN", "#F0EEE0", (30, 110, 70), "lengkung", [], "genteng", 2, None, "#2E8C64"),
    (("asrama", "dormitory"), "ASRAMA", "#E2E6E0", (60, 80, 120), "kayu", [], "genteng", 3, None, None),
    (("pos satpam", "security post"), "POS SATPAM", "#E8E8E0", (30, 50, 90), "kaca", [], "datar", 1, None, None),
    (("rumah gubuk", "gubuk reyot", "shack"), None, "#8A7050", (0, 0, 0), "kayu", [], "seng", 1, None, None),
    (("rumah panggung", "stilt house"), None, "#9A7048", (0, 0, 0), "kayu", [], "genteng", 1, None, None),
    (("joglo", "rumah adat jawa"), None, "#8A6040", (0, 0, 0), "kayu", ["pot"], "genteng", 1, None, None),
    (("pasar ikan", "fish market", "tpi"), "TPI PASAR IKAN", "#C8D8DC", (30, 100, 140), "lengkung", ["kardus"], "seng", 1, None, None),
]


# ==================================================================== ALAM & TEMPAT UMUM (luar)
def _sungai(k, jembatan=False, gantung=False):
    d = k.d
    k.langit_bukit((40, 100, 60))
    k.tanah_jalan()
    air = ((20, 40, 60), (12, 24, 40)) if k.malam else ((70, 130, 150), (40, 100, 120))
    d.polygon([(0, k.tanah + 60), (k.W, k.tanah + 20), (k.W, k.tanah + 320), (0, k.tanah + 380)], fill=air[0])
    for _ in range(50):
        x, y = k.rnd.randint(0, k.W), k.rnd.randint(k.tanah + 60, k.tanah + 340)
        d.line([(x, y), (x + k.rnd.randint(30, 80), y)], fill=(255, 255, 255, 90), width=3)
    for _ in range(12):
        x = k.rnd.randint(0, k.W)
        d.ellipse([x, k.tanah + 330, x + k.rnd.randint(60, 140), k.tanah + 400], fill=(110, 104, 96))   # batu kali
    if jembatan or gantung:
        y = k.tanah - (60 if not gantung else 120)
        if gantung:
            d.arc([-200, y - 300, k.W + 200, y + 60], 20, 160, fill=(80, 60, 40), width=8)
            for x in range(0, k.W, 60):
                d.line([(x, y - 200 + abs(x - k.W / 2) / k.W * 200), (x, y)], fill=(80, 60, 40), width=3)
        d.rectangle([0, y, k.W, y + 30], fill=(130, 96, 60))
        for x in range(0, k.W, 30):
            d.line([(x, y), (x, y + 30)], fill=(100, 72, 44), width=3)
    k.pohon(int(k.W * 0.1), 760, 300)
    k.pohon(int(k.W * 0.9), 700, 280)


def _danau(k):
    d = k.d
    k.langit_bukit((50, 90, 80), garis=0.5)
    air = ((16, 30, 50), (24, 44, 70)) if k.malam else ((80, 150, 190), (50, 120, 160))
    k.grad(k.H * 0.62, k.tanah + 200, *air)
    for _ in range(80):
        x, y = k.rnd.randint(0, k.W), k.rnd.randint(int(k.H * 0.62), k.tanah + 200)
        d.line([(x, y), (x + k.rnd.randint(20, 60), y)], fill=(255, 255, 255, 70), width=2)
    k.grad(k.tanah + 200, k.H, (90, 120, 60) if not k.malam else (30, 40, 26), (60, 90, 40) if not k.malam else (20, 28, 18))
    d.rectangle([k.W * 0.35, k.tanah + 140, k.W * 0.65, k.tanah + 200], fill=(130, 96, 60))   # dermaga kayu
    k.pohon(int(k.W * 0.08), 820, 300)


def _air_terjun(k):
    d = k.d
    k.langit_bukit((40, 90, 60), garis=0.35)
    d.polygon([(k.W * 0.2, k.tanah - 900), (k.W * 0.8, k.tanah - 900), (k.W * 0.9, k.tanah), (k.W * 0.1, k.tanah)], fill=(90, 90, 84))
    for i in range(40):   # tebing berbatu
        x, y = k.rnd.randint(int(k.W * 0.12), int(k.W * 0.88)), k.rnd.randint(k.tanah - 900, k.tanah)
        d.ellipse([x, y, x + k.rnd.randint(40, 110), y + k.rnd.randint(30, 70)], fill=_w((90, 90, 84), k.rnd.uniform(0.7, 1.2)))
    for i in range(30):   # aliran air terjun
        x = k.W * 0.42 + i * 7
        d.line([(x, k.tanah - 900), (x + k.rnd.randint(-6, 6), k.tanah)], fill=(220, 240, 250, 190), width=6)
    k.grad(k.tanah, k.H, (60, 130, 150), (40, 100, 120))
    for _ in range(30):   # buih
        x, y = k.W * 0.35 + k.rnd.randint(0, int(k.W * 0.3)), k.tanah + k.rnd.randint(-30, 60)
        d.ellipse([x, y, x + 50, y + 30], fill=(255, 255, 255, 160))
    for x in (0.05, 0.95):
        k.daun(k.W * x, k.tanah - 400, 220, 400, (40, 100, 50), n=420, uk=30)


def _gunung(k):
    d = k.d
    k.grad(0, k.tanah, *k.LANGIT.get(k.langit, k.LANGIT["siang"]))
    d.polygon([(-200, k.tanah), (k.W * 0.5, k.H * 0.18), (k.W + 200, k.tanah)], fill=(90, 100, 110) if not k.malam else (30, 36, 50))
    d.polygon([(k.W * 0.42, k.H * 0.25), (k.W * 0.5, k.H * 0.18), (k.W * 0.58, k.H * 0.25), (k.W * 0.53, k.H * 0.27),
               (k.W * 0.47, k.H * 0.26)], fill=(240, 240, 245))
    k.langit = "x"
    for i in range(2):
        yb = int(k.H * (0.62 + i * 0.07))
        d.polygon([(0, k.H)] + [(x, yb - int(50 * math.sin(x / 250 + i))) for x in range(0, k.W + 60, 60)] + [(k.W, k.H)],
                  fill=_w((50, 100, 60) if not k.malam else (20, 34, 26), 0.8 + i * 0.2))
    k.tanah_jalan()
    for x in (0.15, 0.85):   # cemara gunung
        cx = k.W * x
        for j in range(5):
            d.polygon([(cx - 140 + j * 20, k.tanah - j * 140), (cx, k.tanah - 260 - j * 140), (cx + 140 - j * 20, k.tanah - j * 140)],
                      fill=(30, 70, 40) if not k.malam else (14, 30, 20))


def _kebun_baris(k, warna, tinggi=40, rapat=60, pohon=False):
    d = k.d
    k.langit_bukit(_w(warna, 0.8))
    k.tanah_jalan()
    for i in range(14):
        y = k.tanah - 200 + i * 50
        for x in range(-40, k.W + 40, rapat + i * 4):
            if pohon:
                k.d.line([(x, y + 20), (x, y - tinggi)], fill=(90, 70, 50), width=8)
                k.daun(x, y - tinggi - 20, 40 + i * 2, 30 + i, warna, n=30, uk=18)
            else:
                d.ellipse([x - 30 - i * 2, y - tinggi, x + 30 + i * 2, y + 10], fill=_w(warna, 0.7 + 0.03 * i))


def _pelabuhan(k):
    d = k.d
    k.grad(0, k.H * 0.6, *k.LANGIT.get(k.langit, k.LANGIT["siang"]))
    k.grad(k.H * 0.6, k.H, (30, 90, 130) if not k.malam else (12, 26, 44), (20, 60, 100) if not k.malam else (8, 18, 30))
    d.rectangle([0, k.tanah - 40, k.W * 0.55, k.tanah + 40], fill=(110, 110, 110))   # dermaga beton
    for i in range(3):   # kapal
        x = k.W * 0.5 + i * 220
        y = k.H * 0.66 + i * 60
        d.polygon([(x, y), (x + 360, y), (x + 320, y + 80), (x + 40, y + 80)], fill=k.rnd.choice(((200, 40, 40), (40, 90, 170), (240, 200, 40))))
        d.rectangle([x + 120, y - 90, x + 240, y], fill=(240, 240, 240))
        d.line([(x + 180, y - 90), (x + 180, y - 260)], fill=(90, 70, 50), width=6)
    for x in range(0, int(k.W * 0.55), 160):
        d.rectangle([x + 40, k.tanah - 90, x + 80, k.tanah - 40], fill=(60, 60, 60))   # tambatan


def _rel(k):
    d = k.d
    k.langit_bukit()
    k.tanah_jalan((110, 100, 90), (70, 60, 50))
    for i in range(16):   # bantalan rel perspektif
        y = k.tanah + 20 + (i / 15) ** 1.6 * (k.H - k.tanah - 20)
        lb = 200 + i * 60
        d.rectangle([k.W / 2 - lb, y, k.W / 2 + lb, y + 10 + i * 2], fill=(90, 70, 50))
    for s in (-1, 1):
        d.line([(k.W / 2 + s * 80, k.tanah + 20), (k.W / 2 + s * 700, k.H)], fill=(160, 160, 170), width=12)
    d.rectangle([k.W * 0.82, k.tanah - 420, k.W * 0.86, k.tanah], fill=(60, 60, 60))   # sinyal
    d.ellipse([k.W * 0.8, k.tanah - 480, k.W * 0.88, k.tanah - 400], fill=(220, 30, 30))


def _jalan_kota(k, tol=False):
    k.langit_bukit((70, 80, 90))
    k.tanah_jalan(aspal=True)
    if not tol:
        for i, (warna, teks) in enumerate((("#E8D8B0", "TOKO SUMBER REZEKI"), ("#D8E4EC", "SERVIS HP"), ("#F0E0C8", "WARTEG BAHARI"))):
            k.fasad(-60 + i * 520, 500, 900, warna, "datar", teks, k.rnd.choice(((200, 40, 30), (30, 80, 160), (30, 130, 70))),
                    "rolling" if i % 2 else "kaca", [], 2)
    else:
        k.d.rectangle([0, k.tanah - 60, k.W, k.tanah], fill=(170, 170, 170))   # pembatas
        k.papan(k.W * 0.3, k.tanah - 700, k.W * 0.4, "JAKARTA 12 KM", (30, 120, 60))
    k.lampu_jalan(int(k.W * 0.2))
    k.lampu_jalan(int(k.W * 0.75))
    k.mobil(int(k.W * 0.05), angkot=not tol)
    k.motor(int(k.W * 0.7))


def _taman(k, alun=False):
    d = k.d
    k.langit_bukit()
    k.grad(k.tanah, k.H, (80, 150, 70) if not k.malam else (24, 44, 26), (60, 120, 50) if not k.malam else (16, 30, 18))
    for x in range(0, k.W, 300):
        k.pohon(x + 80, 640, 240)
    for i in range(2):   # bangku taman
        bx = k.W * (0.2 + i * 0.45)
        d.rectangle([bx, k.tanah + 40, bx + 300, k.tanah + 64], fill=(140, 90, 50))
        d.rectangle([bx, k.tanah - 20, bx + 300, k.tanah], fill=(140, 90, 50))
    if alun:   # beringin kembar & pagar
        for x in (0.3, 0.7):
            k.pohon(int(k.W * x), 880, 380)
    k.lampu_jalan(int(k.W * 0.5))


def _lapangan(k, kolam=False):
    d = k.d
    k.langit_bukit()
    if kolam:
        k.grad(k.tanah - 40, k.H, (60, 170, 210), (40, 140, 190))
        for _ in range(60):
            x, y = k.rnd.randint(0, k.W), k.rnd.randint(k.tanah, k.H)
            d.line([(x, y), (x + 40, y + 6)], fill=(255, 255, 255, 120), width=3)
        d.rectangle([0, k.tanah - 60, k.W, k.tanah - 30], fill=(230, 230, 230))
        return
    k.grad(k.tanah - 60, k.H, (90, 160, 70) if not k.malam else (30, 50, 30), (60, 130, 50) if not k.malam else (20, 36, 20))
    d.rectangle([k.W * 0.1, k.tanah - 40, k.W * 0.9, k.H - 40], outline=(240, 240, 240), width=6)
    d.ellipse([k.W * 0.4, k.tanah + 120, k.W * 0.6, k.tanah + 260], outline=(240, 240, 240), width=6)
    for x in (k.W * 0.42, k.W * 0.58):   # gawang
        d.line([(x, k.tanah - 40), (x, k.tanah - 200)], fill=(250, 250, 250), width=10)
    d.line([(k.W * 0.42, k.tanah - 200), (k.W * 0.58, k.tanah - 200)], fill=(250, 250, 250), width=10)


def _kandang(k, sapi=False):
    d = k.d
    k.langit_bukit()
    k.tanah_jalan((110, 90, 60), (80, 64, 44))
    k.fasad(k.W * 0.1, k.W * 0.8, 520, "#8A7050", "seng", None, (0, 0, 0), "kayu", [], 1)
    for i in range(5 if not sapi else 2):
        x = k.W * (0.12 + i * (0.17 if not sapi else 0.4))
        y = k.tanah + 80
        if sapi:
            d.ellipse([x, y - 160, x + 300, y], fill=(240, 236, 230))
            d.ellipse([x + 40, y - 140, x + 110, y - 90], fill=(40, 30, 30))
            d.ellipse([x + 260, y - 200, x + 360, y - 110], fill=(240, 236, 230))
            for lx in (x + 40, x + 230):
                d.rectangle([lx, y - 20, lx + 24, y + 60], fill=(230, 226, 220))
        else:
            d.ellipse([x, y - 80, x + 110, y], fill=k.rnd.choice(((240, 240, 236), (180, 100, 50), (60, 40, 30))))
            d.ellipse([x + 80, y - 110, x + 130, y - 60], fill=(240, 240, 236))
            d.polygon([(x + 100, y - 116), (x + 112, y - 130), (x + 120, y - 114)], fill=(220, 30, 30))


def _sumur(k):
    d = k.d
    k.langit_bukit()
    k.tanah_jalan()
    x = k.W * 0.35
    d.ellipse([x, k.tanah - 40, x + 420, k.tanah + 60], fill=(110, 104, 96))
    d.rectangle([x, k.tanah - 220, x + 420, k.tanah + 10], fill=(140, 132, 120))
    for i in range(6):
        d.line([(x, k.tanah - 200 + i * 36), (x + 420, k.tanah - 200 + i * 36)], fill=(100, 94, 86), width=3)
    d.ellipse([x + 10, k.tanah - 250, x + 410, k.tanah - 190], fill=(20, 20, 24))
    for px in (x + 20, x + 380):
        d.rectangle([px, k.tanah - 620, px + 24, k.tanah - 220], fill=(100, 70, 44))
    d.rectangle([x, k.tanah - 640, x + 420, k.tanah - 610], fill=(100, 70, 44))
    d.line([(x + 210, k.tanah - 610), (x + 210, k.tanah - 380)], fill=(60, 50, 40), width=4)
    d.rectangle([x + 180, k.tanah - 380, x + 240, k.tanah - 320], fill=(110, 110, 110))   # timba
    k.pohon(int(k.W * 0.85), 800, 300)


def _tenda(k):
    d = k.d
    k.langit_bukit((30, 70, 40))
    k.tanah_jalan((80, 110, 60), (50, 80, 40))
    for i, c in enumerate(((220, 120, 30), (40, 120, 200))):
        x = k.W * (0.12 + i * 0.45)
        d.polygon([(x, k.tanah + 40), (x + 220, k.tanah - 300), (x + 440, k.tanah + 40)], fill=c)
        d.polygon([(x + 180, k.tanah + 40), (x + 220, k.tanah - 120), (x + 260, k.tanah + 40)], fill=_w(c, 0.5))
    fx = k.W * 0.5   # api unggun
    for i in range(5):
        d.line([(fx - 80 + i * 40, k.tanah + 120), (fx + 80 - i * 40, k.tanah + 60)], fill=(100, 70, 40), width=14)
    d.polygon([(fx - 50, k.tanah + 80), (fx, k.tanah - 60), (fx + 50, k.tanah + 80)], fill=(255, 150, 30))
    d.polygon([(fx - 25, k.tanah + 80), (fx, k.tanah - 10), (fx + 25, k.tanah + 80)], fill=(255, 230, 120))
    for x in (0.03, 0.97):
        k.pohon(int(k.W * x), 900, 300)


def _tpa(k):
    d = k.d
    k.langit_bukit((90, 90, 80))
    k.tanah_jalan((100, 90, 70), (70, 60, 50))
    for _ in range(260):   # tumpukan sampah
        x, y = k.rnd.randint(0, k.W), k.tanah - k.rnd.randint(-80, 380) * (1 - abs(k.rnd.random() - 0.5))
        c = k.rnd.choice(((200, 60, 60), (60, 120, 200), (240, 240, 240), (60, 60, 60), (120, 160, 60), (230, 200, 80)))
        d.rectangle([x, y, x + k.rnd.randint(20, 60), y + k.rnd.randint(14, 40)], fill=c)


def _rooftop(k):
    d = k.d
    k.grad(0, k.tanah, *k.LANGIT.get(k.langit, k.LANGIT["malam"]))
    for i in range(14):   # gedung kota di kejauhan
        x = i * 110
        h = k.rnd.randint(300, 900)
        d.rectangle([x, k.tanah - h, x + 100, k.tanah], fill=(40, 46, 60) if k.malam else (120, 130, 150))
        for j in range(int(h / 60)):
            if k.rnd.random() < 0.5:
                d.rectangle([x + 20, k.tanah - h + 20 + j * 60, x + 40, k.tanah - h + 44 + j * 60],
                            fill=(250, 220, 140) if k.malam else (180, 200, 220))
    k.grad(k.tanah, k.H, (120, 116, 110), (90, 86, 80))
    d.rectangle([0, k.tanah - 80, k.W, k.tanah], fill=(150, 146, 140))   # tembok pembatas
    d.rectangle([k.W * 0.65, k.tanah - 420, k.W * 0.95, k.tanah - 120], fill=(80, 140, 200))   # tandon air
    d.line([(k.W * 0.1, k.tanah - 300), (k.W * 0.5, k.tanah - 320)], fill=(60, 60, 60), width=3)   # jemuran


def _pasar_malam(k):
    k.langit = "malam"
    k.malam = True
    k.langit_bukit()
    k.tanah_jalan()
    ISI["bianglala"](k, 0, k.W, k.tanah)
    for i in range(30):   # lampu hias
        x = i * k.W / 30
        k.d.ellipse([x, k.tanah - 640 + math.sin(i) * 30, x + 20, k.tanah - 620 + math.sin(i) * 30],
                    fill=k.rnd.choice(((255, 80, 80), (80, 200, 255), (255, 230, 80), (120, 255, 120))))
    k.gerobak(int(k.W * 0.1), "ARUM MANIS")
    k.gerobak(int(k.W * 0.6), "SOSIS BAKAR")


def _bambu(k, pinus=False):
    d = k.d
    k.langit_bukit((30, 70, 40))
    k.tanah_jalan((80, 70, 50), (50, 44, 32))
    for i in range(30):
        x = k.rnd.randint(0, k.W)
        if pinus:
            for j in range(6):
                d.polygon([(x - 120 + j * 18, k.tanah - j * 150), (x, k.tanah - 280 - j * 150), (x + 120 - j * 18, k.tanah - j * 150)],
                          fill=(30, 70, 44) if not k.malam else (14, 30, 20))
        else:
            for j in range(12):   # ruas bambu
                y = k.tanah - j * 110
                d.rectangle([x, y - 104, x + 26, y], fill=(110, 140, 60) if not k.malam else (40, 56, 30))
                d.line([(x - 2, y), (x + 28, y)], fill=(80, 100, 40), width=4)
            for j in range(4):
                k.daun(x + k.rnd.randint(-80, 80), k.tanah - k.rnd.randint(800, 1300), 120, 60, (70, 130, 50), n=40, uk=40)


def _tambak(k):
    d = k.d
    k.langit_bukit((60, 100, 70))
    for i in range(4):
        y = k.tanah - 100 + i * 110
        k.grad(y, y + 90, (90, 130, 120), (60, 100, 90))
        d.rectangle([0, y + 90, k.W, y + 110], fill=(120, 100, 70))
    for x in (0.3, 0.7):   # kincir aerator
        d.line([(k.W * x, k.tanah - 80), (k.W * x, k.tanah + 20)], fill=(200, 200, 200), width=8)
        for a in range(4):
            d.line([(k.W * x, k.tanah - 80), (k.W * x + math.cos(a * 1.57) * 70, k.tanah - 80 + math.sin(a * 1.57) * 30)],
                   fill=(220, 50, 40), width=10)
    k.kelapa(int(k.W * 0.9))


ALAM = [
    (("sungai", "kali", "river", "creek"), lambda k: _sungai(k)),
    (("jembatan gantung", "suspension bridge"), lambda k: _sungai(k, gantung=True)),
    (("jembatan", "bridge"), lambda k: _sungai(k, jembatan=True)),
    (("danau", "telaga", "lake", "waduk"), _danau),
    (("air terjun", "curug", "waterfall", "coban"), _air_terjun),
    (("gunung", "puncak", "mountain", "lereng"), _gunung),
    (("kebun teh", "tea"), lambda k: _kebun_baris(k, (60, 140, 60), 50, 70)),
    (("sawit", "palm oil"), lambda k: [k.langit_bukit(), k.tanah_jalan()] + [k.kelapa(int(k.W * x), 600) for x in (0.1, 0.35, 0.6, 0.85)]),
    (("jagung", "corn"), lambda k: _kebun_baris(k, (110, 150, 50), 140, 50, pohon=True)),
    (("kebun pisang", "banana plantation"), lambda k: _kebun_baris(k, (60, 140, 50), 160, 120, pohon=True)),
    (("kebun", "garden", "ladang", "farm"), lambda k: _kebun_baris(k, (80, 150, 60), 60, 60)),
    (("pelabuhan", "harbor", "port", "dermaga", "pier"), _pelabuhan),
    (("hutan bambu", "bamboo"), lambda k: _bambu(k)),
    (("pinus", "pine"), lambda k: _bambu(k, pinus=True)),
    (("rel", "railway", "rail track", "perlintasan"), _rel),
    (("tol", "highway", "jalan raya", "jalan besar", "main road"), lambda k: _jalan_kota(k, tol="tol" in k.teks or "highway" in k.teks)),
    (("kota", "city street", "pertokoan", "ruko", "downtown"), lambda k: _jalan_kota(k)),
    (("alun-alun", "alun alun", "town square"), lambda k: _taman(k, alun=True)),
    (("taman", "park"), lambda k: _taman(k)),
    (("lapangan", "field", "stadion", "soccer"), lambda k: _lapangan(k)),
    (("kolam renang", "swimming pool"), lambda k: _lapangan(k, kolam=True)),
    (("kandang sapi", "cow", "peternakan"), lambda k: _kandang(k, sapi=True)),
    (("kandang", "chicken", "ayam"), lambda k: _kandang(k)),
    (("sumur", "well"), _sumur),
    (("kemah", "camping", "perkemahan", "tenda", "api unggun"), _tenda),
    (("tpa", "sampah", "landfill", "dump"), _tpa),
    (("atap", "rooftop", "loteng luar"), _rooftop),
    (("pasar malam", "night market", "bianglala", "fair"), _pasar_malam),
    (("tambak", "fish pond", "empang"), _tambak),
    (("parkir", "parking"), lambda k: [k.langit_bukit(), k.tanah_jalan(aspal=True)] +
     [k.mobil(int(k.W * x), k.rnd.choice(((200, 200, 205), (40, 40, 44), (180, 40, 40)))) for x in (0.0, 0.5)] +
     [k.motor(int(k.W * x)) for x in (0.1, 0.4, 0.7)]),
]


# ==================================================================== DALAM RUANGAN
def _p_kasur(k, x, rumah_sakit=False):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 260, x + 700, lt - 140], fill=(240, 236, 230) if not rumah_sakit else (230, 240, 246))
    d.rectangle([x, lt - 140, x + 700, lt + 40], fill=(110, 76, 46) if not rumah_sakit else (180, 186, 196))
    d.rounded_rectangle([x + 30, lt - 300, x + 240, lt - 230], radius=30, fill=(250, 250, 250))
    d.polygon([(x + 260, lt - 270), (x + 700, lt - 270), (x + 700, lt - 140), (x + 220, lt - 140)],
              fill=(60, 110, 180) if not rumah_sakit else (120, 170, 200))
    if rumah_sakit:   # tiang infus
        d.line([(x + 780, lt + 40), (x + 780, lt - 600)], fill=(170, 170, 176), width=8)
        d.rounded_rectangle([x + 740, lt - 600, x + 820, lt - 480], radius=12, fill=(220, 240, 250, 200), outline=(150, 150, 160), width=3)
        d.line([(x + 780, lt - 480), (x + 600, lt - 260)], fill=(200, 210, 220), width=3)


def _p_lemari(k, x, w=420):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 760, x + w, lt + 20], fill=(130, 90, 56), outline=(80, 54, 32), width=5)
    d.line([(x + w / 2, lt - 740), (x + w / 2, lt)], fill=(80, 54, 32), width=6)
    for hx in (x + w / 2 - 30, x + w / 2 + 18):
        d.rectangle([hx, lt - 420, hx + 12, lt - 360], fill=(200, 170, 80))


def _p_meja(k, x, w=500, komputer=False, buku=False):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 300, x + w, lt - 270], fill=(150, 104, 60))
    for lx in (x + 20, x + w - 40):
        d.rectangle([lx, lt - 270, lx + 20, lt + 30], fill=(110, 76, 46))
    if komputer:
        d.rectangle([x + 100, lt - 520, x + 380, lt - 340], fill=(30, 30, 34))
        d.rectangle([x + 115, lt - 505, x + 365, lt - 355], fill=(60, 140, 220) if not k.seram else (20, 40, 60))
        d.rectangle([x + 220, lt - 340, x + 260, lt - 300], fill=(30, 30, 34))
    if buku:
        for i in range(6):
            d.rectangle([x + 40 + i * 30, lt - 380, x + 64 + i * 30, lt - 300], fill=k.rnd.choice(((200, 40, 40), (40, 90, 170), (240, 200, 40))))


def _p_kursi(k, x):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 180, x + 160, lt - 160], fill=(120, 80, 50))
    d.rectangle([x + 140, lt - 380, x + 160, lt + 30], fill=(100, 66, 40))
    d.rectangle([x, lt - 160, x + 16, lt + 30], fill=(100, 66, 40))


def _p_rak_buku(k, x, w=500):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 900, x + w, lt + 20], fill=(110, 76, 46))
    for i in range(5):
        yy = lt - 860 + i * 170
        for j in range(int(w / 32) - 1):
            d.rectangle([x + 16 + j * 32, yy + k.rnd.randint(0, 30), x + 42 + j * 32, yy + 150],
                        fill=k.rnd.choice(((180, 40, 40), (40, 80, 160), (220, 180, 40), (40, 130, 70), (120, 60, 140))))
        d.rectangle([x, yy + 150, x + w, yy + 166], fill=(90, 60, 36))


def _p_tv(k, x):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 360, x + 360, lt - 200], fill=(20, 20, 24))
    d.rectangle([x + 16, lt - 344, x + 344, lt - 216], fill=(40, 60, 90) if not k.seram else (10, 12, 16))
    d.rectangle([x - 30, lt - 200, x + 390, lt + 20], fill=(110, 76, 46))


def _p_kulkas(k, x):
    d, lt = k.d, k.lt
    d.rounded_rectangle([x, lt - 820, x + 300, lt + 20], radius=20, fill=(230, 232, 236), outline=(160, 160, 168), width=4)
    d.line([(x, lt - 560), (x + 300, lt - 560)], fill=(160, 160, 168), width=4)
    d.rectangle([x + 250, lt - 760, x + 262, lt - 620], fill=(150, 150, 156))
    for i in range(4):
        d.ellipse([x + 40 + i * 50, lt - 790, x + 70 + i * 50, lt - 760], fill=k.rnd.choice(((220, 40, 40), (40, 160, 80), (240, 200, 40))))


def _p_cermin_wastafel(k, x):
    d, lt = k.d, k.lt
    d.rounded_rectangle([x, lt - 820, x + 320, lt - 460], radius=30, fill=(170, 200, 215), outline=(200, 200, 206), width=10)
    d.polygon([(x + 40, lt - 520), (x + 140, lt - 780), (x + 180, lt - 780), (x + 80, lt - 520)], fill=(255, 255, 255, 70))
    d.rectangle([x - 20, lt - 360, x + 340, lt - 320], fill=(240, 240, 244))
    d.ellipse([x + 40, lt - 360, x + 280, lt - 270], fill=(240, 240, 244))
    d.line([(x + 160, lt - 270), (x + 160, lt + 20)], fill=(200, 200, 206), width=24)


def _p_kloset_bak(k, x):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 380, x + 520, lt + 20], fill=(80, 140, 190))   # bak mandi keramik biru
    for i in range(0, 520, 60):
        d.line([(x + i, lt - 380), (x + i, lt + 20)], fill=(60, 110, 160), width=3)
    d.rectangle([x + 20, lt - 380, x + 500, lt - 340], fill=(40, 90, 140))
    d.ellipse([x + 360, lt - 440, x + 460, lt - 360], fill=(250, 120, 40))   # gayung
    d.ellipse([x + 640, lt - 140, x + 880, lt - 20], fill=(244, 244, 246))   # kloset jongkok
    d.ellipse([x + 690, lt - 110, x + 830, lt - 50], fill=(30, 30, 34))


def _p_sajadah(k, x):
    d, lt = k.d, k.lt
    for i in range(3):
        sx = x + i * 280
        d.polygon([(sx, lt + 200), (sx + 220, lt + 200), (sx + 200, lt + 30), (sx + 20, lt + 30)],
                  fill=k.rnd.choice(((150, 30, 40), (30, 90, 60), (40, 60, 130))))
        d.rectangle([sx + 60, lt + 60, sx + 160, lt + 110], outline=(220, 190, 80), width=4)
    d.rectangle([x + 900, lt - 600, x + 1150, lt + 20], fill=(120, 80, 50))   # mimbar
    d.pieslice([x + 900, lt - 720, x + 1150, lt - 480], 180, 360, fill=(120, 80, 50))


def _p_kasir(k, x):
    d, lt = k.d, k.lt
    d.rectangle([x, lt - 300, x + 600, lt + 20], fill=(200, 60, 40))
    d.rectangle([x, lt - 320, x + 600, lt - 290], fill=(240, 240, 240))
    d.rectangle([x + 380, lt - 440, x + 560, lt - 320], fill=(40, 40, 44))
    d.rectangle([x + 396, lt - 424, x + 544, lt - 360], fill=(100, 200, 120))


def _p_rak_toko(k, x, w=900):
    d, lt = k.d, k.lt
    for i in range(5):
        yy = lt - 120 - i * 150
        d.rectangle([x, yy, x + w, yy + 14], fill=(200, 200, 206))
        for j in range(int(w / 44)):
            c = k.rnd.choice(((220, 50, 40), (250, 200, 40), (40, 100, 190), (40, 150, 80), (240, 240, 240), (240, 130, 40)))
            h = k.rnd.randint(60, 120)
            d.rectangle([x + 6 + j * 44, yy - h, x + 40 + j * 44, yy], fill=c, outline=_w(c, 0.6), width=2)


def _p_papan_tulis(k, teks="PR: Hal. 45"):
    d = k.d
    d.rectangle([k.W * 0.15, k.H * 0.15, k.W * 0.85, k.H * 0.42], fill=(40, 70, 50), outline=(120, 90, 60), width=14)
    d.text((k.W * 0.2, k.H * 0.2), teks, fill=(240, 240, 240), font=_font(60))


def _p_bangku_kelas(k):
    d, lt = k.d, k.lt
    for i in range(3):
        for j in range(2):
            mx, my = 100 + i * 460, lt + 60 + j * 200
            d.rectangle([mx, my - 80, mx + 360, my - 50], fill=(150, 104, 60))
            d.rectangle([mx + 20, my - 50, mx + 40, my + 40], fill=(110, 76, 46))
            d.rectangle([mx + 320, my - 50, mx + 340, my + 40], fill=(110, 76, 46))


def _p_kursi_kendaraan(k, kereta=False):
    d, lt = k.d, k.lt
    for i in range(4):   # jendela berderet
        wx = 60 + i * 350
        d.rounded_rectangle([wx, k.H * 0.2, wx + 300, k.H * 0.45], radius=30, fill=(140, 180, 210) if not k.malam else (20, 26, 40),
                            outline=(150, 150, 156), width=10)
    for i in range(4):
        sx = 40 + i * 360
        warna = (40, 80, 150) if kereta else (150, 40, 40)
        d.rounded_rectangle([sx, lt - 420, sx + 300, lt - 120], radius=30, fill=warna)
        d.rectangle([sx, lt - 140, sx + 300, lt - 60], fill=_w(warna, 0.8))
    for x in range(100, k.W, 300):   # pegangan
        d.line([(x, 0), (x, 120)], fill=(170, 170, 176), width=5)
        d.ellipse([x - 26, 110, x + 26, 170], outline=(170, 170, 176), width=6)


def _p_kursi_salon(k):
    d, lt = k.d, k.lt
    for i in range(2):
        x = 160 + i * 640
        _p_cermin_wastafel(k, x)
        d.rounded_rectangle([x + 40, lt - 200, x + 280, lt - 60], radius=30, fill=(30, 30, 34))
        d.rectangle([x + 140, lt - 60, x + 180, lt + 40], fill=(150, 150, 156))


def _p_komputer_deret(k):
    for i in range(3):
        _p_meja(k, 40 + i * 470, 420, komputer=True)


def _p_meja_kafe(k):
    d, lt = k.d, k.lt
    for i in range(3):
        x = 120 + i * 440
        d.ellipse([x, lt - 260, x + 260, lt - 220], fill=(120, 80, 50))
        d.rectangle([x + 120, lt - 230, x + 140, lt + 30], fill=(60, 40, 26))
        d.rectangle([x + 100, lt - 300, x + 140, lt - 255], fill=(240, 240, 240))   # cangkir
    for i in range(6):   # lampu gantung kafe
        x = 100 + i * 240
        d.line([(x, 0), (x, 220)], fill=(30, 30, 30), width=3)
        d.ellipse([x - 26, 220, x + 26, 272], fill=(255, 210, 120))


def _p_jadul(k):
    d, lt = k.d, k.lt
    d.rectangle([60, lt - 520, 460, lt + 20], fill=(100, 66, 40))   # bufet jadul
    for i in range(3):
        d.rectangle([80, lt - 500 + i * 160, 440, lt - 360 + i * 160], fill=(150, 180, 190, 150), outline=(70, 46, 28), width=5)
    d.ellipse([k.W * 0.78, k.H * 0.12, k.W * 0.9, k.H * 0.12 + 170], fill=(250, 250, 245), outline=(60, 40, 20), width=8)
    d.rectangle([k.W * 0.4, k.H * 0.14, k.W * 0.58, k.H * 0.24], fill=(80, 70, 60), outline=(200, 170, 60), width=8)
    d.rounded_rectangle([k.W * 0.55, lt - 280, k.W * 0.95, lt - 120], radius=20, fill=(110, 76, 46))   # kursi rotan
    for x in range(int(k.W * 0.56), int(k.W * 0.94), 18):
        d.line([(x, lt - 270), (x, lt - 130)], fill=(140, 100, 60), width=3)


def _p_tumpukan(k):
    d, lt = k.d, k.lt
    for i in range(12):
        x = 40 + (i % 6) * 230
        y = lt + 20 - (i // 6) * 200
        d.rectangle([x, y - 190, x + 210, y], fill=(190, 150, 100), outline=(130, 100, 60), width=3)
        d.line([(x, y - 95), (x + 210, y - 95)], fill=(160, 120, 70), width=6)
    d.ellipse([k.W * 0.8, lt - 300, k.W * 0.95, lt], fill=(60, 110, 160))   # drum


def _p_jendela_gorden(k, x, y, w=360, h=420):
    d = k.d
    d.rectangle([x, y, x + w, y + h], fill=(20, 26, 40) if k.malam else (170, 205, 235), outline=(74, 52, 32), width=14)
    d.line([(x + w / 2, y), (x + w / 2, y + h)], fill=(74, 52, 32), width=8)
    for gx in (x - 40, x + w - 90):
        d.polygon([(gx, y - 20), (gx + 130, y - 20), (gx + 100, y + h + 40), (gx - 10, y + h + 40)], fill=(170, 60, 60))


DALAM = [
    (("kamar mandi", "bathroom", "wc", "toilet"), ((150, 190, 200), (200, 200, 204)), lambda k: (_p_kloset_bak(k, 120), _p_cermin_wastafel(k, 1000))),
    (("rumah sakit", "hospital", "ruang rawat", "ward", "bangsal"), ((210, 230, 225), (220, 224, 228)),
     lambda k: (_p_kasur(k, 120, True), _p_jendela_gorden(k, k.W * 0.62, k.H * 0.2))),
    (("uks", "ruang periksa", "klinik", "puskesmas"), ((220, 235, 230), (220, 224, 228)),
     lambda k: (_p_kasur(k, 80, True), _p_lemari(k, k.W * 0.72, 340))),
    (("kamar hotel", "hotel room"), ((200, 180, 150), (150, 110, 90)),
     lambda k: (_p_kasur(k, 120), _p_tv(k, k.W * 0.7), _p_jendela_gorden(k, k.W * 0.6, k.H * 0.18))),
    (("kamar nenek", "kamar jadul", "kamar tua"), ((170, 150, 120), (140, 110, 80)),
     lambda k: (_p_kasur(k, 100), _p_lemari(k, k.W * 0.7), _p_jadul(k))),
    (("kamar anak", "kids room"), ((180, 210, 240), (220, 200, 170)),
     lambda k: (_p_kasur(k, 100), _p_meja(k, k.W * 0.62, 460, buku=True))),
    (("kantor", "office", "ruang kerja"), ((220, 224, 230), (180, 180, 186)),
     lambda k: (_p_meja(k, 120, 520, komputer=True), _p_meja(k, 760, 520, komputer=True), _p_lemari(k, k.W * 0.86, 180))),
    (("ruang guru", "teacher"), ((230, 226, 210), (200, 190, 170)),
     lambda k: (_p_meja(k, 100, 560, buku=True), _p_meja(k, 760, 560, buku=True), _p_rak_buku(k, k.W * 0.78, 300))),
    (("perpustakaan", "library"), ((210, 200, 180), (170, 140, 110)),
     lambda k: (_p_rak_buku(k, 40, 560), _p_rak_buku(k, 860, 560), _p_meja(k, 420, 600, buku=True))),
    (("lab", "laboratorium"), ((230, 236, 240), (210, 214, 218)),
     lambda k: (_p_meja(k, 80, 1280), _p_rak_buku(k, k.W * 0.8, 260))),
    (("gudang", "storage", "store room"), ((120, 110, 96), (110, 100, 86)), _p_tumpukan),
    (("masjid", "musholla", "mushola", "surau", "langgar"), ((236, 232, 220), (60, 110, 80)), lambda k: _p_sajadah(k, 120)),
    (("minimarket", "supermarket", "toko"), ((240, 240, 240), (220, 220, 224)), lambda k: (_p_rak_toko(k, 80, 800), _p_kasir(k, 900))),
    (("salon", "barbershop", "pangkas"), ((240, 220, 230), (230, 230, 230)), _p_kursi_salon),
    (("warnet", "internet cafe", "rental ps"), ((40, 40, 56), (60, 60, 70)), _p_komputer_deret),
    (("kafe", "cafe", "coffee", "restoran", "restaurant", "rumah makan"), ((90, 64, 46), (140, 100, 70)), _p_meja_kafe),
    (("bus", "angkot", "mobil"), ((200, 200, 204), (120, 120, 124)), lambda k: _p_kursi_kendaraan(k)),
    (("kereta", "gerbong", "train"), ((220, 224, 228), (150, 150, 156)), lambda k: _p_kursi_kendaraan(k, True)),
    (("ruang makan", "dining"), ((220, 200, 170), (170, 130, 90)),
     lambda k: (_p_meja(k, 300, 800), _p_kursi(k, 200), _p_kursi(k, 1000), _p_kulkas(k, k.W * 0.8))),
    (("ruang keluarga", "family room", "ruang tengah"), ((200, 210, 190), (190, 170, 140)),
     lambda k: (_p_tv(k, k.W * 0.6), _p_jadul(k))),
    (("loteng", "attic", "plafon"), ((110, 90, 70), (100, 80, 60)), _p_tumpukan),
    (("aula", "hall", "balai"), ((230, 220, 200), (190, 170, 140)),
     lambda k: ([_p_kursi(k, 80 + i * 190) for i in range(7)], k.papan(k.W * 0.2, k.H * 0.15, k.W * 0.6, "SELAMAT DATANG", (150, 30, 30)))),
    (("ruang tunggu", "waiting room"), ((220, 230, 230), (200, 204, 208)),
     lambda k: ([_p_kursi(k, 80 + i * 190) for i in range(7)], k.papan(k.W * 0.25, k.H * 0.12, k.W * 0.5, "ANTRIAN 07", (30, 120, 70)))),
    (("kos", "kost", "boarding"), ((150, 170, 190), (190, 175, 150)),
     lambda k: (_p_kasur(k, 60), _p_lemari(k, k.W * 0.72), _p_jendela_gorden(k, k.W * 0.5, k.H * 0.2, 300, 360))),
]

SEMUA = len(TOKO) + len(ALAM) + len(DALAM)


def cocokkan(teks, luar):
    """Cari tempat yang cocok dari teks (kode + deskripsi). Hasil: (jenis, data) atau None."""
    teks = " " + teks.lower().replace("_", " ") + " "
    daftar = ([("dalam", x) for x in DALAM] if not luar else [("alam", x) for x in ALAM] + [("toko", x) for x in TOKO])
    terbaik = None
    for jenis, item in daftar:
        for kunci in item[0]:
            kk = f" {kunci} " if len(kunci) <= 3 else kunci   # kata pendek (tk, sma, rel) harus utuh
            if kk in teks:
                if terbaik is None or len(kunci) > terbaik[2]:
                    terbaik = (jenis, item, len(kunci))
    return terbaik[:2] if terbaik else None


def gambar(img, rnd, teks, luar, malam, seram, langit):
    """Gambar tempat ke img (ukuran kerja). True kalau ada tempat yang cocok."""
    hasil = cocokkan(teks, luar)
    if not hasil:
        return False
    k = K(img, rnd, malam, seram, langit)
    k.teks = teks.lower()
    jenis, item = hasil
    if jenis == "dalam":
        k.ruang(item[1][0], item[1][1], ubin=item[1][1] not in ((60, 110, 80),))
        item[2](k)
    elif jenis == "alam":
        item[1](k)
    else:
        _, teks_papan, dinding, papan, pintu, isi, atap, lantai, kanopi, kubah = item
        k.langit_bukit()
        k.tanah_jalan(aspal=atap == "datar")
        w = k.W * 0.78
        tinggi = 700 + lantai * 360
        k.fasad(k.W * 0.11, w, tinggi, dinding, atap, teks_papan, papan, pintu, isi, lantai, kanopi, kubah)
        if not any(x in item[0] for x in ("spbu", "pertamini")):
            k.lampu_jalan(int(k.W * 0.06))
        if atap == "genteng":
            k.pohon(int(k.W * 0.95), 640, 240)
    return True
