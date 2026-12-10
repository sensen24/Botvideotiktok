"""Menggambar karakter kartun 2D (gaya kepala bulat besar) dengan kode.
Satu 'sprite' = gambar karakter dengan ekspresi, mulut, kedip, dan langkah tertentu."""
import math
from functools import lru_cache

from PIL import Image, ImageColor, ImageDraw, ImageFilter

import karakter

W, H = 400, 720          # ukuran kanvas karakter (kaki di y=690)
S = 3                    # supersampling supaya garis halus
GARIS = "#1A1A1F"


def _gelap(hexwarna, f=0.75):
    h = hexwarna.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def _garis_warna(isi, garis):
    """Garis ala film kartun: bukan hitam rata, tapi versi gelap dari warna isinya."""
    if garis != GARIS or isi is None:
        return garis
    try:
        c = ImageColor.getrgb(isi) if isinstance(isi, str) else tuple(isi)
    except Exception:
        return garis
    r, g, b = c[:3]
    # makin gelap & sedikit lebih jenuh / kebiruan seperti tinta animasi
    return (int(r * 0.38 + 8), int(g * 0.34 + 6), int(b * 0.36 + 14)) + ((c[3],) if len(c) > 3 else ())


def _toon(img, f):
    """Sentuhan akhir gaya film kartun pada satu bagian tubuh:
    bayangan cel tegas di sisi kanan-bawah, cahaya tepi (rim light) di kiri-atas,
    dan garis luar siluet yang lebih tebal dari garis dalam."""
    if img.width < 4 or img.height < 4:
        return img
    arr = np.asarray(img).astype(np.float32)
    a = arr[..., 3] / 255.0
    d = max(2, int(round(10 * f)))
    d2 = max(1, int(round(2.5 * f)))

    def geser(m, dx, dy):
        o = np.zeros_like(m)
        h, w = m.shape
        ys, yd = (slice(dy, h), slice(0, h - dy)) if dy >= 0 else (slice(0, h + dy), slice(-dy, h))
        xs, xd = (slice(dx, w), slice(0, w - dx)) if dx >= 0 else (slice(0, w + dx), slice(-dx, w))
        o[yd, xd] = m[ys, xs]
        return o

    bay = a * (1 - geser(a, d, int(d * 0.7)))                 # sisi yang jauh dari cahaya
    bay = np.asarray(Image.fromarray((bay * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(0.6, f)))) / 255.0 * a
    rim = a * (1 - geser(a, -d2, -d2))
    rgb = arr[..., :3]
    warna_bay = np.array([0.62, 0.58, 0.78], np.float32)       # bayangan sejuk keunguan
    k = (bay * 0.55)[..., None]
    rgb = rgb * (1 - k) + rgb * warna_bay * k
    rgb = rgb + (255 - rgb) * (rim * 0.32)[..., None]
    arr[..., :3] = rgb
    hasil = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # garis luar siluet
    ukuran = 2 * max(1, int(round(1.3 * f))) + 1
    tepi = img.getchannel("A").point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(ukuran))
    tepi = tepi.filter(ImageFilter.GaussianBlur(0.6))
    luar = Image.new("RGBA", img.size, (28, 20, 30, 0))
    luar.putalpha(tepi)
    luar.alpha_composite(hasil)
    return luar


class Pena:
    def __init__(self, d, k, img=None):
        self.d = d
        self.k = k
        self.img = img

    def _p(self, *xy):
        return [v * self.k for v in xy]

    def elips(self, cx, cy, rx, ry, isi, garis=GARIS, tebal=3):
        garis = _garis_warna(isi, garis)
        self.d.ellipse(self._p(cx - rx, cy - ry, cx + rx, cy + ry), fill=isi,
                       outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def kotak(self, x0, y0, x1, y1, isi, r=20, garis=GARIS, tebal=3):
        garis = _garis_warna(isi, garis)
        self.d.rounded_rectangle(self._p(x0, y0, x1, y1), radius=r * self.k, fill=isi,
                                 outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def poli(self, titik, isi, garis=GARIS, tebal=3):
        garis = _garis_warna(isi, garis)
        pts = [(x * self.k, y * self.k) for x, y in titik]
        self.d.polygon(pts, fill=isi, outline=garis if tebal else None, width=max(1, int(tebal * self.k)))

    def garis(self, titik, warna=GARIS, tebal=4):
        self.d.line([(x * self.k, y * self.k) for x, y in titik], fill=warna,
                    width=max(1, int(tebal * self.k)), joint="curve")

    def busur(self, x0, y0, x1, y1, a0, a1, warna=GARIS, tebal=4):
        self.d.arc(self._p(x0, y0, x1, y1), a0, a1, fill=warna, width=max(1, int(tebal * self.k)))


# ---------------------------------------------------------------- shading 2.5D
import numpy as np
CAHAYA = (-0.45, -0.55)   # arah sumber cahaya (kiri atas)


def _shade(img, kk, bentuk, x0, y0, x1, y1, jenis="bola", kuat=1.0):
    """Beri volume pada area (unit) berbentuk 'elips' atau 'kotak':
    jenis 'bola' = bayangan bulat + kilau, 'silinder' = gelap di sisi kiri-kanan."""
    X0, Y0, X1, Y1 = [int(v * kk) for v in (x0, y0, x1, y1)]
    X0, Y0 = max(0, X0), max(0, Y0)
    X1, Y1 = min(img.width, X1), min(img.height, Y1)
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return
    area = img.crop((X0, Y0, X1, Y1))
    arr = np.asarray(area).astype(np.float32)
    h, w = arr.shape[:2]
    topeng = Image.new("L", (w, h), 0)
    td = ImageDraw.Draw(topeng)
    tepi = max(1, int(3 * kk))  # jangan menimpa garis tepi
    if bentuk == "elips":
        td.ellipse([tepi, tepi, w - 1 - tepi, h - 1 - tepi], fill=255)
    else:
        td.rounded_rectangle([tepi, tepi, w - 1 - tepi, h - 1 - tepi], radius=int(min(w, h) * 0.3), fill=255)
    m = np.asarray(topeng.filter(ImageFilter.GaussianBlur(max(1, w // 40)))).astype(np.float32) / 255
    yy, xx = np.mgrid[0:h, 0:w]
    u = (xx + 0.5) / w * 2 - 1      # -1..1
    v = (yy + 0.5) / h * 2 - 1
    if jenis == "bola":
        d = np.sqrt((u - CAHAYA[0]) ** 2 + (v - CAHAYA[1]) ** 2) / 2.2
        faktor = 1.12 - 0.42 * np.clip(d, 0, 1) ** 1.4
        kilau = np.exp(-((u - CAHAYA[0] * 0.9) ** 2 + (v - CAHAYA[1] * 0.9) ** 2) / 0.05) * 0.10
        faktor = faktor + kilau
        tepi_gelap = np.clip((np.sqrt(u ** 2 + v ** 2) - 0.82) / 0.18, 0, 1) * 0.12  # rim bawah-kanan
        faktor -= tepi_gelap * np.clip(u + v + 0.5, 0, 1)
    else:  # silinder
        faktor = 1.08 - 0.30 * np.clip(np.abs(u - CAHAYA[0] * 0.4) / 1.4, 0, 1) ** 1.6 - 0.06 * np.clip(v, 0, 1)
    faktor = 1 + (faktor - 1) * kuat
    rgb = arr[..., :3] * (1 + (faktor[..., None] - 1) * m[..., None])
    arr[..., :3] = np.clip(rgb, 0, 255)
    img.paste(Image.fromarray(arr.astype(np.uint8), "RGBA"), (X0, Y0))


def _elips_tembus(img, kk, x0, y0, x1, y1, rgba, blur=0):
    """Elips semi-transparan yang DICAMPUR (bukan menimpa) ke gambar."""
    X0, Y0, X1, Y1 = [int(v * kk) for v in (x0, y0, x1, y1)]
    pad = int(blur * 3) + 2
    lap = Image.new("RGBA", (X1 - X0 + 2 * pad, Y1 - Y0 + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(lap).ellipse([pad, pad, pad + X1 - X0, pad + Y1 - Y0], fill=rgba)
    if blur:
        lap = lap.filter(ImageFilter.GaussianBlur(blur))
    # hanya di atas piksel yang sudah ada (tidak keluar dari badan)
    dasar = img.crop((X0 - pad, Y0 - pad, X1 + pad, Y1 + pad))
    a = Image.fromarray(np.minimum(np.asarray(lap.getchannel("A")), np.asarray(dasar.getchannel("A"))))
    lap.putalpha(a)
    img.alpha_composite(lap, (max(0, X0 - pad), max(0, Y0 - pad)),
                        (max(0, pad - X0), max(0, pad - Y0)))


# ---------------------------------------------------------------- bagian wajah
def _mata_normal(p, x, y, lx, gaya, sisi):
    """Gaya mata khas tiap tokoh (ekspresi normal/marah)."""
    if gaya == "besar":
        p.elips(x, y, 16, 18, "#FFFFFF", tebal=3)
        p.elips(x + lx, y + 2, 9, 10, GARIS, tebal=0)
        p.elips(x + lx + 3, y - 2, 3, 3, "#FFFFFF", tebal=0)
    elif gaya == "sayu":  # kelopak berat
        p.elips(x + lx, y + 3, 10, 9, GARIS, tebal=0)
        p.garis([(x - 15, y - 3), (x + 15, y - 3)], tebal=5)
        p.elips(x + lx + 3, y + 1, 2.4, 2.4, "#FFFFFF", tebal=0)
    elif gaya == "tajam":  # sudut mata naik, galak
        p.elips(x + lx, y + 1, 9, 10, GARIS, tebal=0)
        p.garis([(x - 16 * sisi, y - 4), (x + 15 * sisi, y - 12)], tebal=5)
        p.elips(x + lx + 3, y - 2, 2.6, 2.6, "#FFFFFF", tebal=0)
    elif gaya == "sipit":  # garis lengkung tersenyum
        p.busur(x - 15, y - 6, x + 15, y + 10, 200, 340, tebal=6)
    elif gaya == "bulu":  # bulu mata lentik
        p.elips(x + lx, y, 11, 13, GARIS, tebal=0)
        p.elips(x + lx + 3.5, y - 4, 3.2, 3.2, "#FFFFFF", tebal=0)
        for i in (-1, 0, 1):
            ax = x + sisi * (10 + i * 2)
            p.garis([(ax, y - 8 + i * 5), (ax + sisi * 10, y - 14 + i * 6)], tebal=3)
    elif gaya == "kosong":  # mata hantu: putih dengan pupil kecil
        p.elips(x, y, 15, 17, "#F4F4F4", tebal=3)
        p.elips(x + lx, y + 1, 3.5, 3.5, GARIS, tebal=0)
    elif gaya in ("seram", "seram_merah", "seram_kuning"):  # rongga mata hitam, pupil menyala
        nyala = {"seram": "#F2FFF4", "seram_merah": "#FF2A2A", "seram_kuning": "#FFE14D"}[gaya]
        p.elips(x, y + 2, 19, 21, "#0B0B0F", garis="#0B0B0F", tebal=2)
        p.elips(x + lx * 0.6, y + 3, 7, 7, nyala, tebal=0)
        p.elips(x + lx * 0.6, y + 3, 3, 3, "#FFFFFF", tebal=0)
    elif gaya in ("realis", "realis_merah"):  # mata sipit semi-realistis (iris tertutup kelopak)
        wp = getattr(p, "w", None) or {}
        iris = wp.get("iris", "#3E2418") if gaya == "realis" else "#4E1212"
        kulit_gelap = "#9C6B52"
        rx, ry = 21, getattr(p, "bukaan", None) or wp.get("bukaan", 9.0)   # mata lebar & terbuka
        cx, cy = x + lx * 0.6 - sisi * 1.5, y + 4
        # bagian putih + iris digambar di lapisan sendiri lalu dipotong bentuk mata (iris tertutup kelopak)
        k = p.k
        X0, Y0 = int((x - rx - 2) * k), int((y + 4 - ry - 2) * k)
        W_, H_ = int((2 * rx + 4) * k), int((2 * ry + 4) * k)
        lap = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        dl = ImageDraw.Draw(lap)
        ox, oy = X0 / k, Y0 / k
        dl.ellipse([0, 0, W_ - 1, H_ - 1], fill="#EFE7DD")
        ir = 9.6
        dl.ellipse([(cx - ir - ox) * k, (cy - ir - oy) * k, (cx + ir - ox) * k, (cy + ir - oy) * k], fill=iris)
        if gaya == "realis_merah":
            dl.ellipse([(cx - ir - ox) * k, (cy - ir - oy) * k, (cx + ir - ox) * k, (cy + ir - oy) * k],
                       outline="#B71C1C", width=max(1, int(1.4 * k)))
        pr = 3.6
        dl.ellipse([(cx - pr - ox) * k, (cy - pr - oy) * k, (cx + pr - ox) * k, (cy + pr - oy) * k], fill="#0B0706")
        dl.ellipse([(cx + 1.2 - ox) * k, (cy - 3.4 - oy) * k, (cx + 4.0 - ox) * k, (cy - 0.6 - oy) * k], fill="#FFFFFF")
        dl.ellipse([(cx - 3.6 - ox) * k, (cy + 2.0 - oy) * k, (cx - 2.2 - ox) * k, (cy + 3.4 - oy) * k], fill="#FFFFFF")   # kilau kedua
        topeng = Image.new("L", (W_, H_), 0)
        # bentuk almond sipit: sudut luar sedikit naik
        td = ImageDraw.Draw(topeng)
        pts = []
        for i in range(25):
            u = -1 + i / 12
            if i > 24:
                break
            t_ = i / 24
            ux = -rx + 2 * rx * t_
            atas = -ry * (1 - (2 * t_ - 1) ** 2) ** 0.55 - sisi * (t_ - 0.5) * 0.8   # kelopak atas membulat
            pts.append((ux, atas))
        for i in range(24, -1, -1):
            t_ = i / 24
            ux = -rx + 2 * rx * t_
            bawah = ry * 0.95 * (1 - (2 * t_ - 1) ** 2) ** 0.7
            pts.append((ux, bawah))
        td.polygon([((x + px - ox) * k, (y + 4 + py - oy) * k) for px, py in pts], fill=255)
        lap.putalpha(Image.fromarray(np.minimum(np.asarray(lap.getchannel("A")), np.asarray(topeng))))
        p.img.alpha_composite(lap, (X0, Y0))
        # kelopak atas tebal (bulu mata) & lipatan
        p.garis([(x + px, y + 4 + py) for px, py in pts[:25]], "#1C1210", 4.5)
        p.garis([(x + px, y + 4 + py) for px, py in pts[25:]], "#B07A60", 1.6)
        p.busur(x - 20, y - 12, x + 20, y + 4, 205, 335, kulit_gelap, 2.5)          # lipatan kelopak
        if ry < 6:
            p.busur(x - 17, y + 5, x + 17, y + 17, 30, 150, "#B07A60", 2)          # kantung mata
        if wp.get("bulu_mata"):                                                   # bulu mata lentik
            for i in range(3):
                ax = x + sisi * (8 + i * 5)
                ay = y + 4 - ry * (0.9 - i * 0.25)
                p.garis([(ax, ay), (ax + sisi * 6, ay - 6)], "#1C1210", 2.4)
    elif gaya in ("kecil", "kecil_merah"):  # mata sipit berkelopak tebal (mirip foto)
        pupil = "#8E1B1B" if gaya == "kecil_merah" else GARIS
        p.elips(x, y + 3, 15, 8, "#FFFFFF", tebal=2)
        p.elips(x + lx * 0.7 - sisi * 2, y + 4, 6, 6, pupil, tebal=0)
        p.elips(x + lx * 0.7 - sisi * 2, y + 4, 2.5, 2.5, GARIS, tebal=0)
        p.busur(x - 17, y - 8, x + 17, y + 10, 200, 340, GARIS, 5)       # kelopak atas tebal
        p.busur(x - 15, y + 2, x + 15, y + 14, 20, 160, _gelap("#C9A07E", 0.8), 2)  # kantung bawah
    elif gaya == "melotot":  # bola mata menonjol berurat merah
        p.elips(x, y, 22, 24, "#FFF8F0", tebal=3)
        for i in range(4):
            a = i * 1.6 + sisi
            p.garis([(x + math.cos(a) * 20, y + math.sin(a) * 22), (x + math.cos(a) * 11, y + math.sin(a) * 12)],
                    "#D32F2F", 2)
        p.elips(x + lx, y + 1, 5, 5, "#B71C1C", tebal=0)
        p.elips(x + lx, y + 1, 2.4, 2.4, GARIS, tebal=0)
    elif gaya == "nakal":  # setengah tertutup sambil melirik
        p.elips(x + lx + 2, y + 3, 10, 9, GARIS, tebal=0)
        p.garis([(x - 14, y - 2 + sisi * 2), (x + 14, y - 2 - sisi * 2)], tebal=5)
    else:  # titik
        p.elips(x + lx, y, 10, 12, GARIS, tebal=0)
        p.elips(x + lx + 3.5, y - 4, 3.2, 3.2, "#FFFFFF", tebal=0)
        p.elips(x + lx - 3, y + 4, 1.6, 1.6, "#FFFFFF", tebal=0)


def _alis(p, gaya, kiri, kanan, y):
    if gaya == "realis_tipis":  # alis rapi tipis bertekstur halus
        for x, sisi in ((kiri, -1), (kanan, 1)):
            for i in range(13):
                ux = x - sisi * 20 + sisi * i * 3.2
                uy = y - 34 - math.sin(i / 12 * math.pi) * 5
                p.garis([(ux, uy + 2), (ux + sisi * 4, uy - 2)], "#2A1C16", 2.2)
        return
    if gaya == "realis":  # alis tebal bertekstur helai
        for x, sisi in ((kiri, -1), (kanan, 1)):
            for i in range(16):
                ux = x - sisi * 22 + sisi * i * 2.9
                uy = y - 33 - math.sin(i / 15 * math.pi) * 3
                p.garis([(ux, uy + 4), (ux + sisi * 5, uy - 3)], "#16100E", 3.2)
        return
    if gaya == "tebal":
        for x in (kiri, kanan):
            p.garis([(x - 18, y - 30), (x + 16, y - 32)], tebal=10)
    elif gaya == "tipis":
        for x in (kiri, kanan):
            p.busur(x - 18, y - 42, x + 18, y - 22, 205, 335, tebal=3)
    elif gaya == "menyatu":
        p.garis([(kiri - 20, y - 30), (200, y - 26), (kanan + 20, y - 30)], tebal=9)
    elif gaya == "miring":
        p.garis([(kiri - 18, y - 36), (kiri + 16, y - 27)], tebal=6)
        p.garis([(kanan + 18, y - 36), (kanan - 16, y - 27)], tebal=6)
    elif gaya == "naik":
        p.garis([(kiri - 18, y - 28), (kiri + 14, y - 36)], tebal=5)
        p.garis([(kanan + 18, y - 28), (kanan - 14, y - 36)], tebal=5)


def _mata_imut(p, ekspresi, kedip, lx, w, kiri, kanan, y):
    iris = w.get("iris", "#6B4226")
    bulu = w.get("bulu_mata")
    if kedip == 2 or (kedip and ekspresi != "kaget") or ekspresi == "pusing":
        for x, sisi in ((kiri, -1), (kanan, 1)):
            if ekspresi == "pusing":
                p.busur(x - 16, y - 14, x + 16, y + 14, 0, 300, GARIS, 4)
                continue
            p.busur(x - 20, y - 6, x + 20, y + 16, 15 if ekspresi != "senang" else 195,
                    165 if ekspresi != "senang" else 345, GARIS, 5)
            if bulu:
                p.garis([(x + sisi * 19, y + 4), (x + sisi * 28, y - 2)], GARIS, 4)
        return
    s = {"kaget": 1.14, "takut": 1.05, "senang": 0.98}.get(ekspresi, 1.0)
    for x, sisi in ((kiri, -1), (kanan, 1)):
        rx, ry = 24 * s, 29 * s
        p.elips(x, y, rx, ry, "#FFFFFF", tebal=3.5)
        ir = 16.5 if ekspresi not in ("kaget", "takut") else 11.5
        ix, iy = x + lx, y + 3
        p.elips(ix, iy, ir, ir * 1.18, iris, tebal=0)
        p.elips(ix, iy + ir * 0.35, ir * 0.75, ir * 0.7, _ubah(iris, 1.35), tebal=0)   # pantulan bawah iris
        p.elips(ix, iy, ir * 0.55, ir * 0.62, "#120C0A", tebal=0)                     # pupil
        p.elips(ix + ir * 0.42, iy - ir * 0.5, ir * 0.36, ir * 0.36, "#FFFFFF", tebal=0)  # kilau besar
        p.elips(ix - ir * 0.45, iy + ir * 0.45, ir * 0.16, ir * 0.16, "#FFFFFF", tebal=0)  # kilau kecil
        p.busur(x - rx, y - ry, x + rx, y + ry, 190, 350, GARIS, 5)                     # kelopak atas tebal
        if bulu:
            for k in range(3):
                a = (-0.95 + k * 0.32) if sisi > 0 else (-2.19 - k * 0.32)
                bx, by = x + math.cos(a) * rx, y + math.sin(a) * ry
                p.garis([(bx, by), (bx + sisi * 9, by - 7 + k * 2)], GARIS, 3.5)
        if ekspresi == "senang":   # pipi naik: mata tersenyum
            p.busur(x - rx * 0.9, y + ry * 0.55, x + rx * 0.9, y + ry * 1.5, 215, 325, GARIS, 3)
        elif ekspresi == "sedih":
            p.garis([(x - rx, y - ry * 0.55 + sisi * 6), (x + rx, y - ry * 0.55 - sisi * 6)], GARIS, 5)
        elif ekspresi == "marah":
            p.garis([(x - rx, y - ry * 0.6 - sisi * 7), (x + rx, y - ry * 0.6 + sisi * 7)], GARIS, 6)


def _mata(p, ekspresi, kedip, kacamata, lirik=0, w=None):
    w = w or {}
    p.w, p.bukaan = w, None
    kiri, kanan, y = 158, 242, 282
    lx = lirik * 6   # pupil bergeser ke arah yang dilihat
    realis = str(w.get("mata", "")).startswith("realis")
    if w.get("mata") == "imut":   # mata kartun anak: besar, beriris, berkilau
        _mata_imut(p, ekspresi, kedip, lx, w, kiri, kanan, y)
        return
    if w.get("mata") == "hantu":
        dasar = w.get("bukaan", 6.5)
        kali = {"kaget": 1.5, "takut": 1.2, "senang": 0.7, "marah": 0.75, "sedih": 0.85}.get(ekspresi, 1.0)
        if kedip == 1:
            kali *= 0.55
        for x, sisi in ((kiri, -1), (kanan, 1)):
            _mata_hantu(p, x, y, lx, w, sisi, max(2.0, dasar * kali))
        if ekspresi == "marah":   # dahi berkerut gelap
            _elips_tembus(p.img, p.k, 130, 236, 270, 262, (20, 6, 14, 90), blur=8 * p.k)
        return
    if realis and not (kedip == 2 or (kedip and ekspresi != "kaget")) and ekspresi != "pusing":
        dasar = w.get("bukaan", 4.6)
        kali = {"kaget": 1.35, "takut": 1.2, "senang": 0.78, "sedih": 0.9, "marah": 0.85}.get(ekspresi, 1.0)
        if kedip == 1:
            kali = 0.45
        p.bukaan = max(1.6, min(17.0, dasar * kali))
        for x, sisi in ((kiri, -1), (kanan, 1)):
            _mata_normal(p, x, y, lx, w["mata"], sisi)
        p.bukaan = None
    elif realis and kedip and ekspresi != "kaget":   # mata terpejam realistis
        for x in (kiri, kanan):
            p.busur(x - 18, y - 2, x + 18, y + 12, 20, 160, "#1C1210", 3.5)
    elif kedip == 1 and ekspresi in ("normal", "marah", "sedih"):   # setengah kedip
        for x in (kiri, kanan):
            p.elips(x + lx * 0.5, y + 3, 11, 5, GARIS, tebal=0)
    elif kedip and ekspresi not in ("kaget",):
        for x in (kiri, kanan):
            p.garis([(x - 13, y), (x + 13, y)], tebal=5)
    elif w.get("mata", "").startswith("seram") or w.get("mata") == "melotot":
        for x, sisi in ((kiri, -1), (kanan, 1)):   # hantu: mata seram di semua ekspresi
            _mata_normal(p, x, y, lx, w["mata"], sisi)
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
            p.elips(x + lx, y + 2, 7, 7, GARIS, tebal=0)
            p.elips(x + lx + 3, y - 1, 2.5, 2.5, "#FFFFFF", tebal=0)
    elif ekspresi == "takut":
        for x in (kiri, kanan):
            p.elips(x, y + 2, 15, 17, "#FFFFFF", tebal=3)
            p.elips(x + lx * 0.8, y + 6, 7, 8, GARIS, tebal=0)
            p.elips(x + lx * 0.8 + 3, y + 3, 2.5, 2.5, "#FFFFFF", tebal=0)
    else:
        for x, sisi in ((kiri, -1), (kanan, 1)):
            _mata_normal(p, x, y, lx, w.get("mata", "titik"), sisi)

    # alis
    if ekspresi in ("normal", "senang", "pusing"):
        _alis(p, w.get("alis", "tidak"), kiri, kanan, y)
    if ekspresi == "marah":
        p.garis([(kiri - 22, y - 38), (kiri + 16, y - 24)], tebal=7)
        p.garis([(kanan + 22, y - 38), (kanan - 16, y - 24)], tebal=7)
    elif ekspresi in ("takut", "sedih"):
        p.garis([(kiri - 20, y - 26), (kiri + 14, y - 40)], tebal=6)
        p.garis([(kanan + 20, y - 26), (kanan - 14, y - 40)], tebal=6)
    elif ekspresi == "kaget":
        p.busur(kiri - 22, y - 62, kiri + 22, y - 32, 200, 340, tebal=6)
        p.busur(kanan - 22, y - 62, kanan + 22, y - 32, 200, 340, tebal=6)

    if kacamata == "kotak":  # kacamata kotak tebal, bingkai bening abu-cokelat (seperti foto)
        luar, dalam = "#C9AFA2", "#8C7266"
        for x in (kiri, kanan):
            p.d.rounded_rectangle(p._p(x - 42, y - 26, x + 42, y + 26), radius=12 * p.k,
                                  outline=luar, width=int(9 * p.k))
            p.d.rounded_rectangle(p._p(x - 38, y - 22, x + 38, y + 22), radius=10 * p.k,
                                  outline=dalam, width=max(1, int(2 * p.k)))
            p.garis([(x - 28, y - 13), (x - 16, y - 18)], "#F4F4F4", 3)   # kilau lensa
        p.garis([(kiri + 42, y - 8), (kanan - 42, y - 8)], luar, 8)
        p.garis([(kiri - 42, y - 12), (kiri - 70, y - 16)], luar, 8)
        p.garis([(kanan + 42, y - 12), (kanan + 70, y - 16)], luar, 8)
    elif kacamata:
        for x in (kiri, kanan):
            p.elips(x, y, 30, 26, None, tebal=5)
        p.garis([(kiri + 30, y), (kanan - 30, y)], tebal=5)


def _mulut_taring(p, ekspresi, buka, x, y, lb):
    """Seringai jahil dengan deretan gigi runcing + 2 taring (tuyul)."""
    lebar = 30 * lb
    tinggi = 6 + buka * 8 + (6 if ekspresi in ("senang", "marah", "kaget") else 0)
    sudut = -6 if ekspresi in ("sedih", "takut") else 8   # ujung mulut naik = menyeringai
    luar = [(x - lebar, y - sudut), (x - lebar * 0.5, y + 2), (x, y + 4), (x + lebar * 0.5, y + 2),
            (x + lebar, y - sudut), (x + lebar * 0.6, y + 6 + tinggi), (x, y + 8 + tinggi),
            (x - lebar * 0.6, y + 6 + tinggi)]
    p.poli(luar, "#3A0E12", garis="#1A0608", tebal=2.5)
    n = 7
    for i in range(n):   # gigi atas runcing
        gx = x - lebar * 0.8 + i * (lebar * 1.6 / (n - 1))
        gy = y + 3 - abs(i - (n - 1) / 2) * 0.8
        p.poli([(gx - 4.5, gy), (gx + 4.5, gy), (gx, gy + 9)], "#F6F1E4", garis="#9A9080", tebal=1)
    for sisi in (-1, 1):  # 2 taring panjang
        tx = x + sisi * lebar * 0.55
        p.poli([(tx - 5, y + 2), (tx + 5, y + 2), (tx + sisi * 1.5, y + 22 + buka * 2)], "#FFFFFF", garis="#8A8070", tebal=1.5)
    if tinggi > 12:      # gigi bawah
        for i in range(5):
            gx = x - lebar * 0.5 + i * (lebar / 4)
            p.poli([(gx - 4, y + 7 + tinggi), (gx + 4, y + 7 + tinggi), (gx, y - 1 + tinggi)], "#EDE6D6", tebal=0)


def _mulut(p, ekspresi, buka, w=None):
    w = w or {}
    x, y = 200, 340 + getattr(p, "geser_mulut", 0)
    lb = w.get("mulut", 1.0)
    bibir = w.get("bibir", GARIS)
    if w.get("mulut_hantu"):
        _mulut_hantu(p, ekspresi, buka, w)
        return
    if w.get("mulut_realis"):
        atas, bawah, garis_m = "#A2645A", "#B87468", "#5A2E28"
        if w.get("bibir") and w["bibir"] != GARIS:
            atas, bawah, garis_m = _gelap(w["bibir"], 0.85), w["bibir"], _gelap(w["bibir"], 0.5)
        if buka:
            tinggi_m = 5 + buka * 7
            p.elips(x, y + 7, 22, tinggi_m, "#3A1612", garis=garis_m, tebal=2)
            p.kotak(x - 15, y + 7 - tinggi_m, x + 15, y + 7 - tinggi_m + 6, "#F1ECE2", r=3, tebal=0)
            if buka >= 2:
                p.elips(x, y + 7 + tinggi_m * 0.5, 11, 4, "#C9655E", tebal=0)       # lidah
        senyum = 6 if ekspresi == "senang" else (-4 if ekspresi in ("sedih", "marah", "takut") else -1)
        # bibir atas berbentuk busur cupid
        p.poli([(x - 26, y + 3 - senyum), (x - 10, y - 6), (x, y - 3), (x + 10, y - 6),
                (x + 26, y + 3 - senyum), (x, y + 4 - buka * 6)], atas, garis=garis_m, tebal=1.5)
        p.poli([(x - 24, y + 4 - senyum), (x, y + 6 + buka * 7), (x + 24, y + 4 - senyum),
                (x + 14, y + 16 + buka * 7), (x, y + 19 + buka * 7), (x - 14, y + 16 + buka * 7)],
               bawah, garis=garis_m, tebal=1.5)
        p.elips(x + 4, y + 11 + buka * 7, 7, 2.5, "#D49A8E", tebal=0)                # kilau bibir
        return
    if w.get("mulut_seram"):
        lebar_m = 30 * lb + buka * 3
        tinggi_m = 8 + buka * 9 + (10 if ekspresi in ("senang", "marah") else 0)
        p.elips(x, y + 8, lebar_m, tinggi_m, "#140808", garis="#140808", tebal=2)
        n_gigi = 7
        for i in range(n_gigi):  # gigi runcing atas & bawah
            gx = x - lebar_m * 0.8 + i * (lebar_m * 1.6 / (n_gigi - 1))
            p.poli([(gx - 5, y + 8 - tinggi_m * 0.75), (gx + 5, y + 8 - tinggi_m * 0.75), (gx, y + 8)],
                   "#EDE6D6", tebal=0)
            if tinggi_m > 12:
                p.poli([(gx - 4, y + 8 + tinggi_m * 0.75), (gx + 4, y + 8 + tinggi_m * 0.75),
                        (gx, y + 10)], "#EDE6D6", tebal=0)
        if w.get("lidah"):
            p.kotak(x - 9, y + 10, x + 9, y + 95, "#C62828", r=9, tebal=2)
        return
    if w.get("gigi_tajam"):
        _mulut_taring(p, ekspresi, buka, x, y, lb)
        return
    if w.get("mata") == "imut" and buka:   # mulut bernyanyi kartun anak: bentuk "D" ceria
        lebar_m, tinggi_m = 15 + buka * 5, 7 + buka * 8
        y0 = y - 4
        titik = [(x - lebar_m, y0)]
        for i in range(1, 12):
            a = math.pi * i / 12
            titik.append((x - lebar_m * math.cos(a), y0 + tinggi_m * math.sin(a)))
        titik.append((x + lebar_m, y0))
        p.poli(titik, "#7A1F2B", tebal=3.5)
        p.elips(x + 2, y0 + tinggi_m * 0.72, lebar_m * 0.55, tinggi_m * 0.3, "#FF7A8A", tebal=0)   # lidah
        if buka >= 2:
            p.kotak(x - lebar_m * 0.7, y0 + 1.5, x + lebar_m * 0.7, y0 + 6, "#FFFFFF", r=2, tebal=0)   # gigi atas
        return
    if buka == 3:
        p.elips(x, y + 6, 26, 26, "#5B1A1A", tebal=3)
        p.kotak(x - 17, y - 14, x + 17, y - 6, "#FFFFFF", r=4, tebal=0)   # gigi atas
        p.elips(x, y + 20, 14, 8, "#E86A6A", tebal=0)
    elif buka == 2:
        p.elips(x, y + 4, 20, 22, "#5B1A1A", tebal=3)
        p.elips(x, y + 16, 11, 7, "#E86A6A", tebal=0)
    elif buka == 1:
        p.elips(x, y + 2, 15, 11, "#5B1A1A", tebal=3)
    elif ekspresi == "senang":
        p.busur(x - 26 * lb, y - 22, x + 26 * lb, y + 16, 20, 160, bibir, 5)
        if w.get("gigi"):
            p.kotak(x - 8, y + 12, x + 8, y + 24, "#FFFFFF", r=3, tebal=2)
    elif ekspresi in ("sedih", "takut"):
        p.busur(x - 20 * lb, y + 2, x + 20 * lb, y + 30, 200, 340, bibir, 5)
    elif ekspresi == "kaget":
        p.elips(x, y + 6, 13, 16, "#5B1A1A", tebal=3)
    elif ekspresi == "marah":
        p.garis([(x - 20, y + 10), (x + 20, y + 4)], tebal=5)
    else:
        if bibir == GARIS:   # senyum tipis alami, bukan garis lurus
            p.busur(x - 17 * lb, y - 8, x + 17 * lb, y + 10, 25, 155, bibir, 4.5)
        else:
            p.garis([(x - 13 * lb, y + 4), (x + 13 * lb, y + 4)], bibir, 7)
        if w.get("gigi"):
            p.kotak(x - 7, y + 8, x + 7, y + 19, "#FFFFFF", r=3, tebal=2)


def _hidung_ciri(p, w, kulit, ekspresi):
    """Hidung dan ciri wajah khas (keriput, tahi lalat, bintik, jenggot, kantung mata)."""
    gelap = _gelap(kulit, 0.78)
    h = w.get("hidung", "tidak")
    if w.get("kulit_hantu"):
        _kulit_hantu(p, w, kulit)
    if w.get("realis") == "halus":  # wajah muda: bayangan lembut tanpa lipatan
        _elips_tembus(p.img, p.k, 86, 310, 150, 400, (90, 50, 35, 45), blur=16 * p.k)
        _elips_tembus(p.img, p.k, 250, 310, 314, 400, (90, 50, 35, 45), blur=16 * p.k)
        _elips_tembus(p.img, p.k, 118, 284, 172, 316, (255, 232, 214, 80), blur=8 * p.k)
        _elips_tembus(p.img, p.k, 228, 284, 282, 316, (255, 232, 214, 60), blur=8 * p.k)
        _elips_tembus(p.img, p.k, 176, 360, 224, 384, (90, 50, 35, 40), blur=6 * p.k)   # bayangan dagu
    elif w.get("realis"):  # kontur wajah: bayangan rahang, lipatan pipi, sorot pipi
        _elips_tembus(p.img, p.k, 84, 300, 150, 400, (90, 50, 35, 70), blur=14 * p.k)
        _elips_tembus(p.img, p.k, 250, 300, 316, 400, (90, 50, 35, 70), blur=14 * p.k)
        _elips_tembus(p.img, p.k, 120, 286, 170, 316, (255, 230, 210, 70), blur=8 * p.k)
        _elips_tembus(p.img, p.k, 230, 286, 280, 316, (255, 230, 210, 50), blur=8 * p.k)
        p.busur(150, 300, 196, 360, 120, 200, _gelap(kulit, 0.72), 2.5)  # lipatan senyum
        p.busur(204, 300, 250, 360, -20, 60, _gelap(kulit, 0.72), 2.5)
    if h == "nusantara":  # hidung khas Indonesia: pangkal rendah, ujung membulat, cuping sedang
        g2 = _gelap(kulit, 0.68)
        _elips_tembus(p.img, p.k, 186, 280, 198, 316, (90, 50, 35, 55), blur=3 * p.k)   # bayangan batang hidung
        _elips_tembus(p.img, p.k, 186, 304, 214, 326, (90, 50, 35, 45), blur=3 * p.k)   # ujung hidung
        p.busur(178, 306, 196, 328, 110, 250, g2, 2.6)       # cuping kiri
        p.busur(204, 306, 222, 328, -70, 70, g2, 2.6)        # cuping kanan
        p.busur(190, 318, 210, 330, 20, 160, g2, 2)          # bawah ujung hidung
        p.elips(192, 324, 3.6, 2.2, "#3A2018", tebal=0)       # lubang hidung
        p.elips(208, 324, 3.6, 2.2, "#3A2018", tebal=0)
        _elips_tembus(p.img, p.k, 197, 306, 207, 314, (255, 225, 200, 110), blur=2 * p.k)   # kilau ujung
    elif h == "realis":  # hidung lebar bercuping
        g2 = _gelap(kulit, 0.7)
        p.garis([(194, 286), (192, 304)], _gelap(kulit, 0.82), 2.5)
        p.elips(200, 316, 13, 10, _gelap(kulit, 0.95), garis=None, tebal=0)
        p.busur(176, 304, 196, 326, 100, 260, g2, 3)      # cuping kiri
        p.busur(204, 304, 224, 326, -80, 80, g2, 3)       # cuping kanan
        p.elips(190, 322, 5, 3, "#4A2A20", tebal=0)       # lubang hidung
        p.elips(210, 322, 5, 3, "#4A2A20", tebal=0)
        p.elips(202, 311, 3.5, 2.5, "#F2C9A8", tebal=0)   # kilau ujung hidung
    elif h == "babi":   # moncong besar menonjol + taring kecil
        p.elips(200, 320, 46, 34, _gelap(kulit, 1.15) if kulit.lower() < "#888888" else _gelap(kulit, 0.92),
                garis=_gelap(kulit, 0.6), tebal=3)
        p.elips(200, 314, 36, 24, "#B88A90", garis="#7A4E56", tebal=2.5)
        for dx in (-13, 13):
            p.elips(200 + dx, 314, 6, 10, "#3A1E22", tebal=0)
        for sisi in (-1, 1):   # taring babi hutan
            p.poli([(200 + sisi * 34, 344), (200 + sisi * 44, 340), (200 + sisi * 50, 312)], "#F1E8D2", tebal=2)
    elif h == "titik":
        p.elips(200, 312, 4, 3, gelap, tebal=0)
    elif h == "bulat":
        p.elips(200, 310, 14, 11, _gelap(kulit, 0.9), garis=gelap, tebal=2)
    elif h == "mancung":
        p.garis([(204, 290), (212, 316), (198, 318)], gelap, 4)
    ciri = w.get("ciri", ())
    if "bintik" in ciri:
        for dx, dy in ((-74, 300), (-62, 310), (-80, 314), (74, 300), (62, 310), (80, 314)):
            p.elips(200 + dx, dy, 2.6, 2.6, _gelap(kulit, 0.6), tebal=0)
    if "tahi_lalat" in ciri:
        p.elips(236, 334, 4, 4, "#2B1B14", tebal=0)
    if "tahi_lalat_kiri" in ciri:
        p.elips(146, 356, 4, 4, "#3A2418", tebal=0)
    if "tahi_lalat_dagu" in ciri:  # tahi lalat di bawah mulut
        p.elips(193, 369, 3.6, 3.6, "#3A2418", tebal=0)
    if "keriput" in ciri:
        p.busur(150, 214, 250, 240, 200, 340, gelap, 3)
        p.busur(160, 226, 240, 248, 200, 340, gelap, 3)
        for x, s_ in ((122, -1), (278, 1)):
            p.garis([(x, 278), (x + s_ * 10, 272)], gelap, 3)
            p.garis([(x, 286), (x + s_ * 10, 290)], gelap, 3)
    if "plester" in ciri:   # plester luka di pipi (anak bandel)
        p.kotak(236, 318, 276, 334, "#E8C9A0", r=6, garis="#B8956A", tebal=2)
        p.kotak(250, 320, 262, 332, "#D9B48A", r=2, tebal=0)
        for dx in (240, 270):
            p.elips(dx, 326, 1.4, 1.4, "#B8956A", tebal=0)
    if "kantung_mata" in ciri:
        for x in (158, 242):
            p.busur(x - 16, 290, x + 16, 306, 20, 160, "#6B6B8A", 4)
    if "jenggot" in ciri:
        for i in range(28):
            ang = math.pi * (0.15 + 0.7 * i / 27)
            gx, gy = 200 - math.cos(ang) * 86, 300 + math.sin(ang) * 70
            p.elips(gx, gy, 2, 2, _gelap(kulit, 0.55), tebal=0)
    if "jenggot_panjang" in ciri:   # jenggot panjang beruban (khas mbah dukun)
        jw = "#E6E6E2"
        p.poli([(160, 360), (180, 372), (200, 376), (220, 372), (240, 360), (238, 410), (226, 460),
                (212, 500), (200, 516), (188, 500), (174, 460), (162, 410)], jw, garis="#9A9A96", tebal=2)
        for dx in (-22, -11, 0, 11, 22):
            p.garis([(200 + dx, 380), (200 + dx * 0.4, 500 - abs(dx))], "#B8B8B4", 1.6)
    if "jenggot_lancip" in ciri:   # jenggot kambing rapi di dagu (ciri khas ustad)
        jw = "#2A1E18"
        p.poli([(176, 368), (200, 372), (224, 368), (220, 392), (206, 420), (200, 428), (194, 420), (180, 392)],
               jw, garis=_gelap(jw, 0.6), tebal=2)
        for dx in (-10, 0, 10):
            p.garis([(200 + dx, 378), (200 + dx * 0.6, 412)], "#4A3A30", 1.5)
    if "dagu_ganda" in ciri:
        p.busur(150, 352, 250, 404, 25, 155, gelap, 3)
    if "kumis_tipis" in ciri:
        for i in range(14):
            p.elips(176 + i * 3.7, 328 + (i % 2) * 2, 1.6, 1.6, _gelap(kulit, 0.62), tebal=0)
    if "brewok" in ciri:  # bayangan brewok tipis di dagu & rahang
        _elips_tembus(p.img, p.k, 150, 336, 250, 392, (60, 40, 30, 45), blur=6 * p.k)
        import random as _r
        rr = _r.Random(7)
        for _ in range(70):
            a = rr.uniform(0.15, 0.85) * math.pi
            d = rr.uniform(52, 82)
            p.elips(200 - math.cos(a) * d, 318 + math.sin(a) * d * 0.75, 1.1, 1.1, _gelap(kulit, 0.55), tebal=0)
    if "bibir_tebal" in ciri:  # bibir tebal agak manyun (ekspresi serius seperti foto)
        p.elips(200, 340, 25, 8, _gelap(kulit, 0.86), garis=_gelap(kulit, 0.68), tebal=2)
        p.elips(200, 352, 21, 8, _gelap(kulit, 0.9), garis=_gelap(kulit, 0.68), tebal=2)
    if "retak" in ciri:  # retakan / urat gelap di wajah pucat
        for pts in ([(110, 232), (126, 250), (118, 266), (134, 284)], [(292, 226), (276, 246), (286, 262)],
                    [(150, 352), (162, 366), (156, 380)], [(258, 348), (246, 368)]):
            p.garis(pts, "#3E4A5C", 3)
    if "noda_mata" in ciri:  # bayangan hitam mengalir dari mata
        for x in (158, 242):
            p.garis([(x - 4, 302), (x - 6, 330), (x - 2, 352)], "#1A1A22", 4)
    if "tembem" in ciri and ekspresi not in ("kaget",):
        for x in (122, 278):
            p.busur(x - 18, 300, x + 18, 336, 60 if x < 200 else -60, 150 if x < 200 else 30, gelap, 3)



# ================================================================ WAJAH HANTU REALISTIS
def _rgba(hexw, a=255):
    hexw = hexw.lstrip("#")
    return (int(hexw[0:2], 16), int(hexw[2:4], 16), int(hexw[4:6], 16), a)


def _mata_hantu(p, x, y, lx, w, sisi, bukaan):
    """Mata hantu semi-realistis: rongga cekung gelap, bola mata kusam berurat merah, iris/pupil kecil,
    kelopak bawah kemerahan. Bisa putih polos (kuntilanak/pocong) atau iris merah/kuning menyala."""
    k = p.k
    rongga = w.get("rongga", 1.0)
    _elips_tembus(p.img, k, x - 34, y - 24, x + 34, y + 26, (20, 6, 16, int(170 * rongga)), blur=10 * k)
    _elips_tembus(p.img, k, x - 22, y + 6, x + 22, y + 24, (60, 20, 40, int(110 * rongga)), blur=5 * k)  # kantung
    rx, ry = 19, bukaan
    sklera = w.get("sklera", "#E6DECB")
    iris = w.get("iris")                         # None = putih polos tanpa iris
    cx, cy = x + lx * 0.7, y + 3
    X0, Y0 = int((x - rx - 2) * k), int((y + 3 - ry - 2) * k)
    W_, H_ = max(2, int((2 * rx + 4) * k)), max(2, int((2 * ry + 4) * k))
    ox, oy = X0 / k, Y0 / k
    lap = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lap)
    dl.ellipse([0, 0, W_ - 1, H_ - 1], fill=sklera)
    if w.get("urat_mata", True):                 # urat darah di bola mata
        import random as _r
        rr = _r.Random(int(x))
        for _ in range(7):
            sx = rr.choice((-1, 1))
            x1, y1 = cx + sx * rx, cy + rr.uniform(-ry, ry) * 0.6
            x2, y2 = cx + sx * rr.uniform(6, 12), cy + rr.uniform(-ry, ry) * 0.4
            dl.line([((x1 - ox) * k, (y1 - oy) * k), ((x2 - ox) * k, (y2 - oy) * k)],
                    fill=(170, 30, 30, 200), width=max(1, int(0.9 * k)))
    if iris:
        ir = w.get("iris_r", 5.5)
        dl.ellipse([(cx - ir - ox) * k, (cy - ir - oy) * k, (cx + ir - ox) * k, (cy + ir - oy) * k], fill=iris)
        pr = w.get("pupil", 1.8)
        dl.ellipse([(cx - pr - ox) * k, (cy - pr - oy) * k, (cx + pr - ox) * k, (cy + pr - oy) * k], fill="#050304")
    elif w.get("pupil_putih"):                   # titik pupil pucat samar
        dl.ellipse([(cx - 2 - ox) * k, (cy - 2 - oy) * k, (cx + 2 - ox) * k, (cy + 2 - oy) * k], fill="#B9B3A6")
    # bayangan kelopak atas di bola mata
    dl.rectangle([0, 0, W_, int(H_ * 0.28)], fill=(60, 40, 40, 70))
    topeng = Image.new("L", (W_, H_), 0)
    td = ImageDraw.Draw(topeng)
    pts = []
    for i in range(25):
        t_ = i / 24
        pts.append((-rx + 2 * rx * t_, -ry * (1 - (2 * t_ - 1) ** 2) ** 0.75 - sisi * (t_ - 0.5) * 2))
    for i in range(24, -1, -1):
        t_ = i / 24
        pts.append((-rx + 2 * rx * t_, ry * 0.85 * (1 - (2 * t_ - 1) ** 2) ** 0.9))
    td.polygon([((x + px - ox) * k, (y + 3 + py - oy) * k) for px, py in pts], fill=255)
    lap.putalpha(Image.fromarray(np.minimum(np.asarray(lap.getchannel("A")), np.asarray(topeng))))
    p.img.alpha_composite(lap, (X0, Y0))
    if iris and w.get("menyala"):                # pendar iris di kegelapan
        g = Image.new("RGBA", p.img.size, (0, 0, 0, 0))
        _elips_tembus(g, k, cx - 9, cy - 9, cx + 9, cy + 9, _rgba(iris, 150), blur=5 * k)
        p.img.alpha_composite(g)
    p.garis([(x + px, y + 3 + py) for px, py in pts[:25]], "#120A0C", 3.6)      # kelopak atas
    p.garis([(x + px, y + 3 + py) for px, py in pts[25:]], "#8E3B44", 2.2)      # kelopak bawah merah
    p.busur(x - 20, y - 13, x + 20, y + 3, 205, 335, "#2A1A22", 2)              # lipatan kelopak
    if w.get("air_mata_darah"):
        p.garis([(x - 6 * sisi, y + 3 + ry * 0.8), (x - 8 * sisi, y + 30), (x - 6 * sisi, y + 52)], "#6E0A0E", 3.4)
        p.elips(x - 6 * sisi, y + 55, 3, 4.5, "#7E0C11", tebal=0)


def _mulut_hantu(p, ekspresi, buka, w):
    """Mulut hantu semi-realistis: bibir pucat pecah-pecah, rongga gelap, gigi kuning tidak rata."""
    x, y = 200, 342
    lebar = 26 * w.get("mulut", 1.0)
    seringai = ekspresi in ("senang", "marah")
    tinggi = 3 + buka * 7 + (7 if seringai else 0) + (10 if ekspresi == "kaget" else 0)
    naik = 6 if ekspresi == "senang" else (-3 if ekspresi in ("sedih", "takut") else 0)
    if seringai:
        lebar *= 1.25
    bibir = w.get("bibir_hantu", "#6B5560")
    atas = [(x - lebar, y - naik), (x - lebar * 0.5, y - tinggi * 0.45), (x, y - tinggi * 0.5 - 1),
            (x + lebar * 0.5, y - tinggi * 0.45), (x + lebar, y - naik)]
    bawah = [(x + lebar, y - naik), (x + lebar * 0.45, y + tinggi * 0.7), (x, y + tinggi * 0.8),
             (x - lebar * 0.45, y + tinggi * 0.7), (x - lebar, y - naik)]
    p.poli(atas + bawah, "#1A080A", garis=bibir, tebal=4)
    if tinggi > 5:                               # gigi tidak rata, kekuningan
        import random as _r
        rr = _r.Random(int(lebar * 10))
        n = 8 if lebar > 26 else 6
        for i in range(n):
            gx = x - lebar * 0.72 + i * (lebar * 1.44 / (n - 1))
            pj = rr.uniform(0.25, 0.48) * tinggi + (5 if w.get("gigi_runcing") else 0)
            lb = rr.uniform(3.4, 5.2)
            ujung = y - tinggi * 0.42 + pj
            if w.get("gigi_runcing"):
                p.poli([(gx - lb, y - tinggi * 0.42), (gx + lb, y - tinggi * 0.42), (gx + rr.uniform(-1, 1), ujung)],
                       "#D8CCA8", garis="#6E6248", tebal=1)
            else:
                p.kotak(gx - lb, y - tinggi * 0.45, gx + lb, ujung, "#D6CBA6", r=2, garis="#6E6248", tebal=1)
            if tinggi > 14 and rr.random() < 0.8:
                p.kotak(gx - lb * 0.9, y + tinggi * 0.72 - pj * 0.6, gx + lb * 0.9, y + tinggi * 0.62,
                        "#CFC39C", r=2, garis="#6E6248", tebal=1)
    if w.get("taring_hantu"):
        for sx in (-1, 1):
            gx = x + sx * lebar * 0.55
            p.poli([(gx - 5, y - tinggi * 0.4), (gx + 5, y - tinggi * 0.4), (gx, y - tinggi * 0.4 + 24)],
                   "#EDE3C6", garis="#6E6248", tebal=1.2)
    for i in range(5):                           # retak-retak kecil di bibir
        bx = x - lebar * 0.7 + i * lebar * 0.35
        p.garis([(bx, y - tinggi * 0.45 - 2), (bx + 1, y - tinggi * 0.45 + 2)], "#3A262C", 1.4)
    if w.get("lidah_panjang"):                  # lidah panjang menjulur (leak)
        pj = 110 + buka * 8
        p.poli([(x - 13, y + tinggi * 0.4), (x + 13, y + tinggi * 0.4), (x + 10, y + pj * 0.7),
                (x + 4, y + pj), (x - 4, y + pj), (x - 10, y + pj * 0.7)], "#B23A44", garis="#5A1218", tebal=2.5)
        p.garis([(x, y + tinggi * 0.5 + 6), (x, y + pj - 12)], "#7E1E28", 2.2)
        _elips_tembus(p.img, p.k, x - 6, y + 20, x + 4, y + pj * 0.6, (255, 170, 170, 70), blur=3 * p.k)
    if w.get("darah_mulut"):
        p.garis([(x + lebar * 0.6, y + 2), (x + lebar * 0.65, y + 28), (x + lebar * 0.6, y + 44)], "#7A0A0E", 3.4)
        p.elips(x + lebar * 0.6, y + 47, 3.2, 4.6, "#8A0C12", tebal=0)


def _kulit_hantu(p, w, kulit):
    """Tekstur kulit mayat: belang pucat kebiruan, pipi cekung, urat ungu di pelipis, hidung samar."""
    k = p.k
    for x0, y0, x1, y1, c in ((96, 180, 190, 260, (120, 140, 170, 45)), (210, 300, 300, 380, (110, 90, 120, 40)),
                               (120, 330, 180, 390, (100, 120, 150, 40)), (230, 190, 300, 250, (90, 110, 130, 35))):
        _elips_tembus(p.img, k, x0, y0, x1, y1, c, blur=14 * k)
    for x0 in (102, 250):                        # pipi cekung
        _elips_tembus(p.img, k, x0, 304, x0 + 48, 372, (30, 20, 34, 85), blur=12 * k)
    _elips_tembus(p.img, k, 186, 250, 214, 300, (255, 255, 255, 25), blur=6 * k)   # tulang hidung
    if w.get("urat", True):
        for pts in ([(108, 214), (118, 236), (114, 252), (124, 270)], [(118, 236), (130, 244)],
                    [(292, 212), (282, 232), (288, 250)], [(282, 232), (272, 238)]):
            p.garis(pts, "#5E4A78", 1.8)
    # hidung samar realistis
    g = _gelap(kulit, 0.62)
    p.garis([(195, 284), (193, 306)], _gelap(kulit, 0.8), 2)
    p.busur(180, 304, 198, 324, 100, 250, g, 2.4)
    p.busur(202, 304, 220, 324, -70, 80, g, 2.4)
    p.elips(191, 320, 4, 2.6, "#2A161A", tebal=0)
    p.elips(209, 320, 4, 2.6, "#2A161A", tebal=0)


def _rambut_helai(p, warna, bawah, depan, sisi_tutup=1):
    """Rambut panjang kusut dari helai-helai (bukan blok), menjuntai menutupi sebagian wajah."""
    import random as _r
    rr = _r.Random(11)
    terang = _gelap(warna, 1.35) if warna.lower() not in ("#08080a", "#000000") else "#26262E"
    if not depan:   # massa rambut belakang
        p.poli([(82, 230), (100, 168), (150, 138), (200, 130), (250, 138), (300, 168), (318, 230),
                (330, bawah * 0.7 + 90), (316, bawah), (84, bawah), (70, bawah * 0.7 + 90)], warna, tebal=2)
        for _ in range(26):
            x0 = rr.uniform(84, 316)
            p.garis([(x0, 230), (x0 + rr.uniform(-14, 14), (230 + bawah) / 2), (x0 + rr.uniform(-20, 20), bawah - 4)],
                    terang, rr.uniform(1.4, 2.6))
        return
    # poni/helai depan: dari ubun-ubun turun ke samping, sebagian jatuh menutupi wajah
    p.poli([(84, 262), (92, 200), (130, 158), (200, 144), (270, 158), (308, 200), (316, 262),
            (296, 210), (240, 186), (200, 182), (160, 186), (104, 210)], warna, tebal=2)
    for i in range(34):
        mulai = (rr.uniform(120, 280), rr.uniform(150, 175))
        sisi = -1 if mulai[0] < 200 else 1
        jatuh = rr.uniform(230, 330)
        x_akhir = mulai[0] + sisi * rr.uniform(20, 70)
        p.garis([mulai, ((mulai[0] + x_akhir) / 2 + sisi * 10, (mulai[1] + jatuh) / 2), (x_akhir, jatuh)],
                warna, rr.uniform(3, 6))
    for i in range(14):                          # helai panjang menutupi sebagian wajah (satu sisi)
        x0 = 200 + sisi_tutup * rr.uniform(10, 70)
        pts = [(x0, 160)]
        for j in range(1, 6):
            pts.append((x0 + sisi_tutup * j * rr.uniform(2, 7) + math.sin(j + i) * 5, 160 + j * rr.uniform(46, 62)))
        p.garis(pts, warna, rr.uniform(2.5, 5.5))
    for i in range(10):
        x0 = rr.uniform(130, 270)
        p.garis([(x0, 162), (x0 + rr.uniform(-10, 10), 200)], terang, 1.6)


# ---------------------------------------------------------------- tubuh
def _tabung(p, titik, isi, tebal, garis="#4A0E10"):
    """Organ berbentuk selang (usus, kerongkongan): garis tepi gelap + isi + kilau."""
    p.garis(titik, garis, tebal + 5)
    p.garis(titik, isi, tebal)
    p.garis([(x - tebal * 0.18, y - tebal * 0.22) for x, y in titik], "#F3B3AE", max(2, tebal * 0.22))


def _jeroan(img, p):
    """Jantung, paru-paru, hati, dan usus yang menjuntai di bawah kepala kuyang (gaya kartun 2.5D)."""
    k = p.k
    cahaya = Image.new("RGBA", img.size, (0, 0, 0, 0))   # pendar merah samar di belakang organ
    pc = Pena(ImageDraw.Draw(cahaya), k)
    pc.elips(200, 520, 120, 190, (200, 20, 20, 120), tebal=0)
    img.alpha_composite(cahaya.filter(ImageFilter.GaussianBlur(26 * k)))
    # kerongkongan & tenggorokan
    for x0 in (186, 214):
        _tabung(p, [(x0, 372), (x0 - 2, 410), (x0 + 1, 448)], "#C25A60", 14)
    for y in range(388, 446, 10):                         # cincin tulang rawan tenggorokan
        p.garis([(178, y), (194, y + 1)], "#E9A3A0", 2.5)
    # paru-paru kiri & kanan
    for cx, sisi in ((160, -1), (240, 1)):
        p.poli([(cx - 30 * sisi, 436), (cx + 6 * sisi, 430), (cx + 34 * sisi, 470), (cx + 30 * sisi, 520),
                (cx - 4 * sisi, 540), (cx - 30 * sisi, 512)], "#D9727C", garis="#6E1C24", tebal=3)
        _shade(img, k, "elips", cx - 34, 430, cx + 34, 540, "bola", 0.9)
        for j in range(3):                                 # urat paru
            p.garis([(cx - 10 * sisi, 446 + j * 4), (cx + 8 * sisi, 476 + j * 14)], "#A8404C", 2)
    # jantung (merah tua, berurat)
    p.garis([(204, 448), (210, 462)], "#7A1418", 14)       # pembuluh besar (aorta)
    p.garis([(214, 446), (226, 432)], "#3D4E8C", 9)        # pembuluh vena kebiruan
    p.poli([(178, 470), (200, 458), (226, 466), (234, 492), (214, 528), (200, 540), (184, 520), (174, 494)],
           "#9E1B22", garis="#3E0609", tebal=3)
    _shade(img, k, "elips", 172, 456, 236, 542, "bola", 1.2)
    p.garis([(190, 476), (198, 500), (206, 522)], "#5E0D12", 3)
    p.garis([(214, 474), (220, 496)], "#3D4E8C", 2.5)
    p.elips(192, 478, 6, 4, "#E46A6E", tebal=0)            # kilau basah
    # hati (cokelat kemerahan)
    p.poli([(150, 540), (210, 534), (256, 546), (246, 574), (200, 584), (156, 570)], "#7A2526",
           garis="#2E0A0B", tebal=3)
    _shade(img, k, "elips", 150, 532, 256, 586, "bola", 1.0)
    # usus melingkar-lingkar menjuntai
    usus = []
    for i in range(46):
        t = i / 45
        usus.append((200 + math.sin(t * math.pi * 5.2) * (34 - t * 12) + math.sin(t * 13) * 4,
                     578 + t * 104))
    _tabung(p, usus, "#E3938C", 15, "#5A1416")
    _tabung(p, [(176, 580), (160, 612), (172, 646), (158, 676)], "#D88078", 11, "#5A1416")
    _tabung(p, [(228, 580), (246, 616), (232, 650), (244, 670)], "#D88078", 11, "#5A1416")
    # tetesan darah
    for x, panjang in ((172, 30), (206, 44), (238, 24), (192, 18)):
        y0 = 684 if x != 192 else 560
        p.garis([(x, y0 - 10), (x, y0 + panjang * 0.5)], "#8E0C10", 4)
        p.elips(x, y0 + panjang * 0.5 + 4, 4, 6, "#A50F14", tebal=0)


def _ubah(c, f):
    """Terang/gelapkan warna dengan batas 0-255 (aman untuk faktor > 1)."""
    r_, g_, b_ = _rgb(c)
    if f > 1:   # campur ke putih supaya warna gelap tetap bisa diterangkan
        t = min(1, f - 1)
        r_, g_, b_ = [int(v + (255 - v) * t * 0.6) for v in (r_, g_, b_)]
    else:
        r_, g_, b_ = [int(v * f) for v in (r_, g_, b_)]
    return "#%02X%02X%02X" % tuple(max(0, min(255, v)) for v in (r_, g_, b_))


def _kilau_rambut(p, gaya, warna):
    """Kilau cahaya & helai rambut supaya rambut tidak terlihat datar."""
    terang = _ubah(warna, 2.6) if sum(_rgb(warna)) < 150 else _ubah(warna, 1.35)
    sedang = _ubah(warna, 1.8) if sum(_rgb(warna)) < 150 else _ubah(warna, 1.15)
    if gaya == "jabrik":
        for x0, y0, x1, y1 in ((150, 160, 132, 206), (196, 150, 186, 200), (244, 148, 252, 196)):
            p.garis([(x0, y0), ((x0 + x1) / 2 + 3, (y0 + y1) / 2), (x1, y1)], sedang, 3)
        p.busur(118, 162, 222, 236, 200, 260, terang, 5)
    else:
        p.busur(112, 158, 236, 250, 196, 262, terang, 6)            # pita kilau melengkung
        p.busur(122, 172, 226, 256, 205, 250, sedang, 3)
        for i in range(7):                                       # helai halus
            x = 120 + i * 26
            p.garis([(x + 8, 166 + abs(i - 3) * 4), (x - 2, 204 + abs(i - 3) * 3)], sedang, 2)


def _rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _pakaian(img, p, r, lebar, bawah):
    """Detail baju per tokoh: kerah, kancing, saku, motif, resleting, lipatan kain."""
    gaya, baju = r["pakaian"], r["baju"]
    gel, ter = _gelap(baju, 0.72), _ubah(baju, 1.18)
    kiri, kanan = 200 - lebar, 200 + lebar
    # lipatan kain halus (semua gaya)
    for sx in (-1, 1):
        p.busur(200 + sx * lebar * 0.55 - 30, 470, 200 + sx * lebar * 0.55 + 30, 560,
                90 if sx < 0 else 0, 180 if sx < 0 else 90, gel, 2)
    if gaya == "kaos":           # kaos oblong: kerah rib, jahitan bahu, logo naga kecil
        p.busur(150, 380, 250, 440, 0, 180, gel, 6)
        p.busur(154, 384, 246, 436, 10, 170, ter, 2)
        lx, ly = 228, 460
        p.elips(lx, ly, 18, 18, _gelap(baju, 0.55), tebal=0)
        p.poli([(lx - 10, ly + 6), (lx - 2, ly - 12), (lx + 2, ly - 2), (lx + 11, ly - 10), (lx + 6, ly + 8)], "#FFF3C4", tebal=0)
        p.garis([(kiri + 4, bawah - 14), (kanan - 4, bawah - 14)], gel, 3)            # kelim bawah
    elif gaya == "seragam":      # kemeja seragam: kerah lancip, kancing, saku, papan nama
        for sx in (-1, 1):
            p.poli([(200, 412), (200 + sx * 46, 392), (200 + sx * 54, 430), (200 + sx * 14, 440)], "#FFFFFF", garis=_gelap(baju, 0.6), tebal=2.5)
        p.garis([(200, 436), (200, bawah - 6)], _gelap(baju, 0.75), 2.5)
        for i in range(4):
            p.elips(208, 456 + i * 34, 4.5, 4.5, "#D8D8D8", garis="#9A9A9A", tebal=1.5)
        p.kotak(kiri + 26, 452, kiri + 82, 506, baju, r=4, garis=_gelap(baju, 0.6), tebal=2)   # saku
        p.kotak(kanan - 92, 452, kanan - 28, 470, "#1F2A44", r=3, tebal=1.5)               # papan nama
        p.garis([(kanan - 84, 461), (kanan - 36, 461)], "#FFFFFF", 2)
    elif gaya == "jaket_ojol":   # jaket ojol: resleting, strip reflektif, saku, logo
        p.garis([(200, 404), (200, bawah - 8)], "#2B2B2B", 5)
        for yy in range(412, int(bawah) - 12, 10):
            p.garis([(196, yy), (204, yy)], "#9A9A9A", 2)
        p.elips(200, 404, 6, 6, "#C0C0C0", garis="#707070", tebal=1.5)
        for yy in (470, 500):
            p.garis([(kiri + 8, yy), (192, yy)], "#D9F2E3", 6)
            p.garis([(208, yy), (kanan - 8, yy)], "#D9F2E3", 6)
        p.kotak(kiri + 20, 520, kiri + 74, 560, gel, r=6, tebal=1.5)
        p.kotak(kanan - 74, 520, kanan - 20, 560, gel, r=6, tebal=1.5)
        p.elips(kanan - 46, 434, 15, 15, "#FFFFFF", garis=gel, tebal=2)
        p.poli([(kanan - 54, 438), (kanan - 46, 424), (kanan - 38, 438)], baju, tebal=0)
        p.busur(150, 384, 250, 430, 0, 180, gel, 8)                                    # kerah tinggi
    elif gaya == "koko":         # baju koko: kerah sanghai, bordir di bilah kancing & dada
        bordir = "#C9A227"
        p.kotak(170, 384, 230, 404, ter, r=6, garis=gel, tebal=2)                   # kerah berdiri
        p.kotak(186, 404, 214, bawah - 8, ter, r=4, garis=gel, tebal=2)             # bilah kancing
        for i, yy in enumerate(range(414, int(bawah) - 14, 14)):                     # bordir rantai
            p.poli([(200, yy - 5), (207, yy), (200, yy + 5), (193, yy)], bordir, tebal=0)
        for i in range(3):
            p.elips(200, 430 + i * 40, 4, 4, "#8D6E63", garis="#5D4037", tebal=1.2)
        for sx in (-1, 1):                                                           # sulaman dada
            cx = 200 + sx * 44
            for j in range(5):
                p.elips(cx, 420 + j * 12, 3, 3, bordir, tebal=0)
                p.elips(cx + sx * 10, 426 + j * 12, 2, 2, bordir, tebal=0)
        p.garis([(kiri + 4, bawah - 14), (kanan - 4, bawah - 14)], gel, 3)
    elif gaya == "beskap":       # beskap Jawa: jas hitam, kancing emas berbaris miring, kerah berdiri
        emas = "#D4AF37"
        p.kotak(168, 384, 232, 406, ter, r=6, garis=gel, tebal=2)
        p.garis([(214, 404), (kiri + 26, bawah - 10)], gel, 4)
        for i in range(5):
            u = (i + 0.5) / 5
            p.elips(214 + (kiri + 26 - 214) * u + 10, 404 + (bawah - 10 - 404) * u, 5, 5, emas, garis="#8A6D12", tebal=1.2)
        p.garis([(kiri + 6, 430), (kanan - 6, 430)], _ubah(ter, 1.25), 2)
        for sx in (-1, 1):   # saku dada bersulam emas
            p.garis([(200 + sx * 48, 448), (200 + sx * 78, 448)], emas, 2)
    elif gaya == "batik":        # kemeja batik: motif kawung/parang + kerah + kancing
        for row in range(6):
            for col in range(6):
                cx = kiri + 20 + col * (2 * lebar - 40) / 5
                cy = 420 + row * (bawah - 440) / 5
                for dx, dy in ((-7, 0), (7, 0), (0, -7), (0, 7)):
                    p.elips(cx + dx, cy + dy, 5.5, 3.5 if dx else 5.5, "#E9C46A", garis=_gelap(baju, 0.5), tebal=1)
                p.elips(cx, cy, 2, 2, _gelap(baju, 0.45), tebal=0)
        for i in range(int((2 * lebar) / 22)):                                          # garis parang di bawah
            x = kiri + 8 + i * 22
            p.garis([(x, bawah - 6), (x + 16, bawah - 26)], "#3B2416", 4)
        for sx in (-1, 1):
            p.poli([(200, 412), (200 + sx * 42, 394), (200 + sx * 50, 428), (200 + sx * 12, 436)], baju, garis=_gelap(baju, 0.5), tebal=2.5)
        p.garis([(200, 434), (200, bawah - 30)], _gelap(baju, 0.5), 2.5)
        for i in range(3):
            p.elips(206, 452 + i * 34, 4, 4, "#F1E3C0", garis="#6D4C41", tebal=1.5)
    elif gaya == "gamis":        # gamis bermotif bunga kecil + renda
        for row in range(5):
            for col in range(5):
                cx = kiri + 26 + col * (2 * lebar - 52) / 4 + (12 if row % 2 else 0)
                cy = 430 + row * (bawah - 450) / 4
                for a in range(5):
                    ang = a * 1.2566
                    p.elips(cx + math.cos(ang) * 5, cy + math.sin(ang) * 5, 3.5, 3.5, "#F6D6E8", tebal=0)
                p.elips(cx, cy, 2.2, 2.2, "#F4C430", tebal=0)
        for x in range(int(kiri) + 20, int(kanan) - 30, 14):                           # renda bawah
            p.busur(x, bawah - 20, x + 14, bawah - 6, 0, 180, "#F4EAF8", 2.5)
    elif gaya == "kaos_garis":   # kaos bergaris horizontal
        for i, yy in enumerate(range(420, int(bawah) - 6, 22)):
            if i % 2 == 0:
                masuk = 3 if yy < bawah - 50 else 14   # jangan keluar dari sudut bawah yang membulat
                p.kotak(kiri + masuk, yy, kanan - masuk, yy + 11, "#F4F4F4", r=2, tebal=0)
        p.busur(152, 382, 248, 438, 0, 180, gel, 6)
    elif gaya == "kebaya":       # kebaya: kerah V berenda, bros emas, motif kecil
        p.poli([(200, 470), (160, 396), (176, 396), (200, 444), (224, 396), (240, 396)], ter, garis=gel, tebal=2)
        for i in range(8):
            yy = 400 + i * 9
            p.elips(166 + i * 4.5, yy, 3, 3, "#F4EAD8", tebal=0)
            p.elips(234 - i * 4.5, yy, 3, 3, "#F4EAD8", tebal=0)
        p.elips(200, 476, 10, 10, "#E0B84A", garis="#9A7A20", tebal=2)                    # bros
        p.elips(200, 476, 4, 4, "#C0392B", tebal=0)
        for i in range(10):
            p.elips(kiri + 20 + (i * 47) % (2 * lebar - 40), 500 + (i * 31) % max(1, int(bawah - 520)), 3, 3, ter, tebal=0)
    # jahitan bahu (semua)
    for sx in (-1, 1):
        p.garis([(200 + sx * (lebar - 6), 410), (200 + sx * (lebar - 16), 470)], gel, 2)


def _rambut_gimbal_kusut(img, p, warna, depan):
    """Rambut gimbal tak terurus: tali-tali dread tebal tak rata panjangnya, bersimpul,
    dengan helai keriting mencuat ke segala arah."""
    import random as _r
    acak = _r.Random(7 if depan else 3)
    gelap, terang = _gelap(warna, 0.6), _gelap(warna, 1.35)
    if not depan:   # dread di belakang kepala sampai bahu
        p.elips(200, 230, 140, 112, warna)
        for i in range(15):
            a = math.pi * (0.92 + 1.16 * i / 14)
            bx, by = 200 + math.cos(a) * 128, 236 + math.sin(a) * 100
            panjang = acak.randint(150, 270)
            ujung_x = bx + math.cos(a) * 26 + acak.randint(-24, 24)
            tengah = ((bx + ujung_x) / 2 + acak.randint(-16, 16), by + panjang * 0.5)
            pts = [(bx, by), tengah, (ujung_x, by + panjang)]
            p.garis(pts, gelap, 24)
            p.garis(pts, warna, 18)
            for t_ in (0.3, 0.62):   # simpul / gumpalan
                kx = bx + (ujung_x - bx) * t_ + acak.randint(-3, 3)
                ky = by + panjang * t_
                p.elips(kx, ky, 12, 9, _gelap(warna, 0.85), garis=gelap, tebal=2)
            p.elips(ujung_x, by + panjang, 9, 11, gelap, tebal=0)
        return
    # depan: poni gimbal menjuntai di dahi + helai keriting mencuat
    duri = []
    for i in range(23):
        a = math.pi * (1.0 + i / 22)
        rr = (140 if i % 2 == 0 else 112) + acak.randint(-12, 16)
        duri.append((200 + math.cos(a) * rr, 250 + math.sin(a) * rr * 0.92))
    duri += [(330, 300), (300, 222), (250, 206), (200, 214), (150, 204), (100, 224), (70, 300)]
    p.poli(duri, warna)
    for i in range(7):   # dread pendek jatuh ke dahi & samping muka
        x0 = (88, 112, 150, 196, 244, 288, 312)[i] + acak.randint(-5, 5)
        y0 = 200 + acak.randint(0, 14)
        L = acak.randint(18, 34) if 1 < i < 5 else acak.randint(120, 175)
        pts = [(x0, y0), (x0 + acak.randint(-10, 10), y0 + L * 0.5), (x0 + acak.randint(-14, 14), y0 + L)]
        p.garis(pts, gelap, 20)
        p.garis(pts, warna, 14)
        p.elips(pts[-1][0], pts[-1][1], 8, 9, gelap, tebal=0)
    for i in range(26):  # helai kusut mencuat ke segala arah
        a = math.pi * (0.95 + 1.1 * acak.random())
        bx, by = 200 + math.cos(a) * 118, 248 + math.sin(a) * 104
        ex, ey = bx + math.cos(a) * acak.randint(20, 46), by + math.sin(a) * acak.randint(20, 46)
        cx, cy = (bx + ex) / 2 + acak.randint(-12, 12), (by + ey) / 2 + acak.randint(-12, 12)
        p.garis([(bx, by), (cx, cy), (ex, ey)], terang if i % 3 == 0 else gelap, 2.2)
    for i in range(10):  # garis tekstur pilinan
        x0 = 110 + i * 19
        p.garis([(x0, 160 + (i % 3) * 8), (x0 + 6, 182), (x0 - 2, 198)], gelap, 2)


def _baju_robek(img, p, r, lebar, bawah):
    """Baju lusuh: ujung bawah compang-camping, lubang robek, tambalan, dan noda kotor."""
    baju, celana, kulit = r["baju"], r["celana"], r["kulit"]
    # ujung baju sobek bergerigi menjuntai
    xs = list(range(int(200 - lebar + 8), int(200 + lebar - 8), 18))
    for i, x in enumerate(xs):
        p.poli([(x, bawah - 6), (x + 18, bawah - 6), (x + 9, bawah + (16 if i % 3 else 30))], baju, tebal=2)
    # lubang robek memperlihatkan kulit
    for pts in ([(150, 452), (172, 444), (182, 466), (164, 486), (146, 474)],
                [(232, 510), (252, 500), (262, 520), (240, 534)]):
        p.poli(pts, _gelap(kulit, 0.85), garis=_gelap(baju, 0.55), tebal=2.5)
        p.garis([pts[0], (pts[0][0] - 6, pts[0][1] - 8)], _gelap(baju, 0.55), 2)
    # tambalan kain beda warna dengan jahitan
    p.kotak(212, 420, 256, 460, "#C0533A", r=4, tebal=2)
    for i in range(5):
        p.garis([(214 + i * 9, 418), (218 + i * 9, 424)], "#F1E3C0", 2)
    # noda kotor
    for cx, cy, rx, ry in ((180, 520, 26, 14), (248, 440, 14, 10), (160, 420, 16, 9), (220, 570, 30, 10)):
        _elips_tembus(img, p.k, cx - rx, cy - ry, cx + rx, cy + ry, (60, 45, 25, 80), blur=4 * p.k)
    # celana sobek di bawah (benang menjuntai)
    for x in (200 - lebar + 22, 200 + lebar - 30):
        p.garis([(x, 592), (x - 4, 604), (x + 3, 612)], _gelap(celana, 0.6), 2)


def _kurva(titik, n=10):
    """Haluskan titik kontrol jadi kurva lembut (Catmull-Rom) untuk bentuk kain yang jatuh alami."""
    hasil = []
    m = len(titik)
    for i in range(m):
        p0, p1, p2, p3 = titik[(i - 1) % m], titik[i], titik[(i + 1) % m], titik[(i + 2) % m]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            hasil.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                      + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    return hasil


def _lengkung(*titik, n=14):
    """Titik-titik kurva halus (Catmull-Rom terbuka) melewati semua titik kontrol."""
    t_ = [titik[0]] + list(titik) + [titik[-1]]
    hasil = []
    for i in range(1, len(t_) - 2):
        p0, p1, p2, p3 = t_[i - 1], t_[i], t_[i + 1], t_[i + 2]
        for k in range(n):
            t = k / n
            hasil.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                      + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    return hasil + [titik[-1]]


def _kerudung_jatuh(p, img, warna, lebar):
    """Kerudung pashmina yang jatuh lembut menutupi bahu & dada: ujung kanan lebih panjang
    tersampir ke depan, tepi bawah melengkung, dengan lipatan kain mengalir (tidak kaku)."""
    gel, ter = _gelap(warna, 0.78), _ubah(warna, 1.22)
    luar = [(124, 340), (88, 396), (200 - lebar - 18, 446), (200 - lebar + 4, 482), (152, 488), (200, 500),
            (250, 506), (200 + lebar + 4, 530), (200 + lebar + 22, 488), (316, 412), (278, 340), (200, 324)]
    p.poli(_kurva(luar), warna)
    # ujung kain yang tersampir di bahu kanan (lapisan depan)
    sampir = [(250, 380), (300, 408), (200 + lebar + 20, 462), (200 + lebar + 12, 540), (266, 528), (240, 462)]
    p.poli(_kurva(sampir, 8), _gelap(warna, 0.92))
    # lipatan kain: garis melengkung gelap + kilau tipis di sebelahnya
    for (x0, y0, x1, y1, x2, y2) in ((150, 410, 140, 446, 148, 480), (178, 424, 174, 456, 182, 492),
                                     (224, 428, 230, 462, 226, 500), (268, 436, 280, 480, 276, 524),
                                     (112, 420, 106, 444, 116, 466)):
        p.garis(_lengkung((x0, y0), (x1, y1), (x2, y2)), gel, 2.5)
        p.garis(_lengkung((x0 + 5, y0 + 4), (x1 + 6, y1), (x2 + 5, y2 - 6)), ter, 1.5)
    _shade(img, p.k, "elips", 84, 320, 326, 548, "bola", 0.55)


def _kerudung_kepala(p, img, warna, kulit, kr):
    """Kerudung di kepala: tudung bervolume dengan puncak lembut, ciput (dalaman) terang di dahi,
    lipatan di sisi wajah, dan lilitan kain di bawah dagu."""
    gel, ter = _gelap(warna, 0.76), _ubah(warna, 1.25)
    tudung = [(200, 128), (268, 142), (322, 196), (338, 270), (326, 338), (290, 392), (200, 418),
              (110, 392), (74, 338), (62, 270), (78, 196), (132, 142)]
    p.poli(_kurva(tudung), warna)
    _shade(img, p.k, "elips", 62, 128, 338, 418, "bola", 0.8)
    # lipatan melengkung di sisi wajah (kain terlipat mengikuti kepala)
    for sx in (-1, 1):
        for k, (dx, w_) in enumerate(((112, 3), (124, 2))):
            p.garis(_lengkung((200 + sx * (dx - 30), 170 + k * 6), (200 + sx * dx, 250), (200 + sx * (dx - 6), 330),
                              (200 + sx * (dx - 28), 380)), gel if k == 0 else ter, w_)
    p.garis(_lengkung((150, 150), (200, 140), (252, 152)), ter, 3)                 # kilau puncak tudung
    # ciput (dalaman) berwarna terang di sekeliling dahi
    p.elips(200, 286, 100, 104, "#F4E9E2", tebal=2)
    p.busur(108, 186, 292, 300, 200, 340, "#E2D2C8", 2)
    p.elips(200, 298, 90, 92, kulit)
    # lilitan kain di bawah dagu (menutup leher, menyilang ke kanan)
    bawah = [(116, 352), (150, 384), (200, 396), (252, 384), (286, 350), (300, 372), (262, 414),
             (200, 428), (138, 418), (104, 380)]
    p.poli(_kurva(bawah, 6), _gelap(warna, 0.9))
    p.garis(_lengkung((132, 392), (200, 412), (276, 386)), gel, 2.5)


def _gambar(nama, ekspresi, buka, kedip, langkah, tinggi, lirik=0, tanpa_kepala=False):
    k = karakter.cari(nama) or karakter.KARAKTER[0]
    r = k["rupa"]
    f = tinggi / H
    kk = f * (S if f <= 1 else 2)  # resolusi gambar sementara (supersampling)
    img = Image.new("RGBA", (int(W * kk), int(H * kk)), (0, 0, 0, 0))
    p = Pena(ImageDraw.Draw(img), kk, img)
    kulit, rambut = r["kulit"], r["warna_rambut"]
    lebar = r.get("lebar_badan") or (92 if r.get("gendut") else 72)
    pocong, gaun = r.get("pocong"), r.get("gaun")

    terbang = r.get("kepala_terbang") or r.get("bola_api")
    # --- di belakang badan
    if r.get("kepala_terbang"):  # kuyang/leak: kepala terbang dengan jantung & jeroan menjuntai
        _jeroan(img, p)
    if r.get("bola_api"):  # lidah api di sekeliling kepala
        lap = Image.new("RGBA", img.size, (0, 0, 0, 0))
        pl = Pena(ImageDraw.Draw(lap), p.k)
        for i in range(14):
            a = math.pi * (0.9 + 1.2 * i / 13)
            bx, by = 200 + math.cos(a) * 110, 270 + math.sin(a) * 110
            ux, uy = 200 + math.cos(a) * 200, 270 + math.sin(a) * 210
            pl.poli([(bx - 30, by), (ux, uy), (bx + 30, by)], (255, 140 + (i % 3) * 40, 20, 220), tebal=0)
        pl.poli([(130, 330), (270, 330), (200, 620)], (255, 120, 20, 200), tebal=0)
        img.alpha_composite(lap.filter(ImageFilter.GaussianBlur(6 * p.k)))
        img.alpha_composite(lap.filter(ImageFilter.GaussianBlur(22 * p.k)))
    if r["rambut"] == "gimbal":
        if r.get("robek"):
            _rambut_gimbal_kusut(img, p, rambut, depan=False)
        else:
            p.kotak(70, 190, 330, 390 if terbang else 470, rambut, r=80)
    if r.get("helai"):
        _rambut_helai(p, rambut, 430 if terbang else 580, depan=False)
    elif r["rambut"] == "bob":
        p.kotak(74, 196, 326, 372, rambut, r=80)
    elif r["rambut"] == "kuncir_dua":   # dua kuncir di sisi kepala + ikat rambut
        for sisi in (-1, 1):
            p.poli([(200 + sisi * 112, 214), (200 + sisi * 168, 230), (200 + sisi * 186, 300),
                    (200 + sisi * 170, 372), (200 + sisi * 140, 330), (200 + sisi * 120, 262)], rambut)
    elif r["rambut"] in ("panjang", "kunti"):
        bawah = 560 if r["rambut"] == "kunti" else 470
        if terbang:
            bawah = 430
        p.kotak(78, 210, 322, bawah, rambut, r=70)
    if r.get("tas"):
        p.kotak(200 - lebar - 16, 430, 200 + lebar + 16, 560, r["tas"], r=24)

    # --- kaki
    if terbang:
        pass
    elif pocong:
        p.poli([(122, 410), (278, 410), (292, 520), (270, 640), (234, 690), (166, 690), (130, 640), (108, 520)],
               r["baju"])
        for yy in (470, 560):   # lipatan kain kafan
            p.busur(130, yy - 20, 270, yy + 20, 20, 160, "#C9C6BC", 3)
        for cx, cy, rx, ry in ((160, 600, 24, 14), (246, 500, 18, 12), (210, 660, 20, 10)):   # noda tanah
            _elips_tembus(img, p.k, cx - rx, cy - ry, cx + rx, cy + ry, (120, 100, 70, 70), blur=4 * p.k)
        tali = "#E9E4D6"
        for yy in (418, 650):    # ikatan tali + simpul pita
            p.garis([(132 if yy < 500 else 150, yy), (268 if yy < 500 else 250, yy)], "#A9A496", 7)
            p.poli([(200, yy), (176, yy - 16), (172, yy + 12)], tali, garis="#8E897C", tebal=2)
            p.poli([(200, yy), (224, yy - 16), (228, yy + 12)], tali, garis="#8E897C", tebal=2)
            p.elips(200, yy, 7, 7, tali, garis="#8E897C", tebal=2)
            p.garis([(196, yy + 4), (186, yy + 36)], "#A9A496", 4)
            p.garis([(204, yy + 4), (214, yy + 36)], "#A9A496", 4)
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

    if r.get("sarung") and not (terbang or pocong or gaun):   # sarung kotak-kotak sampai lutut
        sw = r["sarung"]
        p.kotak(200 - lebar - 4, 520, 200 + lebar + 4, 640, sw, r=18)
        for gx in range(int(200 - lebar + 14), int(200 + lebar), 26):
            p.garis([(gx, 524), (gx, 636)], _gelap(sw, 0.65), 5)
        for gy in (550, 580, 610):
            p.garis([(200 - lebar, gy), (200 + lebar, gy)], "#D9C27A", 3)
        _shade(img, p.k, "kotak", 200 - lebar - 4, 520, 200 + lebar + 4, 640, "silinder")

    # --- badan
    if terbang:
        pass
    elif not pocong:
        bawah_badan = 580 if not gaun else 520
        p.kotak(200 - lebar, 395, 200 + lebar, bawah_badan,
                r["baju"] if (r["rambut"] != "botak" or gaun) else kulit, r=70 if r.get("telanjang") else 46)
        _shade(img, p.k, "kotak", 200 - lebar, 395, 200 + lebar, bawah_badan, "silinder")
        if r.get("perut"):  # perut buncit
            pl = r.get("perut_lebar", 0.98)
            p.elips(200, 505, lebar * pl, 88, r["baju"])
            _shade(img, p.k, "elips", 200 - lebar * pl, 417, 200 + lebar * pl, 593, "bola", 0.9)
            p.garis([(200 - lebar * 0.95, 566), (200 + lebar * 0.95, 566)], "#7A1F1F", 9)  # sabuk
        if r.get("lencana"):  # lencana persegi bordir di dada (jubah pejabat Qing)
            p.kotak(160, 418, 240, 476, "#C9A227", r=6)
            p.kotak(168, 426, 232, 468, "#3E5A3A", r=4, tebal=0)
            p.poli([(178, 458), (200, 432), (222, 458), (200, 450)], "#E8D9A0", tebal=0)
        if r.get("bulu"):  # badan berbulu lebat (genderuwo)
            for i in range(16):
                yy = 400 + i * ((bawah_badan - 410) / 15)
                for sx in (-1, 1):
                    bx = 200 + sx * (lebar - 2)
                    p.poli([(bx, yy), (bx + sx * 18, yy + 8), (bx, yy + 14)], r["baju"], tebal=0)
            for i in range(30):
                bx = 200 - lebar + 14 + (i * 37) % (2 * lebar - 28)
                by = 410 + (i * 53) % max(1, (bawah_badan - 430))
                p.garis([(bx, by), (bx + 4, by + 12)], _gelap(r["baju"], 0.6), 3)
        if r.get("pakaian") and not gaun:
            _pakaian(img, p, r, lebar, bawah_badan)
        if r.get("rok"):   # rok mengembang anak perempuan
            rk = r["rok"]
            p.poli([(200 - lebar + 4, 512), (200 + lebar - 4, 512), (200 + lebar + 30, 612),
                    (200 - lebar - 30, 612)], rk)
            for dx in (-40, -14, 14, 40):
                p.garis([(200 + dx * 0.6, 520), (200 + dx * 1.25, 606)], _gelap(rk, 0.8), 3)
            p.garis([(200 - lebar - 26, 600), (200 + lebar + 26, 600)], _ubah(rk, 1.3), 5)
            _shade(img, p.k, "kotak", 200 - lebar - 30, 512, 200 + lebar + 30, 612, "silinder", 0.7)
        if r.get("sorban"):   # sorban/selendang putih tersampir di kedua bahu
            sw, tepi = r["sorban"], "#2F6B4F"
            for sx in (-1, 1):
                x0 = 200 + sx * 38
                strip = [(x0 - 15 * sx, 392), (x0 + 26 * sx, 396), (x0 + 30 * sx, bawah_badan - 20),
                         (x0 - 2 * sx, bawah_badan - 14)]
                p.poli(strip, sw, garis=_gelap(sw, 0.7), tebal=2)
                p.garis([(x0 + 22 * sx, 400), (x0 + 25 * sx, bawah_badan - 20)], tepi, 3)       # garis hijau
                p.garis([(x0 - 9 * sx, 398), (x0 + 2 * sx, bawah_badan - 18)], tepi, 3)
                for i in range(4):                                                             # rumbai
                    fx = x0 - 1 * sx + i * 8 * sx
                    p.garis([(fx, bawah_badan - 16), (fx, bawah_badan - 4)], _gelap(sw, 0.8), 2)
            _shade(img, p.k, "kotak", 200 - 70, 392, 200 + 70, bawah_badan - 10, "silinder", 0.5)
        if r.get("robek"):
            _baju_robek(img, p, r, lebar, bawah_badan)
        if r.get("telanjang"):   # tanpa baju: perut buncit, pusar, tulang rusuk, cawat
            p.elips(200, 500, lebar * 0.9, 74, kulit)
            _shade(img, p.k, "elips", 200 - lebar * 0.9, 426, 200 + lebar * 0.9, 574, "bola", 0.9)
            p.elips(200, 520, 4, 6, _gelap(kulit, 0.55), tebal=0)
            for i in range(3):
                for sisi in (-1, 1):
                    p.busur(200 + sisi * 24 - 22, 420 + i * 14, 200 + sisi * 24 + 22, 440 + i * 14,
                            200 if sisi < 0 else 270, 270 if sisi < 0 else 340, _gelap(kulit, 0.7), 2.5)
            cw = r.get("cawat", "#F2EEE2")
            p.poli([(200 - lebar - 2, 548), (200 + lebar + 2, 548), (200 + lebar - 8, 596),
                    (200 + 30, 600), (200, 640), (200 - 30, 600), (200 - lebar + 8, 596)], cw)
            p.garis([(200 - lebar, 556), (200 + lebar, 556)], _gelap(cw, 0.7), 4)
            p.poli([(188, 556), (212, 556), (206, 574), (194, 574)], _gelap(cw, 0.85), tebal=2)   # simpul
        if r["rambut"] != "botak" and not gaun:
            p.busur(200 - 46, 372, 200 + 46, 430, 0, 180, _gelap(r["baju"]), 6)  # kerah hoodie
        _elips_tembus(img, p.k, 200 - 72, 382, 200 + 72, 430, (0, 0, 0, 70), blur=6 * p.k)  # bayangan dagu
    else:
        _shade(img, p.k, "kotak", 118, 400, 282, 690, "silinder", 0.8)
    if gaun:
        _shade(img, p.k, "kotak", 100, 410, 300, 668, "silinder", 0.8)

    # --- leher: kepala menyambung ke badan (tidak melayang)
    if not terbang:
        warna_leher = r["baju"] if pocong else kulit
        lh = 40 if not r.get("besar") else 52
        bawah_leher = 408 if pocong else 430   # pocong: ikatan tali leher tetap terlihat
        p.kotak(200 - lh, 340, 200 + lh, bawah_leher, warna_leher, r=lh * 0.6, tebal=0 if pocong else 3)
        _shade(img, p.k, "kotak", 200 - lh, 340, 200 + lh, bawah_leher, "silinder", 0.9)
        _elips_tembus(img, p.k, 200 - lh, 370, 200 + lh, 410, (0, 0, 0, 60), blur=6 * p.k)   # bayangan dagu di leher
        if pocong:   # kain kafan menyatu dari kepala ke badan
            p.poli([(200 - 70, 360), (200 + 70, 360), (200 + 74, 408), (200 - 74, 408)], r["baju"], tebal=0)

    if r["rambut"] == "jilbab":     # kerudung jatuh DI DEPAN dada & bahu (menutup leher)
        _kerudung_jatuh(p, img, rambut, lebar)
    if tanpa_kepala:   # lapisan badan saja (kepala digambar terpisah supaya bisa menoleh/mengangguk)
        return _toon(img.resize((max(1, round(W * f)), int(tinggi)), Image.LANCZOS), f)
    # --- kepala (bentuk berbeda tiap tokoh)
    kr = 118
    bentuk = r.get("wajah", {}).get("bentuk", "bulat")
    kx, ky = {"bulat": (118, 118), "lonjong": (106, 126), "lebar": (128, 110), "kotak": (114, 114),
              "telur": (110, 121), "kecil": (112, 112), "bulat_besar": (130, 120)}.get(bentuk, (118, 118))
    if r["rambut"] == "jilbab":
        _kerudung_kepala(p, img, rambut, kulit, kr)
    elif pocong:
        p.elips(200, 270, kr + 12, kr + 14, r["baju"])
        p.poli([(176, 150), (224, 150), (240, 110), (200, 128), (160, 110)], r["baju"])
        p.elips(200, 290, 88, 92, kulit)
    else:
        if r.get("kuping") == "runcing":   # telinga lancip lebar khas tuyul
            for sisi in (-1, 1):
                p.poli([(200 + sisi * 100, 236), (200 + sisi * 178, 196), (200 + sisi * 160, 250),
                        (200 + sisi * 118, 318)], kulit)
                p.poli([(200 + sisi * 112, 250), (200 + sisi * 160, 216), (200 + sisi * 146, 254),
                        (200 + sisi * 120, 296)], _gelap(kulit, 0.78), tebal=0)
        elif r.get("kuping_babi"):        # telinga babi segitiga menghadap depan
            for sisi in (-1, 1):
                p.poli([(200 + sisi * 70, 170), (200 + sisi * 150, 120), (200 + sisi * 128, 214)], kulit)
                p.poli([(200 + sisi * 84, 176), (200 + sisi * 138, 140), (200 + sisi * 124, 200)],
                       "#C98A92", tebal=0)
        elif r.get("kuping"):
            for sisi in (-1, 1):
                p.elips(200 + sisi * 120, 270, 34, 46, kulit)
        elif not r.get("bola_api"):  # telinga kecil di samping (bola api tidak bertelinga)
            for sisi in (-1, 1):
                p.elips(200 + sisi * (kx - 4), 286, 16, 22, kulit)
                p.busur(200 + sisi * (kx - 4) - 8, 274, 200 + sisi * (kx - 4) + 8, 298,
                        100 if sisi < 0 else 280, 260 if sisi < 0 else 80, _gelap(kulit, 0.7), 2.5)   # lekuk daun telinga
        if bentuk == "kotak":
            p.kotak(200 - kx, 270 - ky, 200 + kx, 270 + ky, kulit, r=88)
        else:
            p.elips(200, 270, kx, ky, kulit)
    if r["rambut"] == "jilbab":
        _shade(img, p.k, "elips", 110, 206, 290, 390, "bola", 0.7)
    elif pocong:
        _shade(img, p.k, "elips", 200 - kr - 12, 270 - kr - 14, 200 + kr + 12, 270 + kr + 14, "bola", 0.8)
    else:
        _shade(img, p.k, "elips" if bentuk != "kotak" else "kotak", 200 - kx, 270 - ky, 200 + kx, 270 + ky, "bola")

    # --- rambut / penutup kepala (depan)
    gaya = r["rambut"]
    if r.get("helai"):
        gaya = "_"          # rambut helai depan digambar setelah wajah supaya menutupi sebagian muka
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
    elif gaya in ("kuncir_dua", "bob"):   # poni rata anak perempuan
        p.poli([(80, 276), (86, 200), (128, 156), (200, 142), (272, 156), (314, 200), (320, 276),
                (300, 232), (262, 218), (236, 230), (200, 214), (162, 230), (134, 218), (100, 236)], rambut)
        if gaya == "kuncir_dua":
            ikat = r.get("ikat", "#FF5E8A")
            for sisi in (-1, 1):
                p.elips(200 + sisi * 122, 222, 14, 16, ikat)
                p.elips(200 + sisi * 122 - 4, 216, 4, 4, "#FFFFFF", tebal=0)
    elif gaya == "poni_anak":   # rambut anak laki-laki mengembang dengan jambul
        p.poli([(82, 268), (84, 206), (112, 164), (156, 140), (196, 120), (214, 134), (238, 118),
                (250, 142), (288, 156), (314, 196), (318, 268), (296, 222), (262, 206), (244, 222),
                (214, 204), (186, 222), (154, 206), (122, 226), (102, 222)], rambut)
    elif gaya == "mangkok":
        p.poli([(82, 262), (90, 196), (140, 156), (200, 146), (260, 156), (310, 196), (318, 262),
                (318, 240), (82, 240)], rambut)
    elif gaya == "sanggul":
        p.elips(200, 140, 40, 34, rambut)
        p.poli([(84, 262), (96, 196), (150, 160), (200, 152), (250, 160), (304, 196), (316, 262),
                (280, 220), (200, 206), (120, 220)], rambut)
    elif gaya == "peci":
        # rambut tipis di pelipis supaya peci terlihat "dipakai", bukan kotak tempelan
        p.poli([(86, 262), (90, 206), (118, 196), (112, 250)], "#1B1B1F", tebal=0)
        p.poli([(314, 262), (310, 206), (282, 196), (288, 250)], "#1B1B1F", tebal=0)
        peci = [(102, 214), (114, 150), (150, 138), (200, 134), (250, 138), (286, 150), (298, 214),
                (250, 206), (200, 204), (150, 206)]
        p.poli(peci, rambut, tebal=3)
        _shade(img, p.k, "kotak", 102, 134, 298, 214, "silinder", 1.2)
        terang = sum(_rgb(rambut)) > 450          # peci putih (haji) / peci hitam
        p.garis([(130, 148), (200, 142), (270, 148)], "#FFFFFF" if terang else "#3A3A40", 4)   # kilau
        p.garis([(108, 196), (200, 190), (292, 196)], "#CFC9B8" if terang else "#2A2A30", 3)   # lipatan bawah
        if terang:   # motif rajut halus peci putih
            for yy in (160, 176):
                for xx in range(122, 282, 14):
                    p.elips(xx, yy, 2.2, 2.2, "#DCD6C6", tebal=0)
    elif gaya == "blangkon":
        # rambut uban di pelipis + blangkon batik (ikat kepala Jawa) dengan mondolan (benjolan) di belakang
        p.poli([(84, 270), (88, 210), (116, 198), (112, 262)], "#CFCFCF", tebal=1.5)
        p.poli([(316, 270), (312, 210), (284, 198), (288, 262)], "#CFCFCF", tebal=1.5)
        p.elips(300, 150, 38, 30, _gelap(rambut, 0.85), tebal=2.5)                         # mondolan
        blang = [(96, 226), (102, 168), (128, 136), (168, 120), (200, 117), (232, 120), (272, 136),
                 (298, 168), (304, 226), (270, 214), (232, 208), (200, 214), (168, 208), (130, 214)]
        p.poli(blang, rambut, tebal=3)
        _shade(img, p.k, "elips", 96, 110, 304, 300, "bola", 1.1)
        motif = _ubah(rambut, 1.6)
        for yy in range(134, 206, 16):                                                       # motif batik titik
            for xx in range(116 + (yy // 16 % 2) * 8, 290, 16):
                if ((xx - 200) / 96) ** 2 + ((yy - 222) / 96) ** 2 < 0.92:   # hanya di dalam blangkon
                    p.elips(xx, yy, 3, 3, motif, tebal=0)
        for dx in (-46, -24, 0, 24, 46):                                                     # lipatan (wiru) di depan
            p.garis([(200 + dx * 0.25, 122), (200 + dx, 210)], _gelap(rambut, 0.65), 2.5)
        p.garis([(98, 220), (200, 210), (302, 220)], _gelap(rambut, 0.55), 6)             # tepi bawah
    if gaya in ("jabrik", "pendek", "panjang", "mangkok", "sanggul", "kuncir_dua", "bob", "poni_anak") and not r.get("helm"):
        _kilau_rambut(p, gaya, rambut)
    if r.get("helm"):  # helm ojol: kubah + garis + kaca depan
        hw = r["helm"]
        p.poli([(74, 258), (80, 196), (112, 150), (160, 124), (200, 120), (240, 124), (288, 150),
                (320, 196), (326, 258), (300, 236), (200, 224), (100, 236)], hw)
        _shade(img, p.k, "elips", 74, 110, 326, 330, "bola", 1.0)
        p.garis([(200, 122), (200, 222)], "#F4F4F4", 9)
        p.garis([(186, 124), (186, 222)], _gelap(hw, 0.7), 3)
        p.poli([(96, 236), (200, 222), (304, 236), (300, 252), (200, 240), (100, 252)], "#1C2833", tebal=2)
        p.garis([(120, 236), (190, 228)], "#5D6D7E", 3)                      # pantulan kaca
    if r.get("bando"):
        p.busur(96, 156, 304, 300, 200, 340, r["bando"], 12)
    if gaya == "topi_qing" and r.get("poni"):  # mirip foto: topi kecil di belakang, poni tebal menyamping
        for sisi in (-1, 1):  # sisi rambut dicukur tipis (undercut)
            p.elips(200 + sisi * 116, 236, 14, 34, "#5A524C", tebal=0)
        p.poli([(122, 150), (160, 104), (240, 104), (278, 150)], "#141414")          # topi kecil
        p.elips(200, 150, 92, 14, "#1E1E1E")
        p.elips(200, 92, 11, 11, "#D32F2F")
        for i in range(6):
            p.garis([(168 + i * 13, 108), (166 + i * 13, 140)], "#B71C1C", 3)
        # poni tebal disisir menyamping: tepi bawah miring halus dari kiri-atas ke kanan-bawah
        poni = [(84, 250), (86, 196), (110, 160), (150, 140), (200, 134), (252, 142), (292, 166),
                (314, 206), (320, 270), (304, 252), (284, 246), (262, 236), (240, 228), (216, 222),
                (192, 218), (168, 216), (146, 216), (124, 218), (104, 226)]
        p.poli(poni, "#121212")
        for x0, x1 in ((150, 230), (180, 262), (210, 292)):  # helai berkilau
            p.garis([(x0, 156), (x1, 206)], "#3A3A3A", 4)
    elif gaya == "topi_qing":  # topi pejabat Dinasti Qing (vampir China)
        p.poli([(96, 196), (304, 196), (290, 150), (250, 118), (150, 118), (110, 150)], "#141414")
        p.elips(200, 198, 128, 22, "#1E1E1E")
        p.garis([(110, 186), (290, 186)], "#7A1F1F", 6)
        for i in range(9):  # rumbai merah
            x = 140 + i * 15
            p.garis([(x, 124), (x + (i - 4) * 2, 170)], "#B71C1C", 4)
        p.elips(200, 108, 16, 16, "#D32F2F")      # mutiara merah di puncak
    if gaya == "gimbal" and not r.get("robek"):  # rambut kusut acak-acakan
        duri = []
        for i in range(19):
            a = math.pi * (1.0 + i / 18)
            rr = 132 if i % 2 == 0 else 112
            duri.append((200 + math.cos(a) * rr, 262 + math.sin(a) * rr * 0.95))
        duri += [(320, 300), (290, 230), (200, 214), (110, 230), (80, 300)]
        p.poli(duri, rambut)
    if gaya == "gimbal" and r.get("robek"):   # gimbal tak terurus: gumpalan dread, helai mencuat
        _rambut_gimbal_kusut(img, p, rambut, depan=True)
    if gaya == "gimbal" and r.get("robek"):   # daun kering & jerami nyangkut di rambut kusut
        p.poli([(120, 170), (150, 150), (162, 168), (132, 186)], "#8BA33A", tebal=2)
        p.garis([(120, 170), (162, 168)], "#5E7020", 2)
        p.poli([(250, 150), (282, 140), (284, 156), (254, 162)], "#B08A3A", tebal=2)
        p.garis([(200, 128), (228, 96)], "#D8B860", 3)
        p.garis([(214, 130), (246, 108)], "#D8B860", 3)
    if r.get("tanduk"):
        for sisi in (-1, 1):
            p.poli([(200 + sisi * 70, 170), (200 + sisi * 112, 70), (200 + sisi * 104, 178)], "#F2E6C9")
    if r.get("mahkota"):
        p.poli([(120, 166), (120, 96), (150, 128), (175, 82), (200, 120), (225, 82), (250, 128),
                (280, 96), (280, 166)], "#F4C430")
        for x in (150, 200, 250):
            p.elips(x, 148, 9, 9, "#D63031", tebal=2)

    w = r.get("wajah", {})
    _mata(p, ekspresi, kedip, r.get("kacamata"), lirik, w)
    _hidung_ciri(p, w, kulit, ekspresi)
    p.geser_mulut = 0
    if r.get("kumis"):
        p.geser_mulut = 10
    if pocong:   # kapas di lubang hidung seperti jenazah
        for dx in (-9, 9):
            p.elips(200 + dx, 322, 7, 6, "#FAFAF5", garis="#BDBAB0", tebal=1.5)
    if r.get("kotor"):   # coreng debu di pipi & dahi
        for cx, cy, rx, ry in ((142, 340, 20, 11), (262, 214, 24, 9), (250, 352, 12, 8)):
            _elips_tembus(img, p.k, cx - rx, cy - ry, cx + rx, cy + ry, (70, 50, 30, 85), blur=3 * p.k)
    _mulut(p, ekspresi, buka, w)
    if r.get("kumis"):   # kumis rapi melengkung di bawah hidung, tidak menabrak hidung/mulut
        wk = r.get("warna_kumis") or (r["warna_rambut"] if r["rambut"] not in ("peci", "jilbab", "blangkon") else "#1C1A18")
        if not r.get("warna_kumis") and (r.get("helm") or r["rambut"] == "peci"):
            wk = "#1C1A18"
        kumis = [(200, 330), (186, 326), (170, 327), (156, 333), (148, 342), (158, 340), (172, 337),
                 (188, 337), (200, 339), (212, 337), (228, 337), (242, 340), (252, 342), (244, 333),
                 (230, 327), (214, 326)]
        p.poli(kumis, wk, garis=_gelap(wk, 0.6) if wk != "#1C1A18" else "#000000", tebal=1.5)
        for i in range(6):   # helai halus
            for sisi in (-1, 1):
                hx = 200 + sisi * (10 + i * 7)
                p.garis([(hx, 330 + i * 0.6), (hx + sisi * 3, 337 + i * 0.4)], _gelap(wk, 1.6) if wk == "#1C1A18" else _gelap(wk, 0.7), 1.2)
    if r.get("helai"):
        _rambut_helai(p, rambut, 0, depan=True, sisi_tutup=r.get("sisi_tutup", 1))
    if r.get("jimat") == "samping":  # jimat kecil menjuntai di sisi topi (wajah tetap terlihat)
        p.poli([(252, 144), (280, 140), (288, 236), (260, 240)], "#F2D23C", garis="#B8961C", tebal=2)
        p.garis([(268, 152), (262, 172), (274, 190), (264, 210), (272, 228)], "#C62828", 4)
    elif r.get("jimat"):  # kertas jimat kuning menjuntai dari dahi
        p.poli([(182, 190), (218, 190), (221, 318), (179, 322)], "#F2D23C", garis="#B8961C", tebal=2)
        p.garis([(200, 204), (194, 222), (206, 238), (193, 256), (207, 274), (197, 294), (203, 310)],
                "#C62828", 4)
        p.garis([(188, 214), (212, 214)], "#C62828", 3)
        p.garis([(189, 300), (211, 300)], "#C62828", 3)
    if r.get("taring") and w.get("mulut_realis"):  # taring kecil di sudut bibir
        for x in (184, 216):
            p.poli([(x - 4, 343 + buka * 2), (x + 4, 343 + buka * 2), (x, 358 + buka * 4)], "#FFFFFF", tebal=1.5)
    elif r.get("taring"):
        for x in (178, 222):
            p.poli([(x - 9, 344), (x + 9, 344), (x, 372)], "#FFFFFF", tebal=2)
    if ekspresi == "takut":  # keringat
        p.poli([(300, 220), (290, 248), (300, 258), (310, 248)], "#7FD3FF", tebal=2)
    if r.get("pipi") or ekspresi == "malu":
        warna_pipi = tuple(r.get("pipi") or (240, 130, 130)) + (150 if ekspresi in ("senang", "malu") else 70,)
        for x in (128, 272):
            _elips_tembus(img, p.k, x - 18, 308, x + 18, 328, warna_pipi, blur=3 * p.k)

    return _toon(img.resize((max(1, round(W * f)), int(tinggi)), Image.LANCZOS), f)


# ================================================================ BAGIAN TUBUH BERGERAK
def _info(nama):
    k = karakter.cari(nama) or karakter.KARAKTER[0]
    r = k["rupa"]
    lebar = r.get("lebar_badan") or (92 if r.get("gendut") else 72)
    return k, r, lebar


def punya_kaki(nama):
    r = _info(nama)[1]
    return not (r.get("pocong") or r.get("gaun") or r.get("kepala_terbang") or r.get("bola_api"))


def punya_lengan(nama):
    r = _info(nama)[1]
    return not (r.get("pocong") or r.get("kepala_terbang") or r.get("bola_api"))


@lru_cache(maxsize=90)
def badan(nama, ekspresi, buka, kedip, tinggi, lirik=0):
    """Kepala + badan (tanpa lengan & kaki)."""
    return _gambar(nama, ekspresi, buka, kedip, 1, int(tinggi), lirik)


@lru_cache(maxsize=60)
def _lapis_kepala(nama, ekspresi, buka, kedip, tinggi, lirik=0):
    """Pisahkan kepala dari badan: (badan_saja, kepala_saja). Kepala = piksel yang berubah
    setelah kepala digambar di atas badan, jadi tidak perlu menggambar ulang semua bagian."""
    utuh = badan(nama, ekspresi, buka, kedip, tinggi, lirik)
    polos = _badan_saja(nama, tinggi)
    a = np.asarray(utuh).astype(np.int16)
    b = np.asarray(polos).astype(np.int16)
    beda = (np.abs(a - b).max(axis=2) > 6)
    # tutup "lubang" di dalam kepala (piksel wajah yang kebetulan mirip leher/badan) supaya tidak
    # muncul garis samar saat kepala menoleh: isi tiap baris dari piksel beda paling kiri s/d paling kanan
    ada = beda.any(axis=1)
    if ada.any() and _info(nama)[1].get("wajah", {}).get("mata") == "imut":   # khusus tokoh lagu anak
        kol = np.arange(beda.shape[1])[None, :]
        kiri = np.where(ada, beda.argmax(axis=1), 0)[:, None]
        kanan = np.where(ada, beda.shape[1] - 1 - beda[:, ::-1].argmax(axis=1), -1)[:, None]
        beda = beda | ((kol >= kiri) & (kol <= kanan) & ada[:, None])
    kepala = np.asarray(utuh).copy()
    kepala[..., 3] = np.where(beda, kepala[..., 3], 0)
    return polos, Image.fromarray(kepala, "RGBA")


@lru_cache(maxsize=30)
def _badan_saja(nama, tinggi):
    return _gambar(nama, "normal", 0, 0, 1, int(tinggi), 0, tanpa_kepala=True)


def _kanvas_bagian(ukuran_unit, f):
    kk = f * (S if f <= 1 else 2)
    img = Image.new("RGBA", (int(ukuran_unit * kk), int(ukuran_unit * kk)), (0, 0, 0, 0))
    return img, Pena(ImageDraw.Draw(img), kk), kk


def _tangan_detail(img, p, kk, c, hr, kl, sisi, r):
    """Tangan lebih detail (khusus Cerita Kartun): telapak, 4 jari dengan panjang berbeda,
    ruas/buku jari, kuku, ibu jari menghadap ke depan, dan garis telapak."""
    jempol = -sisi                       # ibu jari menghadap ke arah badan (depan)
    gel = _gelap(kl, 0.62)
    kuku = _ubah(kl, 1.22)
    py = c + 128                          # pusat telapak
    jari = [(-0.62, 0.78), (-0.2, 1.0), (0.22, 0.95), (0.62, 0.8)]   # (posisi x, panjang relatif) dari sisi jempol
    for i, (dx, pj) in enumerate(jari):
        x = c - jempol * dx * hr          # jari telunjuk paling dekat ibu jari
        lj, pjg = hr * 0.27, hr * 1.25 * pj
        y0, y1 = py + hr * 0.35, py + hr * 0.35 + pjg
        p.kotak(x - lj, y0, x + lj, y1, kl, r=lj * 0.9, tebal=2.2)
        p.garis([(x - lj * 0.55, y0 + pjg * 0.45), (x + lj * 0.55, y0 + pjg * 0.45)], gel, 1.4)    # ruas tengah
        p.garis([(x - lj * 0.45, y0 + pjg * 0.72), (x + lj * 0.45, y0 + pjg * 0.72)], gel, 1.1)    # ruas ujung
        p.elips(x, y1 - lj * 0.68, lj * 0.55, lj * 0.48, kuku, garis=gel, tebal=1)   # kuku
    p.elips(c, py, hr * 0.98, hr * 0.82, kl, tebal=2.5)                                   # telapak (menutup pangkal jari)
    for dx, _ in jari:                                                                     # buku jari
        x = c - jempol * dx * hr
        p.busur(x - hr * 0.16, py + hr * 0.42, x + hr * 0.16, py + hr * 0.66, 200, 340, gel, 1.3)
    p.busur(c - hr * 0.6, py - hr * 0.35, c + hr * 0.6, py + hr * 0.5, 20, 160, gel, 1.3)   # garis telapak
    # ibu jari: dua ruas, condong ke depan, dengan kuku
    jx = c + jempol * hr * 0.92
    p.poli([(jx - jempol * hr * 0.1, py - hr * 0.45), (jx + jempol * hr * 0.32, py - hr * 0.1),
            (jx + jempol * hr * 0.36, py + hr * 0.55), (jx + jempol * hr * 0.12, py + hr * 0.75),
            (jx - jempol * hr * 0.12, py + hr * 0.4)], kl, tebal=2.2)
    p.garis([(jx + jempol * hr * 0.06, py + hr * 0.22), (jx + jempol * hr * 0.32, py + hr * 0.18)], gel, 1.2)
    p.elips(jx + jempol * hr * 0.23, py + hr * 0.56, hr * 0.1, hr * 0.12, kuku, garis=gel, tebal=1)
    _shade(img, kk, "elips", c - hr, py - hr * 0.85, c + hr, py + hr * 1.6, "bola", 0.5)


def _tutup_bahu(c, rad, y0, bawah, lebar_bawah, n=14):
    """Satu bentuk lengan baju dengan pangkal BULAT tepat di titik putar bahu:
    saat lengan berputar, pangkalnya tetap menempel di bahu (tidak ada sudut kotak yang lepas)."""
    titik = [(c + math.cos(math.pi + math.pi * i / n) * rad, y0 + math.sin(math.pi + math.pi * i / n) * rad)
             for i in range(n + 1)]
    return titik + [(c + lebar_bawah, bawah), (c - lebar_bawah, bawah)]


@lru_cache(maxsize=60)
def _lengan_dasar(nama, sisi, tinggi, halus=False):
    """Lengan menggantung ke bawah, titik putar (bahu) di tengah gambar.
    halus=True (khusus Cerita Kartun): pangkal lengan bulat supaya bahu menyatu saat bergerak."""
    k, r, lebar = _info(nama)
    f = tinggi / H
    U = 620                        # kanvas persegi (unit), bahu di (310, 310)
    img, p, kk = _kanvas_bagian(U, f)
    c = U / 2
    baju = r["baju"] if (r["rambut"] != "botak" or r.get("gaun")) else r["kulit"]
    if sisi == 1 and (r.get("sapu") or r.get("tongkat")):   # benda dipegang tangan kanan
        if r.get("sapu"):
            p.garis([(c + 4, c + 70), (c + 10, c + 280)], "#8D6E63", 9)
            p.poli([(c - 18, c + 262), (c + 34, c + 262), (c + 52, c + 300), (c - 34, c + 300)], "#E6B85C")
        else:
            p.garis([(c + 2, c + 110), (c + 8, c + 270)], "#6D4C41", 10)
    if sisi == -1 and r.get("dupa"):   # pedupaan tanah liat dengan bara & asap kemenyan
        p.poli([(c - 30, c + 158), (c + 30, c + 158), (c + 20, c + 190), (c - 20, c + 190)], "#9C5B32", tebal=2.5)
        p.kotak(c - 14, c + 190, c + 14, c + 204, "#7A4326", r=3, tebal=2)
        p.elips(c, c + 157, 30, 7, "#5D3A1A", tebal=2)
        p.elips(c - 8, c + 155, 6, 3, "#FF7043", tebal=0)                     # bara
        p.elips(c + 7, c + 156, 5, 3, "#FFAB40", tebal=0)
        asap = [(c - 22, c + 152), (c - 44, c + 130), (c - 36, c + 104), (c - 58, c + 80), (c - 50, c + 56)]
        for j, (ax_, ay_) in enumerate(asap):   # gumpalan asap tipis yang makin besar & makin samar
            rr = 8 + j * 4
            p.elips(ax_, ay_, rr, rr * 0.8, (236, 236, 242, 190 - j * 30), tebal=0)
    if r.get("akik"):   # cincin batu akik besar di jari
        p.elips(c + sisi * 8, c + 150, 7, 7, "#B71C1C" if sisi == 1 else "#1B5E20", garis="#D4AF37", tebal=2.5)
    if sisi == -1 and r.get("tasbih"):   # tasbih menjuntai dari tangan kiri
        for i in range(17):
            a_ = math.pi * (0.1 + 0.8 * i / 16)
            p.elips(c + math.cos(a_) * 20, c + 150 + math.sin(a_) * 46, 4.2, 4.2, "#6D3B1F", garis="#3E1F0E", tebal=1.2)
        p.elips(c, c + 204, 6, 6, "#C9A227", garis="#8A6D12", tebal=1.2)
        p.poli([(c - 5, c + 208), (c + 5, c + 208), (c + 8, c + 232), (c - 8, c + 232)], "#2F6B4F", tebal=1.2)
    if r.get("telanjang"):    # lengan kurus tanpa baju
        if sisi == 1 and r.get("koin"):   # kantong kain berisi uang curian
            p.elips(c + 4, c + 168, 30, 26, "#8D6E63")
            p.poli([(c - 10, c + 140), (c + 18, c + 140), (c + 12, c + 150), (c - 4, c + 150)], "#6D4C41")
            for dx, dy in ((-22, 196), (-8, 204), (10, 200)):
                p.elips(c + dx, c + dy, 9, 9, "#F4C430", garis="#B8901C", tebal=2)
        if halus:
            p.poli(_tutup_bahu(c, 13, c + 2, c + 124, 12), r["kulit"])
        else:
            p.kotak(c - 13, c - 12, c + 13, c + 124, r["kulit"], r=13)
        _shade(img, kk, "kotak", c - 13, c - 12, c + 13, c + 124, "silinder")
        p.elips(c, c + 134, 19, 21, r["kulit"])
        p.elips(c - 13, c + 126, 7, 11, r["kulit"])
        _shade(img, kk, "elips", c - 19, c + 113, c + 19, c + 155, "bola", 0.8)
        return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)
    if r.get("bulu"):   # lengan raksasa berbulu lebat + kuku panjang
        bw = r["baju"]
        p.kotak(c - 26, c - 14, c + 26, c + 130, bw, r=24)
        for i in range(12):
            yy = c - 6 + i * 11
            for sx in (-1, 1):
                p.poli([(c + sx * 24, yy), (c + sx * 40, yy + 10), (c + sx * 22, yy + 14)], bw, tebal=0)
        for i in range(10):
            p.garis([(c - 14 + (i * 7) % 28, c + i * 12), (c - 12 + (i * 7) % 28, c + 12 + i * 12)], _gelap(bw, 0.55), 2.5)
        p.elips(c, c + 140, 26, 24, r["kulit"])
        for dx in (-16, -5, 6, 17):   # kuku panjang kekuningan
            p.poli([(dx + c - 4, c + 156), (dx + c + 4, c + 156), (dx + c + 1, c + 180)], "#D8C9A0", tebal=1.5)
        return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)
    tb = r.get("lengan_tebal", 1.0)          # lengan lebih tebal untuk tokoh berbadan besar
    lw, hr = 22 * tb, 21 * (1 + (tb - 1) * 0.6)
    # lengan bawah (kulit) lalu lengan baju yang sedikit melebar di ujung
    p.kotak(c - lw * 0.74, c + 50, c + lw * 0.74, c + 124, r["kulit"], r=lw * 0.7)
    _shade(img, kk, "kotak", c - lw * 0.74, c + 50, c + lw * 0.74, c + 124, "silinder")
    if halus:     # pangkal bulat di bahu (warna sama dengan badan baju) + lipatan kain
        p.poli(_tutup_bahu(c, lw * 1.04, c + 2, c + 76, lw * 1.12), _gelap(baju, 0.97))
        for k_, (y_a, y_b) in enumerate(((34, 44), (52, 58))):      # lipatan kain di siku-dalam lengan baju
            p.garis([(c - lw * 0.7, c + y_a), (c - lw * 0.15, c + y_b)], _gelap(baju, 0.72 + k_ * 0.08), 2)
    else:
        p.poli([(c - lw, c - 14), (c + lw, c - 14), (c + lw * 1.12, c + 76), (c - lw * 1.12, c + 76)],
               _gelap(baju, 0.9))
    _shade(img, kk, "kotak", c - lw * 1.12, c - 14, c + lw * 1.12, c + 76, "silinder")
    if r.get("robek"):   # ujung lengan baju compang-camping
        for i in range(4):
            x = c - lw * 1.1 + i * lw * 0.55
            p.poli([(x, c + 74), (x + lw * 0.55, c + 74), (x + lw * 0.27, c + 92 + (i % 2) * 10)],
                   _gelap(baju, 0.9), tebal=2)
        _elips_tembus(img, kk, c - lw * 0.6, c + 10, c + lw * 0.5, c + 34, (60, 45, 25, 80), blur=3 * kk)
    else:
        p.garis([(c - lw * 1.05, c + 70), (c + lw * 1.05, c + 70)], _gelap(baju, 0.65), 3)
    # tangan: telapak + ibu jari
    # tangan kartun: telapak, tiga jari rapat & ibu jari (gaya film animasi)
    kl = r["kulit"]
    if halus:
        _tangan_detail(img, p, kk, c, hr, kl, sisi, r)
        if r.get("jam_tangan") and sisi == 1:
            p.kotak(c - lw - 1, c + 108, c + lw + 1, c + 122, "#151515", r=4, tebal=2)
            p.kotak(c - 7, c + 106, c + 7, c + 124, "#2A2A2A", r=3, garis="#555555", tebal=1.5)
        return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)
    for i, dx in enumerate((-0.55, 0.0, 0.55)):
        p.kotak(c + dx * hr - hr * 0.3, c + 132, c + dx * hr + hr * 0.3, c + 138 + hr * (1.25 - abs(dx) * 0.35),
                kl, r=hr * 0.3, tebal=2.5)
    p.elips(c, c + 132, hr * 0.98, hr * 0.85, kl, tebal=2.5)
    p.kotak(c - hr * 1.15, c + 118, c - hr * 0.55, c + 146, kl, r=hr * 0.3, tebal=2.5)     # ibu jari
    for dx in (-0.27, 0.27):   # garis pemisah jari
        p.garis([(c + dx * hr, c + 140), (c + dx * hr, c + 132 + hr * 1.05)], _gelap(kl, 0.6), 2)
    _shade(img, kk, "elips", c - hr, c + 132 - hr * 0.85, c + hr, c + 138 + hr * 1.25, "bola", 0.6)
    if r.get("helai") and r.get("gaun"):   # kuntilanak / wewe: kuku panjang hitam
        for dx in (-12, -4, 4, 12):
            p.poli([(c + dx - 3, c + 150), (c + dx + 3, c + 150), (c + dx + dx * 0.3, c + 182)], "#1E1A1C", tebal=1)
    if r.get("jam_tangan") and sisi == 1:     # jam tangan hitam di pergelangan
        p.kotak(c - lw - 1, c + 108, c + lw + 1, c + 122, "#151515", r=4, tebal=2)
        p.kotak(c - 7, c + 106, c + 7, c + 124, "#2A2A2A", r=3, garis="#555555", tebal=1.5)
    return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)


@lru_cache(maxsize=40)
def _kaki_dasar(nama, sisi, tinggi):
    """Kaki lurus ke bawah, titik putar (pinggul) di tengah gambar."""
    k, r, lebar = _info(nama)
    f = tinggi / H
    U = 300
    img, p, kk = _kanvas_bagian(U, f)
    c = U / 2
    p.kotak(c - 15, c - 6, c + 15, c + 112, _gelap(r["celana"], 0.8), r=12, tebal=2.5)
    _shade(img, kk, "kotak", c - 15, c - 6, c + 15, c + 112, "silinder")
    if r.get("bulu"):   # kaki besar berbulu
        bw = r["baju"]
        p.kotak(c - 22, c - 6, c + 22, c + 118, bw, r=18)
        for i in range(10):
            for sx in (-1, 1):
                p.poli([(c + sx * 20, c + i * 11), (c + sx * 34, c + 8 + i * 11), (c + sx * 18, c + 12 + i * 11)], bw, tebal=0)
        p.elips(c + sisi * 8, c + 124, 34, 15, r["kulit"], tebal=2.5)
        return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)
    if r.get("telanjang"):   # kaki kurus telanjang
        p.kotak(c - 12, c - 6, c + 12, c + 116, r["kulit"], r=12, tebal=2.5)
        _shade(img, kk, "kotak", c - 12, c - 6, c + 12, c + 116, "silinder")
        p.elips(c + sisi * 8, c + 120, 22, 12, r["kulit"], tebal=2.5)
        return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)
    if r.get("sandal_jepit"):  # kaki telanjang di atas sandal jepit tipis
        p.kotak(c - 18 + sisi * 6, c + 124, c + 22 + sisi * 12, c + 134, r["sepatu"], r=5, tebal=2)
        p.kotak(c - 14 + sisi * 6, c + 106, c + 18 + sisi * 12, c + 126, r["kulit"], r=10, tebal=2.5)
        p.garis([(c - 12 + sisi * 6, c + 126), (c + 2 + sisi * 9, c + 110), (c + 16 + sisi * 12, c + 126)],
                r["sepatu"], 4)
    else:
        p.kotak(c - 16 + sisi * 6, c + 104, c + 20 + sisi * 12, c + 132, r["sepatu"], r=13, tebal=3)
        p.garis([(c - 12 + sisi * 6, c + 126), (c + 16 + sisi * 12, c + 126)], "#F2F2F2", 3)  # sol
    _shade(img, kk, "kotak", c - 16 + sisi * 6, c + 104, c + 20 + sisi * 12, c + 132, "bola", 0.7)
    return _toon(img.resize((max(1, round(U * f)), max(1, round(U * f))), Image.LANCZOS), f)


@lru_cache(maxsize=400)
def _putar(jenis, nama, sisi, tinggi, sudut):
    if jenis == "lengan_halus":
        dasar = _lengan_dasar(nama, sisi, tinggi, True)
    else:
        dasar = (_lengan_dasar if jenis == "lengan" else _kaki_dasar)(nama, sisi, tinggi)
    if sudut == 0:
        return dasar
    return dasar.rotate(sudut, resample=Image.BICUBIC)


def tokoh(nama, ekspresi="normal", buka=0, kedip=0, tinggi=H, pose=None, lirik=0, halus=False):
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
    miring = int(round(max(-9, min(9, pose.get("kepala", 0)))))   # kepala menoleh/miring (derajat)
    angguk = int(round(max(-8, min(8, pose.get("angguk", 0)))))    # kepala mengangguk (unit, + = turun)
    gerak_kepala = ("kepala" in pose or "angguk" in pose) and not (_info(nama)[1].get("pocong") or _info(nama)[1].get("kepala_terbang")
                                               or _info(nama)[1].get("bola_api"))
    if gerak_kepala:
        b, kepala = _lapis_kepala(nama, ekspresi, buka, int(kedip), tinggi, lirik)
        b = b.copy()
        if miring:
            kepala = kepala.rotate(-miring, resample=Image.BICUBIC, center=(200 * f, 392 * f))
        b.alpha_composite(kepala, (0, int(angguk * f)))
    else:
        b = badan(nama, ekspresi, buka, int(kedip), tinggi, lirik)
    img = Image.new("RGBA", (b.width + 2 * pad, b.height + pad), (0, 0, 0, 0))

    def tempel(sp, ux, uy):           # tempel sprite yang titik putarnya di tengah ke titik (unit)
        img.alpha_composite(sp, (int(pad + ux * f - sp.width / 2), int(pad + uy * f - sp.height / 2)))

    q = lambda v: int(round(v / 3.0) * 3)  # bulatkan sudut supaya cache efektif
    if punya_kaki(nama):
        tempel(_putar("kaki", nama, -1, tinggi, q(pose.get("kk", 0))), 200 - 26, 560)
        tempel(_putar("kaki", nama, 1, tinggi, q(pose.get("kr", 0))), 200 + 26, 560)
    if halus and punya_lengan(nama):
        # Cerita Kartun: lengan keluar DARI BAWAH bahu baju (seperti lengan baju asli yang dijahit ke badan),
        # jadi garis bahu depan menyambung dengan baju. Lengan yang diangkat tinggi digambar di depan badan.
        bahu = lebar - 8 if r.get("telanjang") else lebar - 2
        depan = []
        for sisi, sud in ((-1, -q(pose.get("lk", 0))), (1, q(pose.get("lr", 0)))):
            sp = _putar("lengan_halus", nama, sisi, tinggi, sud)
            if abs(sud) > 105:
                depan.append((sp, 200 + sisi * bahu))
            else:
                tempel(sp, 200 + sisi * bahu, 420)
        img.alpha_composite(b, (pad, pad))
        for sp, ux in depan:
            tempel(sp, ux, 420)
        return img, pad + int(200 * f), pad + int(690 * f)
    img.alpha_composite(b, (pad, pad))
    if punya_lengan(nama):
        bahu = lebar - 8 if r.get("telanjang") else lebar + 4
        tempel(_putar("lengan", nama, -1, tinggi, -q(pose.get("lk", 0))), 200 - bahu, 420)
        tempel(_putar("lengan", nama, 1, tinggi, q(pose.get("lr", 0))), 200 + bahu, 420)
    return img, pad + int(200 * f), pad + int(690 * f)


EKSPRESI = ("normal", "senang", "takut", "kaget", "marah", "sedih", "pusing")
