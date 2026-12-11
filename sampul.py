"""Sampul (thumbnail) video gaya kanal profesional, supaya orang ingin klik.

Komposisi (9:16, 1080x1920):
- latar adegan klimaks: diburamkan, digelapkan, diberi color grading sesuai tema + cahaya sorot
- tokoh utama close-up besar (kepala & badan atas) dengan ekspresi kaget/takut + rim light berwarna
- lawan/hantu di belakang sisi kanan, lebih gelap, dengan kabut di bawahnya
- judul 2 baris: baris atas putih tebal, kata kunci di kotak warna miring
- label tema & nama channel kecil yang rapi
"""
import math
import random
import textwrap
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import boneka
import config
import karakter

W, H = 1080, 1920
URL_FONT = "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf"
NAMA_CHANNEL = config.env("NAMA_CHANNEL", "CERITA WARGA PIXEL")
LABEL_TEMA = {"fakta": "FAKTA UNIK", "horor": "HOROR", "lucu": "KOMEDI", "horor-lucu": "HOROR KOMEDI", "legenda": "LEGENDA",
              "wonogiri": "MISTERI WONOGIRI", "kisah": "KISAH DESA",
              "kisah-kartun": "KISAH KAMPUNG"}
# (warna aksen, warna cahaya tokoh, warna bayangan grading)
GAYA = {"fakta": ((0, 150, 255), (120, 230, 255), (5, 35, 70)),
        "horor": ((214, 28, 40), (90, 170, 255), (10, 30, 60)),
        "wonogiri": ((214, 28, 40), (120, 200, 170), (12, 30, 28)),
        "horor-lucu": ((140, 60, 255), (255, 90, 170), (30, 12, 60)),
        "lucu": ((255, 140, 0), (255, 220, 90), (60, 25, 0)),
        "legenda": ((20, 150, 100), (255, 210, 120), (10, 40, 30)),
        "kisah": ((232, 150, 50), (255, 214, 140), (45, 25, 8)),
        "kisah-kartun": ((240, 120, 60), (255, 214, 140), (45, 22, 10))}


def _font(ukuran):
    """Font judul tebal (Anton). Diunduh sekali; kalau gagal pakai DejaVu Bold."""
    calon = [Path(__file__).with_name("fonts") / "Anton-Regular.ttf", config.DATA_DIR / "Anton-Regular.ttf"]
    for p in calon:
        if p.exists():
            return ImageFont.truetype(str(p), ukuran)
    try:
        r = requests.get(URL_FONT, timeout=20)
        if r.status_code == 200 and len(r.content) > 10000:
            calon[1].write_bytes(r.content)
            return ImageFont.truetype(str(calon[1]), ukuran)
    except Exception:
        pass
    return ImageFont.truetype(f"{config.FONT_DIR}/DejaVuSans-Bold.ttf", int(ukuran * 0.8))


def _latar(img, tema):
    """Latar sinematik: penuh layar, diburamkan (kedalaman), color grading, vignette, sorot cahaya."""
    aksen, cahaya, bayang = GAYA.get(tema, GAYA["horor"])
    img = img.convert("RGB")
    s = max(W / img.width, H / img.height) * 1.08
    img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
    x, y = (img.width - W) // 2, int((img.height - H) * 0.35)
    img = img.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(7))
    img = ImageEnhance.Color(img).enhance(1.25)
    arr = np.asarray(img).astype(np.float32) / 255
    # color grading: bayangan ke warna tema, terang tetap hangat
    lum = arr.mean(axis=2, keepdims=True)
    arr = arr * (0.55 + 0.45 * lum) + np.array(bayang, np.float32) / 255 * (1 - lum) * 0.55
    # sorot cahaya lembut di belakang tokoh utama (kiri bawah) + vignette
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sorot = np.exp(-(((xx - W * 0.38) / (W * 0.55)) ** 2 + ((yy - H * 0.7) / (H * 0.38)) ** 2))
    arr += sorot[..., None] * np.array(cahaya, np.float32) / 255 * 0.22
    vig = np.clip(1.25 - (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.55) / (H * 0.62)) ** 2), 0.18, 1)
    arr *= vig[..., None]
    return Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8))


def _tokoh(nama, ekspresi, tinggi, pose=None, halus=False):
    buka = 0.9 if ekspresi in ("kaget", "takut", "senang", "seram") else 0.3
    k = karakter.cari(nama) or {}
    if k.get("gaya3d"):          # tokoh Kisah 3D
        import warga3d
        tinggi = int(tinggi * 0.82)    # topi/caping tetap muat di sampul
        im, _, _ = warga3d.tokoh(k["nama"], ekspresi if ekspresi in warga3d.EKSPRESI else "kaget",
                                 2 if buka > 0.5 else 1, 0, tinggi, pose or {})
    else:
        im, _, _ = boneka.tokoh(nama, ekspresi, buka, 0, tinggi, pose or {}, halus=halus)
    return im.crop(im.getbbox()) if im.getbbox() else im


def _rim(im, warna, tebal=7, glow=26):
    """Rim light berwarna + pendar lembut di sekeliling tokoh (gaya poster film)."""
    a = im.getchannel("A")
    luar = a.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(tebal * 2 + 1))
    hasil = Image.new("RGBA", (im.width + glow * 4, im.height + glow * 4), (0, 0, 0, 0))
    pendar = Image.new("RGBA", im.size, warna + (0,))
    pendar.putalpha(luar.filter(ImageFilter.GaussianBlur(glow)).point(lambda v: int(v * 0.85)))
    hasil.alpha_composite(pendar, (glow * 2, glow * 2))
    garis = Image.new("RGBA", im.size, (255, 255, 255, 0))
    garis.putalpha(luar.point(lambda v: int(v * 0.95)))
    hasil.alpha_composite(garis, (glow * 2, glow * 2))
    hasil.alpha_composite(im, (glow * 2, glow * 2))
    return hasil


def _kabut(kanvas, y0, warna=(200, 210, 230), kuat=150, rnd=None):
    rnd = rnd or random.Random(3)
    lapis = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lapis)
    for _ in range(14):
        x, y = rnd.uniform(-200, W), rnd.uniform(y0, H)
        r = rnd.uniform(180, 380)
        d.ellipse((x - r, y - r * 0.4, x + r, y + r * 0.4), fill=warna + (rnd.randint(kuat // 3, kuat),))
    kanvas.alpha_composite(lapis.filter(ImageFilter.GaussianBlur(60)))


def _teks_garis(d, xy, teks, f, isi, garis=(0, 0, 0), tebal=10, bayang=True):
    x, y = xy
    if bayang:
        d.text((x + 6, y + 12), teks, font=f, fill=(0, 0, 0, 170), stroke_width=tebal, stroke_fill=(0, 0, 0, 170))
    d.text((x, y), teks, font=f, fill=isi, stroke_width=tebal, stroke_fill=garis)


def _ukuran_pas(d, teks, lebar, mulai, minimal=80):
    uk = mulai
    while uk > minimal and d.textlength(teks, font=_font(uk)) > lebar:
        uk -= 4
    return _font(uk), uk


def _judul(kanvas, teks, aksen, y=210):
    """Baris atas putih besar, kata kunci (baris bawah) di kotak warna yang sedikit miring."""
    kata = teks.upper().replace("?!", "").split()
    if len(kata) <= 1:
        atas, bawah = "", " ".join(kata)
    else:
        potong = max(1, math.ceil(len(kata) / 2) if len(kata) > 3 else len(kata) - 1)
        if len(" ".join(kata[potong:])) > 14 and potong < len(kata) - 1:
            potong += 1
        atas, bawah = " ".join(kata[:potong]), " ".join(kata[potong:])
    d = ImageDraw.Draw(kanvas)
    if atas:
        f, uk = _ukuran_pas(d, atas, W - 120, 170)
        x = (W - d.textlength(atas, font=f)) / 2
        _teks_garis(d, (x, y), atas, f, (255, 255, 255), tebal=max(8, uk // 15))
        y += int(uk * 1.12)
    # kotak kata kunci
    f, uk = _ukuran_pas(d, bawah, W - 190, 160)
    lebar = d.textlength(bawah, font=f)
    kotak = Image.new("RGBA", (int(lebar + 90), int(uk * 1.32)), (0, 0, 0, 0))
    dk = ImageDraw.Draw(kotak)
    dk.rounded_rectangle((0, 0, kotak.width - 1, kotak.height - 1), radius=26, fill=aksen + (255,))
    dk.rounded_rectangle((0, kotak.height * 0.55, kotak.width - 1, kotak.height - 1), radius=26,
                         fill=tuple(int(c * 0.82) for c in aksen) + (255,))
    dk.rounded_rectangle((0, 0, kotak.width - 1, kotak.height - 1), radius=26, outline=(255, 255, 255), width=6)
    dk.text((45, uk * 0.06), bawah, font=f, fill=(255, 255, 255), stroke_width=max(4, uk // 30),
            stroke_fill=tuple(int(c * 0.45) for c in aksen))
    kotak = kotak.rotate(-3, resample=Image.BICUBIC, expand=True)
    bayang = Image.new("RGBA", kotak.size, (0, 0, 0, 0))
    bayang.putalpha(kotak.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.6)))
    x = (W - kotak.width) // 2
    kanvas.alpha_composite(bayang, (x + 10, y + 16))
    kanvas.alpha_composite(kotak, (x, y))
    return y + kotak.height


def _label(kanvas, teks, aksen):
    d = ImageDraw.Draw(kanvas)
    f = _font(46)
    lb = d.textlength(teks, font=f)
    x, y = 56, 72
    d.rounded_rectangle((x, y, x + lb + 86, y + 76), radius=38, fill=(0, 0, 0, 150), outline=aksen, width=4)
    d.ellipse((x + 22, y + 26, x + 46, y + 50), fill=aksen)
    d.text((x + 60, y + 9), teks, font=f, fill=(255, 255, 255))


def _merek(kanvas):
    d = ImageDraw.Draw(kanvas)
    f = _font(38)
    lb = d.textlength(NAMA_CHANNEL, font=f)
    x, y = (W - lb) / 2 - 34, H - 118
    d.rounded_rectangle((x, y, x + lb + 68, y + 62), radius=31, fill=(0, 0, 0, 140))
    d.text((x + 34, y + 8), NAMA_CHANNEL, font=f, fill=(255, 255, 255, 230))


def _butir(kanvas, kuat=10, seed=1):
    """Butiran halus seperti poster film (menghilangkan kesan 'datar')."""
    rnd = np.random.default_rng(seed)
    n = rnd.normal(0, kuat, (H // 2, W // 2)).astype(np.float32)
    n = np.asarray(Image.fromarray(np.clip(n + 128, 0, 255).astype(np.uint8)).resize((W, H)), np.float32) - 128
    arr = np.asarray(kanvas).astype(np.float32)
    arr[..., :3] += n[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def _pilih_lawan(cerita, utama):
    adegan = cerita.get("adegan") or []
    if not adegan:
        return None
    puncak = adegan[min(max(0, int(cerita.get("puncak", 0) or 0)), len(adegan) - 1)]
    nama_puncak = [t.get("nama") for t in (puncak.get("tokoh") or []) if isinstance(t, dict)]
    semua = nama_puncak + [t.get("nama") for a in adegan for t in (a.get("tokoh") or []) if isinstance(t, dict)]
    calon = [n for n in semua if n and n != utama and karakter.cari(n)]
    hantu = [n for n in calon if karakter.cari(n).get("rupa", {}).get("hantu") or
             (hasattr(karakter, "adalah_setan") and karakter.adalah_setan(karakter.cari(n)))]
    return (hantu or calon or [None])[0]


# ================================================================ CERITA KARTUN: sampul "bikin penasaran"
GODA = {"horor": "JANGAN NONTON SENDIRIAN", "horor-lucu": "ENDINGNYA GAK NYANGKA", "lucu": "ENDINGNYA BIKIN NGAKAK",
        "legenda": "BANYAK YANG BELUM TAHU", "fakta": "KAMU PASTI BELUM TAHU", "kisah-kartun": "ENDINGNYA BIKIN NANGIS"}


def _lingkar_panah(kanvas, cx, cy, r, dari):
    """Lingkaran merah tebal di wajah 'rahasia' + panah melengkung dari judul (gaya thumbnail viral)."""
    lap = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    for tb, warna in ((26, (0, 0, 0, 120)), (16, (255, 30, 40, 255))):
        d.ellipse((cx - r, cy - r * 0.92, cx + r, cy + r * 0.92), outline=warna, width=tb)
    # panah melengkung
    x0, y0 = dari
    x1, y1 = cx - r * 0.75, cy - r * 0.75
    titik = []
    for i in range(31):
        t = i / 30
        bx = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + 40) + t * t * x1
        by = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (y1 - 60) + t * t * y1
        titik.append((bx, by))
    for tb, warna in ((30, (0, 0, 0, 120)), (18, (255, 30, 40, 255))):
        d.line(titik, fill=warna, width=tb, joint="curve")
    ax, ay = titik[-1]
    bx, by = titik[-4]
    sud = math.atan2(ay - by, ax - bx)
    ujung = [(ax + math.cos(sud) * 30, ay + math.sin(sud) * 30),
             (ax + math.cos(sud + 2.4) * 46, ay + math.sin(sud + 2.4) * 46),
             (ax + math.cos(sud - 2.4) * 46, ay + math.sin(sud - 2.4) * 46)]
    d.polygon(ujung, fill=(255, 30, 40, 255), outline=(0, 0, 0, 160))
    kanvas.alpha_composite(lap)


def _stiker(kanvas, teks, xy, sudut, isi=(255, 222, 0), warna_teks=(20, 10, 10), ukuran=70):
    f = _font(ukuran)
    d0 = ImageDraw.Draw(kanvas)
    lb = d0.textlength(teks, font=f)
    st = Image.new("RGBA", (int(lb + 70), int(ukuran * 1.45)), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rounded_rectangle((0, 0, st.width - 1, st.height - 1), radius=18, fill=isi + (255,), outline=(0, 0, 0), width=6)
    d.text((35, ukuran * 0.12), teks, font=f, fill=warna_teks)
    st = st.rotate(sudut, resample=Image.BICUBIC, expand=True)
    bay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    bay.putalpha(st.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.55)))
    x, y = int(xy[0] - st.width / 2), int(xy[1] - st.height / 2)
    kanvas.alpha_composite(bay, (x + 8, y + 12))
    kanvas.alpha_composite(st, (x, y))


def _pad(im, n):
    """Beri ruang kosong di sekeliling tokoh supaya pendar cahaya tidak terpotong kotak."""
    hasil = Image.new("RGBA", (im.width + 2 * n, im.height + 2 * n), (0, 0, 0, 0))
    hasil.alpha_composite(im, (n, n))
    return hasil


def _buat_kartun(cerita, latar_img, out, tema):
    """Sampul Cerita Kartun yang bikin penasaran: tokoh utama close-up kaget, sosok 'rahasia' di belakang
    (siluet gelap kalau bukan horor) dilingkari merah + panah, judul besar, tanda tanya, dan kalimat penggoda."""
    aksen, cahaya, _ = GAYA[tema]
    rnd = random.Random(str(cerita.get("judul")))
    seram = tema in ("horor", "horor-lucu", "wonogiri")
    kanvas = _latar(latar_img, tema).convert("RGBA")
    utama = cerita.get("utama")
    lawan = _pilih_lawan(cerita, utama)
    kepala = None
    if lawan:
        try:
            im = _tokoh(lawan, "seram" if seram else "senang", 1500, {"lk": 8, "lr": 8}, halus=True)
            if seram:
                im = ImageEnhance.Brightness(_pad(im, 90)).enhance(0.78)
                im = _rim(im, (255, 60, 60), tebal=4, glow=30)
            else:   # sosok rahasia: siluet gelap -> penonton penasaran siapa dia
                a = im.getchannel("A")
                gel = ImageEnhance.Brightness(im).enhance(0.18)
                gel.putalpha(a)
                gel = _pad(gel, 80)
                im = _rim(gel, cahaya, tebal=4, glow=24)
            lx, ly = W - int(im.width * 0.82), int(H * 0.30)
            kanvas.alpha_composite(im, (lx, ly))
            kepala = (lx + im.width * 0.5, ly + im.height * 0.2, im.width * 0.3)
            if seram:
                _kabut(kanvas, H * 0.64, (170, 180, 210), 120, rnd)
            else:
                f = _font(330)
                d = ImageDraw.Draw(kanvas)
                _teks_garis(d, (kepala[0] - 75, kepala[1] - 190), "?", f, (255, 255, 255), garis=(20, 10, 30),
                            tebal=14)
        except Exception as e:
            print("Sampul: lawan dilewati:", e, flush=True)
    if utama and karakter.cari(utama):
        try:
            ek = "takut" if seram else "kaget"
            im = _tokoh(utama, ek, 2050, {"lk": 128, "lr": 128, "kepala": 6}, halus=True)
            im = im.crop((0, 0, im.width, int(im.height * 0.62)))
            try:
                import animasi
                im = animasi.rim_light(im, 0.8, -0.6, cahaya, 1.0)
            except Exception:
                pass
            im = _rim(_pad(im, 100), cahaya, tebal=6, glow=34)
            kanvas.alpha_composite(im, (int(W * 0.32 - im.width / 2), H - im.height + 140))
        except Exception as e:
            print("Sampul: tokoh utama dilewati:", e, flush=True)

    grad = np.zeros((H, W), np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None]
    grad += np.clip(1 - yy / (H * 0.40), 0, 1) ** 1.5 * 210
    grad += np.clip((yy - H * 0.84) / (H * 0.16), 0, 1) * 150
    gelap = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gelap.putalpha(Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8)))
    kanvas.alpha_composite(gelap)

    label = LABEL_TEMA.get(tema, "CERITA")
    if int(cerita.get("part") or 1) > 1:
        label += f" · PART {cerita['part']}"
    _label(kanvas, label, aksen)
    teks = str(cerita.get("teks_sampul") or cerita.get("teks_hook") or cerita.get("judul") or "")
    teks = " ".join(teks.replace("...", "").replace("!", "").replace("?", "").split()[:6])
    bawah_judul = _judul(kanvas, teks, aksen, y=190)
    if kepala:
        _lingkar_panah(kanvas, kepala[0], kepala[1], kepala[2], (W * 0.2, bawah_judul + 40))
    goda = GODA.get(tema)
    if goda:
        _stiker(kanvas, goda, (W * 0.5, H - 230), 3 if rnd.random() < 0.5 else -3)
    _merek(kanvas)
    kanvas = _butir(kanvas, 7, seed=len(teks))
    out = Path(out)
    kanvas.convert("RGB").save(out, "JPEG", quality=93)
    return out


def buat(cerita, latar_img, out):
    """Buat sampul untuk cerita. latar_img: gambar latar adegan klimaks (PIL). Hasil: path JPG."""
    tema = cerita.get("tema") if cerita.get("tema") in GAYA else "horor"
    if tema != "kisah":                  # Cerita Kartun: sampul baru (Kisah 3D tetap seperti sebelumnya)
        try:
            return _buat_kartun(cerita, latar_img, out, tema)
        except Exception as e:
            print("Sampul kartun baru gagal, pakai yang lama:", e, flush=True)
    aksen, cahaya, _ = GAYA[tema]
    rnd = random.Random(str(cerita.get("judul")))
    seram = tema in ("horor", "horor-lucu", "wonogiri")
    kanvas = _latar(latar_img, tema).convert("RGBA")
    utama = cerita.get("utama")
    lawan = _pilih_lawan(cerita, utama)

    # lawan / hantu: besar di kanan, agak gelap, menjulang di belakang tokoh utama
    if lawan:
        try:
            im = _tokoh(lawan, "seram" if seram else "senang", 1550)
            im = ImageEnhance.Brightness(im).enhance(0.82 if seram else 0.95)
            im = _rim(im, (255, 60, 60) if seram else cahaya, tebal=4, glow=30)
            kanvas.alpha_composite(im, (W - int(im.width * 0.80), int(H * 0.25)))
            if seram:
                _kabut(kanvas, H * 0.62, (170, 180, 210), 120, rnd)
        except Exception as e:
            print("Sampul: lawan dilewati:", e, flush=True)
    # tokoh utama: close-up kepala & badan atas, ekspresi kaget/takut
    if utama and karakter.cari(utama):
        try:
            ek = "takut" if seram else "kaget"
            im = _tokoh(utama, ek, 1950, {"lk": 16, "lr": 16, "kepala": 7})
            im = im.crop((0, 0, im.width, int(im.height * 0.66)))     # potong di pinggang
            im = _rim(im, cahaya, tebal=6, glow=34)
            x = int(W * 0.34 - im.width / 2)
            kanvas.alpha_composite(im, (x, H - im.height + 30))
        except Exception as e:
            print("Sampul: tokoh utama dilewati:", e, flush=True)

    # gradasi gelap di atas & bawah supaya teks selalu terbaca
    grad = np.zeros((H, W), np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None]
    grad += np.clip(1 - yy / (H * 0.42), 0, 1) ** 1.5 * 200
    grad += np.clip((yy - H * 0.86) / (H * 0.14), 0, 1) * 140
    gelap = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gelap.putalpha(Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8)))
    kanvas.alpha_composite(gelap)

    label = LABEL_TEMA.get(tema, "CERITA")
    if int(cerita.get("part") or 1) > 1:   # "PART" hanya untuk cerita bersambung
        label += f" · PART {cerita['part']}"
    _label(kanvas, label, aksen)
    teks = str(cerita.get("teks_sampul") or cerita.get("teks_hook") or cerita.get("judul") or "")
    teks = " ".join(teks.replace("...", "").replace("!", "").split()[:5])
    _judul(kanvas, teks, aksen)
    _merek(kanvas)
    kanvas = _butir(kanvas, 7, seed=len(teks))

    out = Path(out)
    kanvas.convert("RGB").save(out, "JPEG", quality=93)
    return out
