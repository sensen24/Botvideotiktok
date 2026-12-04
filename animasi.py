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

LW, LH = 720, 1280          # resolusi kerja (ffmpeg memperbesar ke 1080x1920)
FPS = 24
FONT = f"{config.FONT_DIR}/DejaVuSans-Bold.ttf"
KUNING, MERAH = (255, 214, 64), (255, 77, 77)
POSISI = {"kiri": 0.27, "tengah": 0.5, "kanan": 0.73}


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

    if tema != "lucu":  # suasana malam kebiruan
        biru = Image.new("RGB", lebar.size, (20, 30, 70))
        lebar = Image.blend(lebar, biru, 0.22)
    lebar = _vignette(lebar)

    z = 1.30
    dekat = lebar.resize((int(tw * z), int(th * z)), Image.BILINEAR)
    cx, cy = (dekat.width - tw) // 2, int((dekat.height - th) * 0.55)
    dekat = dekat.crop((cx, cy, cx + tw, cy + th)).filter(ImageFilter.GaussianBlur(5))
    return lebar.convert("RGBA"), dekat.convert("RGBA")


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


# ================================================================ SUBTITLE & KARTU
_font_cache = {}


def font(ukuran):
    if ukuran not in _font_cache:
        _font_cache[ukuran] = ImageFont.truetype(FONT, ukuran)
    return _font_cache[ukuran]


def gambar_teks(kata_warna, ukuran=44):
    """kata_warna: [(kata, warna)] -> gambar RGBA satu baris (atau 2 baris kalau panjang)."""
    f = font(ukuran)
    baris, skr, lebar_skr = [], [], 0
    spasi = f.getlength(" ")
    for kata, warna in kata_warna:
        w = f.getlength(kata)
        if skr and lebar_skr + spasi + w > LW * 0.82:
            baris.append(skr)
            skr, lebar_skr = [], 0
        skr.append((kata, warna, w))
        lebar_skr += (spasi if lebar_skr else 0) + w
    if skr:
        baris.append(skr)
    tinggi_baris = int(ukuran * 1.25)
    img = Image.new("RGBA", (LW, tinggi_baris * len(baris) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, b in enumerate(baris):
        total = sum(w for _, _, w in b) + spasi * (len(b) - 1)
        x = (LW - total) / 2
        for kata, warna, w in b:
            d.text((x, 8 + i * tinggi_baris), kata, font=f, fill=warna,
                   stroke_width=5, stroke_fill=(10, 10, 14))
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
        lv.append(2 if r > 0.55 else 1 if r > 0.2 else 0)
    return lv


# ================================================================ RENDER ADEGAN
class Perender:
    def __init__(self, tema):
        self.tema = tema
        self.hujan = Hujan()
        self.kabut = None
        self.f_global = 0

    def adegan(self, a, latar, n_frame, mulut, kata_waktu, tulis):
        """a: dict adegan; latar: (lebar, dekat); kata_waktu: [(kata, warna, mulai, selesai)] detik."""
        dekat = a.get("shot") == "dekat"
        bg = latar[1] if dekat else latar[0]
        efek = set(a.get("efek") or [])
        tokoh = [t for t in (a.get("tokoh") or []) if karakter.cari(t.get("nama"))][:3]
        bicara = karakter.cari(a.get("bicara"))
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
            potong.append((grup[0][2], grup[-1][3], [(k, w) for k, w, _, _ in grup]))

        arah = random.choice((-1, 1))
        kilat_frame = set(random.sample(range(n_frame), k=min(2, n_frame))) if "kilat" in efek else set()
        mx, my = bg.width - LW, bg.height - LH

        for f in range(n_frame):
            t = f / FPS
            g = self.f_global
            p = f / max(1, n_frame - 1)
            # --- kamera pelan geser + zoom halus lewat crop
            ox = int(mx / 2 + arah * (p - 0.5) * mx * 0.8)
            oy = int(my * (0.6 - 0.2 * p))
            if "goyang" in efek:
                ox += random.randint(-10, 10)
                oy += random.randint(-8, 8)
            frame = bg.crop((ox, oy, ox + LW, oy + LH))

            # --- karakter
            for t_i, tk in enumerate(tokoh):
                k = karakter.cari(tk["nama"])
                rupa = k["rupa"]
                aksi = tk.get("aksi") or ("melayang" if rupa.get("hantu") == "melayang" else "diam")
                if rupa.get("hantu") == "lompat" and aksi == "jalan":
                    aksi = "lompat"
                ek = tk.get("ekspresi") if tk.get("ekspresi") in boneka.EKSPRESI else "normal"
                bicara_ini = bicara is k
                buka = mulut[f] if bicara_ini and f < len(mulut) else 0
                kedip = ((g + t_i * 37) % 86) < 3
                langkah = 1
                if dekat:
                    tinggi = int(LH * 0.95)
                    kaki_y = int(LH * 1.22)
                else:
                    tinggi = int(LH * 0.44 * (0.78 if rupa.get("kecil") else 1.0))
                    kaki_y = int(LH * 0.86)
                x = LW * POSISI.get(tk.get("posisi"), 0.5)
                y = kaki_y + math.sin((g + t_i * 20) / 9) * 3  # napas
                if aksi == "jalan":
                    x += (p - 1) * LW * 0.25 * (1 if tk.get("posisi") != "kanan" else -1)
                    langkah = (0, 1, 2, 1)[(f // 4) % 4]
                    y -= abs(math.sin(f / 4 * math.pi / 2)) * 6
                elif aksi == "lompat":
                    y -= abs(math.sin(f / 7)) * (LH * 0.06)
                elif aksi == "melayang":
                    y -= LH * 0.04 + math.sin(g / 12) * 14
                elif aksi == "gemetar":
                    x += random.randint(-4, 4)
                if ek == "kaget" and f < 6:  # loncat kaget
                    y -= (6 - f) * 6
                if rupa.get("hantu") and aksi == "melayang":
                    sp = boneka.sprite_transparan(k["nama"], ek, buka, kedip, langkah, tinggi)
                else:
                    sp = boneka.sprite(k["nama"], ek, buka, kedip, langkah, tinggi)
                frame.paste(sp, (int(x - sp.width / 2), int(y - sp.height * (690 / 720))), sp)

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

            # --- subtitle
            for i, (m, s, isi) in enumerate(potong):
                berikut = potong[i + 1][0] if i + 1 < len(potong) else 1e9
                if m <= t < berikut:
                    if i not in sub_img:
                        sub_img[i] = gambar_teks(isi)
                    si = sub_img[i]
                    frame.paste(si, (0, int(LH * 0.66)), si)
                    break

            tulis(frame.convert("RGB").tobytes())
            self.f_global += 1


def mulai_ffmpeg(audio, musik, out):
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{LW}x{LH}", "-r", str(FPS), "-i", "-",
           "-i", str(audio)]
    if musik:
        cmd += ["-stream_loop", "-1", "-i", str(musik), "-filter_complex",
                "[0:v]scale=1080:1920:flags=lanczos[v];[2:a]volume=0.10[m];"
                "[1:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-vf", "scale=1080:1920:flags=lanczos", "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)
