"""Animasi video lagu anak 16:9 (YouTube & Facebook): tokoh bernyanyi (mulut ikut suara), menari ikut
ketukan lagu, lirik karaoke berwarna, kartu judul di awal, kartu penutup di akhir.

Resolusi kerja 1280x720, diperbesar ffmpeg ke 1920x1080. Dirender paralel per potongan."""
import math
import random
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import boneka
import config
import karakter

LW, LH = 1280, 720
FPS = 24
LANTAI = 612                      # garis kaki tokoh
NAMA_CHANNEL = (getattr(config, "NAMA_CHANNEL_ANAK", "") or config.env("NAMA_CHANNEL", "") or "DRAGON KIDS").upper()
WARNA_TOKOH = {"Kiki": "#FF5E8A", "Bima": "#2E86FF", "Lala": "#9B59B6", "Dafa": "#FF7A2F", "Kak Nina": "#7C5CFF"}
SKALA_TOKOH = {"Kak Nina": 1.0, "Kiki": 0.8, "Bima": 0.82, "Lala": 0.74, "Dafa": 0.78}
TINGGI_DASAR = 480                # tinggi gambar tokoh dewasa (px) pada skala 1.0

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


@lru_cache(maxsize=64)
def font(ukuran):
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
    d.text(xy, teks, font=f, fill=isi, stroke_width=lebar, stroke_fill=tepi, anchor=anchor)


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
    """Latar kartun cerah buatan sendiri (kalau AI gambar gagal): langit, matahari, awan, bukit, bunga."""
    rnd = random.Random(f"{kode}{seed}")
    W, H = LW + 160, LH + 90
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    atas, bawah = (110, 196, 255), (190, 236, 255)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(atas[i] + (bawah[i] - atas[i]) * k) for i in range(3)))
    sx, sy = rnd.randint(140, W - 200), rnd.randint(70, 140)
    for r, c in ((90, (255, 240, 170)), (64, (255, 214, 64))):
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)
    for _ in range(5):
        cx, cy, s = rnd.randint(0, W), rnd.randint(40, 260), rnd.uniform(0.6, 1.3)
        for dx, dy, r in ((0, 0, 46), (44, 8, 38), (-42, 10, 34), (20, -24, 36)):
            d.ellipse([cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s],
                      fill=(255, 255, 255))
    warna_bukit = [(120, 210, 110), (92, 190, 96), (70, 170, 84)]
    for i, c in enumerate(warna_bukit):
        y0 = 430 + i * 70
        titik = [(0, H)]
        for x in range(0, W + 60, 60):
            titik.append((x, y0 + 40 * math.sin(x / (180 + i * 40) + rnd.random() * 6)))
        titik.append((W, H))
        d.polygon(titik, fill=c)
    for _ in range(40):
        x, y = rnd.randint(0, W), rnd.randint(600, H - 10)
        c = rnd.choice([(255, 94, 138), (255, 214, 64), (255, 255, 255), (155, 89, 182)])
        for a in range(5):
            ax, ay = x + 7 * math.cos(a * 1.256), y + 7 * math.sin(a * 1.256)
            d.ellipse([ax - 5, ay - 5, ax + 5, ay + 5], fill=c)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 200, 40))
    return img


def siapkan_latar(path_atau_img, kode=""):
    """Gambar latar -> ukuran sedikit lebih besar dari layar (untuk gerak kamera pelan)."""
    if isinstance(path_atau_img, Image.Image):
        im = path_atau_img.convert("RGB")
    else:
        try:
            im = Image.open(path_atau_img).convert("RGB")
        except Exception:
            return latar_cadangan(kode)
    W, H = LW + 160, LH + 90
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
    return pose, dy, rot, dx, sx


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
    im = Image.new("RGBA", (lebar * 2, 40), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([lebar * 0.2, 6, lebar * 1.8, 34], fill=(20, 40, 30, 80))
    return im.filter(ImageFilter.GaussianBlur(5))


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
    return im.filter(ImageFilter.GaussianBlur(18))


# ================================================================ PARTIKEL
class Partikel:
    """Not balok beterbangan di dekat penyanyi + konfeti saat reff."""
    def __init__(self, seed):
        self.rnd = random.Random(seed)
        self.not_ = []
        self.konfeti = []

    def update(self, frame, t, penyanyi_x, reff, en):
        rnd = self.rnd
        for x in penyanyi_x:
            if rnd.random() < 0.022 + 0.03 * en:
                self.not_.append([x + rnd.uniform(-60, 60), LANTAI - 360, rnd.uniform(-20, 20), -rnd.uniform(40, 70),
                                  rnd.choice(["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#9B59B6"]), 0.0,
                                  rnd.choice((0, 1))])
        if reff and rnd.random() < 0.9:
            for _ in range(2):
                self.konfeti.append([rnd.uniform(0, LW), -10, rnd.uniform(-30, 30), rnd.uniform(90, 160),
                                     rnd.choice(["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#FF7A2F", "#FFFFFF"]),
                                     rnd.uniform(0, 6.28), rnd.uniform(-6, 6)])
        d = ImageDraw.Draw(frame, "RGBA")
        dt = 1 / FPS
        baru = []
        for n in self.not_:
            n[0] += n[2] * dt + 14 * math.sin(t * 3 + n[1] / 40) * dt
            n[1] += n[3] * dt
            n[5] += dt
            if n[5] < 3.2:
                baru.append(n)
                a = int(255 * min(1, (3.2 - n[5]) / 1.2))
                _gambar_not(d, n[0], n[1], n[4], a, n[6])
        self.not_ = baru[-40:]
        baru = []
        for k in self.konfeti:
            k[0] += k[2] * dt
            k[1] += k[3] * dt
            k[5] += k[6] * dt
            if k[1] < LH + 20:
                baru.append(k)
                w = 6 * abs(math.cos(k[5]))
                d.rectangle([k[0] - w, k[1] - 4, k[0] + w, k[1] + 4], fill=k[4])
        self.konfeti = baru[-160:]


def _gambar_not(d, x, y, warna, a, jenis):
    c = Image.new("RGB", (1, 1), warna).getpixel((0, 0)) + (a,)
    d.ellipse([x - 9, y + 14, x + 7, y + 26], fill=c)
    d.line([(x + 6, y + 20), (x + 6, y - 12)], fill=c, width=4)
    if jenis:
        d.ellipse([x + 15, y + 8, x + 31, y + 20], fill=c)
        d.line([(x + 30, y + 14), (x + 30, y - 18)], fill=c, width=4)
        d.line([(x + 6, y - 12), (x + 30, y - 18)], fill=c, width=6)
    else:
        d.line([(x + 6, y - 12), (x + 16, y - 2)], fill=c, width=4)


# ================================================================ LIRIK KARAOKE
def gambar_lirik(frame, br, t, berikut=None):
    if not br:
        return
    d = ImageDraw.Draw(frame)
    f = font(46)
    kata = br["teks"].split()
    w_total = d.textlength(br["teks"], font=f)
    if w_total > LW - 160:   # baris kepanjangan: perkecil
        f = font(int(46 * (LW - 160) / w_total))
        w_total = d.textlength(br["teks"], font=f)
    x0, y = (LW - w_total) / 2, LH - 92
    # pita latar
    pita = Image.new("RGBA", (int(w_total + 90), 76), (0, 0, 0, 0))
    ImageDraw.Draw(pita).rounded_rectangle([0, 0, pita.width - 1, 75], 38, fill=(255, 255, 255, 215),
                                           outline=(255, 255, 255, 255), width=3)
    frame.alpha_composite(pita, (int(x0 - 45), int(y - 12)))
    # nama penyanyi
    peny = br["penyanyi"]
    label = "Semua" if peny == ["semua"] else " & ".join(peny)
    warna = "#FF5E8A" if peny == ["semua"] else WARNA_TOKOH.get(peny[0], "#FF5E8A")
    fl = font(26)
    wl = d.textlength(label, font=fl)
    d.rounded_rectangle([x0 - 40, y - 46, x0 - 40 + wl + 30, y - 10], 16, fill=warna)
    d.text((x0 - 25, y - 28), label, font=fl, fill="#FFFFFF", anchor="lm")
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
        dy = -5 if aktif else 0
        d.text((x, y + 26 + dy), k, font=f, fill=isi, anchor="lm",
               stroke_width=2 if sudah else 0, stroke_fill="#FFFFFF")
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
    teks_tepi(d, (LW / 2, 110), NAMA_CHANNEL, fs, "#FFFFFF", "#7C5CFF", 5, "mm")
    wc = d.textlength(NAMA_CHANNEL, font=fs)
    _gambar_not(d, LW / 2 - wc / 2 - 44, 96, "#FFD23F", 255, 1)
    _gambar_not(d, LW / 2 + wc / 2 + 14, 96, "#FF5E8A", 255, 0)
    f = font(92)
    w = d.textlength(judul, font=f)
    if w > LW - 120:
        f = font(int(92 * (LW - 120) / w))
        w = d.textlength(judul, font=f)
    warna = ["#FF5E8A", "#FFD23F", "#3DA5FF", "#2ECC71", "#FF7A2F", "#9B59B6"]
    x = (LW - w) / 2
    skala = 0.6 + 0.4 * (1 - (1 - masuk) ** 3)
    for i, h in enumerate(judul):
        dy = -14 * math.sin(t * 6 + i * 0.55)
        teks_tepi(d, (x, 215 + dy), h, f, warna[i % len(warna)], "#FFFFFF", 9, "lm")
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
    teks_tepi(d, (LW / 2, 150 - 8 * math.sin(t * 4)), "Sampai jumpa lagi!", font(76), "#FFD23F", "#FFFFFF", 9, "mm")
    teks_tepi(d, (LW / 2, 240), "Ayo nyanyi bareng lagi ya!", font(40), "#FF5E8A", "#FFFFFF", 7, "mm")
    bx, by = LW / 2, 312
    d.rounded_rectangle([bx - 170, by - 34, bx + 170, by + 34], 34, fill="#FF0033")
    d.text((bx, by), "SUBSCRIBE", font=font(40), fill="#FFFFFF", anchor="mm")
    lap.putalpha(lap.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lap)


@lru_cache(maxsize=1)
def tanda_air():
    f = font(22)
    w = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(NAMA_CHANNEL, font=f)) + 36
    im = Image.new("RGBA", (w, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, 39], 20, fill=(255, 255, 255, 120))
    d.text((w / 2, 20), NAMA_CHANNEL, font=f, fill=(124, 92, 255, 230), anchor="mm")
    return im


# ================================================================ PERENDER
class Perender:
    def __init__(self, lagu, baris, latar, level, ketukan, energi):
        self.lagu, self.baris, self.latar = lagu, baris, latar
        self.level, self.ketukan, self.energi = level, ketukan, energi
        self.tokoh = lagu["tokoh"]
        self.intro_detik = 0.0                    # kartu judul tampil di atas intro lagu (tanpa hening di awal)
        self.part = Partikel(7)
        rnd = random.Random(lagu.get("judul", ""))
        self.kedip = {n: sorted(rnd.uniform(0, 400) for _ in range(160)) for n in self.tokoh}
        n = len(self.tokoh)
        jarak = min(340 if n <= 3 else 270, (LW - 240) / max(1, n - 1)) if n > 1 else 0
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
            return z, cx, LANTAI - 250
        return 1.0, LW / 2, LH / 2

    def _kamera(self, frame, t, b, idx, bt):
        if t <= 0:
            return frame
        z, cx, cy = self._target_kamera(b)
        lama = t - b["t0"]
        if idx > 0 and lama < 0.9:
            z0, cx0, cy0 = self._target_kamera(self.lagu["bagian"][idx - 1])
            k = lama / 0.9
            k = k * k * (3 - 2 * k)
            z, cx, cy = z0 + (z - z0) * k, cx0 + (cx - cx0) * k, cy0 + (cy - cy0) * k
        z *= 1.0 + 0.012 * math.sin(math.pi * bt / 4)          # "napas" kamera ikut irama
        if z <= 1.003:
            return frame
        w, h = LW / z, LH / z
        x0 = min(max(0.0, cx - w / 2), LW - w)
        y0 = min(max(0.0, cy - h / 2), LH - h)
        return frame.resize((LW, LH), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))

    def frame(self, i):
        tv = i / FPS                                # waktu video
        t = tv - self.intro_detik                   # waktu lagu
        b = self.bagian_di(max(0.0, t))
        # ---- latar (geser pelan + transisi silang antar tempat)
        bg = self.latar.get(b["latar"]) or next(iter(self.latar.values()))
        lama = max(0.0, t - b["t0"])
        px = 80 + 70 * math.sin(lama / 9.0)
        py = 45 + 30 * math.sin(lama / 13.0)
        frame = bg.crop((int(px), int(py), int(px) + LW, int(py) + LH)).convert("RGBA")
        idx = self.lagu["bagian"].index(b)
        if idx > 0 and lama < 0.6:
            sebelum = self.latar.get(self.lagu["bagian"][idx - 1]["latar"])
            if sebelum is not None and sebelum is not bg:
                f2 = sebelum.crop((80, 45, 80 + LW, 45 + LH)).convert("RGBA")
                frame = Image.blend(f2, frame, lama / 0.6)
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
            tinggi = int(TINGGI_DASAR * sk / 8) * 8
            x = self.posisi[nama] + dx
            cermin = x > LW / 2 + 40 and gerak not in ("putar",)
            sp, ax, ay = _sprite(nama, ekspresi, buka, kedip, tinggi, tuple(sorted(pose.items())), cermin)
            frame.alpha_composite(bayangan(int(sp.width * 0.22)), (int(x - sp.width * 0.22), LANTAI - 22))
            if nyanyi and penyanyi != self.tokoh:
                so = sorot(380, WARNA_TOKOH.get(nama, "#FFD23F"))
                frame.alpha_composite(so, (int(x - 190), int(LANTAI - tinggi * 0.62 - 190)))
            tempel(frame, sp, ax, ay, x, LANTAI + dy, rot, sx)
            if nyanyi:
                px_nyanyi.append(x)
        # ---- efek
        self.part.update(frame, tv, px_nyanyi, b["jenis"] == "reff" and t > 0, en)
        # ---- kamera: dekat ke penyanyi solo, lebar saat reff/joget (pindah halus)
        frame = self._kamera(frame, t, b, idx, bt)
        # ---- lirik & kartu (tidak ikut kamera)
        if t > 0:
            berikut = None
            gambar_lirik(frame, br, t, berikut)
        kartu_judul(frame, self.lagu["judul"], tv, self.intro_detik + min(6.0, self.lagu["bagian"][0]["detik"]))
        akhir = self.lagu["bagian"][-1]
        kartu_penutup(frame, t, akhir["t0"] + 0.3)
        frame.alpha_composite(tanda_air(), (24, 20))
        return frame


# ================================================================ RENDER PARALEL
_VF = "scale=1920:1080:flags=lanczos,unsharp=5:5:0.6:3:3:0.0,setsar=1"
_R = None


def _render_potongan(tugas):
    a, b, out = tugas
    p = _R
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{LW}x{LH}", "-r", str(FPS),
           "-i", "-", "-vf", _VF, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-threads", "2", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    # partikel butuh "pemanasan" supaya potongan tidak mulai kosong
    p.part = Partikel(a)
    for i in range(a, b):
        ff.stdin.write(p.frame(i).tobytes())
    ff.stdin.close()
    ff.wait()
    if ff.returncode:
        raise RuntimeError(f"ffmpeg potongan gagal ({ff.returncode})")
    return b - a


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
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(daftar), "-i", str(audio),
                    "-filter_complex", "[1:a]apad,"
                    "alimiter=limit=0.95:attack=5:release=80:level=false[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-metadata", f"artist={pemilik}", "-metadata", f"copyright=© {pemilik}",
                    "-metadata", f"title={lagu['judul']}", "-movflags", "+faststart", "-shortest", str(out)],
                   check=True, timeout=1800)
    _R = None
    return out


# ================================================================ SAMPUL (thumbnail YouTube 1280x720)
def buat_sampul(lagu, latar_img, out):
    bg = siapkan_latar(latar_img, "").crop((80, 45, 80 + LW, 45 + LH)).convert("RGBA")
    from PIL import ImageEnhance
    bg = ImageEnhance.Color(bg).enhance(1.25)
    frame = bg
    # tokoh besar
    tokoh = lagu["tokoh"][:3]
    xs = {1: [LW * 0.73], 2: [LW * 0.6, LW * 0.86], 3: [LW * 0.55, LW * 0.73, LW * 0.92]}[len(tokoh)]
    for nama, x in sorted(zip(tokoh, xs), key=lambda z: -abs(z[1] - LW * 0.73)):
        tinggi = int(600 * SKALA_TOKOH.get(nama, 0.8) / 0.8)
        depan = abs(x - LW * 0.73) < 1
        sp, ax, ay = boneka.tokoh(nama, "senang", 0.75, 0, tinggi,
                                  {"lk": 30, "lr": 150 if depan else 25, "kepala": 6 if depan else -4})
        so = sorot(520, WARNA_TOKOH.get(nama, "#FFD23F"))
        frame.alpha_composite(so, (int(x - 260), int(LH + 40 - tinggi * 0.7 - 260)))
        tempel(frame, sp, ax, ay, x, LH + 40)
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
    y = 360 - len(baris) * 58
    for i, bt in enumerate(baris[:3]):
        ff = f
        while d.textlength(bt, font=ff) > LW * 0.56 and ff.size > 50:
            ff = font(ff.size - 6)
        teks_tepi(d, (60, y), bt, ff, warna[i % len(warna)], "#2B1B3A", 12, "lm")
        y += 118
    d.rounded_rectangle([50, 52, 50 + d.textlength("LAGU ANAK", font=font(40)) + 40, 112], 30, fill="#FF0033")
    d.text((70, 82), "LAGU ANAK", font=font(40), fill="#FFFFFF", anchor="lm")
    teks_tepi(d, (60, LH - 50), NAMA_CHANNEL, font(32), "#FFFFFF", "#7C5CFF", 6, "lm")
    frame.convert("RGB").save(out, quality=92)
    return out
