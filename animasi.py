"""Mesin animasi 2D: latar + karakter bergerak + lip-sync + efek + subtitle per kata.
Frame digambar dengan Pillow lalu dialirkan langsung ke ffmpeg."""
import math
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import boneka
import config
import karakter

# Pengaman: kalau config.py di server masih versi lama, isi pengaturan baru dengan nilai bawaan
import os as _os
for _nama, _bawaan in {"NAMA_CHANNEL": "", "MUSIK_OTOMATIS": True, "MESIN_SUARA": "gemini",
                       "GEMINI_TTS_MODEL": "", "CF_ACCOUNT_ID": "", "CF_API_TOKEN": "", "CF_STEPS": 6}.items():
    if not hasattr(config, _nama):
        _isi = _os.getenv(_nama, "").strip()
        if isinstance(_bawaan, bool):
            _isi = (_isi or "1") == "1"
        elif isinstance(_bawaan, int):
            _isi = int(_isi or _bawaan)
        setattr(config, _nama, _isi or _bawaan if not isinstance(_bawaan, bool) else _isi)


LW, LH = 720, 1280          # resolusi kerja (ffmpeg memperbesar ke 1080x1920)
FPS = 24
FONT = f"{config.FONT_DIR}/DejaVuSans-Bold.ttf"
KUNING, MERAH = (255, 214, 64), (255, 77, 77)
POSISI = {"kiri": 0.27, "tengah": 0.5, "kanan": 0.73, "luar-kiri": -0.25, "luar-kanan": 1.25}
AKSI = ("diam", "jalan", "lari", "masuk", "keluar", "jatuh", "lompat", "melayang", "gemetar",
        "lambai", "tunjuk", "kaget", "joget")


def _mulus(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def gerak_tokoh(tk, rupa, aksi, t, p, bicara_ini, g, idx, varian=0, buka=0):
    """Hitung pose & posisi tokoh di waktu t (detik) / p (0..1 progres adegan).
    Hasil dict: pose, x (0..1 lebar layar), dy (piksel relatif tinggi tokoh, negatif = naik),
    putar (derajat), skala, alpha, ekspresi (opsional ganti)."""
    pos = POSISI.get(tk.get("posisi"), 0.5)
    dari = POSISI.get(tk.get("dari"), None)
    ke = POSISI.get(tk.get("ke"), None)
    h = {"pose": {}, "x": pos, "dy": 0.0, "putar": 0.0, "skala": 1.0, "alpha": 1.0, "ekspresi": None,
         "bayangan": True}
    fase = idx * 1.7

    def idle():
        ayun = math.sin(t * 2.2 + fase) * 5
        h["pose"] = {"lk": 9 + ayun, "lr": 9 - ayun,
                     "kk": math.sin(t * 0.9 + fase) * 3, "kr": -math.sin(t * 0.9 + fase) * 3}
        h["x"] += math.sin(t * 1.1 + fase) * 0.006          # bergoyang pelan ke kiri-kanan
        h["dy"] = math.sin(g / 8 + fase) * 0.006            # napas
        if bicara_ini:  # gerak tangan & badan saat bicara, gayanya berganti tiap adegan
            v = (varian + idx) % 4
            w1 = max(0.0, math.sin(t * 3.4 + fase))
            w2 = max(0.0, math.sin(t * 2.6 + fase + 2))
            if v == 0:
                h["pose"].update(lr=20 + 45 * w1, lk=12 + 15 * w2)
            elif v == 1:
                h["pose"].update(lr=35 + 35 * w1, lk=35 + 35 * w2)
            elif v == 2:
                h["pose"].update(lr=80 + 15 * math.sin(t * 4), lk=12 + 20 * w2)  # menunjuk sambil bicara
            else:
                h["pose"].update(lk=25 + 45 * w1, lr=10 + 15 * w2)
            h["dy"] -= 0.010 * buka                          # badan sedikit memantul mengikuti suara
        else:  # pendengar: sesekali mengangguk
            h["dy"] += 0.006 * max(0.0, math.sin(t * 1.7 + fase * 3)) ** 8

    def langkah(kec, ayun_kaki, ayun_tangan, pantul):
        w = t * kec * 2 * math.pi
        sn = math.sin(w)
        h["pose"] = {"kk": ayun_kaki * sn, "kr": -ayun_kaki * sn,
                     "lk": 12 + ayun_tangan * max(0.0, sn), "lr": 12 + ayun_tangan * max(0.0, -sn)}
        h["dy"] = -abs(math.sin(w)) * pantul

    def pindah(a, b, mulai, selesai, gaya_langkah):
        u = (p - mulai) / max(1e-6, selesai - mulai)
        if u < 0:
            h["x"] = a
            idle()
        elif u <= 1:
            h["x"] = a + (b - a) * _mulus(u)
            gaya_langkah()
        else:
            h["x"] = b
            idle()

    jalan = lambda: langkah(1.7, 24, 22, 0.012)
    lari = lambda: langkah(2.8, 38, 55, 0.03)

    if aksi in ("jalan", "lari"):
        if dari is None and ke is None:
            dari = POSISI["luar-kiri"] if pos <= 0.5 else POSISI["luar-kanan"]
            ke = pos
        dari = pos if dari is None else dari
        ke = pos if ke is None else ke
        pindah(dari, ke, 0.0, 0.7 if aksi == "jalan" else 0.45, jalan if aksi == "jalan" else lari)
    elif aksi == "masuk":  # jalan ke pintu lalu masuk (mengecil & menghilang)
        a = pos if dari is None else dari
        b = POSISI["tengah"] if ke is None else ke
        if p < 0.6:
            pindah(a, b, 0.0, 0.6, jalan)
        else:
            u = _mulus((p - 0.6) / 0.3)
            h["x"] = b
            jalan()
            h["skala"] = 1 - 0.3 * u
            h["dy"] -= 0.10 * u
            h["alpha"] = 1 - u
            h["bayangan"] = u < 0.5
    elif aksi == "keluar":  # muncul dari pintu lalu jalan ke depan
        a = POSISI["tengah"] if dari is None else dari
        b = pos if ke is None else ke
        if p < 0.25:
            u = _mulus(p / 0.25)
            h["x"] = a
            jalan()
            h["skala"] = 0.7 + 0.3 * u
            h["dy"] -= 0.10 * (1 - u)
            h["alpha"] = u
        else:
            pindah(a, b, 0.25, 0.8, jalan)
    elif aksi == "jatuh":  # jalan, tersandung, terkapar, bangun
        arah = 1 if (ke or pos) >= 0.5 else -1
        a = pos if dari is None else dari
        b = (a + 0.12 * arah) if ke is None else ke
        if p < 0.3:
            pindah(a, b, 0.0, 0.3, jalan)
        else:
            h["x"] = b
            u = (p - 0.3) / 0.12
            if p < 0.42:  # terjatuh
                h["putar"] = 84 * arah * _mulus(u) ** 1.5
                h["pose"] = {"lk": 120, "lr": 120, "kk": -20 * arah, "kr": -20 * arah}
                h["ekspresi"] = "kaget"
            elif p < 0.82:  # terkapar, sedikit memantul
                v = (p - 0.42) * 10
                h["putar"] = 84 * arah + math.sin(v * 6) * 4 * math.exp(-v * 2)
                h["pose"] = {"lk": 160, "lr": 40, "kk": 10, "kr": -10}
                h["ekspresi"] = "pusing"
            else:  # bangun lagi
                u = _mulus((p - 0.82) / 0.15)
                h["putar"] = 84 * arah * (1 - u)
                h["pose"] = {"lk": 40, "lr": 40}
                h["ekspresi"] = "pusing"
    elif aksi == "lompat":
        idle()
        loncat = abs(math.sin(t * 4.2 + fase))
        h["dy"] = -loncat * 0.13
        h["pose"] = {"lk": 20 + 30 * loncat, "lr": 20 + 30 * loncat, "kk": -10 * loncat, "kr": 10 * loncat}
        if rupa.get("hantu") == "lompat" and ke is not None:
            h["x"] = (pos if dari is None else dari) + (ke - (pos if dari is None else dari)) * _mulus(p / 0.8)
    elif aksi == "melayang":
        h["pose"] = {"lk": 70 + math.sin(t * 2) * 6, "lr": 70 + math.cos(t * 2) * 6}
        h["dy"] = -0.07 - math.sin(g / 12 + fase) * 0.02
        h["alpha"] = 0.9
        h["bayangan"] = False
        if dari is not None or ke is not None:
            a = pos if dari is None else dari
            b = pos if ke is None else ke
            h["x"] = a + (b - a) * _mulus(p / 0.8)
    elif aksi == "gemetar":
        h["pose"] = {"lk": 125 + random.uniform(-6, 6), "lr": 125 + random.uniform(-6, 6),
                     "kk": random.uniform(-4, 4), "kr": random.uniform(-4, 4)}
        h["x"] = pos + random.uniform(-0.004, 0.004)
    elif aksi == "lambai":
        idle()
        h["pose"]["lr"] = 145 + math.sin(t * 9) * 22
    elif aksi == "tunjuk":
        idle()
        h["pose"]["lr" if pos <= 0.5 else "lk"] = 88
    elif aksi == "kaget":
        if t < 0.55:
            u = math.sin(min(1.0, t / 0.55) * math.pi)
            h["dy"] = -0.08 * u
            h["pose"] = {"lk": 155, "lr": 155, "kk": -12, "kr": 12}
        else:
            h["pose"] = {"lk": 120 + random.uniform(-5, 5), "lr": 120 + random.uniform(-5, 5)}
        h["ekspresi"] = "kaget"
    elif aksi == "joget":
        w = t * 2.4 * 2 * math.pi
        h["pose"] = {"lk": 100 + 50 * math.sin(w), "lr": 100 - 50 * math.sin(w),
                     "kk": 14 * math.sin(w), "kr": 14 * math.sin(w)}
        h["dy"] = -abs(math.sin(w)) * 0.03
        h["putar"] = math.sin(w) * 5
    else:
        idle()
    return h


_aura_cache = {}
WARNA_AURA = {"Banaspati": (255, 140, 30), "Mbak Kunti": (170, 255, 210), "Pocong Ucup": (200, 255, 220),
              "Kuyang": (255, 40, 40), "Leak": (255, 60, 40)}


def aura_hantu(nama, tinggi):
    """Cahaya samar di sekeliling hantu (siluet diburamkan & diwarnai)."""
    kunci = (nama, tinggi)
    if kunci not in _aura_cache:
        im, ax, ay = boneka.tokoh(nama, "normal", 0, 0, tinggi, {})
        warna = WARNA_AURA.get(nama, (200, 30, 40))
        a = im.getchannel("A").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(max(4, tinggi // 28)))
        lap = Image.new("RGBA", im.size, warna + (0,))
        lap.putalpha(a.point(lambda v: int(v * 0.75)))
        _aura_cache[kunci] = (lap, ax, ay)
    return _aura_cache[kunci]


_bayang_cache = {}


def bayangan(lebar):
    lebar = max(10, int(lebar))
    if lebar not in _bayang_cache:
        im = Image.new("RGBA", (lebar, max(6, lebar // 5)), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([0, 0, lebar - 1, im.height - 1], fill=(0, 0, 0, 90))
        _bayang_cache[lebar] = im.filter(ImageFilter.GaussianBlur(max(1, lebar // 25)))
    return _bayang_cache[lebar]


def tempel_tokoh(frame, im, ax, ay, x, y, putar=0.0, skala=1.0, alpha=1.0, tint=None):
    """Tempel gambar tokoh supaya telapak kakinya di (x, y) layar. tint = warna cahaya tempat."""
    if tint:
        arr = np.asarray(im).astype(np.float32)
        arr[..., :3] *= np.array(tint, dtype=np.float32)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    if skala != 1.0:
        im = im.resize((max(1, int(im.width * skala)), max(1, int(im.height * skala))), Image.BILINEAR)
        ax, ay = ax * skala, ay * skala
    if abs(putar) > 0.5:
        sisi = int(2 * max(im.width, im.height))
        kanvas = Image.new("RGBA", (sisi, sisi), (0, 0, 0, 0))
        kanvas.paste(im, (int(sisi / 2 - ax), int(sisi / 2 - ay)))
        im = kanvas.rotate(-putar, resample=Image.BICUBIC, center=(sisi / 2, sisi / 2))
        ax = ay = sisi / 2
    if alpha < 0.999:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    frame.paste(im, (int(x - ax), int(y - ay)), im)
# ukuran karakter per jenis shot: (tinggi karakter, posisi kaki, posisi subtitle) relatif tinggi layar
SHOT = {   # proporsi badan realistis (kepala ±1/5 tinggi badan)
    "lebar":  (0.50, 0.86, 0.79),   # seluruh badan, latar terlihat luas
    "sedang": (0.80, 1.04, 0.80),   # dari lutut ke atas
    "dekat":  (1.05, 1.20, 0.80),   # close-up kepala & badan atas
}
URUT_SHOT = ["lebar", "sedang", "dekat", "sedang"]


# ================================================================ LATAR
def latar_cadangan(kode, tema):
    """Latar malam sederhana kalau AI gambar gagal."""
    img = Image.new("RGB", (LW, LH))
    d = ImageDraw.Draw(img)
    atas, bawah = ((12, 18, 38), (30, 40, 70)) if tema != "lucu" else ((70, 120, 170), (150, 190, 220))
    for y in range(LH):
        t = y / LH
        d.line([(0, y), (LW, y)], fill=tuple(int(atas[i] + (bawah[i] - atas[i]) * t) for i in range(3)))
    lantai = (28, 26, 34) if tema != "lucu" else (120, 100, 80)
    d.rectangle([0, int(LH * 0.78), LW, LH], fill=lantai)
    d.line([(0, int(LH * 0.78)), (LW, int(LH * 0.78))], fill=(60, 55, 70), width=4)
    # rumah / pohon siluet
    rnd = random.Random(kode)
    for _ in range(5):
        x = rnd.randint(-50, LW)
        w, h = rnd.randint(120, 220), rnd.randint(200, 420)
        d.rectangle([x, int(LH * 0.78) - h, x + w, int(LH * 0.78)], fill=(20, 22, 35))
        for _ in range(3):
            wx, wy = x + rnd.randint(15, w - 40), int(LH * 0.78) - rnd.randint(60, h - 20)
            d.rectangle([wx, wy, wx + 24, wy + 30], fill=(235, 190, 90) if rnd.random() < .5 else (40, 45, 60))
    return img


def _perpanjang_vertikal(img, tw, th):
    """Gambar persegi dari AI -> 9:16 TANPA memotong kiri-kanan.
    Gambar utuh diletakkan di tengah-bawah, bagian atas & bawah diisi perpanjangan halus."""
    skala = max(tw / img.width, 0.72 * th / img.height)  # potong sisi sedikit saja
    img = img.resize((round(img.width * skala), round(img.height * skala)), Image.LANCZOS)
    x = (img.width - tw) // 2
    img = img.crop((x, 0, x + tw, img.height))
    if img.height >= th:  # sudah cukup tinggi
        y = (img.height - th) // 2
        return img.crop((0, y, tw, y + th))
    y0 = int(th * 0.90) - img.height          # posisi atas gambar (lantai di ~90%)
    y0 = max(0, min(y0, th - img.height))
    kanvas = Image.new("RGB", (tw, th))
    strip = max(8, img.height // 10)
    atas = img.crop((0, 0, tw, strip)).resize((tw, max(1, y0 + strip)), Image.BILINEAR)
    atas = Image.blend(atas.filter(ImageFilter.GaussianBlur(22)), Image.new("RGB", atas.size, (8, 10, 20)), 0.35)
    kanvas.paste(atas, (0, 0))
    sisa = th - (y0 + img.height)
    if sisa > 0:
        bawah = img.crop((0, img.height - strip, tw, img.height)).resize((tw, sisa + strip), Image.BILINEAR)
        kanvas.paste(bawah.filter(ImageFilter.GaussianBlur(18)), (0, th - sisa - strip))
    # tempel gambar asli dengan tepi atas/bawah yang menyatu halus
    topeng = Image.new("L", img.size, 255)
    d = ImageDraw.Draw(topeng)
    halus = min(90, img.height // 6)
    for i in range(halus):
        v = int(255 * i / halus)
        if y0 > 0:
            d.line([(0, i), (tw, i)], fill=v)
        if sisa > 0:
            d.line([(0, img.height - 1 - i), (tw, img.height - 1 - i)], fill=v)
    kanvas.paste(img, (0, y0), topeng)
    return kanvas


def siapkan_latar(gambar, tema):
    """Gambar latar -> versi lebar (geser pelan) & versi dekat (zoom + blur). Tambah vignette & warna."""
    tw, th = int(LW * 1.08), int(LH * 1.08)   # sedikit lebih besar untuk ruang geser kamera
    lebar = _perpanjang_vertikal(gambar.convert("RGB"), tw, th)

    # bloom: bagian terang (lampu, bulan, jendela) berpendar lembut seperti film animasi
    abu = np.asarray(lebar.convert("L")).astype(np.float32)
    topeng_terang = Image.fromarray(np.clip((abu - 185) * 4, 0, 255).astype(np.uint8))
    pendar = Image.composite(lebar, Image.new("RGB", lebar.size), topeng_terang).filter(ImageFilter.GaussianBlur(28))
    lebar = Image.fromarray(np.clip(np.asarray(lebar).astype(np.float32)
                                    + np.asarray(pendar).astype(np.float32) * 0.55, 0, 255).astype(np.uint8))
    if tema == "horor":  # sedikit lebih suram, warna asli tetap terlihat
        lebar = Image.blend(lebar, Image.new("RGB", lebar.size, (15, 20, 40)), 0.10)
    lebar = _vignette(lebar)

    def zoom(z, blur, ty):
        im = lebar.resize((int(tw * z), int(th * z)), Image.BILINEAR)
        cx, cy = (im.width - tw) // 2, int((im.height - th) * ty)
        im = im.crop((cx, cy, cx + tw, cy + th))
        return (im.filter(ImageFilter.GaussianBlur(blur)) if blur else im).convert("RGBA")

    # warna suasana: rata-rata warna latar -> karakter ikut "kena" cahaya tempat itu
    rata = np.asarray(lebar.resize((32, 32))).reshape(-1, 3).mean(axis=0)
    terang = max(1.0, rata.max())
    tint = tuple(float(np.clip(0.80 + 0.28 * (c / terang), 0.72, 1.06)) for c in rata)
    gelap = float(np.clip(0.62 + rata.mean() / 255 * 0.7, 0.78, 1.0))   # latar gelap -> karakter agak redup
    return {"lebar": lebar.convert("RGBA"), "sedang": zoom(1.15, 0.8, 0.6), "dekat": zoom(1.28, 2.2, 0.55),
            "tint": tuple(t * gelap for t in tint)}


def lapisan_depan(seed, tema, luar=True):
    """Semak/rumput/dahan di depan kamera (buram) yang bergerak lebih cepat -> efek kedalaman 2.5D."""
    r = random.Random(seed)
    W2 = int(LW * 1.6)
    im = Image.new("RGBA", (W2, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    warna = (14, 22, 18, 255) if tema != "lucu" else (34, 70, 40, 255)
    if luar:
        for _ in range(r.randint(3, 5)):          # gumpalan semak di bawah
            cx = r.uniform(0, W2)
            w = r.uniform(140, 260)
            for _ in range(7):
                ex, ey = cx + r.uniform(-w / 2, w / 2), LH - r.uniform(10, 110)
                rr = r.uniform(45, 95)
                d.ellipse([ex - rr, ey - rr, ex + rr, ey + rr], fill=warna)
        for _ in range(60):                       # helai rumput
            x = r.uniform(0, W2)
            tinggi = r.uniform(60, 170)
            miring = r.uniform(-30, 30)
            d.polygon([(x - 5, LH), (x + 5, LH), (x + miring, LH - tinggi)], fill=warna)
        if r.random() < 0.6:                      # dahan menggantung di pojok atas
            x0 = r.choice((-40, W2 - 260))
            for i in range(9):
                ex, ey = x0 + i * 32 + r.uniform(-10, 10), r.uniform(-30, 90) + i * 6
                rr = r.uniform(35, 60)
                d.ellipse([ex - rr, ey - rr * 0.7, ex + rr, ey + rr * 0.7], fill=warna)
    else:  # dalam ruangan: tepi perabot buram di bawah
        d.rounded_rectangle([r.uniform(-100, 50), LH - 120, r.uniform(250, 420), LH + 40], 40,
                            fill=(20, 16, 14, 255))
    return im.filter(ImageFilter.GaussianBlur(9))


def _vignette(img):
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    gelap = np.clip((d - 0.55) * 0.9, 0, 0.75)
    arr = np.asarray(img).astype(np.float32) * (1 - gelap[..., None])
    return Image.fromarray(arr.astype(np.uint8))


# ================================================================ EFEK
class Hujan:
    def __init__(self, n=140, seed=1):
        r = random.Random(seed)
        self.tetes = [[r.uniform(0, LW), r.uniform(0, LH), r.uniform(28, 46), r.uniform(18, 30)]
                      for _ in range(n)]

    def gambar(self, frame):
        lapis = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
        d = ImageDraw.Draw(lapis)
        for t in self.tetes:
            x, y, kec, pjg = t
            d.line([(x, y), (x - 4, y + pjg)], fill=(190, 200, 230, 110), width=2)
            t[1] += kec
            t[0] -= 1.5
            if t[1] > LH:
                t[1] = -pjg
                t[0] = random.uniform(0, LW + 40)
        frame.alpha_composite(lapis)


def kabut_lapis():
    rnd = np.random.default_rng(3)
    kecil = rnd.random((20, 8)).astype(np.float32)
    img = Image.fromarray((kecil * 255).astype(np.uint8)).resize((LW * 2, LH), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(40))
    a = np.asarray(img).astype(np.float32) / 255
    tinggi = np.linspace(0.2, 1.0, LH)[:, None]  # lebih tebal di bawah
    alpha = (a * 120 * tinggi).astype(np.uint8)
    rgba = np.dstack([np.full_like(alpha, 200), np.full_like(alpha, 205), np.full_like(alpha, 220), alpha])
    return Image.fromarray(rgba, "RGBA")


# ================================================================ LANGIT HIDUP
WARNA_AWAN = {
    "malam": ((70, 80, 110), 150), "senja": ((255, 170, 150), 170), "siang": ((255, 255, 255), 200),
    "mendung": ((120, 125, 135), 200), "subuh": ((190, 200, 225), 160),
}
_awan_cache = {}


def gambar_awan(seed, langit, lebar):
    kunci = (seed, langit, lebar)
    if kunci not in _awan_cache:
        r = random.Random(seed)
        W_, H_ = int(lebar * 1.2), int(lebar * 0.62)
        im = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        warna, a = WARNA_AWAN.get(langit, WARNA_AWAN["malam"])
        gelap = tuple(int(c * 0.82) for c in warna)
        dasar_y = H_ * 0.62
        # lapisan bawah (lebih gelap) lalu gumpalan atas (lebih terang)
        for lapis, w_ in ((gelap, 0), (warna, -H_ * 0.06)):
            for _ in range(r.randint(4, 6)):
                w = r.uniform(0.22, 0.38) * lebar
                h = w * r.uniform(0.6, 0.85)
                cx = W_ * r.uniform(0.25, 0.75)
                cy = dasar_y - h * r.uniform(0.2, 0.5) + w_
                d.ellipse([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=lapis + (a,))
            d.rounded_rectangle([W_ * 0.18, dasar_y - H_ * 0.12 + w_, W_ * 0.82, dasar_y + w_ * 0.2],
                                radius=int(H_ * 0.1), fill=lapis + (a,))
        _awan_cache[kunci] = im.filter(ImageFilter.GaussianBlur(lebar / 45))
    return _awan_cache[kunci]


class Langit:
    """Awan bergerak, bintang berkelip, bulan, burung, dan petir untuk tempat luar ruangan."""

    def __init__(self, langit, seed):
        self.langit = langit if langit in WARNA_AWAN else "malam"
        r = random.Random(seed)
        self.awan = []
        for i in range(r.randint(4, 6)):
            lebar = int(LW * r.uniform(0.35, 0.75))
            self.awan.append({"im": gambar_awan(seed * 10 + i, self.langit, lebar),
                              "x": r.uniform(-0.3, 1.0) * LW, "y": LH * r.uniform(-0.02, 0.20),
                              "v": r.uniform(4, 16) * (1 + lebar / LW)})
        self.bintang = [(r.uniform(0, LW), r.uniform(0, LH * 0.25), r.uniform(0, 6.28), r.choice((1, 2)))
                        for _ in range(45)] if self.langit in ("malam", "subuh") else []
        self.bulan = (r.uniform(0.18, 0.82) * LW, LH * r.uniform(0.07, 0.14)) if self.langit == "malam" else None
        self.burung = [(r.uniform(0, 1), LH * r.uniform(0.08, 0.22), r.uniform(25, 45))
                       for _ in range(r.randint(2, 4))] if self.langit in ("siang", "senja") else []
        self._bulan_img = None

    def gambar(self, frame, t):
        d = ImageDraw.Draw(frame)
        for x, y, fase, uk in self.bintang:
            nyala = 0.5 + 0.5 * math.sin(t * 3 + fase)
            if nyala > 0.25:
                c = int(150 + 105 * nyala)
                d.ellipse([x - uk, y - uk, x + uk, y + uk], fill=(c, c, 255, int(255 * nyala)))
        if self.bulan:
            if self._bulan_img is None:
                im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
                ImageDraw.Draw(im).ellipse([40, 40, 200, 200], fill=(255, 245, 200, 90))
                im = im.filter(ImageFilter.GaussianBlur(28))
                ImageDraw.Draw(im).ellipse([82, 82, 158, 158], fill=(250, 245, 220, 255))
                ImageDraw.Draw(im).ellipse([96, 92, 112, 108], fill=(225, 220, 195, 255))
                ImageDraw.Draw(im).ellipse([124, 118, 138, 132], fill=(225, 220, 195, 255))
                self._bulan_img = im
            bx, by = self.bulan
            frame.alpha_composite(self._bulan_img, (int(bx - 120), int(by - 120)))
        for b in self.burung:
            x0, y, v = b
            x = (x0 * (LW + 200) + t * v) % (LW + 200) - 100
            kepak = math.sin(t * 10 + x0 * 9) * 6
            d.line([(x - 12, y - kepak), (x, y), (x + 12, y - kepak)], fill=(30, 30, 40, 220), width=3)
        for a in self.awan:
            x = (a["x"] + t * a["v"]) % (LW + a["im"].width) - a["im"].width
            frame.alpha_composite(a["im"], (int(x), int(a["y"])))


def gambar_petir(seed):
    """Petir bercabang (RGBA seukuran layar)."""
    r = random.Random(seed)
    im = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def cabang(x, y, panjang, tebal, kedalaman):
        titik = [(x, y)]
        for _ in range(int(panjang / 28)):
            x += r.uniform(-26, 26)
            y += r.uniform(18, 34)
            titik.append((x, y))
            if kedalaman < 2 and r.random() < 0.18:
                cabang(x, y, panjang * 0.45, max(1, tebal - 2), kedalaman + 1)
        d.line(titik, fill=(200, 210, 255, 255), width=tebal + 8)
        d.line(titik, fill=(255, 255, 255, 255), width=tebal)

    cabang(r.uniform(0.2, 0.8) * LW, -10, LH * r.uniform(0.35, 0.5), 5, 0)
    glow = im.filter(ImageFilter.GaussianBlur(14))
    return Image.alpha_composite(glow, im)


# ================================================================ SUBTITLE & KARTU
_font_cache = {}


def font(ukuran):
    if ukuran not in _font_cache:
        _font_cache[ukuran] = ImageFont.truetype(FONT, ukuran)
    return _font_cache[ukuran]


def gambar_teks(kata_warna, ukuran=52, aktif=-1):
    """kata_warna: [(kata, warna)] -> gambar RGBA. aktif = indeks kata yang sedang diucapkan
    (diberi kotak sorot seperti subtitle karaoke)."""
    f = font(ukuran)
    baris, skr, lebar_skr = [], [], 0
    spasi = f.getlength(" ")
    for j, (kata, warna) in enumerate(kata_warna):
        w = f.getlength(kata)
        if skr and lebar_skr + spasi + w > LW * 0.82:
            baris.append(skr)
            skr, lebar_skr = [], 0
        skr.append((kata, warna, w, j))
        lebar_skr += (spasi if lebar_skr else 0) + w
    if skr:
        baris.append(skr)
    tinggi_baris = int(ukuran * 1.25)
    img = Image.new("RGBA", (LW, tinggi_baris * len(baris) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, b in enumerate(baris):
        total = sum(w for _, _, w, _ in b) + spasi * (len(b) - 1)
        x = (LW - total) / 2
        for kata, warna, w, j in b:
            y = 8 + i * tinggi_baris
            if j == aktif:  # kotak sorot kata yang sedang diucapkan
                sorot = (255, 196, 0) if warna != KUNING else (255, 90, 90)
                d.rounded_rectangle([x - 10, y + 2, x + w + 10, y + ukuran * 1.12], radius=14,
                                    fill=sorot + (255,), outline=(20, 20, 24), width=4)
                d.text((x, y), kata, font=f, fill=(25, 22, 20), stroke_width=1, stroke_fill=(25, 22, 20))
            else:
                d.text((x, y), kata, font=f, fill=warna, stroke_width=5, stroke_fill=(10, 10, 14))
            x += w + spasi
    return img


def gambar_kartu(teks):
    f, fk = font(34), font(24)
    baris = []
    for bagian in str(teks).replace("\\n", "\n").split("\n"):
        kata, skr = bagian.split(), ""
        for k in kata:
            uji = (skr + " " + k).strip()
            if f.getlength(uji) > 330 and skr:
                baris.append(skr)
                skr = k
            else:
                skr = uji
        baris.append(skr)
    baris = baris[:5]
    h = 40 + len(baris) * 46
    img = Image.new("RGBA", (400, h + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([6, 8, 396, h + 8], 22, fill=(0, 0, 0, 90))
    d.rounded_rectangle([0, 0, 390, h], 22, fill=(24, 26, 34, 235), outline=(90, 95, 110), width=2)
    for i, b in enumerate(baris):
        d.text((24, 22 + i * 46), b, font=f, fill=(255, 255, 255) if i else KUNING)
    return img


# ================================================================ SUARA -> GERAK MULUT
def level_mulut(path_audio, n_frame):
    """Volume suara per frame -> 0 (tutup), 1 (setengah), 2 (buka)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path_audio), "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if len(a) == 0:
        return [0] * n_frame
    per = 16000 / FPS
    rms = np.array([np.sqrt(np.mean(a[int(i * per):int((i + 1) * per)] ** 2) + 1e-6)
                    if int(i * per) < len(a) else 0 for i in range(n_frame)])
    ref = np.percentile(rms[rms > 0], 90) if np.any(rms > 0) else 1
    lv = []
    for i, v in enumerate(rms):
        r = v / (ref + 1e-6)
        lv.append(3 if r > 0.85 else 2 if r > 0.5 else 1 if r > 0.18 else 0)
    return lv


# ================================================================ RENDER ADEGAN
_kartu_besar = {}


def gambar_kartu_besar(teks, warna):
    kunci = (teks, warna)
    if kunci not in _kartu_besar:
        f = font(44)
        baris = []
        for bagian in teks.split("\n"):
            skr = ""
            for k in bagian.split():
                uji = (skr + " " + k).strip()
                if f.getlength(uji) > LW * 0.78 and skr:
                    baris.append(skr)
                    skr = k
                else:
                    skr = uji
            baris.append(skr)
        baris = baris[:3]
        lebar = int(max(f.getlength(b) for b in baris) + 70)
        tinggi = 40 + 62 * len(baris)
        im = Image.new("RGBA", (lebar + 10, tinggi + 10), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([8, 10, lebar + 8, tinggi + 8], 28, fill=(0, 0, 0, 110))
        d.rounded_rectangle([0, 0, lebar, tinggi], 28, fill=(20, 22, 30, 235), outline=warna, width=4)
        for i, b in enumerate(baris):
            w = f.getlength(b)
            d.text(((lebar - w) / 2, 22 + i * 62), b, font=f, fill=warna, stroke_width=2, stroke_fill=(0, 0, 0))
        _kartu_besar[kunci] = im
    return _kartu_besar[kunci]


class Perender:
    def __init__(self, tema):
        self.tema = tema
        self.hujan = Hujan()
        self.kabut = None
        self.f_global = 0

    def _tempel_kartu_besar(self, frame, teks, t, lama, y, warna):
        im = gambar_kartu_besar(teks, warna)
        if t < 0.25:  # pop masuk
            z = 0.6 + 0.4 * _mulus(t / 0.25) + 0.08 * math.sin(t / 0.25 * math.pi)
        elif t > lama - 0.25:  # mengecil keluar
            z = max(0.05, (lama - t) / 0.25)
        else:
            z = 1.0
        if z != 1.0:
            im = im.resize((max(1, int(im.width * z)), max(1, int(im.height * z))), Image.BILINEAR)
        frame.paste(im, (int((LW - im.width) / 2), int(y - im.height / 2 + 60)), im)

    def adegan(self, a, latar, n_frame, mulut, kata_waktu, tulis, no=0, judul=None, outro=False,
               fade_in=False, fade_out=False):
        """a: dict adegan; latar: dict lebar/sedang/dekat; kata_waktu: [(kata, warna, mulai, selesai)]."""
        shot = a.get("shot")
        shot = {"close": "dekat", "medium": "sedang", "wide": "lebar"}.get(shot, shot)
        if shot not in SHOT:
            shot = URUT_SHOT[no % len(URUT_SHOT)]
        dekat = shot == "dekat"
        bg = latar[shot]
        t_skala, t_kaki, t_sub = SHOT[shot]
        efek = set(a.get("efek") or [])
        tokoh = [t for t in (a.get("tokoh") or [])
                 if karakter.cari(t.get("nama")) and not karakter.cari(t.get("nama")).get("narator")][:3]
        bicara = karakter.cari(a.get("bicara"))
        if shot == "sedang" and len(tokoh) > 2:
            tokoh = tokoh[:2]
        if dekat and tokoh:  # close-up: fokus ke yang bicara (atau tokoh pertama)
            utama = next((t for t in tokoh if bicara and karakter.cari(t["nama"]) is bicara), tokoh[0])
            tokoh = [dict(utama, posisi="tengah")]

        kartu = gambar_kartu(a["kartu"]) if a.get("kartu") else None
        if "kabut" in efek and self.kabut is None:
            self.kabut = kabut_lapis()

        # potongan subtitle (maks 3 kata)
        potong, sub_img = [], {}
        for i in range(0, len(kata_waktu), 3):
            grup = kata_waktu[i:i + 3]
            potong.append((grup[0][2], grup[-1][3], [(k, w) for k, w, _, _ in grup], [m for _, _, m, _ in grup]))

        arah = random.choice((-1, 1))
        gerak = random.choice(("masuk", "masuk", "keluar", "diam")) if not dekat else "masuk"
        if "goyang" in efek or "kilat" in efek:
            gerak = "masuk"
        if any(tk.get("aksi") == "kaget" or tk.get("ekspresi") == "kaget" for tk in tokoh):
            gerak = "hentak"   # kamera menghentak maju saat momen kaget
        petir = "kilat" in efek or "petir" in efek
        kilat_frame = {int(0.5 * FPS), int(0.5 * FPS) + 4} if petir else set()  # sama dgn suara petir
        meta = latar.get("meta", {})
        langit = None
        if meta.get("luar") and not dekat:
            jenis = meta.get("langit") or ("malam" if self.tema != "lucu" else "siang")
            if petir or "hujan" in efek:
                jenis = "mendung" if jenis != "malam" else "malam"
            langit = Langit(jenis, hash((a.get("latar"), no)) & 0xFFFF)
            if meta.get("ai"):
                langit.bulan = None   # cegah 2 bulan dalam satu adegan
        petir_img = gambar_petir(no * 31 + 7) if petir else None
        ada_hantu = self.tema != "lucu" and any(
            (karakter.cari(o.get("nama")) or {}).get("rupa", {}).get("hantu") for o in tokoh)
        if ada_hantu and not hasattr(self, "_gelap_hantu"):
            yy, xx = np.mgrid[0:LH, 0:LW]
            d = np.sqrt(((xx - LW / 2) / (LW / 2)) ** 2 + ((yy - LH * 0.55) / (LH / 2)) ** 2)
            al = (np.clip((d - 0.35) * 1.1, 0, 0.85) * 255).astype(np.uint8)
            self._gelap_hantu = Image.fromarray(np.dstack([np.zeros_like(al)] * 3 + [al]), "RGBA")
        tint = latar.get("tint")
        depan = None
        if shot != "dekat" and random.Random(no).random() < 0.75:
            depan = lapisan_depan(hash(a.get("latar")) & 0xFFFF, self.tema, bool(meta.get("luar", True)))
        geser_depan = random.Random(no + 5).uniform(0, depan.width - LW) if depan else 0
        mx, my = bg.width - LW, bg.height - LH

        MAJU = 0.08   # teks & sorot karaoke tampil 80 ms lebih awal supaya terasa tepat dengan suara
        for f in range(n_frame):
            t = f / FPS
            t_teks = t + MAJU
            g = self.f_global
            p = f / max(1, n_frame - 1)
            # --- kamera pelan geser + zoom halus lewat crop
            ox = int(mx / 2 + arah * (p - 0.5) * mx * 0.8 + math.sin(g / 21) * 4 + math.sin(g / 7.3) * 1.5)
            oy = int(my * (0.6 - 0.2 * p) + math.sin(g / 17 + 1) * 3)
            ox = max(0, min(mx, ox))
            oy = max(0, min(my, oy))
            if "goyang" in efek:
                ox += random.randint(-10, 10)
                oy += random.randint(-8, 8)
            frame = bg.crop((ox, oy, ox + LW, oy + LH))
            if langit:
                langit.gambar(frame, t + no * 3)
            if petir_img is not None and (f in kilat_frame or f - 1 in kilat_frame or f - 5 in kilat_frame):
                frame.alpha_composite(petir_img)

            # --- karakter
            posisi_bicara = next((POSISI.get(o.get("posisi"), 0.5) for o in tokoh
                                  if bicara and karakter.cari(o.get("nama")) is bicara), None)
            for t_i, tk in enumerate(tokoh):
                k = karakter.cari(tk["nama"])
                rupa = k["rupa"]
                aksi = tk.get("aksi") if tk.get("aksi") in AKSI else (
                    "melayang" if rupa.get("hantu") == "melayang" else "diam")
                if rupa.get("hantu") == "lompat" and aksi in ("jalan", "lari"):
                    aksi = "lompat"
                if rupa.get("hantu") == "melayang" and aksi in ("jalan", "lari"):
                    aksi = "melayang"
                if dekat and aksi in ("jalan", "lari", "masuk", "keluar", "jatuh"):
                    aksi = "kaget" if aksi == "jatuh" else "diam"
                ek = tk.get("ekspresi") if tk.get("ekspresi") in boneka.EKSPRESI else "normal"
                bicara_ini = bicara is k
                buka = mulut[f] if bicara_ini and f < len(mulut) else 0
                fk = (g + t_i * 37) % 86
                kedip = (1, 2, 2, 1)[fk] if fk < 4 else 0
                gk = gerak_tokoh(tk, rupa, aksi, t, p, bicara_ini, g, t_i, varian=no, buka=buka)
                if rupa.get("tangan_lurus") and aksi not in ("jatuh",):  # vampir China: tangan lurus
                    gk["pose"]["lk"] = 88 + math.sin(t * 3) * 3
                    gk["pose"]["lr"] = 88 - math.sin(t * 3) * 3
                if gk["alpha"] <= 0.01:
                    continue
                kecil = 0.68 if rupa.get("kecil") and not dekat else 1.0   # anak-anak / tuyul
                if rupa.get("besar") and not dekat:
                    kecil = 1.15
                if shot == "sedang" and len(tokoh) >= 2:
                    kecil *= 0.78          # 2 tokoh berdampingan: sedikit mundur supaya tidak bertumpuk
                tinggi = int(LH * t_skala * kecil)
                x = LW * gk["x"]
                if shot == "sedang" and len(tokoh) == 2 and aksi in ("diam", "lambai", "tunjuk", "kaget",
                                                                       "gemetar", "joget"):
                    x = LW * (0.28 if t_i == 0 else 0.72)
                if aksi not in ("masuk", "keluar", "jalan", "lari", "jatuh") and (shot == "lebar" or len(tokoh) == 1):
                    batas = min(0.40, 0.165 * tinggi / LW + 0.03)   # setengah lebar badan + sedikit jarak
                    x = min(LW * (1 - batas), max(LW * batas, x))
                y = LH * t_kaki + gk["dy"] * tinggi
                if gk["bayangan"] and not dekat:
                    bw = tinggi * 0.42 * gk["skala"]
                    bs = bayangan(bw)
                    frame.paste(bs, (int(x - bs.width / 2), int(LH * t_kaki - bs.height / 2)), bs)
                # mata melirik: pendengar melihat ke yang bicara, yang bicara melihat lawan bicaranya
                lirik = 0
                if len(tokoh) > 1 and not dekat:
                    if bicara_ini:
                        lain = [POSISI.get(o.get("posisi"), 0.5) for o in tokoh if o is not tk]
                        lirik = (1 if lain[0] > gk["x"] else -1) if lain else 0
                    elif posisi_bicara is not None:
                        lirik = 1 if posisi_bicara > gk["x"] + 0.02 else -1 if posisi_bicara < gk["x"] - 0.02 else 0
                im, ax, ay = boneka.tokoh(k["nama"], gk["ekspresi"] or ek, buka, kedip, tinggi, gk["pose"], lirik)
                seram = bool(rupa.get("hantu")) or str(rupa.get("wajah", {}).get("mata", "")).startswith("seram")
                alpha_t, tint_t = gk["alpha"], tint
                if seram and self.tema != "lucu":
                    # aura berdenyut + kadang "glitch" (bergeser & tembus pandang) seperti gangguan sinyal
                    denyut = 0.65 + 0.35 * math.sin(t * 5 + t_i)
                    au, aax, aay = aura_hantu(k["nama"], tinggi)
                    tempel_tokoh(frame, au, aax, aay, x, y, gk["putar"], gk["skala"], alpha_t * denyut)
                    if random.random() < 0.05:
                        x += random.choice((-1, 1)) * random.uniform(8, 18)
                        alpha_t *= 0.55
                    tint_t = None  # hantu tidak ikut redup, justru terlihat pucat menyala
                tempel_tokoh(frame, im, ax, ay, x, y, gk["putar"], gk["skala"], alpha_t, tint_t)

            # --- suasana mencekam saat hantu muncul: pinggir layar gelap + kedip lampu sesekali
            if ada_hantu:
                frame.alpha_composite(self._gelap_hantu)
                if random.random() < 0.03:
                    frame.alpha_composite(Image.new("RGBA", (LW, LH), (0, 0, 0, 120)))

            # --- lapisan depan (bergerak 1.7x lebih cepat dari latar = kedalaman)
            if depan is not None:
                gx = int(geser_depan + (ox - mx / 2) * 1.7 + g * 0.6) % max(1, depan.width - LW)
                frame.alpha_composite(depan.crop((gx, 0, gx + LW, LH)))

            # --- efek
            if "hujan" in efek:
                self.hujan.gambar(frame)
            if "kabut" in efek:
                geser = int((g * 1.5) % LW)
                frame.alpha_composite(self.kabut.crop((geser, 0, geser + LW, LH)))
            if "gelap" in efek or ("kedip" in efek and random.random() < 0.08):
                frame.alpha_composite(Image.new("RGBA", (LW, LH), (0, 0, 0, 140)))
            if f in kilat_frame or (f - 1) in kilat_frame:
                frame.alpha_composite(Image.new("RGBA", (LW, LH), (235, 240, 255, 170)))

            if kartu:
                frame.paste(kartu, ((LW - kartu.width) // 2, int(LH * 0.13)), kartu)

            # --- zoom kamera halus (seperti kamera mendekat / menjauh)
            if gerak != "diam":
                if gerak == "hentak":
                    z = 1 + 0.13 * _mulus(min(1.0, t / 0.18)) - 0.03 * _mulus(max(0.0, (t - 0.18) / 0.6))
                else:
                    z = 1 + 0.07 * (p if gerak == "masuk" else 1 - p)
                cw, ch = int(LW / z), int(LH / z)
                cx, cy = (LW - cw) // 2, int((LH - ch) * 0.45)
                frame = frame.crop((cx, cy, cx + cw, cy + ch)).resize((LW, LH), Image.BILINEAR)

            # --- subtitle
            for i, (m, s, isi, mulai_kata) in enumerate([] if a.get("teaser") else potong):
                berikut = potong[i + 1][0] if i + 1 < len(potong) else 1e9
                if (m <= t_teks or i == 0) and t_teks < berikut:
                    aktif = max([j for j, mk in enumerate(mulai_kata) if mk <= t_teks] or [0])
                    if t_teks > s + 0.15:
                        aktif = -1   # kalimat sudah selesai diucapkan
                    if (i, aktif) not in sub_img:
                        sub_img[(i, aktif)] = gambar_teks(isi, aktif=aktif)
                    si = sub_img[(i, aktif)]
                    umur = t_teks - m
                    if 0 <= umur < 0.12:  # muncul dengan efek "pop"
                        z = 1.18 - 0.18 * (umur / 0.12)
                        sz = si.resize((int(si.width * z), int(si.height * z)), Image.BILINEAR)
                        frame.paste(sz, (int((LW - sz.width) / 2), int(LH * t_sub - (sz.height - si.height) / 2)), sz)
                    else:
                        frame.paste(si, (0, int(LH * t_sub)), si)
                    break

            # --- cuplikan pembuka (hook)
            if a.get("teaser"):
                denyut = 1 + 0.05 * math.sin(t * 9)
                kh = gambar_kartu_besar(a.get("teks_hook", "Tunggu sampai akhir..."), KUNING)
                kh = kh.resize((int(kh.width * denyut), int(kh.height * denyut)), Image.BILINEAR)
                frame.paste(kh, (int((LW - kh.width) / 2), int(LH * 0.16)), kh)
                if f >= n_frame - 7:  # efek putar balik (garis-garis seperti video di-rewind)
                    lap = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
                    dl = ImageDraw.Draw(lap)
                    for _ in range(14):
                        yy = random.randint(0, LH)
                        dl.rectangle([0, yy, LW, yy + random.randint(2, 10)], fill=(255, 255, 255, 90))
                    frame.alpha_composite(lap)
                    frame = frame.transform(frame.size, Image.AFFINE, (1, 0, random.randint(-25, 25), 0, 1, 0))

            # --- judul pembuka & ajakan follow
            if judul and t < 2.6:
                self._tempel_kartu_besar(frame, judul, t, 2.6, int(LH * 0.16), KUNING)
            if outro and t > (n_frame / FPS) - 2.8:
                self._tempel_kartu_besar(frame, "FOLLOW buat cerita\nseru lainnya!", t - (n_frame / FPS - 2.8),
                                         2.8, int(LH * 0.16), (255, 255, 255))

            # --- watermark nama channel
            if config.NAMA_CHANNEL:
                if not hasattr(self, "_wm"):
                    f_wm = font(26)
                    w_wm = int(f_wm.getlength(config.NAMA_CHANNEL)) + 20
                    self._wm = Image.new("RGBA", (w_wm, 40), (0, 0, 0, 0))
                    ImageDraw.Draw(self._wm).text((10, 4), config.NAMA_CHANNEL, font=f_wm,
                                                  fill=(255, 255, 255, 150), stroke_width=2,
                                                  stroke_fill=(0, 0, 0, 120))
                frame.alpha_composite(self._wm, (18, int(LH * 0.065)))

            # --- transisi antar tempat (fade hitam)
            gelap = 0.0
            if fade_in and f < 8:
                gelap = 1 - f / 8
            if fade_out and f >= n_frame - 6:
                gelap = max(gelap, (f - (n_frame - 6) + 1) / 6)
            if gelap > 0:
                frame.alpha_composite(Image.new("RGBA", (LW, LH), (0, 0, 0, int(255 * min(1, gelap)))))

            tulis(frame.convert("RGB").tobytes())
            self.f_global += 1


def mulai_ffmpeg(audio, musik, out):
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{LW}x{LH}", "-r", str(FPS), "-i", "-",
           "-i", str(audio)]
    if musik:
        # musik otomatis mengecil saat ada suara (ducking), lalu naik lagi saat hening
        cmd += ["-stream_loop", "-1", "-i", str(musik), "-filter_complex",
                "[0:v]scale=1080:1920:flags=lanczos,setsar=1[v];"
                "[1:a]asplit=2[s1][s2];[2:a]volume=0.30[m0];"
                "[m0][s1]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=450[md];"
                "[s2][md]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-vf", "scale=1080:1920:flags=lanczos,setsar=1", "-map", "0:v", "-map", "1:a"]
    cmd += ["-aspect", "9:16", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)
