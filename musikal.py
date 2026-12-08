"""Animasi video lagu anak 16:9 (YouTube & Facebook): tokoh bernyanyi (mulut ikut suara), menari ikut
ketukan lagu, lirik karaoke berwarna, kartu judul di awal, kartu penutup di akhir.

Dirender langsung di 1920x1080 (RESOLUSI_ASLI=1, tajam tanpa diperbesar) atau 1280x720 lalu diperbesar.
Semua ukuran ditulis dalam satuan desain 1280x720 lalu dikali K. Dirender paralel per potongan."""
import math
import random
import subprocess
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import boneka
import config
import karakter

K = 1.5 if getattr(config, "RESOLUSI_ASLI", True) else 1.0   # skala dari ukuran desain 1280x720
LW, LH = int(1280 * K), int(720 * K)
FPS = 24
LANTAI = int(612 * K)             # garis kaki tokoh
NAMA_CHANNEL = (getattr(config, "NAMA_CHANNEL_ANAK", "") or config.env("NAMA_CHANNEL", "") or "DRAGON KIDS").upper()
WARNA_TOKOH = {"Kiki": "#FF5E8A", "Bima": "#2E86FF", "Lala": "#9B59B6", "Dafa": "#FF7A2F", "Kak Nina": "#7C5CFF"}
SKALA_TOKOH = {"Kak Nina": 1.0, "Kiki": 0.8, "Bima": 0.82, "Lala": 0.74, "Dafa": 0.78}
TINGGI_DASAR = int(480 * K)       # tinggi gambar tokoh dewasa (px) pada skala 1.0

URL_FONT = "https://github.com/google/fonts/raw/main/ofl/fredoka/Fredoka%5Bwdth%2Cwght%5D.ttf"


# ================================================================ FONT
def _file_font():
    calon = [Path(__file__).with_name("fonts") / "Fredoka.ttf", config.DATA_DIR / "Fredoka.ttf"]
    for p in calon:
        if p.exists() and p.stat().st_size > 10_000:
            return p
    try:
        import requests
        r = requests.get(URL_FONT, timeout=30)
        if r.status_code == 200 and len(r.content) > 10_000:
            calon[1].write_bytes(r.content)
            return calon[1]
    except Exception as e:
        print("Font Fredoka gagal diunduh:", e, flush=True)
    for p in ("/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).exists():
            return Path(p)
    return None


_FONT_PATH = None


def font(ukuran):
    """Ukuran dalam satuan desain (otomatis dikali K)."""
    return _font(max(6, int(round(ukuran * K))))


@lru_cache(maxsize=64)
def _font(ukuran):
    global _FONT_PATH
    if _FONT_PATH is None:
        _FONT_PATH = _file_font() or ""
    if not _FONT_PATH:
        return ImageFont.load_default()
    f = ImageFont.truetype(str(_FONT_PATH), ukuran)
    try:   # Fredoka variable: pakai ketebalan Bold
        f.set_variation_by_name("Bold")
    except Exception:
        pass
    return f


def teks_tepi(d, xy, teks, f, isi="#FFFFFF", tepi="#2B1B3A", lebar=6, anchor="la"):
    d.text(xy, teks, font=f, fill=isi, stroke_width=int(round(lebar * K)), stroke_fill=tepi, anchor=anchor)


# ================================================================ AUDIO: ketukan & level suara
def baca_audio(path, sr=16000):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _stft_mag(a, sr, hop):
    win = 1024
    if len(a) < win:
        a = np.pad(a, (0, win - len(a)))
    n = 1 + (len(a) - win) // hop
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = a[idx] * np.hanning(win)[None, :]
    return np.abs(np.fft.rfft(frames, axis=1)), np.fft.rfftfreq(win, 1 / sr)


def analisis(path, bpm, n_frame):
    """Hasil: (level_vokal per frame 0..1, fungsi ketukan(t)->posisi ketukan, energi per frame 0..1)."""
    sr, hop = 16000, 160                       # 100 frame analisis per detik
    a = baca_audio(path, sr)
    if len(a) < sr:
        return np.zeros(n_frame), (lambda t: t * bpm / 60.0), np.zeros(n_frame)
    mag, fr = _stft_mag(a, sr, hop)
    vok = mag[:, (fr > 300) & (fr < 3400)].sum(axis=1)
    bas = mag[:, (fr > 40) & (fr < 200)].sum(axis=1)
    semua = mag.sum(axis=1) + 1e-6
    # onset (lonjakan energi rendah+tengah) untuk mencari fase ketukan
    flux = np.maximum(0, np.diff(np.log1p(bas + 0.5 * vok), prepend=0))
    best = (-1, bpm, 0.0)
    for b in np.arange(bpm * 0.96, bpm * 1.04, bpm * 0.004):
        per = 100 * 60.0 / b
        for fase in np.arange(0, per, max(1.0, per / 24)):
            pos = np.arange(fase, len(flux) - 1, per).astype(int)
            skor = flux[pos].mean()
            if skor > best[0]:
                best = (skor, b, fase / 100.0)
    _, bpm_asli, fase = best
    ketukan = lambda t: (t - fase) * bpm_asli / 60.0

    def per_frame(x):
        t = np.arange(n_frame) / FPS
        return np.interp(t, np.arange(len(x)) / 100.0, x)

    v = per_frame(vok / semua * np.sqrt(semua))
    ref = np.percentile(v[v > 0], 92) if np.any(v > 0) else 1
    lv = np.clip(v / (ref + 1e-6), 0, 1.3)
    lv = np.convolve(lv, np.ones(2) / 2, mode="same")
    en = per_frame(semua)
    en = np.clip(en / (np.percentile(en, 95) + 1e-6), 0, 1)
    return lv, ketukan, en


# ================================================================ LATAR
def latar_cadangan(kode, seed=0):
    """Latar kartun cerah buatan sendiri (kalau AI gambar gagal): langit, matahari, awan, bukit, bunga.
    Digambar 2x lebih besar dari ukuran desain lalu diperkecil -> tepi halus & tajam di resolusi apa pun."""
    rnd = random.Random(f"{kode}{seed}")
    u = 2
    W, H = (1280 + 160) * u, (720 + 90) * u
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    atas, bawah = (110, 196, 255), (190, 236, 255)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(atas[i] + (bawah[i] - atas[i]) * k) for i in range(3)))
    sx, sy = rnd.randint(140, 1240) * u, rnd.randint(70, 140) * u
    for r, c in ((90, (255, 240, 170)), (64, (255, 214, 64))):
        d.ellipse([sx - r * u, sy - r * u, sx + r * u, sy + r * u], fill=c)
    for _ in range(5):
        cx, cy, s = rnd.randint(0, 1440) * u, rnd.randint(40, 260) * u, rnd.uniform(0.6, 1.3) * u
        for dx, dy, r in ((0, 0, 46), (44, 8, 38), (-42, 10, 34), (20, -24, 36)):
            d.ellipse([cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s],
                      fill=(255, 255, 255))
    warna_bukit = [(120, 210, 110), (92, 190, 96), (70, 170, 84)]
    for i, c in enumerate(warna_bukit):
        y0 = (430 + i * 70) * u
        titik = [(0, H)]
        for x in range(0, 1440 + 60, 30):
            titik.append((x * u, y0 + 40 * u * math.sin(x / (180 + i * 40) + rnd.random() * 0.4 + i)))
        titik.append((W, H))
        d.polygon(titik, fill=c)
    for _ in range(40):
        x, y = rnd.randint(0, 1440) * u, rnd.randint(600, 800) * u
        c = rnd.choice([(255, 94, 138), (255, 214, 64), (255, 255, 255), (155, 89, 182)])
        for a in range(5):
            ax, ay = x + 7 * u * math.cos(a * 1.256), y + 7 * u * math.sin(a * 1.256)
            d.ellipse([ax - 5 * u, ay - 5 * u, ax + 5 * u, ay + 5 * u], fill=c)
        d.ellipse([x - 4 * u, y - 4 * u, x + 4 * u, y + 4 * u], fill=(255, 200, 40))
    return img.resize((LW + int(160 * K), LH + int(90 * K)), Image.LANCZOS)


def siapkan_latar(path_atau_img, kode=""):
    """Gambar latar -> ukuran sedikit lebih besar dari layar (untuk gerak kamera pelan)."""
    if isinstance(path_atau_img, Image.Image):
        im = path_atau_img.convert("RGB")
    else:
        try:
            im = Image.open(path_atau_img).convert("RGB")
        except Exception:
            return latar_cadangan(kode)
    W, H = LW + int(160 * K), LH + int(90 * K)
    s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
    x0, y0 = (im.width - W) // 2, max(0, int((im.height - H) * 0.6))
    im = im.crop((x0, y0, x0 + W, y0 + H))
    # warna lebih cerah & sedikit lembut supaya tokoh menonjol
    from PIL import ImageEnhance
    im = ImageEnhance.Color(im).enhance(1.12)
    im = ImageEnhance.Brightness(im).enhance(1.04)
    return im


# ================================================================ TOKOH
@lru_cache(maxsize=int(config.env('CACHE_SPRITE', '260')))
def _sprite(nama, ekspresi, buka, kedip, tinggi, pose_key, cermin):
    pose = dict(pose_key)
    img, ax, ay = boneka.tokoh(nama, ekspresi, buka, kedip, tinggi, pose)
    if cermin:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
        ax = img.width - ax
    return img, ax, ay


def _q(v, step=4):
    return int(round(v / step) * step)


def pose_gerak(gerak, b, kuat=1.0, nyanyi=False, seed=0):
    """Pose tari dari posisi ketukan b. Hasil: (pose dict, dy, putar_derajat, dx, sx (lebar -1..1))."""
    ph = b % 1.0
    detak = math.exp(-ph * 5)                   # hentakan di awal tiap ketukan
    ayun = math.sin(math.pi * b)                # kiri-kanan tiap 2 ketukan
    pose = {"kepala": 5 * ayun * kuat, "lk": 18, "lr": 18}
    dy, rot, dx, sx = -6 * detak * kuat, 2.2 * ayun * kuat, 0.0, 1.0
    if gerak == "tepuk":
        tutup = 0.5 + 0.5 * math.cos(2 * math.pi * ph)     # tangan bertemu tiap ketukan
        pose.update(lk=110 + 40 * tutup * kuat, lr=110 + 40 * tutup * kuat)
        dy = -10 * detak * kuat
    elif gerak == "lompat":
        naik = max(0.0, math.sin(math.pi * ((b / 2) % 1.0)))   # lompat tiap 2 ketukan
        dy = -60 * naik * kuat
        pose.update(lk=60 + 90 * naik, lr=60 + 90 * naik, kk=-10 * naik, kr=10 * naik)
    elif gerak == "goyang":
        pose.update(lk=30 + 25 * ayun, lr=30 - 25 * ayun, kk=6 * ayun, kr=6 * ayun, kepala=7 * ayun * kuat)
        dx, rot = 10 * ayun * kuat, 5 * ayun * kuat
    elif gerak == "lambai":
        pose.update(lk=20, lr=150 + 18 * math.sin(2 * math.pi * b) * kuat)
    elif gerak == "putar":
        siklus = (b / 4) % 1.0                    # berputar sekali tiap 4 ketukan (efek kartu berbalik)
        sx = math.cos(2 * math.pi * siklus) if siklus < 0.5 else 1.0
        pose.update(lk=90, lr=90)
    elif gerak == "tunjuk":
        sisi = 1 if int(b // 2) % 2 == 0 else -1
        pose.update(lr=95 if sisi > 0 else 20, lk=95 if sisi < 0 else 20, kepala=6 * sisi)
    elif gerak == "jalan":
        pose.update(kk=18 * ayun, kr=-18 * ayun, lk=25 - 25 * ayun, lr=25 + 25 * ayun)
        dy = -8 * abs(ayun) * kuat
    elif gerak == "tidur":
        pose.update(kepala=8 * math.sin(math.pi * b / 2), lk=10, lr=10)
        dy, rot = 0, 2 * math.sin(math.pi * b / 2)
    if nyanyi and gerak not in ("tepuk", "lambai", "putar"):
        pose["lr"] = max(pose.get("lr", 0), 40 + 12 * math.sin(math.pi * b / 2))   # tangan ikut "menyanyi"
    return pose, dy * K, rot, dx * K, sx


def tempel(frame, sp, ax, ay, x, y, rot=0.0, sx=1.0, alpha=1.0):
    if abs(sx) < 0.999:
        w = max(4, int(sp.width * abs(sx)))
        ax = ax * w / sp.width
        sp = sp.resize((w, sp.height), Image.BILINEAR)
        if sx < 0:
            sp = sp.transpose(Image.FLIP_LEFT_RIGHT)
            ax = w - ax
    if abs(rot) > 0.4:
        sp = sp.rotate(rot, resample=Image.BICUBIC, center=(ax, ay))
    if alpha < 1:
        a = sp.getchannel("A").point(lambda v: int(v * alpha))
        sp = sp.copy()
        sp.putalpha(a)
    frame.alpha_composite(sp, (int(x - ax), int(y - ay)))


@lru_cache(maxsize=16)
def bayangan(lebar):
    """Bayangan kontak di kaki (ambient occlusion): inti gelap kecil + pinggiran lembut."""
    t = int(40 * K)
    im = Image.new("RGBA", (lebar * 2, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([lebar * 0.2, t * 0.15, lebar * 1.8, t * 0.85], fill=(20, 40, 30, 70))
    im = im.filter(ImageFilter.GaussianBlur(5 * K))
    inti = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(inti).ellipse([lebar * 0.55, t * 0.35, lebar * 1.45, t * 0.68], fill=(10, 24, 18, 95))
    im.alpha_composite(inti.filter(ImageFilter.GaussianBlur(2 * K)))
    return im


@lru_cache(maxsize=8)
def sorot(lebar, warna):
    """Lingkaran cahaya lembut di belakang tokoh yang sedang menyanyi."""
    im = Image.new("RGBA", (lebar, lebar), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r, g, b = Image.new("RGB", (1, 1), warna).getpixel((0, 0))
    for i in range(10, 0, -1):
        k = i / 10
        k *= 0.7
        d.ellipse([lebar / 2 * (1 - k), lebar / 2 * (1 - k), lebar / 2 * (1 + k), lebar / 2 * (1 + k)],
                  fill=(r, g, b, int(10 + 9 * (10 - i))))
    return im.filter(ImageFilter.GaussianBlur(18 * K))


# ================================================================ PARTIKEL
class Partikel:
    """Not balok di dekat penyanyi + konfeti saat reff. Posisi tiap partikel dihitung langsung dari nomor frame
    (deterministik), jadi tidak ada partikel yang hilang/muncul tiba-tiba di sambungan potongan render paralel."""
    WARNA_NOT = ["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#9B59B6"]
    WARNA_KONFETI = ["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#FF7A2F", "#FFFFFF"]
    UMUR_NOT = 3.2

    def __init__(self, info):
        self.info = info            # fungsi(frame) -> (daftar x penyanyi, reff?, energi)

    def gambar(self, frame, i, kam=(0.0, 0.0, 1.0)):
        cx0, cy0, z = kam
        d = ImageDraw.Draw(frame, "RGBA")
        n_not = int(self.UMUR_NOT * FPS)
        for j in range(max(0, i - n_not), i + 1):
            pxs, _, en = self.info(j)
            umur = (i - j) / FPS
            for s_, x in enumerate(pxs):
                rnd = random.Random(j * 7919 + s_ * 104729)
                if rnd.random() >= 0.022 + 0.03 * en:
                    continue
                x0 = x + rnd.uniform(-60, 60) * K
                vx, vy = rnd.uniform(-20, 20) * K, -rnd.uniform(40, 70) * K
                warna, jenis, fase = rnd.choice(self.WARNA_NOT), rnd.choice((0, 1)), rnd.uniform(0, 6.28)
                xx = x0 + vx * umur + 14 * K * math.sin(umur * 3 + fase)
                yy = LANTAI - 360 * K + vy * umur
                a = int(255 * min(1, (self.UMUR_NOT - umur) / 1.2, umur * 6 + 0.2))
                _gambar_not(d, (xx - cx0) * z, (yy - cy0) * z, warna, a, jenis, z)
        n_konf = int((LH + 40) / (90 * K) * FPS) + 1
        for j in range(max(0, i - n_konf), i + 1):
            _, reff, _ = self.info(j)
            if not reff:
                continue
            rnd = random.Random(j * 15485863 + 7)
            if rnd.random() >= 0.9:
                continue
            umur = (i - j) / FPS
            for _ in range(2):
                x0, vx, vy = rnd.uniform(0, LW), rnd.uniform(-30, 30) * K, rnd.uniform(90, 160) * K
                warna, putar0, vputar = rnd.choice(self.WARNA_KONFETI), rnd.uniform(0, 6.28), rnd.uniform(-6, 6)
                y = -10 * K + vy * umur
                if y > LH + 20 * K:
                    continue
                x = x0 + vx * umur
                w = 6 * K * abs(math.cos(putar0 + vputar * umur))
                d.rectangle([x - w, y - 4 * K, x + w, y + 4 * K], fill=warna)


def _gambar_not(d, x, y, warna, a, jenis, z=1.0):
    c = Image.new("RGB", (1, 1), warna).getpixel((0, 0)) + (max(0, a),)
    k = K * z
    w4, w6 = max(1, int(4 * k)), max(1, int(6 * k))
    d.ellipse([x - 9 * k, y + 14 * k, x + 7 * k, y + 26 * k], fill=c)
    d.line([(x + 6 * k, y + 20 * k), (x + 6 * k, y - 12 * k)], fill=c, width=w4)
    if jenis:
        d.ellipse([x + 15 * k, y + 8 * k, x + 31 * k, y + 20 * k], fill=c)
        d.line([(x + 30 * k, y + 14 * k), (x + 30 * k, y - 18 * k)], fill=c, width=w4)
        d.line([(x + 6 * k, y - 12 * k), (x + 30 * k, y - 18 * k)], fill=c, width=w6)
    else:
        d.line([(x + 6 * k, y - 12 * k), (x + 16 * k, y - 2 * k)], fill=c, width=w4)


# ================================================================ LIRIK KARAOKE
def gambar_lirik(frame, br, t, berikut=None):
    if not br:
        return
    d = ImageDraw.Draw(frame)
    f = font(46)
    kata = br["teks"].split()
    w_total = d.textlength(br["teks"], font=f)
    if w_total > LW - 160 * K:   # baris kepanjangan: perkecil
        f = font(46 * (LW - 160 * K) / w_total)
        w_total = d.textlength(br["teks"], font=f)
    x0, y = (LW - w_total) / 2, LH - 92 * K
    # pita latar
    tp = int(76 * K)
    pita = Image.new("RGBA", (int(w_total + 90 * K), tp), (0, 0, 0, 0))
    ImageDraw.Draw(pita).rounded_rectangle([0, 0, pita.width - 1, tp - 1], tp // 2, fill=(255, 255, 255, 215),
                                           outline=(255, 255, 255, 255), width=int(3 * K))
    frame.alpha_composite(pita, (int(x0 - 45 * K), int(y - 12 * K)))
    # nama penyanyi
    peny = br["penyanyi"]
    label = "Semua" if peny == ["semua"] else " & ".join(peny)
    warna = "#FF5E8A" if peny == ["semua"] else WARNA_TOKOH.get(peny[0], "#FF5E8A")
    fl = font(26)
    wl = d.textlength(label, font=fl)
    d.rounded_rectangle([x0 - 40 * K, y - 46 * K, x0 - 40 * K + wl + 30 * K, y - 10 * K], int(16 * K), fill=warna)
    d.text((x0 - 25 * K, y - 28 * K), label, font=fl, fill="#FFFFFF", anchor="lm")
    # kata demi kata: yang sudah dinyanyikan berwarna
    if br.get("kata") and len(br["kata"]) == len(kata):
        mulai_kata = br["kata"]
    else:
        per = (br["t1"] - br["t0"]) / max(1, len(kata))
        mulai_kata = [br["t0"] + i * per for i in range(len(kata))]
    x = x0
    for i, k in enumerate(kata):
        sudah = t >= mulai_kata[i]
        aktif = sudah and (i == len(kata) - 1 or t < mulai_kata[i + 1])
        isi = warna if sudah else "#4A3B5C"
        dy = -5 * K if aktif else 0
        d.text((x, y + 26 * K + dy), k, font=f, fill=isi, anchor="lm",
               stroke_width=int(2 * K) if sudah else 0, stroke_fill="#FFFFFF")
        x += d.textlength(k + " ", font=f)


# ================================================================ KARTU JUDUL & PENUTUP
def kartu_judul(frame, judul, t, durasi):
    """Judul memantul di awal lagu."""
    if t > durasi:
        return
    masuk = min(1.0, t / 0.6)
    keluar = min(1.0, max(0.0, (durasi - t) / 0.5))
    a = masuk * keluar
    lap = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    fs = font(28)
    teks_tepi(d, (LW / 2, 110 * K), NAMA_CHANNEL, fs, "#FFFFFF", "#7C5CFF", 5, "mm")
    wc = d.textlength(NAMA_CHANNEL, font=fs)
    _gambar_not(d, LW / 2 - wc / 2 - 44 * K, 96 * K, "#FFD23F", 255, 1)
    _gambar_not(d, LW / 2 + wc / 2 + 14 * K, 96 * K, "#FF5E8A", 255, 0)
    f = font(92)
    w = d.textlength(judul, font=f)
    if w > LW - 120 * K:
        f = font(92 * (LW - 120 * K) / w)
        w = d.textlength(judul, font=f)
    warna = ["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#FF7A2F", "#9B59B6"]
    x = (LW - w) / 2
    skala = 0.6 + 0.4 * (1 - (1 - masuk) ** 3)
    for i, h in enumerate(judul):
        dy = -14 * K * math.sin(t * 6 + i * 0.55)
        teks_tepi(d, (x, 215 * K + dy), h, f, warna[i % len(warna)], "#FFFFFF", 9, "lm")
        x += d.textlength(h, font=f)
    if skala < 0.999:
        lap = lap.resize((int(LW * skala), int(LH * skala)), Image.BILINEAR)
        tmp = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        tmp.alpha_composite(lap, ((LW - lap.width) // 2, (LH - lap.height) // 2))
        lap = tmp
    if a < 1:
        lap.putalpha(lap.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lap)


def kartu_penutup(frame, t, mulai):
    if t < mulai:
        return
    a = min(1.0, (t - mulai) / 0.8)
    lap = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    teks_tepi(d, (LW / 2, (150 - 8 * math.sin(t * 4)) * K), "Sampai jumpa lagi!", font(76), "#FFD23F", "#FFFFFF", 9, "mm")
    teks_tepi(d, (LW / 2, 240 * K), "Ayo nyanyi bareng lagi ya!", font(40), "#FF5E8A", "#FFFFFF", 7, "mm")
    bx, by = LW / 2, 312 * K
    d.rounded_rectangle([bx - 170 * K, by - 34 * K, bx + 170 * K, by + 34 * K], int(34 * K), fill="#FF0033")
    d.text((bx, by), "SUBSCRIBE", font=font(40), fill="#FFFFFF", anchor="mm")
    lap.putalpha(lap.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lap)


@lru_cache(maxsize=1)
def tanda_air():
    f = font(22)
    w = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(NAMA_CHANNEL, font=f) + 36 * K)
    h = int(40 * K)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=(255, 255, 255, 120))
    d.text((w / 2, h / 2), NAMA_CHANNEL, font=f, fill=(124, 92, 255, 230), anchor="mm")
    return im


# ================================================================ PERENDER
class Perender:
    def __init__(self, lagu, baris, latar, level, ketukan, energi):
        self.lagu, self.baris, self.latar = lagu, baris, latar
        self.level, self.ketukan, self.energi = level, ketukan, energi
        self.tokoh = lagu["tokoh"]
        self.intro_detik = 0.0                    # kartu judul tampil di atas intro lagu (tanpa hening di awal)
        self.part = Partikel(self.info_frame)
        self._info = {}
        rnd = random.Random(lagu.get("judul", ""))
        self.kedip = {n: sorted(rnd.uniform(0, 400) for _ in range(160)) for n in self.tokoh}
        n = len(self.tokoh)
        jarak = min((340 if n <= 3 else 270) * K, (LW - 240 * K) / max(1, n - 1)) if n > 1 else 0
        x0 = LW / 2 - jarak * (n - 1) / 2
        self.posisi = {nm: x0 + i * jarak for i, nm in enumerate(self.tokoh)}

    def bagian_di(self, t):
        for b in self.lagu["bagian"]:
            if b["t0"] <= t < b["t1"]:
                return b
        return self.lagu["bagian"][-1]

    def baris_di(self, t):
        for i, br in enumerate(self.baris):
            if br["t0"] - 0.25 <= t <= br["t1"] + 0.35:
                return br
        return None

    def info_frame(self, j):
        """(x penyanyi, reff?, energi) pada frame j - dipakai partikel deterministik."""
        if j not in self._info:
            t = j / FPS - self.intro_detik
            br = self.baris_di(t) if t > 0 else None
            peny = (self.tokoh if br and br["penyanyi"] == ["semua"] else (br["penyanyi"] if br else []))
            en = float(self.energi[min(j, len(self.energi) - 1)]) if len(self.energi) else 0.0
            self._info[j] = ([self.posisi[p] for p in peny if p in self.posisi],
                             t > 0 and self.bagian_di(t)["jenis"] == "reff", en)
            if len(self._info) > 600:
                for k in sorted(self._info)[:300]:
                    del self._info[k]
        return self._info[j]

    def _berkedip(self, nama, t):
        for k in self.kedip[nama]:
            if k <= t < k + 0.14:
                return 2
            if k > t:
                break
        return 0

    def _target_kamera(self, b):
        peny = [p for p in b["penyanyi"] if p in self.posisi]
        if b["jenis"] in ("bait", "jembatan") and peny and len(peny) <= 2:
            cx = sum(self.posisi[p] for p in peny) / len(peny)
            z = 1.32 if len(peny) == 1 else 1.18
            return z, cx, LANTAI - 250 * K
        return 1.0, LW / 2, LH / 2

    def _kamera(self, t, b, idx):
        """Kamera virtual (x0, y0, z): dunia digambar ulang di ukuran zoom, BUKAN frame jadi yang diperbesar,
        jadi tokoh, teks & partikel tetap tajam saat close-up."""
        if t <= 0:
            return 0.0, 0.0, 1.0
        z, cx, cy = self._target_kamera(b)
        lama = t - b["t0"]
        if idx > 0 and lama < 0.9:
            z0, cx0, cy0 = self._target_kamera(self.lagu["bagian"][idx - 1])
            k = lama / 0.9
            k = k * k * (3 - 2 * k)
            z, cx, cy = z0 + (z - z0) * k, cx0 + (cx - cx0) * k, cy0 + (cy - cy0) * k
        z = round(z / 0.02) * 0.02             # zoom bertingkat halus -> gambar tokoh bisa dipakai ulang (cepat)
        w, h = LW / z, LH / z
        x0 = min(max(0.0, cx - w / 2), LW - w)
        y0 = min(max(0.0, cy - h / 2), LH - h)
        return x0, y0, z

    def frame(self, i):
        tv = i / FPS                                # waktu video
        t = tv - self.intro_detik                   # waktu lagu
        b = self.bagian_di(max(0.0, t))
        # ---- latar (geser pelan + transisi silang antar tempat)
        bg = self.latar.get(b["latar"]) or next(iter(self.latar.values()))
        lama = max(0.0, t - b["t0"])
        idx = self.lagu["bagian"].index(b)
        cx0, cy0, z = self._kamera(t, b, idx)
        px = (80 + 70 * math.sin(lama / 9.0)) * K
        py = (45 + 30 * math.sin(lama / 13.0)) * K

        def potong_latar(im, ox, oy):
            kotak = (ox + cx0, oy + cy0, ox + cx0 + LW / z, oy + cy0 + LH / z)
            if z <= 1.001:
                return im.crop(tuple(int(v) for v in kotak)).convert("RGBA")
            return im.resize((LW, LH), Image.LANCZOS, box=kotak).convert("RGBA")

        frame = potong_latar(bg, px, py)
        if idx > 0 and lama < 0.6:
            sebelum = self.latar.get(self.lagu["bagian"][idx - 1]["latar"])
            if sebelum is not None and sebelum is not bg:
                frame = Image.blend(potong_latar(sebelum, 80 * K, 45 * K), frame, lama / 0.6)

        def layar(x, y):   # koordinat dunia -> koordinat layar
            return (x - cx0) * z, (y - cy0) * z
        # ---- tokoh
        bt = self.ketukan(max(0.0, t)) if t > 0 else tv * self.lagu["bpm"] / 60.0
        br = self.baris_di(t) if t > 0 else None
        lv = float(self.level[min(i, len(self.level) - 1)]) if len(self.level) else 0.0
        en = float(self.energi[min(i, len(self.energi) - 1)]) if len(self.energi) else 0.0
        penyanyi = (self.tokoh if br and br["penyanyi"] == ["semua"] else (br["penyanyi"] if br else []))
        urut = sorted(self.tokoh, key=lambda n: (n in penyanyi, self.posisi[n]))
        px_nyanyi = []
        for j, nama in enumerate(urut):
            nyanyi = nama in penyanyi
            gerak = b["gerak"] if (t > 0 and b["t1"] - b["t0"] > 0) else "lambai"
            if b["jenis"] in ("intro", "joget") and gerak in ("tidur",):
                gerak = "goyang"
            kuat = 1.0 if (nyanyi or b["jenis"] in ("reff", "joget", "intro")) else 0.6
            pose, dy, rot, dx, sx = pose_gerak(gerak, bt + j * 0.07, kuat, nyanyi)
            pose = {k: _q(v, 4) for k, v in pose.items()}
            ekspresi = b.get("ekspresi", "senang") if nyanyi else "senang"
            if ekspresi not in boneka.EKSPRESI:
                ekspresi = "senang"
            buka = 0
            if nyanyi:   # mulut ikut keras-pelannya suara (0 tutup .. 3 terbuka lebar)
                buka = 0 if lv < 0.14 else 1 if lv < 0.42 else 2 if lv < 0.78 else 3
            kedip = self._berkedip(nama, tv)
            if b["gerak"] == "tidur" and b["jenis"] == "outro":
                kedip = 2
            sk = SKALA_TOKOH.get(nama, 0.8) * (1.05 if nyanyi and penyanyi != self.tokoh else 1.0)
            tinggi = int(TINGGI_DASAR * sk * z / 8) * 8
            x = self.posisi[nama] + dx
            cermin = x > LW / 2 + 40 * K and gerak not in ("putar",)
            sp, ax, ay = _sprite(nama, ekspresi, buka, kedip, tinggi, tuple(sorted(pose.items())), cermin)
            lb = int(sp.width * 0.22)
            bx_, by_ = layar(x, LANTAI)
            bay = bayangan(lb)
            frame.alpha_composite(bay, (int(bx_ - lb), int(by_ - bay.height / 2)))
            if nyanyi and penyanyi != self.tokoh:
                so = sorot(int(380 * K * z / 8) * 8, WARNA_TOKOH.get(nama, "#FFD23F"))
                frame.alpha_composite(so, (int(bx_ - so.width / 2), int(by_ - tinggi * 0.62 - so.height / 2)))
            sx_, sy_ = layar(x, LANTAI + dy)
            tempel(frame, sp, ax, ay, sx_, sy_, rot, sx)
            if nyanyi:
                px_nyanyi.append(x)
        # ---- efek
        self.part.gambar(frame, i, (cx0, cy0, z))
        # ---- lirik & kartu (tidak ikut kamera)
        if t > 0:
            berikut = None
            gambar_lirik(frame, br, t, berikut)
        kartu_judul(frame, self.lagu["judul"], tv, self.intro_detik + min(6.0, self.lagu["bagian"][0]["detik"]))
        akhir = self.lagu["bagian"][-1]
        kartu_penutup(frame, t, akhir["t0"] + 0.3)
        frame.alpha_composite(tanda_air(), (int(24 * K), int(20 * K)))
        return frame


# ================================================================ RENDER PARALEL
_VF = ("scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int,setsar=1" if LW == 1920 else
       "scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=5:5:0.6:3:3:0.0,setsar=1")
ENC = ["-c:v", "libx264", "-preset", "faster", "-tune", "animation", "-crf", "17", "-pix_fmt", "yuv420p",
       "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
_R = None


def _render_potongan(tugas):
    a, b, out = tugas
    p = _R
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{LW}x{LH}", "-r", str(FPS),
           "-i", "-", "-vf", _VF] + ENC + ["-threads", "2", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(a, b):
        ff.stdin.write(p.frame(i).tobytes())
    ff.stdin.close()
    ff.wait()
    if ff.returncode:
        raise RuntimeError(f"ffmpeg potongan gagal ({ff.returncode})")
    return b - a


# ================================================================ MASTERING SUARA
# Rantai mastering ala studio: buang dengung bawah (<30 Hz), rapikan frekuensi "lumpur" & tambah kilau,
# kompresi ringan (lem antar-instrumen), lalu loudness 2 tahap ke standar YouTube (-14 LUFS, puncak -2 dBTP, aman dari lonjakan AAC).
_RANTAI = ("highpass=f=30:poles=2,"
           "equalizer=f=250:t=q:w=1.2:g=-1.5,"          # kurangi suara "berdengung/kusam"
           "equalizer=f=2200:t=q:w=1.0:g=0.8,"          # vokal lebih jelas
           "equalizer=f=4800:t=q:w=1.4:g=-1.8,"         # jinakkan suara anak yang melengking (nyaman di telinga)
           "deesser=i=0.35:m=0.5:f=0.5,"                # desis "s" yang tajam dihaluskan
           "highshelf=f=11000:g=1.0,"                   # sedikit kilau (air)
           "acompressor=threshold=-18dB:ratio=2:attack=20:release=250:makeup=1:knee=6")
TARGET_LUFS = -14.0


def master_audio(audio, out, durasi=None):
    """Kembalikan path audio yang sudah di-master. Kalau gagal, pakai audio asli (video tetap jadi)."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio), "-af",
                            _RANTAI + f",loudnorm=I={TARGET_LUFS}:TP=-2.0:LRA=11:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True, timeout=600)
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
        if not m:
            raise RuntimeError("loudnorm tidak terbaca")
        uk = json.loads(m.group(0))
        if float(uk["input_i"]) < -60:      # hampir hening -> jangan dipaksa keras
            raise RuntimeError("audio terlalu pelan untuk di-master")
        ln = (f"loudnorm=I={TARGET_LUFS}:TP=-2.0:LRA=11:measured_I={uk['input_i']}:measured_TP={uk['input_tp']}:"
              f"measured_LRA={uk['input_lra']}:measured_thresh={uk['input_thresh']}:offset={uk['target_offset']}:"
              "linear=true")
        akhir = ""
        if durasi:
            akhir = f",afade=t=out:st={max(0.0, durasi - 1.8):.2f}:d=1.6"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-af",
                        _RANTAI + "," + ln + ",aresample=48000,afade=t=in:d=0.03" + akhir +
                        ",alimiter=limit=0.79:attack=3:release=60:level=false",
                        "-ar", "48000", "-c:a", "pcm_s16le", str(out)], check=True, timeout=600)
        return out
    except Exception as e:
        print("Mastering dilewati:", e, flush=True)
        return audio


def render(lagu, baris, latar_img, audio, out, kerja, lapor=print, proses=None):
    """Render video lagu lengkap ke out (mp4 1920x1080)."""
    global _R
    intro = 0.0
    total_detik = intro + lagu["total_detik"] + 1.0
    n = int(total_detik * FPS)
    lapor("🎚️ Menganalisis ketukan & suara lagu…")
    lv, ketukan, en = analisis(audio, lagu["bpm"], n)
    geser = int(intro * FPS)                      # level suara dihitung dari waktu lagu -> geser ke waktu video
    lv = np.concatenate([np.zeros(geser), lv])[:n]
    en = np.concatenate([np.zeros(geser), en])[:n]
    latar = {k: siapkan_latar(v, k) for k, v in latar_img.items()}
    _R = Perender(lagu, baris, latar, lv, ketukan, en)
    _R.intro_detik = intro
    from animasi import jumlah_cpu
    proses = proses or max(1, min(jumlah_cpu(), int(getattr(config, "RENDER_PROSES", 4))))
    jml = max(1, proses * 3)
    batas = [int(n * k / jml) for k in range(jml + 1)]
    tugas = [(batas[k], batas[k + 1], kerja / f"lagu_{k:02d}.mp4") for k in range(jml)]
    lapor(f"🎬 Menganimasikan {n} frame ({proses} proses sekaligus)…")
    selesai = 0
    if proses > 1:
        try:
            import multiprocessing as _mp
            from concurrent.futures import ProcessPoolExecutor, as_completed
            with ProcessPoolExecutor(max_workers=proses, mp_context=_mp.get_context("fork")) as ex:
                for fut in as_completed([ex.submit(_render_potongan, t) for t in tugas]):
                    selesai += fut.result()
                    lapor(f"🎬 Animasi {int(selesai * 100 / n)}%")
        except Exception as e:
            print("Render paralel gagal, ulang satu per satu:", e, flush=True)
            proses = 1
    if proses == 1:
        for t in tugas:
            selesai += _render_potongan(t)
            lapor(f"🎬 Animasi {int(selesai * 100 / n)}%")
    daftar = kerja / "lagu_segmen.txt"
    daftar.write_text("".join(f"file '{t[2].resolve()}'\n" for t in tugas))
    pemilik = NAMA_CHANNEL
    lapor("🎛️ Mastering suara (standar YouTube)…")
    audio_m = master_audio(audio, kerja / "lagu_master.wav", total_detik)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(daftar), "-i", str(audio_m),
                    "-filter_complex", "[1:a]apad[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                    "-metadata", f"artist={pemilik}", "-metadata", f"copyright=© {pemilik}",
                    "-metadata", f"title={lagu['judul']}", "-movflags", "+faststart", "-shortest", str(out)],
                   check=True, timeout=1800)
    _R = None
    return out


# ================================================================ SAMPUL (thumbnail YouTube 1280x720)
def buat_sampul(lagu, latar_img, out):
    bg = siapkan_latar(latar_img, "").crop((int(80 * K), int(45 * K), int(80 * K) + LW, int(45 * K) + LH)).convert("RGBA")
    from PIL import ImageEnhance
    bg = ImageEnhance.Color(bg).enhance(1.25)
    frame = bg
    # tokoh besar
    tokoh = lagu["tokoh"][:3]
    xs = {1: [LW * 0.73], 2: [LW * 0.6, LW * 0.86], 3: [LW * 0.55, LW * 0.73, LW * 0.92]}[len(tokoh)]
    for nama, x in sorted(zip(tokoh, xs), key=lambda z: -abs(z[1] - LW * 0.73)):
        tinggi = int(600 * K * SKALA_TOKOH.get(nama, 0.8) / 0.8)
        depan = abs(x - LW * 0.73) < 1
        sp, ax, ay = boneka.tokoh(nama, "senang", 0.75, 0, tinggi,
                                  {"lk": 30, "lr": 150 if depan else 25, "kepala": 6 if depan else -4})
        so = sorot(int(520 * K), WARNA_TOKOH.get(nama, "#FFD23F"))
        frame.alpha_composite(so, (int(x - so.width / 2), int(LH + 40 * K - tinggi * 0.7 - so.height / 2)))
        tempel(frame, sp, ax, ay, x, LH + 40 * K)
    d = ImageDraw.Draw(frame)
    # judul besar di kiri
    kata = lagu.get("teks_sampul") or lagu["judul"]
    baris, cur = [], ""
    f = font(104)
    for k in kata.upper().split():
        coba = (cur + " " + k).strip()
        if d.textlength(coba, font=f) > LW * 0.5 and cur:
            baris.append(cur)
            cur = k
        else:
            cur = coba
    baris.append(cur)
    warna = ["#FFD23F", "#FF5E8A", "#3DA5FF", "#2ECC71"]
    y = (360 - len(baris) * 58) * K
    for i, bt in enumerate(baris[:3]):
        ff = f
        uk = 104
        while d.textlength(bt, font=ff) > LW * 0.56 and uk > 50:
            uk -= 6
            ff = font(uk)
        teks_tepi(d, (60 * K, y), bt, ff, warna[i % len(warna)], "#2B1B3A", 12, "lm")
        y += 118 * K
    d.rounded_rectangle([50 * K, 52 * K, 50 * K + d.textlength("LAGU ANAK", font=font(40)) + 40 * K, 112 * K],
                        int(30 * K), fill="#FF0033")
    d.text((70 * K, 82 * K), "LAGU ANAK", font=font(40), fill="#FFFFFF", anchor="lm")
    teks_tepi(d, (60 * K, LH - 50 * K), NAMA_CHANNEL, font(32), "#FFFFFF", "#7C5CFF", 6, "lm")
    hasil = frame.convert("RGB")
    if hasil.size != (1280, 720):   # thumbnail YouTube standar 1280x720 (diperkecil = tetap tajam)
        hasil = hasil.resize((1280, 720), Image.LANCZOS)
    hasil.save(out, quality=93)
    return out
