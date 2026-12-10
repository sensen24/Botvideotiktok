import zlib
import re
"""Mesin animasi 2D: latar + karakter bergerak + lip-sync + efek + subtitle per kata.
Frame digambar dengan Pillow lalu dialirkan langsung ke ffmpeg."""
import math
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import boneka
try:
    import warga3d          # tokoh bergaya 3D untuk tema Kisah 3D
except Exception as _e:
    warga3d = None
    print('warga3d tidak tersedia:', _e, flush=True)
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


K = 1.5 if getattr(config, "RESOLUSI_ASLI", True) else 1.0   # skala gambar terhadap desain dasar 720x1280
LW, LH = int(720 * K), int(1280 * K)   # resolusi kerja: 1080x1920 = langsung resolusi akhir (tanpa diperbesar)
FPS = 24
# encoder: render asli 1080p -> hanya konversi warna penuh (tanpa perbesar/unsharp yang bikin halo);
# render 720p -> diperbesar lanczos + sedikit dipertajam. "tune animation" menjaga garis kartun tetap tegas.
_VF = ("scale=1080:1920:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1" if LW == 1080 else
       "scale=1080:1920:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=5:5:0.6:3:3:0.0,setsar=1")
ENC = ["-c:v", "libx264", "-preset", "faster", "-tune", "animation", "-crf", "17", "-pix_fmt", "yuv420p",
       "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
FONT = f"{config.FONT_DIR}/DejaVuSans-Bold.ttf"
KUNING, MERAH = (255, 214, 64), (255, 77, 77)
POSISI = {"kiri": 0.27, "tengah": 0.5, "kanan": 0.73, "luar-kiri": -0.25, "luar-kanan": 1.25}
TEMA_CERAH = ("lucu", "fakta", "kisah")   # tema tanpa nuansa seram
AKSI = ("diam", "jalan", "lari", "masuk", "keluar", "jatuh", "lompat", "melayang", "gemetar",
        "lambai", "tunjuk", "kaget", "joget", "naik_motor", "bonceng")


def _mulus(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


POSE_EKSPRESI = {   # lengan kiri, lengan kanan, kepala miring, angguk, dy badan
    "normal": (7, 7, 0, 0, 0.0),
    "senang": (22, 22, 4, -2, -0.004),
    "takut":  (36, 36, -3, 4, 0.006),
    "kaget":  (62, 62, 0, -5, -0.01),
    "marah":  (46, 46, 0, 3, 0.0),
    "sedih":  (2, 2, -5, 6, 0.008),
    "pusing": (18, 18, 0, 2, 0.0),
}


def gerak_tokoh(tk, rupa, aksi, t, p, bicara_ini, g, idx, varian=0, buka=0, posisi_lawan=None):
    """Hitung pose & posisi tokoh di waktu t (detik) / p (0..1 progres adegan).
    Hasil dict: pose, x (0..1 lebar layar), dy (piksel relatif tinggi tokoh, negatif = naik),
    putar (derajat), skala, alpha, ekspresi (opsional ganti)."""
    pos = POSISI.get(tk.get("posisi"), 0.5)
    dari = POSISI.get(tk.get("dari"), None)
    ke = POSISI.get(tk.get("ke"), None)
    h = {"pose": {}, "x": pos, "dy": 0.0, "putar": 0.0, "skala": 1.0, "alpha": 1.0, "ekspresi": None,
         "bayangan": True}
    fase = idx * 1.7

    ek = tk.get("ekspresi", "normal")

    # Pose tahan (hold) per ekspresi, seperti animasi film kartun: tokoh diam tenang,
    # bergerak hanya saat masuk ke pose ekspresinya lalu menahan pose itu.
    # (lengan kiri, lengan kanan, kepala miring, angguk, dy badan)
    target = POSE_EKSPRESI.get(ek, POSE_EKSPRESI["normal"])

    def idle():
        lk, lr, km, ag, ddy = target
        if ek != "normal":            # masuk ke pose dengan sedikit "lewat" lalu kembali (ease-out-back)
            u = min(1.0, t / 0.45)
            c = 1.70158
            e = 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2
            n = POSE_EKSPRESI["normal"]
            lk, lr, km, ag, ddy = (n[i] + (v - n[i]) * e for i, v in enumerate((lk, lr, km, ag, ddy)))
        h["pose"] = {"lk": lk, "lr": lr, "kk": 0, "kr": 0, "kepala": km, "angguk": ag}
        h["dy"] = ddy + math.sin(t * 1.9 + fase) * 0.0035        # napas sangat halus
        # gerak yang memang bagian dari ekspresi
        if ek == "takut":                                        # gemetar kecil
            h["x"] += math.sin(t * 38 + fase) * 0.0012
            h["pose"]["kepala"] += math.sin(t * 33 + fase) * 0.8
        elif ek == "pusing":                                     # kepala oleng pelan
            h["pose"]["kepala"] += math.sin(t * 2.2 + fase) * 6
        elif ek == "marah":                                      # napas berat
            h["dy"] += math.sin(t * 3.2 + fase) * 0.004
        elif ek == "senang" and t < 0.6:                         # satu lonjakan kecil saat senang
            h["dy"] -= math.sin(t / 0.6 * math.pi) * 0.025
        if bicara_ini:                                           # bicara: kepala ikut irama suara, kecil saja
            h["pose"]["angguk"] += buka * 1.2
        elif posisi_lawan is not None:                           # pendengar: kepala sedikit ke arah yang bicara
            h["pose"]["kepala"] += 2.5 if posisi_lawan > h["x"] else -2.5

    def langkah(kec, ayun_kaki, ayun_tangan, pantul):
        w = t * kec * 2 * math.pi
        sn = math.sin(w)
        h["pose"] = {"kk": ayun_kaki * sn, "kr": -ayun_kaki * sn,
                     "lk": 12 + ayun_tangan * max(0.0, sn), "lr": 12 + ayun_tangan * max(0.0, -sn)}
        h["dy"] = -abs(math.sin(w)) * pantul
        h["pose"]["kepala"] = sn * 1.5
        h["pose"]["angguk"] = abs(sn) * 1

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
        pindah(dari, ke, 0.0, 0.42 if aksi == "jalan" else 0.3, jalan if aksi == "jalan" else lari)   # cepat sampai, sisanya akting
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
        h["pose"] = {"lk": 120 + math.sin(t * 40) * 3, "lr": 120 + math.sin(t * 43 + 1) * 3,
                     "kk": 0, "kr": 0, "kepala": math.sin(t * 36) * 1.2, "angguk": 3}
        h["x"] = pos + math.sin(t * 47) * 0.0018
    elif aksi == "lambai":
        idle()
        h["pose"]["lr"] = 145 + math.sin(t * 9) * 22
        h["pose"]["kepala"] = 4
    elif aksi == "tunjuk":
        idle()
        h["pose"]["lr" if pos <= 0.5 else "lk"] = 88
    elif aksi == "kaget":
        if t < 0.55:
            u = math.sin(min(1.0, t / 0.55) * math.pi)
            h["dy"] = -0.08 * u
            h["pose"] = {"lk": 155, "lr": 155, "kk": -12, "kr": 12, "angguk": -7 * u, "kepala": 4 * u}
        else:
            h["pose"] = {"lk": 120, "lr": 120, "kepala": 0, "angguk": -3}
        h["ekspresi"] = "kaget"
    elif aksi in ("naik_motor", "bonceng"):
        # naik motor: melaju dari "dari" ke "ke" (bawaan: masuk dari luar layar), lalu berhenti, mesin tetap hidup
        a_ = dari if dari is not None else (POSISI["luar-kiri"] if pos <= 0.5 else POSISI["luar-kanan"])
        b_ = ke if ke is not None else pos
        u = min(1.0, p / 0.38)
        h["x"] = a_ + (b_ - a_) * _mulus(u)
        jalan_ = u < 1.0
        h["motor"] = {"arah": 1 if b_ >= a_ else -1, "jalan": jalan_, "putar_roda": (t * 900 if jalan_ else 0),
                      "bonceng": aksi == "bonceng"}
        getar = math.sin(t * 55) * (0.0025 if jalan_ else 0.0012)          # getaran mesin
        h["dy"] = getar - (abs(math.sin(t * 7)) * 0.006 if jalan_ else 0)
        h["pose"] = {"lk": 38, "lr": 38, "kk": 0, "kr": 0, "kepala": 2 * h["motor"]["arah"]}
        if aksi == "bonceng":
            h["pose"].update(lk=18, lr=18)
        if bicara_ini:
            h["pose"]["angguk"] = buka * 1.2
        h["bayangan"] = False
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



# ---------------------------------------------------------------- CERITA KARTUN: cahaya tepi & bayangan kontak
def cahaya_latar(bg):
    """Cari sumber cahaya utama di gambar latar (jendela, lampu, bulan, langit terang).
    Hasil: (x, y di koordinat latar, warna RGB cahaya, kekuatan 0..1)."""
    k = 16
    kecil = bg.convert("RGB").resize((max(4, bg.width // k), max(4, bg.height // k)), Image.BILINEAR)
    kecil = kecil.filter(ImageFilter.GaussianBlur(1.5))
    arr = np.asarray(kecil).astype(np.float32)
    lum = arr @ np.array([0.299, 0.587, 0.114], np.float32)
    batas = np.percentile(lum, 97)
    m = lum >= batas
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return bg.width * 0.25, bg.height * 0.2, (255, 240, 220), 0.5
    w = (lum[m] - lum.min() + 1)
    cx, cy = float((xs * w).sum() / w.sum()) * k, float((ys * w).sum() / w.sum()) * k
    warna = arr[m].mean(0)
    warna = warna + (255 - warna) * 0.35                       # cahaya sedikit diputihkan
    kuat = float(np.clip((lum[m].mean() - np.median(lum)) / 110, 0.35, 1.0))
    return cx, cy, tuple(int(v) for v in warna), kuat


def rim_light(im, arah_x, arah_y, warna, kuat):
    """Garis cahaya tipis di tepi tokoh yang menghadap sumber cahaya (topi, bahu, sisi wajah),
    supaya tokoh 'terangkat' dari latar (efek film animasi). Dihitung di 1/2 resolusi supaya cepat."""
    if im.width < 8 or im.height < 8:
        return im
    A = im.getchannel("A")
    kecil = A.resize((max(4, im.width // 2), max(4, im.height // 2)), Image.BILINEAR)
    a = np.asarray(kecil).astype(np.float32) / 255.0
    h, w = a.shape
    d = max(1, int(h * 0.0065))
    dx, dy = int(round(arah_x * d)), int(round(arah_y * d))
    geser = np.zeros_like(a)
    ys = slice(max(0, dy), h + min(0, dy)); yd = slice(max(0, -dy), h + min(0, -dy))
    xs = slice(max(0, dx), w + min(0, dx)); xd = slice(max(0, -dx), w + min(0, -dx))
    geser[yd, xd] = a[ys, xs]                     # alpha digeser KE ARAH cahaya
    tepi = np.clip(a - geser, 0, 1) * a           # bagian tepi yang menghadap cahaya
    tepi *= np.linspace(1.0, 0.45, h, dtype=np.float32)[:, None]   # paling terang di kepala & bahu
    tepi = np.clip(tepi * 1.3, 0, 1) * 0.9 * kuat
    m = Image.fromarray((tepi * 255).astype(np.uint8)).resize(im.size, Image.BILINEAR)
    m = Image.fromarray(np.minimum(np.asarray(m), np.asarray(A)))
    lapis = Image.new("RGBA", im.size, tuple(warna) + (255,))
    hasil = im.copy()
    hasil.paste(lapis, (0, 0), m)                 # campur warna cahaya di tepi
    hasil.putalpha(A)
    return hasil


def bayang_lembut(im, ax, ay, arah_x, arah_y, skala=1.0):
    """Bayangan lembut seluruh tubuh di belakang tokoh (berlawanan arah cahaya) + bayangan kontak
    di telapak kaki: tokoh terasa berdiri di dalam ruang (2.5D), bukan stiker."""
    f = 4
    kecil = im.getchannel("A").resize((max(2, im.width // f), max(2, im.height // f)), Image.BILINEAR)
    kecil = kecil.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.28))
    al = kecil.resize((int(im.width * skala), int(im.height * skala)), Image.BILINEAR)
    bay = Image.new("RGBA", al.size, (10, 8, 20, 0))
    bay.putalpha(al)
    geser = im.height * skala * 0.025
    return bay, ax * skala - (-arah_x) * geser, ay * skala - (-arah_y) * geser


def tempel_bayang(frame, im, x, y):
    """alpha_composite yang aman di tepi layar (bagian di luar frame dipotong)."""
    x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(frame.width, x + im.width), min(frame.height, y + im.height)
    if x1 <= x0 or y1 <= y0:
        return
    frame.alpha_composite(im.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def kontak_kaki(lebar):
    """Bayangan kontak pekat & sempit tepat di bawah telapak kaki (yang lama lebih lebar & samar)."""
    lebar = max(10, int(lebar))
    kunci = ("kontak", lebar)
    if kunci not in _bayang_cache:
        im = Image.new("RGBA", (lebar, max(6, lebar // 6)), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([lebar * 0.12, 0, lebar * 0.88 - 1, im.height - 1], fill=(8, 6, 14, 150))
        _bayang_cache[kunci] = im.filter(ImageFilter.GaussianBlur(max(1, lebar // 30)))
    return _bayang_cache[kunci]


_LUT = {}


def _lut_tint(tint):
    """Tabel warna untuk mewarnai tokoh dengan cahaya tempat (R, G, B dikali, alpha tetap)."""
    if tint not in _LUT:
        lut = []
        for t in tint[:3]:
            lut += [min(255, int(v * t)) for v in range(256)]
        _LUT[tint] = lut + list(range(256))
    return _LUT[tint]


_bayang_jatuh_cache = {}



def _hidup_3d(gk, aksi, ek, t, t_i, nama, bicara_ini, buka):
    """Kisah 3D & tokoh manusia Cerita Kartun: tokoh tidak diam kaku seperti patung (yang malah terasa seram).
    Menambah gerak kecil yang hidup: berat badan bergeser, kepala miring pelan, mengangguk saat bicara,
    tangan ikut bergerak saat bicara (gestur), dan kedip mata yang tidak teratur seperti manusia."""
    if aksi not in ("diam", "lambai", "tunjuk", "joget", "kaget", "gemetar"):
        return 0.0
    sd = (zlib.crc32(nama.encode()) & 0xFFFF) / 997.0 + t_i * 2.3
    pose = gk["pose"]
    # napas + pindah tumpuan berat badan (sangat pelan; tanpa memutar gambar supaya render tetap cepat)
    geser = math.sin(t * 0.42 + sd * 1.7) * 0.003
    gk["dy"] += math.sin(t * 1.6 + sd) * 0.002
    # kepala: miring pelan + mengangguk mengikuti irama bicara
    pose["kepala"] = pose.get("kepala", 0) + math.sin(t * 0.7 + sd) * 2.4
    if bicara_ini:
        pose["angguk"] = pose.get("angguk", 0) + math.sin(t * 4.2 + sd) * 1.6 + buka * 0.6
    else:
        pose["angguk"] = pose.get("angguk", 0) + max(0.0, math.sin(t * 0.9 + sd)) ** 6 * 3   # sesekali mengangguk
    if aksi != "diam":
        return geser
    # tangan: saat bicara satu tangan bergestur (naik-turun halus), saat mendengar lengan berayun sedikit
    ayun = lambda f, fa: math.sin(t * f + sd * fa)
    if ek in ("normal", "senang"):
        utama = "lr" if int(sd * 10) % 2 else "lk"
        lain = "lk" if utama == "lr" else "lr"
        if bicara_ini:
            g = 0.55 * ayun(1.3, 1) + 0.3 * ayun(2.7, 2) + 0.15 * ayun(4.1, 3)
            pose[utama] = pose.get(utama, 7) + max(0.0, g) * 55
            pose[lain] = pose.get(lain, 7) + (ayun(0.9, 5) + 1) * 4
        else:
            pose["lk"] = pose.get("lk", 7) + (ayun(0.7, 1) + 1) * 3
            pose["lr"] = pose.get("lr", 7) + (ayun(0.8, 4) + 1) * 3
    return geser


def _kedip_3d(t, t_i, nama):
    """Kedip tidak teratur (2-5 detik sekali, kadang dua kali berturut) -> tatapan terasa hidup, tidak melotot."""
    import random as _r
    rng = _r.Random((zlib.crc32(nama.encode()) & 0xFFFF) * 31 + t_i)
    w = rng.uniform(0.4, 2.0)
    while w < t + 1:
        lama = 0.16
        if w <= t < w + lama:
            u = (t - w) / lama
            return 2 if 0.25 < u < 0.75 else 1
        w += rng.uniform(2.0, 5.0) if rng.random() > 0.15 else 0.35
    return 0

def bayang_jatuh(im, ax, ay, gelap=0.34):
    """Kisah 3D: bayangan tokoh jatuh ke lantai ke arah kanan-belakang (cahaya utama dari kiri atas, sama
    dengan arah cahaya latar 3D). Dihitung di resolusi kecil supaya ringan. Hasil: (gambar, x_kaki, y_kaki)."""
    kunci = (im.size, round(ax), round(ay), im.getbbox())
    if kunci in _bayang_jatuh_cache:
        return _bayang_jatuh_cache[kunci]
    f = 4
    a = im.getchannel("A").resize((max(2, im.width // f), max(2, im.height // f)), Image.BILINEAR)
    w, h = a.size
    tinggi_b = max(2, int(h * 0.13))
    a = a.resize((w, tinggi_b), Image.BILINEAR)
    pudar = Image.linear_gradient("L").resize((w, tinggi_b))          # makin jauh dari kaki makin samar
    a = Image.fromarray((np.asarray(a, np.float32) * (0.3 + 0.7 * np.asarray(pudar, np.float32) / 255)).astype(np.uint8))
    geser = int(h * 0.3)                      # condong ke kanan (cahaya dari kiri)
    kan = Image.new("L", (w + geser + 8, tinggi_b + 8), 0)
    kan.paste(a, (4, 4))
    kan = kan.transform(kan.size, Image.AFFINE, (1, geser / max(1, tinggi_b), -geser, 0, 1, 0), Image.BILINEAR)
    kan = kan.filter(ImageFilter.GaussianBlur(max(1, w // 40)))
    kan = kan.point(lambda v: int(v * gelap))
    bay = Image.new("RGBA", kan.size, (12, 8, 18, 0))
    bay.putalpha(kan)
    bay = bay.resize((bay.width * f, bay.height * f), Image.BILINEAR)
    hasil = (bay, ax + 4 * f, (tinggi_b + 4) * f)
    if len(_bayang_jatuh_cache) > 400:
        _bayang_jatuh_cache.clear()
    _bayang_jatuh_cache[kunci] = hasil
    return hasil


def tempel_tokoh(frame, im, ax, ay, x, y, putar=0.0, skala=1.0, alpha=1.0, tint=None):
    """Tempel gambar tokoh supaya telapak kakinya di (x, y) layar. tint = warna cahaya tempat."""
    if tint:
        lut = _lut_tint(tuple(round(float(t), 3) for t in tint))
        im = im.point(lut)
    if skala != 1.0:
        im = im.resize((max(1, int(im.width * skala)), max(1, int(im.height * skala))), Image.LANCZOS)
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
    # (tinggi tokoh, posisi kaki, posisi subtitle) — subtitle di atas kepala supaya wajah & badan tidak tertutup
    "lebar":  (0.34, 0.88, 0.32),   # seluruh badan kecil, suasana tempat terlihat jelas
    "sedang": (0.48, 0.92, 0.32),   # seluruh badan lebih dekat, latar tetap terlihat
    "dekat":  (0.70, 1.08, 0.32),   # dari dada ke atas, latar masih kelihatan di belakang
}
URUT_SHOT = ["lebar", "sedang", "dekat", "sedang"]


# ================================================================ LATAR
def latar_cadangan(kode, tema, luar=None, desk="", langit=None):
    """Latar cadangan kalau AI gambar gagal: kampung Indonesia digambar dengan kode
    (rumah genteng, pagar bambu, tiang listrik, pohon pisang/beringin, makam, pos ronda, atau dalam rumah)."""
    k = str(kode).lower()
    rnd = random.Random(k)
    jenis_langit = langit if langit in ("malam", "senja", "siang", "mendung", "subuh") else \
        ("siang" if tema in TEMA_CERAH else "malam")
    malam = jenis_langit in ("malam", "subuh")
    seram = tema in ("horor", "horor-lucu", "wonogiri") and malam   # suasana angker hanya untuk horor malam
    if luar is None:
        luar = not any(x in k for x in ("kamar", "dapur", "ruang", "dalam", "kos_kamar", "toilet", "wc", "gudang"))
    S2 = 2
    W2, H2 = 720 * S2, 1280 * S2   # ukuran desain dasar x2 (diperkecil ke LW x LH di akhir: tetap tajam)
    img = Image.new("RGB", (W2, H2))
    d = ImageDraw.Draw(img, "RGBA")
    tanah = int(H2 * 0.80)

    def grad(y0, y1, atas, bawah):
        for y in range(y0, y1):
            t = (y - y0) / max(1, y1 - y0)
            d.line([(0, y), (W2, y)], fill=tuple(int(atas[i] + (bawah[i] - atas[i]) * t) for i in range(3)))

    def _warna(c, f):
        return tuple(max(0, min(255, int(v * f))) for v in c[:3])

    def daun_rimbun(cx, cy, rx, ry, dasar, n=260, ukuran=26):
        """Gerombol daun: ratusan helai daun runcing berlapis, gelap di bawah, terang di kiri atas."""
        for lapis in range(3):
            for _ in range(n // 3):
                a = rnd.random() * 2 * math.pi
                rr = math.sqrt(rnd.random())
                x = cx + math.cos(a) * rx * rr
                y = cy + math.sin(a) * ry * rr
                terang = 0.55 + 0.25 * lapis + 0.35 * (-(x - cx) / rx - (y - cy) / ry) * 0.5
                terang += rnd.uniform(-0.08, 0.08)
                c = _warna(dasar, max(0.35, min(1.45, terang)))
                ang = rnd.uniform(0, 2 * math.pi)
                L = ukuran * rnd.uniform(0.7, 1.25)
                ux, uy = math.cos(ang), math.sin(ang)
                px_, py_ = -uy, ux
                ujung = (x + ux * L, y + uy * L)
                pts = [(x, y), (x + ux * L * 0.5 + px_ * L * 0.28, y + uy * L * 0.5 + py_ * L * 0.28), ujung,
                       (x + ux * L * 0.5 - px_ * L * 0.28, y + uy * L * 0.5 - py_ * L * 0.28)]
                d.polygon(pts, fill=c)
                if lapis == 2:
                    d.line([(x, y), ujung], fill=_warna(c, 0.75), width=1)   # tulang daun

    def batang(x0, y0, x1, y1, tebal, warna=(58, 46, 36)):
        d.line([(x0, y0), (x1, y1)], fill=warna, width=int(tebal))
        n = int(abs(y1 - y0) / 14) + 1
        for i in range(n):  # tekstur kulit kayu
            t = i / max(1, n)
            bx, by = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            d.line([(bx - tebal * 0.35 + rnd.randint(-3, 3), by), (bx - tebal * 0.3, by + 10)],
                   fill=_warna(warna, 0.6), width=2)
            d.line([(bx + tebal * 0.15, by + 4), (bx + tebal * 0.25 + rnd.randint(-3, 3), by + 12)],
                   fill=_warna(warna, 1.35), width=2)

    def rumah(x, w, h, dinding, atap="#7A3B2A", lampu=False):
        dw = tuple(int(dinding[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(dinding, str) else dinding
        at = tuple(int(atap[i:i + 2], 16) for i in (1, 3, 5))
        y1 = tanah - int(H2 * 0.02)
        y0 = y1 - h
        # dinding plester + gradasi bayangan atap
        for yy in range(int(y0), int(y1)):
            f = 0.72 + 0.28 * min(1, (yy - y0) / 140)
            d.line([(x, yy), (x + w, yy)], fill=_warna(dw, f))
        for _ in range(26):  # tekstur plester retak & cat mengelupas
            nx, ny = rnd.randint(x, x + w - 20), rnd.randint(int(y0), int(y1) - 20)
            d.line([(nx, ny), (nx + rnd.randint(-30, 30), ny + rnd.randint(8, 34))], fill=_warna(dw, 0.7), width=2)
        for _ in range(7):
            nx, ny = rnd.randint(x, x + w - 60), rnd.randint(int(y0), int(y1) - 40)
            d.ellipse([nx, ny, nx + rnd.randint(30, 80), ny + rnd.randint(16, 40)], fill=_warna(dw, 1.12) + (120,))
        for _ in range(4):  # lumut & rembesan dari bawah
            nx = rnd.randint(x, x + w - 80)
            d.ellipse([nx, y1 - rnd.randint(60, 140), nx + rnd.randint(60, 140), y1 + 20], fill=(46, 60, 34, 90))
        d.rectangle([x, y1 - 30, x + w, y1], fill=_warna(dw, 0.55))   # plint semen
        # teras: lantai + 2 tiang kayu
        d.rectangle([x - 20, y1 - 6, x + w + 20, y1 + 18], fill=(120, 116, 108))
        # atap limasan genteng tanah liat: baris genteng bergelombang
        ta = int(h * 0.52)
        kiri0, kanan0 = x - 50, x + w + 50
        kiri1, kanan1 = x + w * 0.2, x + w - w * 0.2
        d.polygon([(kiri0, y0), (kanan0, y0), (kanan1, y0 - ta), (kiri1, y0 - ta)], fill=at)
        baris = 9
        for i in range(baris):
            t0, t1 = i / baris, (i + 1) / baris
            ya, yb = y0 - ta * t0, y0 - ta * t1
            xa0, xa1 = kiri0 + (kiri1 - kiri0) * t0, kanan0 + (kanan1 - kanan0) * t0
            lebar_g = 34
            j = xa0
            while j < xa1:
                f = 0.8 + 0.3 * rnd.random() - 0.25 * t0
                if rnd.random() < 0.08:
                    f *= 0.6     # genteng berlumut/gelap
                d.chord([j, ya - (ya - yb) * 1.2, j + lebar_g, ya + 4], 0, 180, fill=_warna(at, f))
                d.arc([j, ya - (ya - yb) * 1.2, j + lebar_g, ya + 4], 0, 180, fill=_warna(at, 0.5), width=2)
                j += lebar_g
        d.line([(kiri1, y0 - ta), (kanan1, y0 - ta)], fill=_warna(at, 0.45), width=16)   # bubungan
        for bx in (kiri1, kanan1):
            d.ellipse([bx - 14, y0 - ta - 22, bx + 14, y0 - ta + 6], fill=_warna(at, 0.5))
        d.rectangle([kiri0, y0 - 6, kanan0, y0 + 14], fill=(70, 50, 34))       # lisplang kayu
        d.rectangle([x, y0 + 14, x + w, y0 + 60], fill=(0, 0, 0, 70))          # bayangan atap
        # pintu kayu panel
        pw, ph = int(w * 0.2), int(h * 0.66)
        px, py = x + int(w * 0.4), y1 - 30 - ph
        d.rectangle([px - 10, py - 10, px + pw + 10, y1 - 30], fill=(60, 40, 24))
        d.rectangle([px, py, px + pw, y1 - 30], fill=(104, 68, 38))
        for i in range(2):
            for j in range(2):
                qx, qy = px + 14 + j * (pw - 28) / 2, py + 16 + i * (ph - 32) / 2
                d.rectangle([qx, qy, qx + (pw - 40) / 2, qy + (ph - 48) / 2], outline=(70, 44, 24), width=4)
        for i in range(0, pw, 6):
            d.line([(px + i, py), (px + i, y1 - 30)], fill=(92, 58, 32, 80), width=1)   # serat kayu
        d.ellipse([px + pw - 24, py + ph * 0.5, px + pw - 12, py + ph * 0.5 + 12], fill=(201, 162, 39))
        # jendela kaca + teralis + daun jendela kayu
        for wx in (x + int(w * 0.08), x + int(w * 0.7)):
            ww, wh = int(w * 0.2), int(h * 0.34)
            wy = y0 + int(h * 0.24)
            nyala = lampu and wx > x + w / 2
            d.rectangle([wx - 10, wy - 10, wx + ww + 10, wy + wh + 10], fill=(60, 40, 24))
            kaca = (235, 190, 95) if nyala else (28, 34, 48)
            d.rectangle([wx, wy, wx + ww, wy + wh], fill=kaca)
            if not nyala:   # pantulan di kaca
                d.polygon([(wx + 8, wy + wh * 0.7), (wx + ww * 0.4, wy + 6), (wx + ww * 0.55, wy + 6),
                           (wx + 18, wy + wh * 0.8)], fill=(80, 96, 120, 90))
            else:           # gorden di jendela yang menyala
                d.polygon([(wx, wy), (wx + ww * 0.35, wy), (wx + ww * 0.2, wy + wh), (wx, wy + wh)], fill=(200, 120, 70))
            for i in range(1, 4):
                d.line([(wx + ww * i / 4, wy), (wx + ww * i / 4, wy + wh)], fill=(40, 40, 40), width=3)   # teralis
            d.line([(wx, wy + wh / 2), (wx + ww, wy + wh / 2)], fill=(60, 40, 24), width=5)
            dj = ww * 0.42
            d.rectangle([wx - dj - 8, wy, wx - 8, wy + wh], fill=(92, 62, 36), outline=(50, 32, 18), width=3)
            for i in range(1, 9):   # kisi-kisi krepyak
                d.line([(wx - dj - 4, wy + wh * i / 9), (wx - 12, wy + wh * i / 9)], fill=(60, 40, 22), width=3)
            d.rectangle([wx - 14, wy + wh + 10, wx + ww + 14, wy + wh + 22], fill=_warna(dw, 0.6))  # ambang
        # pot tanaman di teras
        for tx in (x + int(w * 0.32), x + int(w * 0.64)):
            d.polygon([(tx - 22, y1 - 60), (tx + 22, y1 - 60), (tx + 16, y1), (tx - 16, y1)], fill=(150, 80, 50))
            daun_rimbun(tx, y1 - 86, 34, 30, (50, 110, 50) if not malam else (30, 70, 36), n=60, ukuran=16)

    def pisang(x, s=1.0):
        tinggi = 300 * s
        top = tanah - tinggi
        # batang semu berlapis pelepah
        d.polygon([(x - 16 * s, tanah), (x - 10 * s, top), (x + 10 * s, top), (x + 18 * s, tanah)], fill=(96, 108, 60))
        for i in range(6):
            yy = tanah - tinggi * i / 6
            d.line([(x - 14 * s, yy), (x + 4 * s, yy - 30 * s)], fill=(70, 80, 42), width=3)
        d.line([(x + 10 * s, tanah), (x + 9 * s, top)], fill=(140, 150, 90), width=3)
        dasar = (40, 96, 40) if malam else (70, 150, 60)
        for a in range(9):
            ang = -2.9 + a * 0.62 + rnd.uniform(-0.1, 0.1)
            L = rnd.uniform(170, 230) * s
            ex, ey = x + math.cos(ang) * L, top + math.sin(ang) * L * 0.65 + (0 if math.sin(ang) < 0 else 30 * s)
            # pelepah melengkung + helai daun lebar yang sobek-sobek
            mid = ((x + ex) / 2, (top + ey) / 2 - 30 * s)
            for t_ in range(24):
                t = t_ / 24
                bx = x + (ex - x) * t
                by = top + (ey - top) * t - math.sin(t * math.pi) * 30 * s
                lebar = 34 * s * math.sin(t * math.pi) + 4
                gelap = 0.75 + 0.35 * (a % 2) + rnd.uniform(-0.08, 0.08)
                for sisi in (-1, 1):
                    if rnd.random() < 0.22:
                        continue   # sobekan daun pisang
                    d.polygon([(bx, by), (bx + 9 * s, by + sisi * lebar * 0.15),
                               (bx + 7 * s, by + sisi * lebar), (bx - 3 * s, by + sisi * lebar * 0.92)],
                              fill=_warna(dasar, gelap if sisi < 0 else gelap * 0.8))
            d.line([(x, top), mid, (ex, ey)], fill=(150, 170, 90), width=int(4 * s))   # tulang daun
        if s > 1.2:   # jantung & tandan pisang
            d.ellipse([x + 10 * s, top + 10 * s, x + 34 * s, top + 60 * s], fill=(120, 40, 60))

    def beringin(x):
        # batang besar berlekuk + akar napas
        for dx, tb in ((-40, 70), (30, 60), (0, 90)):
            batang(x + dx, tanah + 10, x + dx * 0.4, tanah - 860, tb)
        for i in range(8):   # akar banir berkelok di pangkal
            ax = x - 250 + i * 70 + rnd.randint(-15, 15)
            pts = [(x + (ax - x) * t * t + math.sin(t * 5 + i) * 8, tanah - 220 + 232 * t) for t in [j / 10 for j in range(11)]]
            for j in range(len(pts) - 1):
                d.line([pts[j], pts[j + 1]], fill=(56, 45, 36), width=int(30 - j * 2.4))
        for i, (bx, by) in enumerate(((-260, -980), (240, -1020), (-80, -1180), (120, -900))):  # dahan
            batang(x, tanah - 760, x + bx, tanah + by, 34)
        dasar = (26, 52, 32) if malam else (50, 110, 55)
        for _ in range(12):   # tajuk lebat berlapis
            cx, cy = x + rnd.randint(-400, 400), tanah - rnd.randint(860, 1280)
            daun_rimbun(cx, cy, rnd.randint(170, 260), rnd.randint(110, 170), dasar, n=420, ukuran=30)
        for _ in range(40):   # akar gantung tipis berkelok
            ax = x + rnd.randint(-380, 380)
            ay = tanah - rnd.randint(800, 920)
            panjang = rnd.randint(300, 680)
            pts = [(ax + math.sin(i * 0.6 + ax) * 6, ay + panjang * i / 10) for i in range(11)]
            d.line(pts, fill=(64, 54, 44), width=rnd.choice((2, 3, 4)))

    def tiang_listrik(x):
        d.line([(x, tanah), (x + 14, int(H2 * 0.28))], fill="#4A4A4A", width=16)
        d.line([(x - 70, int(H2 * 0.31)), (x + 90, int(H2 * 0.30))], fill="#3A3A3A", width=10)
        for i in range(4):  # kabel kusut menjuntai
            y = int(H2 * 0.30) + i * 8
            d.arc([x - W2, y - 40, x + 20, y + 140 + i * 30], 280, 360, fill=(20, 20, 20), width=3)
            d.arc([x + 10, y - 40, x + W2, y + 120 + i * 24], 180, 260, fill=(20, 20, 20), width=3)
        d.ellipse([x - 30, int(H2 * 0.35), x + 30, int(H2 * 0.35) + 40], fill=(255, 210, 110))  # lampu jalan

    def pagar_bambu(x0, x1):
        for x in range(x0, x1, 22):
            h = rnd.randint(150, 180)
            d.rectangle([x, tanah - h, x + 16, tanah + 20], fill="#A68A5B", outline="#5C4A2E", width=2)
        for yy in (tanah - 120, tanah - 50):
            d.line([(x0, yy), (x1, yy)], fill="#7A6340", width=8)

    def nisan(x, s=1.0):
        kw, kh = 150 * s, 40 * s
        d.rectangle([x - kw / 2 - 12 * s, tanah - 6 * s, x + kw / 2 + 12 * s, tanah + 22 * s], fill=(96, 92, 84))  # undakan
        d.rectangle([x - kw / 2, tanah - kh, x + kw / 2, tanah], fill=(176, 172, 160), outline=(90, 86, 78), width=3)   # kijing
        d.line([(x - kw / 2, tanah - kh + 8 * s), (x + kw / 2, tanah - kh + 8 * s)], fill=(140, 136, 126), width=3)
        for _ in range(3):   # lumut & noda
            mx = x + rnd.randint(-int(kw / 2), int(kw / 3))
            d.ellipse([mx, tanah - kh * 0.6, mx + 26 * s, tanah - 4], fill=(60, 80, 44, 110))
        for nx in (x - kw * 0.34, x + kw * 0.34):   # nisan kepala & kaki
            tinggi = (110 if nx < x else 80) * s
            lb = 20 * s
            puncak = [(nx - lb, tanah - kh), (nx - lb, tanah - kh - tinggi * 0.7), (nx - lb * 0.6, tanah - kh - tinggi * 0.85),
                      (nx, tanah - kh - tinggi), (nx + lb * 0.6, tanah - kh - tinggi * 0.85), (nx + lb, tanah - kh - tinggi * 0.7),
                      (nx + lb, tanah - kh)]
            d.polygon(puncak, fill=(222, 216, 200), outline=(90, 86, 78))
            d.line([(nx - lb * 0.5, tanah - kh - tinggi * 0.5), (nx + lb * 0.5, tanah - kh - tinggi * 0.5)], fill=(150, 144, 130), width=2)
            d.ellipse([nx - 4, tanah - kh - tinggi * 0.72, nx + 4, tanah - kh - tinggi * 0.72 + 8], fill=(150, 144, 130))
        for _ in range(14):   # bunga tabur mawar & kenanga
            fx = x + rnd.randint(-int(kw / 2), int(kw / 2))
            fy = tanah - kh + rnd.randint(-4, 6)
            d.ellipse([fx, fy, fx + 9, fy + 9], fill=rnd.choice(((232, 70, 110), (245, 230, 200), (240, 210, 90))))

    def kamboja(x):
        batang(x, tanah, x - 51, tanah - 510, 44, (90, 74, 58))
        batang(x - 51, tanah - 510, x - 204, tanah - 714, 30, (90, 74, 58))
        batang(x - 51, tanah - 510, x + 153, tanah - 731, 28, (90, 74, 58))
        dasar = (34, 70, 40) if malam else (60, 130, 60)
        for cx, cy in ((x - 221, tanah - 765), (x + 170, tanah - 782), (x - 34, tanah - 850)):
            daun_rimbun(cx, cy, 160, 90, dasar, n=160, ukuran=42)
            for _ in range(10):   # bunga kamboja putih-kuning 5 kelopak
                bx, by = cx + rnd.randint(-130, 130), cy + rnd.randint(-70, 50)
                for k_ in range(5):
                    ang = k_ * 2 * math.pi / 5
                    d.ellipse([bx + math.cos(ang) * 9 - 8, by + math.sin(ang) * 9 - 8,
                               bx + math.cos(ang) * 9 + 8, by + math.sin(ang) * 9 + 8], fill=(246, 242, 228))
                d.ellipse([bx - 5, by - 5, bx + 5, by + 5], fill=(240, 200, 60))

    def pos_ronda(x):
        d.rectangle([x, tanah - 416, x + 480, tanah - 192], fill="#7A5A3A", outline="#3A2A1A", width=4)
        for px in (x + 16, x + 448):
            d.rectangle([px, tanah - 416, px + 22, tanah], fill="#5A3A22")
        d.polygon([(x - 48, tanah - 416), (x + 528, tanah - 416), (x + 464, tanah - 576), (x + 16, tanah - 576)], fill="#5C5C5C")
        d.rectangle([x, tanah - 224, x + 480, tanah - 192], fill="#8D6E4A")       # bale-bale
        d.rounded_rectangle([x + 368, tanah - 400, x + 409, tanah - 272], radius=16, fill="#9C7A4A", outline="#3A2A1A", width=3)  # kentongan

    # ------------------------------------------------ pilih jenis tempat dari kode + deskripsi
    teks = k + " " + str(desk).lower()
    def ada(*kata):
        return any(x in teks for x in kata)

    LANGIT = {"malam": ((8, 12, 30), (34, 42, 70)), "senja": ((70, 50, 110), (245, 150, 90)),
              "siang": ((90, 150, 215), (195, 220, 240)), "mendung": ((80, 86, 96), (150, 156, 164)),
              "subuh": ((40, 60, 100), (200, 170, 160))}

    def langit_dan_bukit(warna_bukit=None):
        grad(0, tanah, *LANGIT.get(jenis_langit, LANGIT["malam"]))
        if jenis_langit == "siang":
            for _ in range(5):   # awan putih
                cx, cy = rnd.randint(0, W2), rnd.randint(100, int(H2 * 0.3))
                for j in range(5):
                    r_ = rnd.randint(50, 90)
                    d.ellipse([cx + j * 50 - r_, cy - r_ * 0.6, cx + j * 50 + r_, cy + r_ * 0.6], fill=(255, 255, 255, 200))
        if jenis_langit == "senja":
            d.ellipse([W2 * 0.6, tanah - 520, W2 * 0.6 + 180, tanah - 340], fill=(255, 200, 120))
        wb = warna_bukit or ((20, 34, 40) if malam else (70, 120, 80))
        for i in range(3):
            yb = int(H2 * (0.55 + i * 0.06))
            warna = tuple(int(c * (0.6 + 0.15 * i)) for c in wb)
            pts = [(0, H2)] + [(x, yb - int(60 * math.sin(x / 300 + i * 2) + rnd.randint(0, 40)))
                               for x in range(0, W2 + 60, 60)] + [(W2, H2)]
            d.polygon(pts, fill=warna)

    def jalan(warna=None):
        a, b = warna or (((52, 46, 40), (30, 26, 24)) if malam else ((150, 125, 95), (110, 90, 70)))
        grad(tanah, H2, a, b)
        for _ in range(40):
            x, y = rnd.randint(0, W2), rnd.randint(tanah + 10, H2)
            d.line([(x, y), (x + rnd.randint(-40, 40), y + rnd.randint(-6, 6))], fill=(0, 0, 0, 60), width=2)

    def motor(x, warna=(200, 40, 40)):
        y = tanah + 30
        for wx in (x, x + 190):
            d.ellipse([wx - 44, y - 44, wx + 44, y + 44], fill=(25, 25, 25))
            d.ellipse([wx - 20, y - 20, wx + 20, y + 20], fill=(150, 150, 150))
        d.polygon([(x + 10, y - 40), (x + 150, y - 50), (x + 200, y - 20), (x + 60, y - 10)], fill=warna)
        d.rounded_rectangle([x + 40, y - 80, x + 150, y - 50], radius=14, fill=(30, 30, 30))   # jok
        d.line([(x + 170, y - 50), (x + 200, y - 120)], fill=(40, 40, 40), width=10)
        d.line([(x + 180, y - 120), (x + 240, y - 120)], fill=(40, 40, 40), width=8)          # stang
        d.ellipse([x + 205, y - 110, x + 235, y - 80], fill=(255, 240, 180))                  # lampu

    def warung(x):
        w_, h_ = 900, 560
        y1 = tanah
        d.rectangle([x, y1 - h_, x + w_, y1], fill=(130, 92, 56))
        for i in range(0, w_, 30):   # dinding papan kayu
            d.line([(x + i, y1 - h_), (x + i, y1)], fill=(100, 70, 42), width=3)
        d.polygon([(x - 60, y1 - h_), (x + w_ + 60, y1 - h_), (x + w_ - 40, y1 - h_ - 170), (x + 40, y1 - h_ - 170)], fill=(70, 90, 110))
        for i in range(0, w_ + 120, 40):   # seng bergelombang
            d.line([(x - 60 + i, y1 - h_), (x + 40 + i * 0.9, y1 - h_ - 170)], fill=(50, 66, 84), width=3)
        d.rectangle([x + 60, y1 - h_ + 40, x + w_ - 60, y1 - h_ + 120], fill=(220, 40, 40))       # spanduk
        d.text((x + 120, y1 - h_ + 55), "WARUNG BU SRI", fill=(255, 240, 200),
               font=ImageFont.truetype(FONT, 56))
        d.rectangle([x + 60, y1 - h_ + 160, x + w_ - 60, y1 - 200], fill=(40, 30, 22))          # bukaan warung
        for i in range(6):   # toples kerupuk & rentengan kopi sachet
            tx = x + 100 + i * 120
            d.rounded_rectangle([tx, y1 - 330, tx + 80, y1 - 210], radius=14, fill=(210, 225, 235, 200), outline=(120, 140, 150), width=3)
            d.rectangle([tx + 8, y1 - 300, tx + 72, y1 - 216], fill=rnd.choice(((240, 200, 120), (230, 170, 90), (250, 230, 180))))
            d.rectangle([tx - 4, y1 - 346, tx + 84, y1 - 328], fill=(200, 50, 50))
        for i in range(10):
            sx = x + 90 + i * 72
            for j in range(4):
                d.rectangle([sx, y1 - h_ + 170 + j * 34, sx + 54, y1 - h_ + 200 + j * 34],
                            fill=rnd.choice(((200, 40, 40), (240, 200, 40), (40, 90, 180), (30, 140, 70))))
        d.rectangle([x + 40, y1 - 200, x + w_ - 40, y1 - 170], fill=(150, 108, 66))              # meja etalase
        d.rectangle([x - 40, y1 - 90, x + 420, y1 - 64], fill=(120, 84, 50))                     # bangku panjang
        for lx in (x - 20, x + 400):
            d.rectangle([lx, y1 - 64, lx + 16, y1], fill=(90, 60, 34))
        d.line([(x + w_ * 0.5, y1 - h_ + 130), (x + w_ * 0.5, y1 - h_ + 150)], fill=(20, 20, 20), width=3)
        d.ellipse([x + w_ * 0.5 - 16, y1 - h_ + 150, x + w_ * 0.5 + 16, y1 - h_ + 182], fill=(255, 225, 150))

    def sawah():
        langit_dan_bukit((60, 110, 70))
        for i in range(9):   # petak sawah bertingkat
            y0 = tanah - 120 + i * 70
            warna = (70 + i * 6, 150 - i * 4, 60) if not malam else (28, 60, 34)
            d.polygon([(0, y0), (W2, y0 - 20), (W2, y0 + 70), (0, y0 + 90)], fill=warna)
            d.line([(0, y0), (W2, y0 - 20)], fill=(120, 100, 60), width=6)   # pematang
            for _ in range(70):   # rumpun padi
                px, py = rnd.randint(0, W2), y0 + rnd.randint(10, 70)
                for j in (-1, 0, 1):
                    d.line([(px, py), (px + j * 8, py - 22)], fill=(110, 180, 70) if not malam else (40, 80, 40), width=2)
        gx = int(W2 * 0.65)   # gubuk sawah
        d.polygon([(gx - 40, tanah - 260), (gx + 300, tanah - 260), (gx + 230, tanah - 380), (gx + 30, tanah - 380)], fill=(170, 140, 80))
        for i in range(0, 340, 20):
            d.line([(gx - 40 + i, tanah - 260), (gx + 30 + i * 0.6, tanah - 380)], fill=(130, 104, 56), width=2)
        for px in (gx, gx + 240):
            d.rectangle([px, tanah - 260, px + 16, tanah - 60], fill=(110, 80, 46))
        d.rectangle([gx - 10, tanah - 150, gx + 270, tanah - 130], fill=(140, 104, 60))
        for kx in (int(W2 * 0.12), int(W2 * 0.3)):   # pohon kelapa
            kelapa(kx)

    def kelapa(x):
        top = tanah - 760
        pts = [(x + math.sin(t / 10 * 2) * 40, tanah - (tanah - top) * t / 10) for t in range(11)]
        for j in range(10):
            d.line([pts[j], pts[j + 1]], fill=(110, 90, 66), width=int(34 - j * 1.5))
            d.line([(pts[j][0] - 14, pts[j][1]), (pts[j][0] + 14, pts[j][1])], fill=(80, 64, 46), width=3)
        tx, ty = pts[-1]
        dasar = (40, 100, 40) if not malam else (22, 50, 28)
        for a in range(11):
            ang = a * 2 * math.pi / 11
            L = 300
            for t_ in range(16):
                t = t_ / 16
                bx = tx + math.cos(ang) * L * t
                by = ty + math.sin(ang) * L * t * 0.5 + (t * t) * 150
                for sisi in (-1, 1):
                    d.line([(bx, by), (bx + sisi * 26 * math.sin(ang + 1.5), by + 34)], fill=_warna(dasar, 0.85 + 0.3 * (a % 2)), width=4)
            d.line([(tx, ty), (tx + math.cos(ang) * L, ty + math.sin(ang) * L * 0.5 + 150)], fill=(90, 120, 50), width=4)
        for j in range(4):
            d.ellipse([tx - 40 + j * 18, ty + 10, tx - 10 + j * 18, ty + 44], fill=(90, 110, 40))

    def masjid(x):
        w_ = 820
        d.rectangle([x, tanah - 520, x + w_, tanah], fill=(236, 232, 220))
        for i in range(5):   # lengkungan pintu
            ax = x + 60 + i * 150
            d.rectangle([ax, tanah - 300, ax + 100, tanah], fill=(60, 90, 70))
            d.pieslice([ax, tanah - 360, ax + 100, tanah - 240], 180, 360, fill=(60, 90, 70))
        d.rectangle([x - 20, tanah - 560, x + w_ + 20, tanah - 520], fill=(40, 120, 90))
        d.ellipse([x + w_ / 2 - 220, tanah - 900, x + w_ / 2 + 220, tanah - 480], fill=(40, 140, 100))   # kubah
        d.rectangle([x + w_ / 2 - 230, tanah - 600, x + w_ / 2 + 230, tanah - 540], fill=(236, 232, 220))
        d.line([(x + w_ / 2, tanah - 900), (x + w_ / 2, tanah - 980)], fill=(200, 170, 60), width=8)
        d.ellipse([x + w_ / 2 - 22, tanah - 1000, x + w_ / 2 + 22, tanah - 960], fill=(220, 190, 70))
        mx = x + w_ + 80   # menara
        d.rectangle([mx, tanah - 1150, mx + 110, tanah], fill=(236, 232, 220))
        d.rectangle([mx - 20, tanah - 900, mx + 130, tanah - 870], fill=(40, 120, 90))
        d.ellipse([mx - 10, tanah - 1240, mx + 120, tanah - 1120], fill=(40, 140, 100))
        d.rectangle([mx + 30, tanah - 1080, mx + 80, tanah - 1000], fill=(60, 90, 70))
        d.rectangle([mx + 40, tanah - 1060, mx + 70, tanah - 1030], fill=(120, 120, 120))       # toa

    def sekolah(x):
        w_ = 1300
        d.rectangle([x, tanah - 560, x + w_, tanah], fill=(240, 236, 226))
        d.rectangle([x, tanah - 120, x + w_, tanah], fill=(170, 40, 40))                       # cat merah bawah
        d.polygon([(x - 60, tanah - 560), (x + w_ + 60, tanah - 560), (x + w_ - 40, tanah - 760), (x + 40, tanah - 760)], fill=(150, 60, 40))
        for i in range(5):
            wx = x + 60 + i * 250
            d.rectangle([wx, tanah - 460, wx + 170, tanah - 260], fill=(120, 170, 200), outline=(60, 90, 60), width=8)
            d.line([(wx + 85, tanah - 460), (wx + 85, tanah - 260)], fill=(60, 90, 60), width=6)
        d.rectangle([x + 300, tanah - 620, x + 1000, tanah - 570], fill=(30, 80, 160))
        d.text((x + 330, tanah - 615), "SD NEGERI 2 SUKAMAJU", fill=(255, 255, 255), font=ImageFont.truetype(FONT, 40))
        fx = int(W2 * 0.85)   # tiang bendera merah putih
        d.line([(fx, tanah + 40), (fx, tanah - 900)], fill=(190, 190, 190), width=10)
        d.rectangle([fx + 5, tanah - 890, fx + 190, tanah - 830], fill=(220, 30, 40))
        d.rectangle([fx + 5, tanah - 830, fx + 190, tanah - 770], fill=(250, 250, 250))

    def pasar():
        for i in range(4):   # lapak beratap terpal warna-warni
            x = -80 + i * 400
            terpal = rnd.choice(((40, 110, 200), (230, 120, 30), (200, 40, 50), (40, 150, 90)))
            d.polygon([(x, tanah - 520), (x + 380, tanah - 520), (x + 340, tanah - 620), (x + 40, tanah - 620)], fill=terpal)
            for j in range(0, 380, 38):
                d.line([(x + j, tanah - 520), (x + 40 + j * 0.8, tanah - 620)], fill=_warna(terpal, 0.75), width=4)
            for px in (x + 20, x + 350):
                d.rectangle([px, tanah - 520, px + 12, tanah], fill=(120, 90, 60))
            d.rectangle([x + 10, tanah - 220, x + 370, tanah - 190], fill=(150, 110, 70))     # meja lapak
            for j in range(9):   # dagangan: sayur, buah, cabai
                bx = x + 30 + j * 38
                warna = rnd.choice(((220, 40, 30), (250, 180, 40), (60, 150, 50), (120, 60, 140), (240, 120, 40)))
                for _ in range(6):
                    d.ellipse([bx + rnd.randint(-8, 8), tanah - 250 + rnd.randint(-14, 8),
                               bx + 22 + rnd.randint(-8, 8), tanah - 228 + rnd.randint(-14, 8)], fill=warna)
            d.polygon([(x + 60, tanah - 190), (x + 320, tanah - 190), (x + 300, tanah - 40), (x + 80, tanah - 40)], fill=(170, 130, 80))
        for j in range(8):   # bakul & keranjang
            d.ellipse([60 + j * 170, tanah + 20, 180 + j * 170, tanah + 90], fill=(170, 130, 70), outline=(110, 80, 40), width=4)

    def pantai():
        grad(0, int(H2 * 0.6), *LANGIT.get(jenis_langit, LANGIT["siang"]))
        grad(int(H2 * 0.6), tanah, (30, 120, 170) if not malam else (12, 30, 50), (60, 160, 190) if not malam else (20, 44, 66))
        for _ in range(60):   # kilau ombak
            x, y = rnd.randint(0, W2), rnd.randint(int(H2 * 0.6), tanah)
            d.line([(x, y), (x + rnd.randint(20, 60), y)], fill=(255, 255, 255, 120), width=3)
        d.polygon([(0, tanah - 30), (W2, tanah - 60), (W2, H2), (0, H2)], fill=(230, 210, 160) if not malam else (90, 84, 70))
        d.line([(0, tanah - 30), (W2, tanah - 60)], fill=(255, 255, 255, 180), width=10)  # buih
        kelapa(int(W2 * 0.15))
        kelapa(int(W2 * 0.85))
        px = int(W2 * 0.45)   # perahu nelayan
        d.polygon([(px, tanah - 100), (px + 380, tanah - 100), (px + 330, tanah - 30), (px + 50, tanah - 30)], fill=(40, 120, 170))
        d.line([(px + 190, tanah - 100), (px + 190, tanah - 360)], fill=(110, 80, 50), width=8)

    def hutan():
        langit_dan_bukit((20, 50, 30))
        jalan(((70, 56, 40), (40, 32, 24)) if not malam else ((30, 26, 20), (16, 14, 12)))
        for i in range(9):   # banyak pohon jati / hutan lebat
            x = int(W2 * (i / 8)) + rnd.randint(-60, 60)
            batang(x, tanah + 20, x + rnd.randint(-20, 20), tanah - 900, rnd.randint(36, 60), (78, 62, 46))
        dasar = (40, 90, 46) if not malam else (16, 36, 22)
        for _ in range(16):
            daun_rimbun(rnd.randint(0, W2), tanah - rnd.randint(800, 1250), rnd.randint(180, 280), rnd.randint(110, 170),
                        dasar, n=360, ukuran=36)
        for _ in range(30):   # semak & pakis di tanah
            daun_rimbun(rnd.randint(0, W2), tanah + rnd.randint(-20, 40), 70, 34, _warna(dasar, 1.2), n=40, ukuran=22)

    def kampung():
        langit_dan_bukit()
        jalan()
        posisi = [(-120, 640), (500, 720), (1180, 560)]
        dinding = ["#C9C2B0", "#B7C4A8", "#D2B48C", "#A9B8C4", "#E8C9A0", "#BFD8C8"]
        for i, (x, w) in enumerate(posisi):
            rumah(x, w, rnd.randint(600, 720), rnd.choice(dinding), rnd.choice(("#7A3B2A", "#8A4A30", "#6B3424")),
                  lampu=(i == 1 and malam))
        tiang_listrik(int(W2 * rnd.choice((0.25, 0.7))))
        if ada("pos", "ronda"):
            pos_ronda(int(W2 * 0.3))
        pagar_bambu(0, int(W2 * 0.35))
        pisang(int(W2 * 0.92), 1.8)
        pisang(int(W2 * 0.06), 1.4)
        if not malam:   # jemuran baju khas kampung
            d.line([(W2 * 0.4, tanah - 330), (W2 * 0.75, tanah - 350)], fill=(60, 60, 60), width=3)
            for j in range(6):
                jx = W2 * 0.42 + j * 80
                d.rectangle([jx, tanah - 334 - j * 3, jx + 56, tanah - 260 - j * 3],
                            fill=rnd.choice(((220, 60, 60), (60, 120, 200), (240, 200, 60), (240, 240, 240))))
            motor(int(W2 * 0.5))

    # ------------------------------------------------ dalam ruangan
    def ruang_dasar(dinding, lantai_a=(190, 175, 150), lantai_b=(110, 80, 70)):
        if seram:
            dinding = tuple(int(c * 0.55) for c in dinding)
        grad(0, int(H2 * 0.74), dinding, tuple(int(c * 0.8) for c in dinding))
        lantai = int(H2 * 0.74)
        la, lb = lantai_a, lantai_b
        if seram:
            la, lb = tuple(int(v * 0.6) for v in la), tuple(int(v * 0.6) for v in lb)
        grad(lantai, H2, la, tuple(int(v * 0.85) for v in la))
        tx, ty = W2 / 2, lantai - 700          # titik hilang perspektif
        for i in range(-14, 15):               # nat ubin ke arah titik hilang
            xb = W2 / 2 + i * 150
            d.line([(tx + (xb - tx) * (lantai - ty) / (H2 - ty), lantai), (xb, H2)], fill=lb + (150,), width=3)
        for j in range(1, 10):                 # nat melintang makin rapat ke belakang
            y = lantai + (H2 - lantai) * (j / 9) ** 1.8
            d.line([(0, y), (W2, y)], fill=lb + (150,), width=3)
        for _ in range(6):                     # pantulan lampu di lantai
            rx = rnd.randint(0, W2)
            d.ellipse([rx, lantai + 60, rx + 200, lantai + 110], fill=(255, 255, 255, 18))
        d.rectangle([0, lantai - 30, W2, lantai], fill=(60, 45, 35))
        bx = int(W2 * 0.5)
        d.line([(bx, 0), (bx, int(H2 * 0.08))], fill=(20, 20, 20), width=4)
        d.ellipse([bx - 24, int(H2 * 0.08), bx + 24, int(H2 * 0.08) + 50], fill=(255, 220, 140))
        return lantai

    def jendela_dalam(wx, wy, ww=360, wh=420):
        luar_w = (20, 26, 40) if malam else (170, 205, 235)
        d.rectangle([wx, wy, wx + ww, wy + wh], fill=luar_w, outline=(74, 52, 32), width=14)
        d.line([(wx + ww / 2, wy), (wx + ww / 2, wy + wh)], fill=(74, 52, 32), width=8)
        d.polygon([(wx - 40, wy - 20), (wx + 90, wy - 20), (wx + 50, wy + wh + 40), (wx - 50, wy + wh + 40)], fill=(170, 60, 60))  # gorden
        d.polygon([(wx + ww - 90, wy - 20), (wx + ww + 40, wy - 20), (wx + ww + 50, wy + wh + 40), (wx + ww - 50, wy + wh + 40)], fill=(170, 60, 60))

    def kamar():
        lantai = ruang_dasar((150, 170, 190))
        jendela_dalam(int(W2 * 0.55), int(H2 * 0.22))
        d.rectangle([60, lantai - 260, 760, lantai - 140], fill=(240, 236, 230))                 # kasur
        d.rectangle([60, lantai - 140, 760, lantai + 40], fill=(110, 76, 46))
        d.rounded_rectangle([90, lantai - 300, 300, lantai - 230], radius=30, fill=(250, 250, 250))   # bantal
        d.polygon([(320, lantai - 270), (760, lantai - 270), (760, lantai - 140), (280, lantai - 140)], fill=(60, 110, 180))  # selimut
        d.rectangle([40, lantai - 460, 90, lantai + 40], fill=(110, 76, 46))
        d.rectangle([int(W2 * 0.72), lantai - 760, int(W2 * 0.98), lantai + 20], fill=(130, 90, 56))     # lemari
        d.line([(int(W2 * 0.85), lantai - 740), (int(W2 * 0.85), lantai)], fill=(80, 54, 32), width=6)
        d.rectangle([int(W2 * 0.3), int(H2 * 0.14), int(W2 * 0.45), int(H2 * 0.3)], fill=(30, 30, 50))   # poster
        d.text((int(W2 * 0.31), int(H2 * 0.2)), "BAND", fill=(250, 200, 60), font=ImageFont.truetype(FONT, 50))

    def dapur():
        lantai = ruang_dasar((200, 190, 160), (160, 150, 140), (120, 110, 100))
        d.rectangle([0, lantai - 300, W2, lantai - 260], fill=(90, 90, 96))                      # meja beton
        d.rectangle([0, lantai - 260, W2, lantai], fill=(200, 200, 196))
        for i in range(0, W2, 60):
            d.line([(i, lantai - 260), (i, lantai)], fill=(170, 170, 166), width=3)              # keramik
        kx = 200   # kompor & panci
        d.rectangle([kx, lantai - 340, kx + 300, lantai - 300], fill=(40, 40, 44))
        d.rectangle([kx + 40, lantai - 440, kx + 180, lantai - 340], fill=(170, 170, 176))
        d.rectangle([kx + 200, lantai - 400, kx + 290, lantai - 340], fill=(60, 60, 60))
        d.ellipse([int(W2 * 0.62), lantai - 230, int(W2 * 0.82), lantai + 20], fill=(150, 90, 50))   # gentong air
        for i in range(4):   # rak piring
            d.line([(int(W2 * 0.55), int(H2 * 0.3) + i * 60), (int(W2 * 0.9), int(H2 * 0.3) + i * 60)], fill=(120, 90, 60), width=8)
            for j in range(6):
                d.ellipse([int(W2 * 0.57) + j * 70, int(H2 * 0.3) + i * 60 - 50, int(W2 * 0.57) + j * 70 + 50,
                           int(H2 * 0.3) + i * 60], fill=rnd.choice(((240, 240, 240), (200, 220, 240), (240, 220, 200))))
        jendela_dalam(int(W2 * 0.12), int(H2 * 0.2), 300, 320)

    def ruang_tamu():
        lantai = ruang_dasar((210, 190, 150))
        jendela_dalam(int(W2 * 0.06), int(H2 * 0.22), 300, 380)
        sx = int(W2 * 0.3)   # sofa jadul
        d.rounded_rectangle([sx, lantai - 300, sx + 700, lantai - 120], radius=30, fill=(140, 50, 50))
        d.rounded_rectangle([sx - 40, lantai - 220, sx + 60, lantai + 10], radius=20, fill=(120, 40, 40))
        d.rounded_rectangle([sx + 640, lantai - 220, sx + 740, lantai + 10], radius=20, fill=(120, 40, 40))
        d.rectangle([sx, lantai - 140, sx + 700, lantai + 10], fill=(160, 60, 60))
        d.rectangle([int(W2 * 0.4), int(H2 * 0.14), int(W2 * 0.58), int(H2 * 0.24)], fill=(80, 70, 60), outline=(200, 170, 60), width=8)  # foto keluarga
        d.ellipse([int(W2 * 0.78), int(H2 * 0.12), int(W2 * 0.9), int(H2 * 0.12) + 170], fill=(250, 250, 245), outline=(60, 40, 20), width=8)  # jam dinding
        d.line([(int(W2 * 0.84), int(H2 * 0.12) + 85), (int(W2 * 0.84), int(H2 * 0.12) + 30)], fill=(20, 20, 20), width=6)
        d.line([(int(W2 * 0.84), int(H2 * 0.12) + 85), (int(W2 * 0.87), int(H2 * 0.12) + 100)], fill=(20, 20, 20), width=5)
        d.rectangle([int(W2 * 0.75), lantai - 360, int(W2 * 0.98), lantai - 200], fill=(20, 20, 24))   # TV tabung
        d.rectangle([int(W2 * 0.73), lantai - 200, int(W2 * 1.0), lantai + 10], fill=(110, 76, 46))

    def kelas():
        lantai = ruang_dasar((230, 226, 200), (200, 190, 170), (180, 170, 150))
        d.rectangle([int(W2 * 0.15), int(H2 * 0.15), int(W2 * 0.85), int(H2 * 0.42)], fill=(40, 70, 50), outline=(120, 90, 60), width=14)
        d.text((int(W2 * 0.2), int(H2 * 0.2)), "PR: Hal. 45", fill=(240, 240, 240), font=ImageFont.truetype(FONT, 60))
        d.rectangle([int(W2 * 0.42), int(H2 * 0.05), int(W2 * 0.58), int(H2 * 0.12)], fill=(240, 240, 240), outline=(80, 60, 40), width=5)  # foto presiden/garuda
        d.ellipse([int(W2 * 0.48), int(H2 * 0.06), int(W2 * 0.52), int(H2 * 0.1)], fill=(200, 160, 40))
        for i in range(3):   # bangku & meja kayu
            for j in range(2):
                mx = 100 + i * 460
                my = lantai + 60 + j * 200
                d.rectangle([mx, my - 80, mx + 360, my - 50], fill=(150, 104, 60))
                d.rectangle([mx + 20, my - 50, mx + 40, my + 40], fill=(110, 76, 46))
                d.rectangle([mx + 320, my - 50, mx + 340, my + 40], fill=(110, 76, 46))

    # ------------------------------------------------ gambar sesuai tempat
    import tempat as _tempat
    khusus = _tempat.gambar(img, rnd, teks, luar, malam, seram, jenis_langit)   # 100+ tempat
    if khusus and luar:
        if seram:
            beringin(int(W2 * (1.0 if rnd.random() < 0.5 else 0.0)))   # di pinggir supaya papan nama terbaca
            kab = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            ImageDraw.Draw(kab).rectangle([0, tanah - 120, W2, tanah + 80], fill=(200, 210, 220, 60))
            kb = kab.filter(ImageFilter.GaussianBlur(50))
            img.paste(kb, (0, 0), kb)
    elif khusus:
        if seram:
            for i in range(6):
                d.line([(0, 0), (int(220 * math.cos(i * 0.3)), int(220 * math.sin(i * 0.3)))], fill=(200, 200, 200, 90), width=2)
    elif luar:
        if ada("makam", "kubur", "nisan", "cemetery", "grave", "tomb"):
            langit_dan_bukit()
            jalan()
            kamboja(int(W2 * 0.3))
            if seram:
                beringin(int(W2 * 0.9))
            for i in range(6):
                nisan(int(W2 * (0.1 + i * 0.16)) + rnd.randint(-20, 20), 1.4 + (i % 2) * 0.4)
        elif ada("sawah", "rice", "ladang", "kebun", "paddy"):
            sawah()
        elif ada("pantai", "laut", "beach", "sea", "dermaga"):
            pantai()
        elif ada("hutan", "forest", "jati", "teak", "rimba"):
            hutan()
        elif ada("pasar", "market"):
            langit_dan_bukit()
            jalan()
            pasar()
        elif ada("masjid", "musholla", "mushola", "langgar", "mosque", "surau"):
            langit_dan_bukit()
            jalan()
            masjid(int(W2 * 0.05))
            pisang(int(W2 * 0.95), 1.4)
        elif ada("sekolah", "school", "lapangan", "halaman sd"):
            langit_dan_bukit()
            jalan(((180, 160, 120), (140, 120, 90)) if not malam else None)
            sekolah(int(W2 * 0.02))
        elif ada("warung", "angkringan", "kedai", "toko", "stall", "food stall"):
            langit_dan_bukit()
            jalan()
            rumah(-200, 520, 640, "#C9C2B0", lampu=malam)
            warung(int(W2 * 0.3))
            tiang_listrik(int(W2 * 0.2))
            motor(int(W2 * 0.05), (30, 90, 180))
        else:
            kampung()
        if seram and not ada("makam", "kubur", "nisan", "cemetery", "grave", "tomb", "hutan", "forest"):
            beringin(int(W2 * (0.88 if rnd.random() < 0.5 else 0.12)))
        if seram:  # kabut tanah
            kab = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            ImageDraw.Draw(kab).rectangle([0, tanah - 120, W2, tanah + 80], fill=(200, 210, 220, 60))
            kb = kab.filter(ImageFilter.GaussianBlur(50))
            img.paste(kb, (0, 0), kb)
    else:
        if ada("dapur", "kitchen"):
            dapur()
        elif ada("kelas", "classroom", "sekolah"):
            kelas()
        elif ada("ruang tamu", "ruang_tamu", "living", "tamu"):
            ruang_tamu()
        elif ada("kamar", "bedroom", "kos", "tidur"):
            kamar()
        else:
            ruang_tamu()
        if seram:  # sarang laba-laba di sudut
            for i in range(6):
                d.line([(0, 0), (int(220 * math.cos(i * 0.3)), int(220 * math.sin(i * 0.3)))], fill=(200, 200, 200, 90), width=2)
            for r_ in (60, 120, 180):
                d.arc([-r_, -r_, r_, r_], 0, 90, fill=(200, 200, 200, 80), width=2)
    return img.resize((LW, LH), Image.LANCZOS)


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
    atas = Image.blend(atas.filter(ImageFilter.GaussianBlur(22 * K)), Image.new("RGB", atas.size, (8, 10, 20)), 0.35)
    kanvas.paste(atas, (0, 0))
    sisa = th - (y0 + img.height)
    if sisa > 0:
        bawah = img.crop((0, img.height - strip, tw, img.height)).resize((tw, sisa + strip), Image.BILINEAR)
        kanvas.paste(bawah.filter(ImageFilter.GaussianBlur(18 * K)), (0, th - sisa - strip))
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
    pendar = Image.composite(lebar, Image.new("RGB", lebar.size), topeng_terang).filter(ImageFilter.GaussianBlur(28 * K))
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
    return {"lebar": lebar.convert("RGBA"), "sedang": zoom(1.06, 0.4 * K, 0.62), "dekat": zoom(1.14, 1.2 * K, 0.58),
            "tint": tuple(t * gelap for t in tint)}


def lapisan_depan(seed, tema, luar=True):
    """Semak/rumput/dahan di depan kamera (buram) yang bergerak lebih cepat -> efek kedalaman 2.5D."""
    r = random.Random(seed)
    LW, LH = 720, 1280                         # digambar di ukuran desain dasar, diperbesar di akhir
    W2 = int(LW * 1.6)
    im = Image.new("RGBA", (W2, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    warna = (14, 22, 18, 255) if tema not in TEMA_CERAH else (34, 70, 40, 255)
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
    im = im.filter(ImageFilter.GaussianBlur(9))
    return im if K == 1 else im.resize((int(im.width * K), int(im.height * K)), Image.BICUBIC)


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
        self.tetes = [[r.uniform(0, LW), r.uniform(0, LH), r.uniform(28, 46) * K, r.uniform(18, 30) * K]
                      for _ in range(n)]

    def gambar(self, frame):
        lapis = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
        d = ImageDraw.Draw(lapis)
        for t in self.tetes:
            x, y, kec, pjg = t
            d.line([(x, y), (x - 4 * K, y + pjg)], fill=(190, 200, 230, 110), width=max(2, int(2 * K)))
            t[1] += kec
            t[0] -= 1.5 * K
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


# ================================================================ TANDA AIR (watermark)
TANDA_AIR = config.env("TANDA_AIR", "1") != "0"
_ta_cache = {}


def _gambar_tanda_air():
    """Label kecil: nama channel (+ @akun kalau diisi). Semi-transparan supaya tidak mengganggu."""
    if "img" in _ta_cache:
        return _ta_cache["img"]
    nama = config.env("NAMA_CHANNEL", "CERITA WARGA PIXEL")
    akun = config.env("AKUN_TIKTOK", "")
    f1 = ImageFont.truetype(FONT, int(22 * K))
    f2 = ImageFont.truetype(FONT, int(17 * K))
    uk = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lebar = int(max(uk.textlength(nama, font=f1), uk.textlength(akun, font=f2) if akun else 0) + 64 * K)
    tinggi = int((64 if akun else 44) * K)
    im = Image.new("RGBA", (lebar, tinggi), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, lebar - 1, tinggi - 1), radius=tinggi // 2 if not akun else int(18 * K), fill=(0, 0, 0, 95))
    # ikon kecil (bulatan + segitiga play) supaya terlihat seperti logo
    d.ellipse((10 * K, tinggi / 2 - 13 * K, 36 * K, tinggi / 2 + 13 * K), fill=(255, 200, 40, 235))
    d.polygon([(19 * K, tinggi / 2 - 7 * K), (19 * K, tinggi / 2 + 7 * K), (30 * K, tinggi / 2)], fill=(30, 20, 10, 255))
    d.text((46 * K, (8 if akun else 9) * K), nama, font=f1, fill=(255, 255, 255, 215), stroke_width=1, stroke_fill=(0, 0, 0, 160))
    if akun:
        d.text((46 * K, 36 * K), akun, font=f2, fill=(255, 230, 150, 215))
    _ta_cache["img"] = im
    return im


# posisi berpindah tiap 8 detik (susah dipotong/diburamkan), menghindari teks subtitle di 32% atas
_POSISI_TA = [(0.97, 0.055), (0.03, 0.60), (0.97, 0.78), (0.03, 0.13), (0.97, 0.47), (0.03, 0.88)]


def tempel_tanda_air(frame, f_global):
    im = _gambar_tanda_air()
    blok = FPS * 8
    i, sisa = divmod(f_global, blok)
    px, py = _POSISI_TA[i % len(_POSISI_TA)]
    x = int(px * LW - (im.width if px > 0.5 else 0))
    y = int(py * LH)
    pudar = min(1.0, sisa / (FPS * 0.4), (blok - sisa) / (FPS * 0.4))   # muncul/hilang halus saat pindah
    if pudar < 1.0:
        k = round(pudar * 4) / 4
        kunci = ("pudar", k)
        if kunci not in _ta_cache:
            c = im.copy()
            c.putalpha(c.getchannel("A").point(lambda v: int(v * k)))
            _ta_cache[kunci] = c
        im = _ta_cache[kunci]
        if k == 0:
            return
    frame.alpha_composite(im, (max(0, x), max(0, y)))


# ================================================================ MOTOR (ojol)
_motor_cache = {}


def _gambar_motor(lebar, warna):
    """Motor matic tampak samping (tanpa roda; roda digambar terpisah supaya bisa berputar)."""
    kunci = (lebar, warna)
    if kunci in _motor_cache:
        return _motor_cache[kunci]
    k = lebar / 400.0
    W_, H_ = int(400 * k), int(250 * k)
    im = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * k, (y + 20) * k) for x, y in pts]
    gelap = tuple(int(c * 0.55) for c in warna)
    garis = (25, 25, 30)
    d.polygon(P([(215, 70), (330, 70), (372, 104), (360, 150), (250, 150), (220, 118)]), fill=warna, outline=garis, width=max(2, int(4 * k)))   # bodi belakang
    d.polygon(P([(110, 128), (236, 128), (240, 152), (112, 152)]), fill=(70, 70, 78), outline=garis, width=max(2, int(3 * k)))   # pijakan kaki
    d.polygon(P([(70, 30), (110, 26), (126, 76), (142, 152), (100, 152), (56, 110)]), fill=warna, outline=garis, width=max(2, int(4 * k)))      # bodi depan
    d.rounded_rectangle(P([(205, 52), (345, 52), (345, 76), (205, 76)])[0] + P([(345, 76)])[0], radius=int(12 * k), fill=(30, 28, 32))  # jok
    d.line(P([(240, 100), (350, 100)]), fill=gelap, width=max(2, int(5 * k)))                               # garis bodi
    d.polygon(P([(365, 84), (385, 92), (380, 110), (362, 104)]), fill=(220, 40, 40), outline=garis)         # lampu belakang
    d.ellipse(P([(36, 52), (66, 82)]), fill=(255, 245, 190), outline=garis, width=max(1, int(3 * k)))     # lampu depan
    d.line(P([(92, 30), (78, -0), (60, -6)]), fill=(40, 40, 45), width=max(3, int(9 * k)))                 # setang
    d.line(P([(92, 30), (112, 2)]), fill=(40, 40, 45), width=max(2, int(6 * k)))
    d.ellipse(P([(104, -10), (124, 6)]), fill=(150, 200, 230), outline=garis)                              # spion
    d.rectangle(P([(300, 150), (372, 158)]), fill=(150, 150, 155), outline=garis)                           # knalpot
    d.rectangle(P([(330, 112), (372, 126)]), fill=(250, 250, 250), outline=garis)                           # plat nomor
    _motor_cache[kunci] = im
    return im


def _plat(m, k, arah):
    """Tulisan plat nomor ditulis SETELAH gambar dibalik supaya tidak terbalik."""
    kunci = ("plat", m.width, arah)
    if kunci not in _motor_cache:
        m = m.copy()
        try:
            f = ImageFont.truetype(FONT, max(8, int(11 * k)))
            x = (334 if arah < 0 else 400 - 370) * k
            ImageDraw.Draw(m).text((x, 132 * k), "B 4NG", font=f, fill=(20, 20, 20))
        except Exception:
            pass
        _motor_cache[kunci] = m
    return _motor_cache[kunci]


def _gambar_roda(diam):
    kunci = ("roda", diam)
    if kunci not in _motor_cache:
        im = Image.new("RGBA", (diam, diam), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((0, 0, diam - 1, diam - 1), fill=(28, 28, 30))
        d.ellipse((diam * 0.22, diam * 0.22, diam * 0.78, diam * 0.78), fill=(170, 170, 178), outline=(60, 60, 64), width=2)
        for a in range(0, 360, 72):
            r = math.radians(a)
            d.line((diam / 2, diam / 2, diam / 2 + math.cos(r) * diam * 0.27, diam / 2 + math.sin(r) * diam * 0.27),
                   fill=(70, 70, 76), width=max(2, diam // 16))
        d.ellipse((diam * 0.42, diam * 0.42, diam * 0.58, diam * 0.58), fill=(90, 90, 96))
        _motor_cache[kunci] = im
    return _motor_cache[kunci]


def tempel_motor(frame, x, kaki_y, tinggi, arah, putar_roda, warna, jalan, t):
    """Tempel motor + roda berputar + asap knalpot. (x, kaki_y) = tengah bawah motor."""
    lebar = int(tinggi * 1.08)
    m = _gambar_motor(lebar, warna)
    if arah > 0:   # gambar asli menghadap kiri; melaju ke kanan -> dibalik
        m = m.transpose(Image.FLIP_LEFT_RIGHT)
    k = lebar / 400.0
    m = _plat(m, k, arah)
    diam = int(104 * k)
    roda = _gambar_roda(diam).rotate(-putar_roda * arah % 360, resample=Image.BICUBIC)
    x0, y0 = int(x - m.width / 2), int(kaki_y - 244 * k)
    bs = bayangan(lebar * 1.0)
    frame.paste(bs, (int(x - bs.width / 2), int(kaki_y - bs.height / 2)), bs)
    for rx in (85, 315):   # roda di belakang bodi (spakbor menutupi bagian atas roda)
        cx = x0 + (rx if arah < 0 else 400 - rx) * k
        frame.alpha_composite(roda, (int(cx - diam / 2), int(y0 + 192 * k - diam / 2)))
    frame.alpha_composite(m, (x0, y0))
    titik = lambda u, v: (x0 + (u if arah < 0 else 400 - u) * k, y0 + v * k)   # koordinat gambar motor -> layar
    # asap knalpot
    ex = x0 + (0.04 if arah > 0 else 0.96) * m.width        # knalpot di belakang
    for j in range(3):
        u = ((t * (2.2 if jalan else 1.0)) + j / 3) % 1
        rr = int(6 + u * 22)
        a = int(150 * (1 - u))
        asap = Image.new("RGBA", (rr * 2, rr * 2), (0, 0, 0, 0))
        ImageDraw.Draw(asap).ellipse((0, 0, rr * 2 - 1, rr * 2 - 1), fill=(200, 200, 205, a))
        frame.alpha_composite(asap, (int(ex - arah * u * 60 - rr), int(y0 + 168 * k - u * 30 - rr)))
    return {"titik": titik, "k": k, "arah": arah}


_ukuran_badan = {}


def tempel_pengendara(frame, im, ax, ay, rupa, geom, belakang=False, alpha=1.0, tint=None):
    """Tokoh DUDUK di jok: badan atas (dipotong di pinggul) + paha ke depan + betis turun ke pijakan."""
    if geom is None:
        return
    titik, k, arah = geom["titik"], geom["k"], geom["arah"]
    bb = im.getbbox() or (0, 0, im.width, im.height)
    tinggi_fig = ay - bb[1]
    potong = int(ay - tinggi_fig * 0.17)                     # garis pinggul (kaki ±17% tinggi badan)
    atas = im.crop((0, 0, im.width, potong + 4))
    if tint:
        atas = atas.point(_lut_tint(tuple(round(float(t_), 3) for t_ in tint)))
    # titik pinggul, lutut, telapak (koordinat gambar motor 400x250)
    if belakang:
        pinggul, lutut, kaki = titik(318, 74), titik(266, 92), titik(262, 150)
    else:
        pinggul, lutut, kaki = titik(244, 80), titik(170, 88), titik(152, 146)
    tebal = max(6, int(tinggi_fig * 0.075))
    warna_c = rupa.get("sarung") or (rupa.get("baju") if rupa.get("gaun") else rupa.get("celana")) or "#2B3A55"
    warna_s = rupa.get("sepatu") or "#3E2723"
    try:
        from PIL import ImageColor as _IC
        wc = _IC.getrgb(warna_c) if isinstance(warna_c, str) else tuple(warna_c)
        ws = _IC.getrgb(warna_s) if isinstance(warna_s, str) else tuple(warna_s)
    except Exception:
        wc, ws = (43, 58, 85), (62, 39, 35)
    if tint:
        wc = tuple(int(c * t_) for c, t_ in zip(wc[:3], tint))
        ws = tuple(int(c * t_) for c, t_ in zip(ws[:3], tint))
    lapis = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lapis)
    gelap = tuple(int(c * 0.55) for c in wc[:3])
    for geser, kali in ((-arah * tebal * 0.35, 0.8), (0, 1.0)):   # kaki jauh (lebih gelap) lalu kaki dekat
        w_ = tuple(int(c * kali) for c in wc[:3])
        P = lambda q: (q[0] + geser, q[1])
        d.line([P(pinggul), P(lutut)], fill=gelap, width=tebal + 6, joint="curve")
        d.line([P(lutut), P(kaki)], fill=gelap, width=tebal + 4, joint="curve")
        d.line([P(pinggul), P(lutut)], fill=w_, width=tebal, joint="curve")
        d.line([P(lutut), P(kaki)], fill=w_, width=tebal - 2, joint="curve")
        d.ellipse((P(lutut)[0] - tebal / 2, P(lutut)[1] - tebal / 2, P(lutut)[0] + tebal / 2, P(lutut)[1] + tebal / 2), fill=w_)
        fx, fy = P(kaki)
        d.ellipse((fx - tebal * (0.9 if arah < 0 else 0.4) - tebal * 0.5, fy - tebal * 0.45,
                   fx + tebal * (0.9 if arah > 0 else 0.4) + tebal * 0.5, fy + tebal * 0.45),
                  fill=ws[:3], outline=(20, 15, 12), width=2)                       # sepatu/sandal
    if alpha < 1:
        lapis.putalpha(lapis.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(lapis)
    # badan atas: pinggul tepat di jok
    x_ = int(pinggul[0] - ax)
    y_ = int(pinggul[1] - potong + tebal * 0.3)
    if alpha < 1:
        atas = atas.copy()
        atas.putalpha(atas.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(atas, (x_, y_)) if x_ >= 0 and y_ >= 0 else frame.paste(atas, (x_, y_), atas)


class Suasana:
    """Gerak suasana otomatis di setiap latar supaya tidak terlihat seperti foto diam:
    kunang-kunang (luar, malam, horor), debu melayang di cahaya (dalam ruangan),
    daun berguguran (luar, siang/senja), kelip lampu (dalam ruangan seram)."""

    def __init__(self, tema, meta, seed):
        r = random.Random(seed)
        luar, langit = bool(meta.get("luar")), (meta.get("langit") or "")
        seram = tema not in TEMA_CERAH and langit in ("malam", "subuh", "")
        if luar and seram:
            self.jenis = "kunang"
        elif luar and langit in ("siang", "senja", "mendung"):
            self.jenis = "daun"
        elif luar:
            self.jenis = "kunang" if tema not in TEMA_CERAH else "daun"
        else:
            self.jenis = "debu"
        self.kelip = (not luar) and seram
        n = {"kunang": 16, "daun": 9, "debu": 26}[self.jenis]
        self.p = [{"x": r.uniform(0, LW), "y": r.uniform(LH * 0.25, LH * 0.95), "fase": r.uniform(0, 6.3),
                   "v": r.uniform(0.6, 1.4), "uk": r.uniform(0.6, 1.3), "w": r.choice((0, 1, 2))} for _ in range(n)]
        self.sprite = {}
        if self.jenis == "kunang":
            for i, warna in enumerate(((210, 255, 120), (255, 240, 140), (170, 255, 200))):
                self.sprite[i] = self._cahaya(int(16 * K), warna)
        elif self.jenis == "debu":
            for i in range(3):
                self.sprite[i] = self._cahaya(int(7 * K), (255, 236, 200), lemah=True)
        else:
            for i, warna in enumerate(((120, 160, 60), (200, 140, 50), (170, 90, 40))):
                self.sprite[i] = self._daun(warna)

    def _redup(self, w, tingkat):   # 5 tingkat terang, disimpan supaya cepat
        kunci = (w, tingkat)
        if kunci not in self.sprite:
            sp = self.sprite[w].copy()
            k = (tingkat + 1) / 5
            sp.putalpha(sp.getchannel("A").point(lambda v: int(v * k)))
            self.sprite[kunci] = sp
        return self.sprite[kunci]

    @staticmethod
    def _cahaya(rad, warna, lemah=False):
        uk = rad * 4
        im = Image.new("RGBA", (uk, uk), warna + (0,))
        d = ImageDraw.Draw(im)
        d.ellipse((uk / 2 - rad * 0.35, uk / 2 - rad * 0.35, uk / 2 + rad * 0.35, uk / 2 + rad * 0.35),
                  fill=warna + (150 if lemah else 255,))
        glow = im.filter(ImageFilter.GaussianBlur(rad * 0.7))
        a = np.asarray(glow).copy()
        a[..., 3] = np.clip(a[..., 3].astype(np.int32) * (2 if lemah else 4), 0, 120 if lemah else 255)
        glow = Image.fromarray(a, "RGBA")
        glow.alpha_composite(im.filter(ImageFilter.GaussianBlur(1)))
        return glow

    @staticmethod
    def _daun(warna):
        u = K
        im = Image.new("RGBA", (int(26 * u), int(26 * u)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((5 * u, 9 * u, 21 * u, 17 * u), fill=warna + (230,), outline=tuple(int(c * 0.6) for c in warna) + (230,))
        d.line((6 * u, 13 * u, 22 * u, 13 * u), fill=tuple(int(c * 0.6) for c in warna) + (200,), width=max(1, int(u)))
        return im

    def gambar(self, frame, t, f_global):
        for q in self.p:
            if self.jenis == "kunang":     # terbang berkelok, menyala-redup
                x = q["x"] + (math.sin(t * 0.7 * q["v"] + q["fase"]) * 60 + t * 6 * q["v"]) * K
                y = q["y"] + math.sin(t * 1.1 * q["v"] + q["fase"] * 2) * 34 * K
                nyala = 0.5 + 0.5 * math.sin(t * 2.6 * q["v"] + q["fase"])
                if nyala < 0.15:
                    continue
                sp = self._redup(q["w"], min(4, int(nyala * 5)))
            elif self.jenis == "debu":     # melayang sangat pelan
                x = q["x"] + math.sin(t * 0.3 * q["v"] + q["fase"]) * 30 * K
                y = (q["y"] - t * 9 * K * q["v"]) % (LH * 0.8) + LH * 0.15
                sp = self.sprite[q["w"]]
            else:                          # daun jatuh miring sambil berputar
                y = (q["y"] - LH * 0.3 + t * 70 * K * q["v"]) % (LH * 1.1) - LH * 0.05
                x = (q["x"] + (t * 30 * q["v"] + math.sin(t * 1.6 + q["fase"]) * 40) * K) % LW
                sp = self.sprite[q["w"]].rotate((t * 120 * q["v"] + q["fase"] * 57) % 360)
            x %= LW
            frame.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))
        if self.kelip and (f_global % 97) in (0, 2, 5):   # lampu sesekali berkedip
            frame.alpha_composite(Image.new("RGBA", (LW, LH), (0, 0, 0, 70)))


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
                              "v": r.uniform(4, 16) * K * (1 + lebar / LW)})
        self.bintang = [(r.uniform(0, LW), r.uniform(0, LH * 0.25), r.uniform(0, 6.28), r.choice((1, 2)) * K)
                        for _ in range(45)] if self.langit in ("malam", "subuh") else []
        self.bulan = (r.uniform(0.18, 0.82) * LW, LH * r.uniform(0.07, 0.14)) if self.langit == "malam" else None
        self.burung = [(r.uniform(0, 1), LH * r.uniform(0.08, 0.22), r.uniform(25, 45) * K)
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
                if K != 1:   # digambar ulang di ukuran besar supaya tepinya tetap tajam
                    u = 240 * K
                    im2 = Image.new("RGBA", (int(u), int(u)), (0, 0, 0, 0))
                    ImageDraw.Draw(im2).ellipse([40 * K, 40 * K, 200 * K, 200 * K], fill=(255, 245, 200, 90))
                    im2 = im2.filter(ImageFilter.GaussianBlur(28 * K))
                    dd = ImageDraw.Draw(im2)
                    dd.ellipse([82 * K, 82 * K, 158 * K, 158 * K], fill=(250, 245, 220, 255))
                    dd.ellipse([96 * K, 92 * K, 112 * K, 108 * K], fill=(225, 220, 195, 255))
                    dd.ellipse([124 * K, 118 * K, 138 * K, 132 * K], fill=(225, 220, 195, 255))
                    im = im2
                self._bulan_img = im
            bx, by = self.bulan
            frame.alpha_composite(self._bulan_img, (int(bx - self._bulan_img.width / 2), int(by - self._bulan_img.height / 2)))
        for b in self.burung:
            x0, y, v = b
            x = (x0 * (LW + 200 * K) + t * v) % (LW + 200 * K) - 100 * K
            kepak = math.sin(t * 10 + x0 * 9) * 6 * K
            d.line([(x - 12 * K, y - kepak), (x, y), (x + 12 * K, y - kepak)], fill=(30, 30, 40, 220), width=int(3 * K))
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
        for _ in range(int(panjang / (28 * K))):
            x += r.uniform(-26, 26) * K
            y += r.uniform(18, 34) * K
            titik.append((x, y))
            if kedalaman < 2 and r.random() < 0.18:
                cabang(x, y, panjang * 0.45, max(1, tebal - 2), kedalaman + 1)
        d.line(titik, fill=(200, 210, 255, 255), width=int((tebal + 8) * K))
        d.line(titik, fill=(255, 255, 255, 255), width=int(tebal * K))

    cabang(r.uniform(0.2, 0.8) * LW, -10, LH * r.uniform(0.35, 0.5), 5, 0)
    glow = im.filter(ImageFilter.GaussianBlur(14 * K))
    return Image.alpha_composite(glow, im)


# ================================================================ SUBTITLE & KARTU
_font_cache = {}


def font(ukuran):
    if ukuran not in _font_cache:
        _font_cache[ukuran] = ImageFont.truetype(FONT, ukuran)
    return _font_cache[ukuran]


_AKHIR_KALIMAT = (".", "!", "?", "…", "?!", "!?")


def kelompok_sub(kata_waktu, maks=3):
    """Bagi kata jadi potongan subtitle (maks 3 kata) yang MENGIKUTI KALIMAT: potongan tidak pernah
    menyeberang titik/tanda seru/tanya, jadi tidak ada lagi 'Salah total! Kata' yang terbaca ngawur.
    Koma juga jadi titik potong kalau potongannya sudah 2 kata. Sisa 1 kata di akhir kalimat digabung
    ke potongan sebelumnya (maks 4 kata) supaya tidak ada kata yang menggantung sendirian."""
    kalimat, kini = [], []
    for k in kata_waktu:
        kini.append(k)
        if str(k[0]).rstrip("\"')»”").endswith(_AKHIR_KALIMAT):
            kalimat.append(kini)
            kini = []
    if kini:
        kalimat.append(kini)
    hasil = []
    for kal in kalimat:
        grup, bagian = [], []
        for k in kal:
            bagian.append(k)
            if len(bagian) >= maks or (len(bagian) >= 2 and str(k[0]).endswith((",", ";", ":"))):
                grup.append(bagian)
                bagian = []
        if bagian:
            if len(bagian) == 1 and grup and len(grup[-1]) < maks + 1:
                grup[-1] = grup[-1] + bagian
            else:
                grup.append(bagian)
        hasil.extend(grup)
    return hasil


def gambar_teks(kata_warna, ukuran=52, aktif=-1):
    """kata_warna: [(kata, warna)] -> gambar RGBA. aktif = indeks kata yang sedang diucapkan
    (diberi kotak sorot seperti subtitle karaoke)."""
    ukuran = int(ukuran * K)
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
    img = Image.new("RGBA", (LW, tinggi_baris * len(baris) + int(20 * K)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, b in enumerate(baris):
        total = sum(w for _, _, w, _ in b) + spasi * (len(b) - 1)
        x = (LW - total) / 2
        for kata, warna, w, j in b:
            y = 8 * K + i * tinggi_baris
            if j == aktif:  # kotak sorot kata yang sedang diucapkan
                sorot = (255, 196, 0) if warna != KUNING else (255, 90, 90)
                d.rounded_rectangle([x - 10 * K, y + 2 * K, x + w + 10 * K, y + ukuran * 1.12], radius=int(14 * K),
                                    fill=sorot + (255,), outline=(20, 20, 24), width=int(4 * K))
                d.text((x, y), kata, font=f, fill=(25, 22, 20), stroke_width=max(1, int(K)), stroke_fill=(25, 22, 20))
            else:
                d.text((x, y), kata, font=f, fill=warna, stroke_width=int(5 * K), stroke_fill=(10, 10, 14))
            x += w + spasi
    return img


def gambar_kartu(teks):
    f, fk = font(int(34 * K)), font(int(24 * K))
    baris = []
    for bagian in str(teks).replace("\\n", "\n").split("\n"):
        kata, skr = bagian.split(), ""
        for k in kata:
            uji = (skr + " " + k).strip()
            if f.getlength(uji) > 330 * K and skr:
                baris.append(skr)
                skr = k
            else:
                skr = uji
        baris.append(skr)
    baris = baris[:5]
    h = int((40 + len(baris) * 46) * K)
    img = Image.new("RGBA", (int(400 * K), h + int(12 * K)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([6 * K, 8 * K, 396 * K, h + 8 * K], int(22 * K), fill=(0, 0, 0, 90))
    d.rounded_rectangle([0, 0, 390 * K, h], int(22 * K), fill=(24, 26, 34, 235), outline=(90, 95, 110), width=int(2 * K))
    for i, b in enumerate(baris):
        d.text((24 * K, (22 + i * 46) * K), b, font=f, fill=(255, 255, 255) if i else KUNING)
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
        f = font(int(44 * K))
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
        lebar = int(max(f.getlength(b) for b in baris) + 70 * K)
        tinggi = int((40 + 62 * len(baris)) * K)
        im = Image.new("RGBA", (lebar + int(10 * K), tinggi + int(10 * K)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([8 * K, 10 * K, lebar + 8 * K, tinggi + 8 * K], int(28 * K), fill=(0, 0, 0, 110))
        d.rounded_rectangle([0, 0, lebar, tinggi], int(28 * K), fill=(20, 22, 30, 235), outline=warna, width=int(4 * K))
        for i, b in enumerate(baris):
            w = f.getlength(b)
            d.text(((lebar - w) / 2, (22 + i * 62) * K), b, font=f, fill=warna, stroke_width=int(2 * K), stroke_fill=(0, 0, 0))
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
        frame.paste(im, (int((LW - im.width) / 2), int(y - im.height / 2 + 60 * K)), im)

    def adegan(self, a, latar, n_frame, mulut, kata_waktu, tulis, no=0, judul=None, outro=False,
               fade_in=False, fade_out=False):
        """a: dict adegan; latar: dict lebar/sedang/dekat; kata_waktu: [(kata, warna, mulai, selesai)]."""
        shot = a.get("shot")
        shot = {"close": "dekat", "medium": "sedang", "wide": "lebar"}.get(shot, shot)
        if shot not in SHOT:
            shot = URUT_SHOT[no % len(URUT_SHOT)]
        if any(isinstance(o, dict) and o.get("aksi") in ("naik_motor", "bonceng") for o in (a.get("tokoh") or [])):
            shot = "lebar"     # motor butuh ruang: selalu shot lebar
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
        for grup in kelompok_sub(kata_waktu):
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
            jenis = meta.get("langit") or ("malam" if self.tema not in TEMA_CERAH else "siang")
            if petir or "hujan" in efek:
                jenis = "mendung" if jenis != "malam" else "malam"
            langit = Langit(jenis, hash((a.get("latar"), no)) & 0xFFFF)
            if meta.get("ai"):
                langit.bulan = None   # cegah 2 bulan dalam satu adegan
        petir_img = gambar_petir(no * 31 + 7) if petir else None
        suasana = None
        if not a.get("teaser") and "hujan" not in efek:
            try:
                suasana = Suasana(self.tema, meta, hash((a.get("latar"), no)) & 0xFFFF)
            except Exception as e:
                print("Suasana latar dilewati:", e, flush=True)
        ada_hantu = self.tema not in TEMA_CERAH and any(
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
        cahaya = cahaya_latar(bg) if self.tema != "kisah" else None     # Cerita Kartun: arah & warna cahaya latar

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
            if suasana is not None:
                suasana.gambar(frame, t + no * 2.0, self.f_global)

            # --- karakter
            posisi_bicara = next((POSISI.get(o.get("posisi"), 0.5) for o in tokoh
                                  if bicara and karakter.cari(o.get("nama")) is bicara), None)
            pengendara = next((o for o in tokoh if o.get("aksi") == "naik_motor"), None)
            tinggi_motor = LH * t_skala
            motor_digambar, geom = False, None
            urutan = sorted(range(len(tokoh)), key=lambda i: 0 if tokoh[i].get("aksi") == "bonceng" else 1)
            for t_i in urutan:
                tk = tokoh[t_i]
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
                if aksi == "bonceng" and not pengendara:
                    aksi = "naik_motor"          # tidak ada pengendara -> dia sendiri yang menyetir
                if aksi in ("naik_motor", "bonceng") and (rupa.get("hantu") or dekat):
                    aksi = "diam"                # hantu tidak naik motor; close-up tidak muat motor
                ek = tk.get("ekspresi") if tk.get("ekspresi") in boneka.EKSPRESI else "normal"
                bicara_ini = bicara is k
                buka = mulut[f] if bicara_ini and f < len(mulut) else 0
                fk = (g + t_i * 37) % 86
                kedip = (1, 2, 2, 1)[fk] if fk < 4 else 0
                gk = gerak_tokoh(tk, rupa, aksi, t, p, bicara_ini, g, t_i, varian=no, buka=buka,
                                 posisi_lawan=None if bicara_ini else posisi_bicara)
                if rupa.get("tangan_lurus") and aksi not in ("jatuh",):  # vampir China: tangan lurus
                    gk["pose"]["lk"] = 88 + math.sin(t * 3) * 3
                    gk["pose"]["lr"] = 88 - math.sin(t * 3) * 3
                if gk["alpha"] <= 0.01:
                    continue
                if aksi == "bonceng" and pengendara is not None:   # duduk di motor yang sama dengan pengendara
                    gp = gerak_tokoh(pengendara, {}, "naik_motor", t, p, False, g, 0)
                    gk["x"] = gp["x"]
                    gk["dy"] = gp["dy"]
                    gk["motor"] = dict(gp["motor"], bonceng=True)
                kecil = (rupa.get("skala") or 0.68) if rupa.get("kecil") and not dekat else 1.0   # anak / tuyul
                if dekat and rupa.get("skala"):
                    kecil = 0.6   # tuyul tetap terlihat mungil walau close-up
                if rupa.get("besar") and not dekat:
                    kecil = 1.35 if rupa.get("bulu") else 1.15   # genderuwo menjulang tinggi
                if shot == "sedang" and len(tokoh) >= 2:
                    kecil *= 0.92          # 2 tokoh berdampingan: sedikit mundur supaya tidak bertumpuk
                tinggi = int(LH * t_skala * kecil)
                x = LW * gk["x"]
                if shot == "sedang" and len(tokoh) == 2 and aksi in ("diam", "lambai", "tunjuk", "kaget",
                                                                       "gemetar", "joget"):
                    x = LW * (0.30 if t_i == 0 else 0.70)
                if aksi not in ("masuk", "keluar", "jalan", "lari", "jatuh", "naik_motor", "bonceng") and (shot == "lebar" or len(tokoh) == 1):
                    batas = min(0.40, 0.165 * tinggi / LW + 0.03)   # setengah lebar badan + sedikit jarak
                    x = min(LW * (1 - batas), max(LW * batas, x))
                kaki_y = LH * t_kaki
                if rupa.get("skala") and shot == "dekat":
                    kaki_y = LH * 0.90   # tokoh mungil berdiri di tanah, seluruh badannya terlihat
                y = kaki_y + gk["dy"] * tinggi
                motor = gk.get("motor")
                if gk["bayangan"] and (not dekat or rupa.get("skala")):
                    bw = tinggi * 0.42 * gk["skala"]
                    bs = bayangan(bw)
                    frame.paste(bs, (int(x - bs.width / 2), int(kaki_y - bs.height / 2)), bs)
                # mata melirik: pendengar melihat ke yang bicara, yang bicara melihat lawan bicaranya
                lirik = 0
                if len(tokoh) > 1 and not dekat:
                    if bicara_ini:
                        lain = [POSISI.get(o.get("posisi"), 0.5) for o in tokoh if o is not tk]
                        lirik = (1 if lain[0] > gk["x"] else -1) if lain else 0
                    elif posisi_bicara is not None:
                        lirik = 1 if posisi_bicara > gk["x"] + 0.02 else -1 if posisi_bicara < gk["x"] - 0.02 else 0
                if k.get("gaya3d") and warga3d:     # tokoh "Kisah 3D"
                    x += LW * _hidup_3d(gk, aksi, gk["ekspresi"] or ek, t, t_i, k["nama"], bicara_ini, buka)
                    kedip = _kedip_3d(t + no * 7.3, t_i, k["nama"])
                    im, ax, ay = warga3d.tokoh(k["nama"], gk["ekspresi"] or ek, buka, kedip, tinggi, gk["pose"], lirik)
                    if gk["bayangan"] and not dekat and not gk.get("motor") and abs(gk["dy"]) < 0.02:
                        bj, bx_, by_ = bayang_jatuh(im, ax, ay, 0.34 if self.tema == "kisah" else 0.3)
                        sk = gk["skala"]
                        if sk != 1.0:
                            bj = bj.resize((max(1, int(bj.width * sk)), max(1, int(bj.height * sk))), Image.BILINEAR)
                            bx_, by_ = bx_ * sk, by_ * sk
                        frame.paste(bj, (int(x - bx_), int(kaki_y - by_)), bj)
                else:
                    if not rupa.get("hantu") and not rupa.get("tangan_lurus"):   # Cerita Kartun: tokoh manusia lebih hidup
                        x += LW * _hidup_3d(gk, aksi, gk["ekspresi"] or ek, t, t_i, k["nama"], bicara_ini, buka)
                        kedip = _kedip_3d(t + no * 7.3, t_i, k["nama"])
                    im, ax, ay = boneka.tokoh(k["nama"], gk["ekspresi"] or ek, buka, kedip, tinggi, gk["pose"], lirik,
                                              halus=True)
                    if cahaya and not rupa.get("hantu") and not gk.get("motor"):
                        bb_ = im.getbbox()
                        if bb_:                   # buang ruang kosong supaya efek cahaya cepat
                            im, ax, ay = im.crop(bb_), ax - bb_[0], ay - bb_[1]
                        # arah cahaya dari tokoh ke sumber cahaya di latar (jendela/lampu/bulan)
                        lx, ly = cahaya[0] - ox, cahaya[1] - oy
                        vx, vy = lx - x, ly - (y - tinggi * 0.6)
                        nrm = math.hypot(vx, vy) or 1.0
                        vx, vy = vx / nrm, vy / nrm
                        if gk["alpha"] > 0.5 and (not dekat or rupa.get("skala")):
                            bj, bx_, by_ = bayang_lembut(im, ax, ay, vx, vy, gk["skala"])
                            tempel_bayang(frame, bj, x - bx_, y - by_)
                            kk_ = kontak_kaki(tinggi * 0.3 * gk["skala"])
                            tempel_bayang(frame, kk_, x - kk_.width / 2, kaki_y - kk_.height * 0.55)
                        im = rim_light(im, vx, vy, cahaya[2], cahaya[3])
                seram = bool(rupa.get("hantu")) or str(rupa.get("wajah", {}).get("mata", "")).startswith("seram")
                alpha_t, tint_t = gk["alpha"], tint
                if seram and self.tema not in TEMA_CERAH:
                    # aura berdenyut + kadang "glitch" (bergeser & tembus pandang) seperti gangguan sinyal
                    denyut = 0.65 + 0.35 * math.sin(t * 5 + t_i)
                    au, aax, aay = aura_hantu(k["nama"], tinggi)
                    tempel_tokoh(frame, au, aax, aay, x, y, gk["putar"], gk["skala"], alpha_t * denyut)
                    if random.random() < 0.05:
                        x += random.choice((-1, 1)) * random.uniform(8, 18)
                        alpha_t *= 0.55
                    tint_t = None  # hantu tidak ikut redup, justru terlihat pucat menyala
                if motor and not motor["jalan"]:      # motor berhenti: pastikan seluruh motor masuk layar
                    setengah = tinggi_motor * 1.08 / 2 + 8
                    x = min(LW - setengah, max(setengah, x))
                if motor:
                    # DUDUK di motor: motor digambar sekali, lalu kaki (paha & betis menekuk) + badan atas
                    if not motor_digambar:
                        kp = karakter.cari(pengendara["nama"]) if pengendara else k
                        warna_m = (46, 160, 80) if (kp or k)["rupa"].get("pakaian") == "jaket_ojol" else (200, 45, 45)
                        geom = tempel_motor(frame, x, y, tinggi_motor, motor["arah"], motor["putar_roda"],
                                            warna_m, motor["jalan"], t)
                        motor_digambar = True
                    tempel_pengendara(frame, im, ax, ay, rupa, geom, belakang=bool(motor.get("bonceng")),
                                      alpha=alpha_t, tint=tint_t)
                else:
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

            if kartu and self.tema == "kisah":   # Kisah 3D: kartu tempat/waktu tidak menabrak subtitle & judul
                if not (judul and t < 2.6):
                    frame.paste(kartu, ((LW - kartu.width) // 2, int(LH * 0.13)), kartu)
            elif kartu:
                ky = int(LH * (0.275 if judul else 0.13))   # adegan berjudul: kartu tetap di bawah judul (tidak melompat)
                frame.paste(kartu, ((LW - kartu.width) // 2, ky), kartu)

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
                self._tempel_kartu_besar(frame, re.sub(r'[^\w\s.,!?\'"()%&:+\-]', '', judul).strip(), t, 2.6, int(LH * 0.16), KUNING)
            if outro and t > (n_frame / FPS) - 2.8:
                self._tempel_kartu_besar(frame, "FOLLOW buat cerita\nseru lainnya!", t - (n_frame / FPS - 2.8),
                                         2.8, int(LH * 0.16), (255, 255, 255))

            # --- watermark nama channel
            if config.NAMA_CHANNEL:
                if not hasattr(self, "_wm"):
                    f_wm = font(int(26 * K))
                    w_wm = int(f_wm.getlength(config.NAMA_CHANNEL) + 20 * K)
                    self._wm = Image.new("RGBA", (w_wm, int(40 * K)), (0, 0, 0, 0))
                    ImageDraw.Draw(self._wm).text((10 * K, 4 * K), config.NAMA_CHANNEL, font=f_wm,
                                                  fill=(255, 255, 255, 150), stroke_width=2,
                                                  stroke_fill=(0, 0, 0, 120))
                frame.alpha_composite(self._wm, (int(18 * K), int(LH * 0.065)))

            # --- transisi antar tempat (fade hitam)
            gelap = 0.0
            if fade_in and f < 8:
                gelap = 1 - f / 8
            if fade_out and f >= n_frame - 6:
                gelap = max(gelap, (f - (n_frame - 6) + 1) / 6)
            if gelap > 0:
                frame.alpha_composite(Image.new("RGBA", (LW, LH), (0, 0, 0, int(255 * min(1, gelap)))))

            if TANDA_AIR:
                tempel_tanda_air(frame, self.f_global)
            tulis((frame if frame.mode == "RGBA" else frame.convert("RGBA")).tobytes())
            self.f_global += 1


def mulai_ffmpeg(audio, musik, out):
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{LW}x{LH}", "-r", str(FPS), "-i", "-",
           "-i", str(audio)]
    if musik:
        # musik otomatis mengecil saat ada suara (ducking), lalu naik lagi saat hening
        cmd += ["-stream_loop", "-1", "-i", str(musik), "-filter_complex",
                "[0:v]" + _VF + "[v];"
                "[1:a]volume=0.84,asplit=2[s1][s2];[2:a]volume=0.30[m0];"
                "[m0][s1]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=450[md];"
                "[s2][md]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                "alimiter=limit=0.89:attack=8:release=200:asc=1:level=false[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-vf", _VF,
                "-af", "alimiter=limit=0.89:attack=8:release=200:asc=1:level=false", "-map", "0:v", "-map", "1:a"]
    cmd += ["-aspect", "9:16"] + ENC + [
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# ================================================================ RENDER PARALEL
def jumlah_cpu():
    """Jumlah CPU yang benar-benar boleh dipakai container (Railway membatasi lewat cgroup)."""
    try:
        kuota, periode = open("/sys/fs/cgroup/cpu.max").read().split()[:2]
        if kuota != "max":
            return max(1, int(int(kuota) / int(periode)))
    except Exception:
        pass
    try:
        return max(1, len(_os.sched_getaffinity(0)))
    except Exception:
        return _os.cpu_count() or 1




def mulai_segmen(out):
    """ffmpeg untuk 1 potongan video (tanpa suara). Potongan-potongan nanti digabung tanpa encode ulang."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{LW}x{LH}",
           "-r", str(FPS), "-i", "-", "-vf", _VF] + ENC + ["-threads", "2", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def segmen_gambar(gambar, out, detik=0.5):
    """Potongan video diam dari 1 gambar (dipakai untuk sampul di akhir video)."""
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(gambar), "-t", str(detik),
                    "-r", str(FPS), "-vf", "scale=1080:1920:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1"]
                   + ENC + [str(out)], check=True, timeout=120)
    return out


def gabung_segmen(segmen, audio, musik, out, tunda=0):
    """Gabung potongan video + suara (+ musik dengan ducking) jadi video akhir."""
    _geser = f"adelay={int(tunda * 1000)}:all=1," if tunda else ""   # suara mundur sebanyak sampul di awal
    daftar = out.with_suffix(".segmen.txt")
    daftar.write_text("".join(f"file '{p.resolve()}'\n" for p in segmen))
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(daftar), "-i", str(audio)]
    if musik:
        cmd += ["-stream_loop", "-1", "-i", str(musik), "-filter_complex",
                f"[1:a]{_geser}volume=0.84,asplit=2[s1][s2];[2:a]volume=0.30[m0];"
                "[m0][s1]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=450[md];"
                "[s2][md]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                "alimiter=limit=0.89:attack=8:release=200:asc=1:level=false,apad[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-af", f"{_geser}alimiter=limit=0.89:attack=8:release=200:asc=1:level=false,apad", "-map", "0:v", "-map", "1:a"]
    pemilik = config.env("NAMA_CHANNEL", "CERITA WARGA PIXEL")
    cmd += ["-metadata", f"artist={pemilik}", "-metadata", f"copyright=© {pemilik} - dilarang upload ulang",
            "-metadata", f"comment=Karya asli {pemilik} {config.env('AKUN_TIKTOK', '')}".strip()]
    cmd += ["-c:v", "copy", "-aspect", "9:16", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-shortest", str(out)]
    subprocess.run(cmd, check=True, timeout=1800)
    daftar.unlink(missing_ok=True)
