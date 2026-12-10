"""Tokoh WARGA DESA bergaya animasi 3D semi-realistis (seperti film animasi 3D profesional) untuk Proyek 3
"Kisah 3D". Proporsi tubuh manusia asli (±6 kepala), wajah lengkap (mata beriris dengan kelopak & bulu mata,
alis, hidung, bibir, gigi, telinga, kerutan untuk orang tua), tangan dengan 5 jari, siku, lutut, kaki
dengan sandal/sepatu, pakaian berdetail (kerah, kancing, saku, batik, lurik, jarik, kebaya, kerudung).
Semua bentuk digembungkan & disinari 3D lewat bentuk3d.gembung (key light, rim light, ambient occlusion).

Antarmuka sama dengan boneka.tokoh(): tokoh(nama, ekspresi, buka, kedip, tinggi, pose, lirik)
-> (RGBA, ax, ay) dengan (ax, ay) = titik kaki di tanah. Desain selalu sama untuk masukan yang sama.
Pose: lk/lr (lengan kiri/kanan, 0 = turun, 90 = ke samping, 160 = ke atas), kk/kr (ayun kaki),
kepala (miring derajat), angguk.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from bentuk3d import SS, _elips, _kanvas, _kecil, _putar, _rgb, gembung

# ================================================================ PEMERAN (10 warga, masing-masing khas)
# rambut: pendek | rapi | modern | sanggul | panjang | kuncir | None ; topi: caping | peci | blangkon | kerudung
WARGA = [
    {"nama": "Pak Karto", "hubungan": "suami Bu Ningsih, ayah Lastri & Tole, buruh tani penggarap sawah", "jarak_mata": 1.06, "iris": "#3A2416", "alis_bentuk": "lurus", "wajah": "panjang", "mata": "sayu", "hidung": "pesek", "bibir": "tebal", "telinga": "besar", "kerut_dahi": True, "postur": "bungkuk_sedikit", "sifat": "petani 55 tahun yang jujur & sederhana, kulit legam terbakar matahari, kumis "
     "tebal, selalu pakai caping, kemeja lusuh lengan digulung, celana digulung sampai betis",
     "gemini": ("Schedar", "bapak petani desa Jawa berumur 50-an, jujur dan sederhana, suara hangat agak berat, "
                "pelan dan tulus"),
     "jk": "pria", "umur": "tua", "kulit": "#8E5B3A", "rambut": "pendek", "warna_rambut": "#2B2522",
     "topi": "caping", "kumis": "tebal", "alis": "tebal", "keriput": 2, "badan": "kurus",
     "atasan": "kemeja", "baju": "#6F7F4B", "lengan": "gulung", "bawahan": "celana_gulung", "celana": "#5B4632",
     "alas": "sandal", "sandal": "#3A3A3A"},
    {"nama": "Juragan Wiryo", "hubungan": "juragan beras terkaya di desa, pemilik banyak sawah & gudang beras", "jarak_mata": 0.92, "iris": "#2A1A10", "alis_bentuk": "lebat", "wajah": "tembem", "mata": "sipit", "hidung": "besar", "bibir": "tipis", "mulut_dasar": -0.35, "tahi_lalat": (0.3, 0.74), "dagu_ganda": True, "postur": "tegap", "akimbo": True, "kepala": 1.04, "sifat": "juragan beras 60 tahun yang kaya, terkenal pelit & galak, perut buncit, "
     "berkacamata, peci hitam, kemeja batik coklat emas, cincin batu akik",
     "gemini": ("Zubenelgenubi", "juragan kaya di desa yang galak dan pelit, suara berat berwibawa, ketus, "
                "tapi sebenarnya berhati baik"),
     "jk": "pria", "umur": "tua", "kulit": "#E3B48C", "rambut": "pendek", "warna_rambut": "#6B6560",
     "topi": "peci", "kumis": "tipis", "alis": "tebal", "kacamata": True, "keriput": 2, "badan": "buncit",
     "atasan": "batik", "baju": "#7A4A22", "motif": "#D9A54A", "lengan": "panjang", "bawahan": "celana",
     "celana": "#26231F", "alas": "sepatu", "sepatu": "#1E1A18", "cincin": True},
    {"nama": "Tole", "hubungan": "anak bungsu Pak Karto & Bu Ningsih, adik Lastri, teman main Ayu", "jarak_mata": 1.1, "iris": "#4A2C18", "wajah": "bulat", "mata": "besar", "hidung": "kecil", "gigi": "kelinci", "bintik": True, "telinga": "besar", "rambut_gaya": "jabrik", "sifat": "anak laki-laki desa 10 tahun yang polos, rajin, dan banyak tanya, kaos putih dan "
     "celana pendek merah seragam SD",
     "gemini": ("Sadachbia", "anak laki-laki desa umur 10 tahun, polos, lincah, suara imut dan ceria"),
     "jk": "pria", "umur": "anak", "kulit": "#A86F48", "rambut": "pendek", "warna_rambut": "#1E1A18",
     "alis": "tipis", "badan": "anak", "atasan": "kaos", "baju": "#F1EEE6", "lengan": "pendek",
     "bawahan": "celana_pendek", "celana": "#B3262C", "alas": "sandal", "sandal": "#2F5D9E",
     "efek_suara": "anak", "skala": 0.72},
    {"nama": "Mbok Darmi", "hubungan": "pemilik warung kopi tempat warga berkumpul, nenek Ayu, bibi Mas Bayu", "jarak_mata": 1.0, "iris": "#3E2717", "alis_bentuk": "tipis_tinggi", "wajah": "tembem", "mata": "ceria", "hidung": "pesek", "bibir": "tebal", "mulut_dasar": 0.45, "pipi_merah": True, "tahi_lalat": (-0.16, 0.8), "akimbo": True, "sifat": "pemilik warung kopi 50-an yang ramah, cerewet, tahu semua gosip desa, "
     "bersanggul, kebaya merah muda, kain jarik batik, celemek",
     "gemini": ("Sulafat", "ibu pemilik warung kopi di desa Jawa, ramah, cerewet, logat Jawa medok, suara hangat"),
     "jk": "wanita", "umur": "tua", "kulit": "#B97E55", "rambut": "sanggul", "warna_rambut": "#2A2320",
     "alis": "tipis", "keriput": 1, "badan": "gemuk", "atasan": "kebaya", "baju": "#C25B7A",
     "lengan": "panjang", "bawahan": "jarik", "celana": "#6E4B2A", "motif": "#E3C08A", "celemek": "#EFE6D2",
     "alas": "sandal", "sandal": "#7A4A2A", "anting": True},
    {"nama": "Bu Ningsih", "hubungan": "istri Pak Karto, ibu Lastri & Tole", "jarak_mata": 1.02, "iris": "#5A3A22", "alis_bentuk": "lengkung", "wajah": "oval", "mata": "teduh", "hidung": "mancung", "mulut_dasar": 0.2, "sifat": "istri Pak Karto 45 tahun yang sabar dan penyayang, berkerudung hijau, "
     "blus biru, rok panjang",
     "gemini": ("Callirrhoe", "ibu rumah tangga desa yang sabar dan lembut, suara tenang penuh kasih sayang"),
     "jk": "wanita", "umur": "dewasa", "kulit": "#D6A47C", "rambut": None, "topi": "kerudung",
     "warna_topi": "#6FA36A", "alis": "tipis", "badan": "sedang", "atasan": "blus", "baju": "#4E7FA6",
     "lengan": "panjang", "bawahan": "rok", "celana": "#4A3B33", "alas": "sandal", "sandal": "#6B4A35"},
    {"nama": "Lastri", "hubungan": "anak sulung Pak Karto & Bu Ningsih, kakak Tole", "jarak_mata": 1.0, "iris": "#6B4526", "wajah": "hati", "mata": "besar", "hidung": "mancung", "bibir": "penuh", "alis_bentuk": "tegas", "postur": "tegap", "bulu_mata": True, "sifat": "gadis desa 17 tahun yang pintar dan berani, anak Pak Karto, rambut hitam "
     "panjang, blus kuning, rok ungu",
     "gemini": ("Autonoe", "gadis desa umur 17 tahun, pintar, berani, ceria, suara jernih dan cerah"),
     "jk": "wanita", "umur": "muda", "kulit": "#E8BE98", "rambut": "panjang", "warna_rambut": "#17120F",
     "alis": "tipis", "badan": "langsing", "atasan": "blus", "baju": "#F0C24B", "lengan": "pendek",
     "bawahan": "rok", "celana": "#6C4B93", "alas": "flat", "sepatu": "#3B2A44", "skala": 0.94},
    {"nama": "Pak Lurah Harjo", "hubungan": "kepala desa", "jarak_mata": 0.95, "iris": "#33200F", "wajah": "kotak", "mata": "tajam", "hidung": "mancung", "bibir": "tipis", "alis_bentuk": "tegas", "postur": "tegap", "dagu_naik": True, "sifat": "kepala desa 52 tahun yang berwibawa tapi suka pencitraan, seragam "
     "dinas khaki dengan lencana, rambut klimis beruban di samping, kumis rapi, sepatu hitam mengkilap",
     "gemini": ("Alnilam", "kepala desa berwibawa umur 50-an, suara tegas lantang seperti pidato, sedikit sok"),
     "jk": "pria", "umur": "tua", "kulit": "#C18D66", "rambut": "rapi", "warna_rambut": "#2A2624",
     "uban_samping": True, "kumis": "rapi", "alis": "tebal", "keriput": 1, "badan": "tegap",
     "atasan": "dinas", "baju": "#B9A47A", "lengan": "pendek", "bawahan": "celana", "celana": "#5E543F",
     "alas": "sepatu", "sepatu": "#151312", "jam": True, "skala": 1.03},
    {"nama": "Mas Bayu", "hubungan": "keponakan Mbok Darmi, tukang ojek & montir desa", "jarak_mata": 0.97, "iris": "#2E1C10", "wajah": "oval", "mata": "tajam", "hidung": "mancung", "senyum_miring": True, "luka_alis": True, "postur": "santai", "sifat": "pemuda 25 tahun tukang ojek & montir yang humoris, rambut model kekinian, "
     "jenggot tipis, jaket denim, kaos putih, celana jeans, sepatu kets",
     "gemini": ("Puck", "pemuda desa umur 25-an, humoris, santai, gaul, suara ceria dan cepat"),
     "jk": "pria", "umur": "muda", "kulit": "#A9744C", "rambut": "modern", "warna_rambut": "#1A1512",
     "alis": "tebal", "jenggot": True, "badan": "atletis", "atasan": "jaket", "baju": "#3F6B9C",
     "dalam": "#F2F0EA", "lengan": "panjang", "bawahan": "celana", "celana": "#2E3F5E",
     "alas": "kets", "sepatu": "#EDEDED", "skala": 1.02},
    {"nama": "Mbah Kromo", "hubungan": "sesepuh desa paling tua, dihormati semua warga", "jarak_mata": 1.04, "iris": "#4A4038", "wajah": "panjang", "mata": "sipit", "hidung": "besar", "gigi": "ompong", "telinga": "besar", "kerut_dahi": True, "sifat": "sesepuh desa 80 tahun yang bijak dan tahu cerita lama, keriput, kumis & "
     "jenggot putih tipis, blangkon, baju lurik, sarung kotak-kotak, membawa tongkat kayu",
     "gemini": ("Algenib", "kakek sesepuh desa Jawa umur 80-an, bijak, suara serak tua pelan penuh wibawa"),
     "jk": "pria", "umur": "lansia", "kulit": "#9A6A48", "rambut": None, "warna_rambut": "#E8E4DC",
     "topi": "blangkon", "kumis": "putih", "jenggot_putih": True, "alis": "putih", "keriput": 3,
     "badan": "kurus", "bungkuk": True, "atasan": "lurik", "baju": "#5C4632", "motif": "#2B2018",
     "lengan": "panjang", "bawahan": "sarung", "celana": "#3D5A4A", "motif2": "#B8463C",
     "alas": "sandal", "sandal": "#4A3524", "tongkat": True, "skala": 0.95},
    {"nama": "Ayu", "hubungan": "cucu Mbok Darmi, teman main Tole", "jarak_mata": 1.12, "iris": "#5A361C", "alis_bentuk": "lengkung", "wajah": "bulat", "mata": "besar", "hidung": "kecil", "bibir": "mungil", "pipi_merah": True, "mulut_dasar": 0.3, "bulu_mata": True, "sifat": "anak perempuan 7 tahun yang lucu, manja, dan cerewet, cucu Mbok Darmi, rambut kuncir dua "
     "berpita merah, baju terusan merah muda bermotif bunga",
     "gemini": ("Leda", "anak perempuan umur 7 tahun, lucu, manja, suara imut tinggi dan ceria"),
     "jk": "wanita", "umur": "anak", "kulit": "#D49C76", "rambut": "kuncir", "warna_rambut": "#1E1714",
     "pita": "#D9343C", "alis": "tipis", "badan": "anak", "atasan": "terusan", "baju": "#F09AB4",
     "motif": "#FFFFFF", "lengan": "pendek", "bawahan": "terusan", "celana": "#F09AB4",
     "alas": "sandal", "sandal": "#E2574C", "efek_suara": "anak", "skala": 0.62},
]
_PETA = {w["nama"].lower(): w for w in WARGA}
EKSPRESI = ("normal", "senang", "takut", "kaget", "marah", "sedih", "pusing")
GAYA_LATAR_3D = ("stylized 3D animated film render like a Pixar or Blender short film, soft global illumination, "
                 "warm cinematic lighting, gentle ambient occlusion, detailed but clean, Indonesian Javanese village")


def cari(nama):
    return _PETA.get(str(nama or "").strip().lower())


def _w(nama):
    return _PETA[nama.lower()]


def _c(h, f=1.0, a=None):
    v = tuple(int(min(255, max(0, x * 255 * f))) for x in _rgb(h))
    return v + (a,) if a is not None else v


def _campur(h1, h2, t):
    a, b = _rgb(h1), _rgb(h2)
    return tuple(int(255 * (a[i] * (1 - t) + b[i] * t)) for i in range(3))


# ================================================================ PROPORSI
def _prop(w):
    """Ukuran tubuh (pecahan tinggi H, y diukur dari ubun-ubun ke bawah). Proporsi seperti tokoh Proyek 1:
    kepala besar (±2,6 kepala), badan & kaki pendek, tapi tiap tokoh beda bentuk badannya."""
    anak = w.get("umur") == "anak"
    wanita = w.get("jk") == "wanita"
    hu = (0.40 if anak else 0.36) * w.get("kepala", 1.0)                 # tinggi kepala
    bahu = {"anak": 0.118, "kurus": 0.118, "langsing": 0.112, "sedang": 0.122, "gemuk": 0.15,
            "buncit": 0.15, "tegap": 0.145, "atletis": 0.14}.get(w.get("badan"), 0.13)
    hw_f = {"bulat": 0.96, "tembem": 1.0, "kotak": 0.9, "oval": 0.84, "panjang": 0.76, "hati": 0.84}.get(
        w.get("wajah"), 0.86)
    p = {
        "hu": hu, "hw": hu * hw_f,
        "bahu_y": hu * 1.04, "bahu": bahu,
        "pinggang_y": 0.585 if not anak else 0.62, "pinggul_y": 0.69 if not anak else 0.72,
        "pinggang": bahu * (0.86 if not wanita else 0.76), "pinggul": bahu * (0.88 if not wanita else 0.96),
        "lutut_y": 0.835 if not anak else 0.85, "mata_kaki_y": 0.962,
        "lengan_atas": 0.125 if not anak else 0.115, "lengan_bawah": 0.11 if not anak else 0.1,
        "tangan": 0.07 if not anak else 0.065,
        "tebal_lengan": 0.03 if not anak else 0.028, "tebal_kaki": 0.042 if not anak else 0.04,
    }
    if w.get("badan") == "buncit":
        p["pinggang"] = bahu * 1.1
    if w.get("badan") == "gemuk":
        p["pinggang"], p["pinggul"] = bahu * 1.0, bahu * 1.06
        p["tebal_lengan"] *= 1.25
        p["tebal_kaki"] *= 1.15
    if w.get("badan") in ("tegap", "atletis"):
        p["tebal_lengan"] *= 1.12
    if w.get("badan") in ("kurus", "langsing"):
        p["tebal_lengan"] *= 0.88
        p["tebal_kaki"] *= 0.88
    # satuan detail pakaian (ukuran motif, lipatan) mengikuti tinggi badan, bukan ukuran kepala
    p["hb"] = (p["pinggul_y"] - p["bahu_y"]) / 1.9
    return p


def _gemb(lapis, gambar, warna, W_, H_, tebal=0.35, kilap=0.12, rim=0.38, bulu=0.03, seed=1, ao=0.3, warna_img=None):
    """Gambar bentuk ke mask, warnai, sinari 3D, tumpuk ke lapis."""
    m, c = _kanvas(W_, H_)
    gambar(ImageDraw.Draw(m))
    if warna_img is not None:
        c = warna_img
    else:
        c.paste(warna, (0, 0, W_, H_))
    lapis.alpha_composite(gembung(m, c, tebal=tebal, kilap=kilap, rim=rim, bulu=bulu, seed=seed, ao=ao))


def _blur(img, r):
    """Gaussian blur hanya di area yang ada isinya (jauh lebih cepat untuk lapisan kecil di kanvas besar)."""
    r = max(0.3, float(r))
    bb = img.getbbox() if img.mode in ("RGBA", "LA", "L") else None
    if not bb:
        return img.filter(ImageFilter.GaussianBlur(r)) if img.mode not in ("RGBA", "LA", "L") else img
    pad = int(r * 3) + 2
    x0, y0 = max(0, bb[0] - pad), max(0, bb[1] - pad)
    x1, y1 = min(img.width, bb[2] + pad), min(img.height, bb[3] + pad)
    out = Image.new(img.mode, img.size, 0 if img.mode == "L" else (0,) * len(img.mode))
    out.paste(img.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(r)), (x0, y0))
    return out


def _tenun(c, kuat=0.06, seed=3):
    """Tekstur serat kain halus (tenunan) supaya baju tidak terlihat seperti plastik."""
    w, h = c.size
    rng = np.random.default_rng(seed)
    n = rng.random((max(2, h // 2), max(2, w // 2)), dtype=np.float32)
    n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.NEAREST), np.float32) / 255
    garis = (np.sin(np.arange(w, dtype=np.float32) * 1.3)[None, :] + np.sin(np.arange(h, dtype=np.float32) * 1.3)[:, None]) * 0.25
    a = np.asarray(c, np.float32) * (1 + kuat * (n - 0.5 + garis * 0.5))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _jahitan(d, titik, warna, lebar, putus):
    """Garis jahitan putus-putus mengikuti titik-titik."""
    for (x0, y0), (x1, y1) in zip(titik, titik[1:]):
        pj = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(pj / (putus * 2)))
        for k in range(n):
            t0, t1 = k / n, (k + 0.5) / n
            d.line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)],
                   fill=warna, width=max(1, int(lebar)))


def _lipatan(c, garis, f=0.7, lebar=4, blur=3, terang=None):
    """Lipatan/kerutan kain: garis gelap (dan sorot terang di sebelahnya) yang dilembutkan, di peta warna."""
    lap = Image.new("RGBA", c.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    for g in garis:
        d.line(g, fill=(0, 0, 0, int(255 * (1 - f))), width=max(1, int(lebar)), joint="curve")
        if terang:
            d.line([(x + lebar * 0.9, y - lebar * 0.4) for x, y in g], fill=(255, 255, 255, terang), width=max(1, int(lebar * 0.6)))
    lap = _blur(lap, (blur))
    base = c.convert("RGBA")
    base.alpha_composite(lap)
    return base.convert("RGB")


def _kapsul(d, x0, y0, x1, y1, r0, r1=None, fill=255):
    """Bentuk lonjong dari titik (x0,y0) ke (x1,y1) dengan jari-jari ujung r0 & r1 (meruncing)."""
    r1 = r0 if r1 is None else r1
    ang = math.atan2(y1 - y0, x1 - x0)
    nx, ny = -math.sin(ang), math.cos(ang)
    d.polygon([(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1),
               (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)], fill=fill)
    d.ellipse([x0 - r0, y0 - r0, x0 + r0, y0 + r0], fill=fill)
    d.ellipse([x1 - r1, y1 - r1, x1 + r1, y1 + r1], fill=fill)


# ================================================================ BADAN (tanpa lengan & kaki)
@lru_cache(maxsize=96)
def _badan(nama, H):
    """Leher + badan + pinggul + (rok/jarik/sarung sampai mata kaki). Acuan: titik kaki di (W/2, bawah)."""
    w = _w(nama)
    p = _prop(w)
    u = H * SS
    W_, H_ = int(0.62 * u), int(1.0 * u)
    cx = W_ / 2
    Y = lambda f: f * u          # y dari ubun-ubun
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    kulit = _c(w["kulit"])
    bahu_y, bahu = Y(p["bahu_y"]), p["bahu"] * u
    pg_y, pg = Y(p["pinggang_y"]), p["pinggang"] * u
    pl_y, pl = Y(p["pinggul_y"]), p["pinggul"] * u
    hu = p["hb"] * u          # satuan detail badan
    hk = p["hu"] * u          # tinggi kepala
    # leher
    leher_r = p["hw"] * u * 0.2
    _gemb(lapis, lambda d: d.rounded_rectangle([cx - leher_r, Y(p["hu"] * 0.80), cx + leher_r, bahu_y + hu * 0.18],
                                               radius=int(leher_r * 0.6), fill=255),
          _c(w["kulit"], 0.76), W_, H_, tebal=0.5, seed=3)
    bawahan = w.get("bawahan")
    panjang_bawah = bawahan in ("rok", "jarik", "sarung", "terusan")
    # ------------- bawahan panjang (rok/jarik/sarung) - di belakang atasan
    if panjang_bawah:
        ujung = Y(p["mata_kaki_y"] - 0.02) if bawahan != "terusan" else Y(p["lutut_y"] - 0.01)
        lebar_bawah = pl * (1.25 if bawahan == "rok" else 1.05 if bawahan in ("jarik", "sarung") else 1.35)

        def rok(d):
            d.polygon([(cx - pg * 0.98, pg_y - hu * 0.05), (cx + pg * 0.98, pg_y - hu * 0.05),
                       (cx + pl * 1.02, pl_y), (cx + lebar_bawah, ujung), (cx - lebar_bawah, ujung),
                       (cx - pl * 1.02, pl_y)], fill=255)
            _elips(d, cx, ujung, lebar_bawah, hu * 0.06, 255)
        c = Image.new("RGB", (W_, H_), _c(w["celana"]))
        dc = ImageDraw.Draw(c)
        if bawahan == "jarik":          # batik parang (garis miring berulang)
            mt = _c(w.get("motif", "#E3C08A"))
            s = hu * 0.22
            for k in range(-30, 30):
                x0 = cx + k * s * 0.5
                dc.line([(x0, pg_y), (x0 + (ujung - pg_y) * 0.55, ujung)], fill=mt, width=max(2, int(s * 0.12)))
                dc.line([(x0 + s * 0.18, pg_y), (x0 + s * 0.18 + (ujung - pg_y) * 0.55, ujung)],
                        fill=_c(w["celana"], 0.7), width=max(1, int(s * 0.06)))
        elif bawahan == "sarung":       # kotak-kotak sarung
            s = hu * 0.26
            m2 = _c(w.get("motif2", "#B8463C"))
            for k in range(-20, 21):
                dc.line([(cx + k * s, pg_y), (cx + k * s, ujung)], fill=m2, width=max(2, int(s * 0.16)))
            for k in range(0, 40):
                yy = pg_y + k * s
                dc.line([(0, yy), (W_, yy)], fill=m2, width=max(2, int(s * 0.16)))
            dc.rectangle([cx - pl * 1.1, pl_y + hu * 0.5, cx + pl * 1.1, pl_y + hu * 0.95], fill=_c(w["celana"], 0.75))
        elif bawahan == "terusan":      # gaun anak bermotif bunga
            mt = _c(w.get("motif", "#FFFFFF"))
            s = hu * 0.28
            for i in range(-6, 7):
                for j in range(0, 12):
                    bx, by = cx + i * s + (j % 2) * s * 0.5, pg_y + j * s * 0.8
                    for a in range(5):
                        t = a * 2 * math.pi / 5
                        _elips(dc, bx + math.cos(t) * s * 0.1, by + math.sin(t) * s * 0.1, s * 0.07, s * 0.07, mt)
                    _elips(dc, bx, by, s * 0.05, s * 0.05, (245, 200, 80))
        # lipatan kain (garis gelap lembut)
        for k in (-0.55, -0.15, 0.3, 0.7):
            dc.line([(cx + k * pl * 0.8, pl_y), (cx + k * lebar_bawah * 0.95, ujung)], fill=_c(w["celana"], 0.78),
                    width=max(2, int(hu * 0.03)))
        _gemb(lapis, rok, None, W_, H_, tebal=0.28, rim=0.3, bulu=0.02, seed=5, warna_img=c)
    # ------------- atasan
    atasan = w.get("atasan")
    batas_bawah = pl_y + hu * (0.15 if not panjang_bawah else -0.05)
    if atasan in ("kebaya", "batik", "lurik", "dinas", "jaket"):
        batas_bawah = pl_y + hu * 0.32
    if atasan == "terusan":
        batas_bawah = pg_y + hu * 0.1

    def torso(d):
        d.polygon([(cx - bahu * 0.98, bahu_y + hu * 0.02), (cx - bahu * 0.55, bahu_y - hu * 0.10),
                   (cx + bahu * 0.55, bahu_y - hu * 0.10), (cx + bahu * 0.98, bahu_y + hu * 0.02),
                   (cx + bahu * 1.0, bahu_y + hu * 0.55), (cx + pg, pg_y), (cx + pl * 1.02, batas_bawah),
                   (cx - pl * 1.02, batas_bawah), (cx - pg, pg_y), (cx - bahu * 1.0, bahu_y + hu * 0.55)], fill=255)
        _elips(d, cx - bahu * 0.86, bahu_y + hu * 0.1, bahu * 0.16, hu * 0.14, 255)      # bahu membulat
        _elips(d, cx + bahu * 0.86, bahu_y + hu * 0.1, bahu * 0.16, hu * 0.14, 255)
        if w.get("badan") == "buncit":
            _elips(d, cx, pg_y + hu * 0.05, pg * 1.12, hu * 0.85, 255)
        if w.get("jk") == "wanita" and w.get("umur") not in ("anak",):
            for s in (-1, 1):
                _elips(d, cx + s * bahu * 0.42, bahu_y + hu * 0.75, bahu * 0.36, hu * 0.36, 255)
    c = Image.new("RGB", (W_, H_), _c(w["baju"]))
    dc = ImageDraw.Draw(c)
    gelap = _c(w["baju"], 0.72)
    tl = max(2, int(hu * 0.025))
    if atasan == "batik":            # motif batik kawung
        mt = _c(w.get("motif", "#D9A54A"))
        s = hu * 0.32
        for i in range(-8, 9):
            for j in range(-2, 12):
                bx, by = cx + i * s, bahu_y + j * s
                for a in range(4):
                    t = a * math.pi / 2 + math.pi / 4
                    _elips(dc, bx + math.cos(t) * s * 0.22, by + math.sin(t) * s * 0.22, s * 0.16, s * 0.1 if a % 2 else s * 0.16, mt)
                _elips(dc, bx, by, s * 0.05, s * 0.05, gelap)
    elif atasan == "lurik":          # garis-garis lurik vertikal
        mt = _c(w.get("motif", "#2B2018"))
        s = hu * 0.09
        for k in range(-40, 41):
            dc.line([(cx + k * s, 0), (cx + k * s, H_)], fill=mt, width=max(1, int(s * (0.35 if k % 3 else 0.6))))
    elif atasan == "kebaya":
        mt = _c(w["baju"], 1.25)
        for k in range(14):          # renda di tepi depan
            _elips(dc, cx - hu * 0.12 + (k % 2) * hu * 0.02, bahu_y + hu * 0.05 + k * hu * 0.12, hu * 0.035, hu * 0.035, mt)
            _elips(dc, cx + hu * 0.12 - (k % 2) * hu * 0.02, bahu_y + hu * 0.05 + k * hu * 0.12, hu * 0.035, hu * 0.035, mt)
    elif atasan == "jaket":          # jaket denim terbuka + kaos dalam
        dalam = _c(w.get("dalam", "#F2F0EA"))
        dc.polygon([(cx - bahu * 0.38, bahu_y - hu * 0.08), (cx + bahu * 0.38, bahu_y - hu * 0.08),
                    (cx + bahu * 0.3, batas_bawah), (cx - bahu * 0.3, batas_bawah)], fill=dalam)
        for s in (-1, 1):            # jahitan & saku dada
            dc.line([(cx + s * bahu * 0.32, bahu_y), (cx + s * bahu * 0.27, batas_bawah)], fill=_c(w["baju"], 1.3), width=tl)
            dc.rectangle([cx + s * bahu * 0.48 - hu * 0.13, bahu_y + hu * 0.4, cx + s * bahu * 0.48 + hu * 0.13,
                          bahu_y + hu * 0.68], outline=_c(w["baju"], 1.3), width=tl)
            _elips(dc, cx + s * bahu * 0.48, bahu_y + hu * 0.47, hu * 0.025, hu * 0.025, (200, 160, 90))
        dc.rectangle([cx - pl * 1.1, batas_bawah - hu * 0.2, cx + pl * 1.1, batas_bawah], fill=_c(w["baju"], 0.85))
    elif atasan == "dinas":          # seragam dinas: saku, lencana, papan nama, tanda pangkat
        for s in (-1, 1):
            dc.rectangle([cx + s * bahu * 0.5 - hu * 0.15, bahu_y + hu * 0.42, cx + s * bahu * 0.5 + hu * 0.15,
                          bahu_y + hu * 0.78], outline=gelap, width=tl)
            dc.line([(cx + s * bahu * 0.5 - hu * 0.15, bahu_y + hu * 0.5), (cx + s * bahu * 0.5 + hu * 0.15,
                     bahu_y + hu * 0.5)], fill=gelap, width=tl)
            dc.rectangle([cx + s * bahu * 0.95 - hu * 0.2, bahu_y - hu * 0.02, cx + s * bahu * 0.95 + hu * 0.06,
                          bahu_y + hu * 0.06], fill=_c(w["baju"], 0.8))          # epolet
        _elips(dc, cx - bahu * 0.5, bahu_y + hu * 0.3, hu * 0.08, hu * 0.08, (212, 175, 55))   # lencana emas
        dc.rectangle([cx + bahu * 0.35, bahu_y + hu * 0.3, cx + bahu * 0.68, bahu_y + hu * 0.37], fill=(30, 30, 30))
    elif atasan == "kaos":
        dc.line([(cx - pl, batas_bawah - hu * 0.1), (cx + pl, batas_bawah - hu * 0.1)], fill=_c(w["baju"], 0.9), width=tl)
    elif atasan == "terusan":
        mt = _c(w.get("motif", "#FFFFFF"))
        s = hu * 0.28
        for i in range(-5, 6):
            for j in range(0, 6):
                bx, by = cx + i * s + (j % 2) * s * 0.5, bahu_y + j * s * 0.8
                for a in range(5):
                    t = a * 2 * math.pi / 5
                    _elips(dc, bx + math.cos(t) * s * 0.1, by + math.sin(t) * s * 0.1, s * 0.07, s * 0.07, mt)
                _elips(dc, bx, by, s * 0.05, s * 0.05, (245, 200, 80))
    # kerah & kancing
    if atasan in ("kemeja", "batik", "dinas", "lurik"):
        tk = _c(w["baju"], 0.9 if atasan != "batik" else 0.65)
        dc.line([(cx, bahu_y - hu * 0.05), (cx, batas_bawah)], fill=gelap, width=tl)
        for k in range(5):
            kx, ky = cx + hu * 0.04, bahu_y + hu * 0.18 + k * hu * 0.38
            _elips(dc, kx, ky, hu * 0.03, hu * 0.03, (236, 230, 215))
            _elips(dc, kx, ky, hu * 0.022, hu * 0.022, (214, 206, 190))
            for ox, oy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                _elips(dc, kx + ox * hu * 0.008, ky + oy * hu * 0.008, hu * 0.004, hu * 0.004, (150, 140, 125))
        for s in (-1, 1):
            dc.polygon([(cx, bahu_y + hu * 0.06), (cx + s * hu * 0.36, bahu_y - hu * 0.12),
                        (cx + s * hu * 0.42, bahu_y + hu * 0.1)], fill=tk)
        dc.polygon([(cx - hu * 0.14, bahu_y - hu * 0.1), (cx + hu * 0.14, bahu_y - hu * 0.1), (cx, bahu_y + hu * 0.1)],
                   fill=_c(w["kulit"], 0.8))
        if atasan == "kemeja":       # saku dada + kemeja lusuh (noda pudar)
            dc.rectangle([cx - bahu * 0.62, bahu_y + hu * 0.4, cx - bahu * 0.25, bahu_y + hu * 0.75], outline=gelap, width=tl)
            for k in range(7):
                _elips(dc, cx + ((k * 37) % 9 - 4) * hu * 0.1, bahu_y + hu * (0.6 + (k * 53) % 11 * 0.2),
                       hu * 0.12, hu * 0.08, _c(w["baju"], 1.08))
    elif atasan in ("kaos", "terusan", "blus"):
        dc.chord([cx - hu * 0.3, bahu_y - hu * 0.3, cx + hu * 0.3, bahu_y + hu * 0.22], 0, 180, fill=_c(w["kulit"], 0.85))
        dc.arc([cx - hu * 0.3, bahu_y - hu * 0.3, cx + hu * 0.3, bahu_y + hu * 0.22], 0, 180, fill=gelap, width=tl)
    elif atasan == "kebaya":
        dc.polygon([(cx - hu * 0.2, bahu_y - hu * 0.1), (cx + hu * 0.2, bahu_y - hu * 0.1), (cx, bahu_y + hu * 0.75)],
                   fill=_c(w["kulit"], 0.82))
        for k in range(3):           # bros
            _elips(dc, cx, bahu_y + hu * 0.85 + k * hu * 0.3, hu * 0.05, hu * 0.05, (222, 190, 90))
    elif atasan == "jaket":
        dc.chord([cx - hu * 0.26, bahu_y - hu * 0.3, cx + hu * 0.26, bahu_y + hu * 0.18], 0, 180, fill=_c(w["kulit"], 0.85))
        for s in (-1, 1):            # kerah jaket
            dc.polygon([(cx + s * bahu * 0.36, bahu_y - hu * 0.1), (cx + s * bahu * 0.75, bahu_y - hu * 0.02),
                        (cx + s * bahu * 0.38, bahu_y + hu * 0.45)], fill=_c(w["baju"], 0.82))
    # lipatan kain di badan: dari ketiak menyerong ke pinggang + kerut di pinggang
    lip = []
    for s in (-1, 1):
        lip.append([(cx + s * bahu * 0.78, bahu_y + hu * 0.35), (cx + s * bahu * 0.55, bahu_y + hu * 0.8),
                    (cx + s * pg * 0.6, pg_y - hu * 0.05)])
        lip.append([(cx + s * bahu * 0.85, bahu_y + hu * 0.55), (cx + s * pg * 0.8, pg_y + hu * 0.05)])
        lip.append([(cx + s * pg * 0.2, pg_y + hu * 0.02), (cx + s * pg * 0.7, pg_y - hu * 0.04)])
    c = _lipatan(c, lip, f=0.78, lebar=hu * 0.03, blur=hu * 0.025, terang=40)
    dc = ImageDraw.Draw(c)
    benang = _c(w["baju"], 0.62) if atasan != "jaket" else (205, 160, 80)
    for s in (-1, 1):                # jahitan bahu, sisi badan, kelim bawah
        _jahitan(dc, [(cx + s * hu * 0.3, bahu_y - hu * 0.08), (cx + s * bahu * 0.92, bahu_y + hu * 0.02)], benang, hu * 0.012, hu * 0.035)
        _jahitan(dc, [(cx + s * bahu * 0.96, bahu_y + hu * 0.3), (cx + s * pg * 0.95, pg_y), (cx + s * pl * 0.98, batas_bawah - hu * 0.05)],
                 benang, hu * 0.012, hu * 0.035)
    if not panjang_bawah or atasan in ("kebaya", "batik", "lurik", "dinas", "jaket"):
        _jahitan(dc, [(cx - pl, batas_bawah - hu * 0.06), (cx + pl, batas_bawah - hu * 0.06)], benang, hu * 0.012, hu * 0.035)
    if atasan in ("kemeja", "batik", "dinas", "lurik"):
        for k in range(5):           # lubang kancing di sisi kiri
            dc.line([(cx - hu * 0.06, bahu_y + hu * 0.18 + k * hu * 0.38), (cx - hu * 0.01, bahu_y + hu * 0.18 + k * hu * 0.38)],
                    fill=_c(w["baju"], 0.55), width=max(1, int(hu * 0.012)))
    c = _tenun(c, 0.07, seed=hash(nama) & 0xFF)
    dc = ImageDraw.Draw(c)
    # sabuk (kemeja dimasukkan)
    if atasan in ("kemeja", "kaos") and not panjang_bawah:
        dc.rectangle([cx - pl * 1.05, batas_bawah - hu * 0.13, cx + pl * 1.05, batas_bawah], fill=_c(w["celana"], 0.9))
    _gemb(lapis, torso, None, W_, H_, tebal=0.3, rim=0.36, bulu=0.025, seed=7, warna_img=c)
    # celemek (Mbok Darmi)
    if w.get("celemek"):
        def celemek(d):
            d.rounded_rectangle([cx - pg * 0.62, pg_y + hu * 0.05, cx + pg * 0.62, pl_y + hu * 1.25], radius=int(hu * 0.12), fill=255)
        c2 = Image.new("RGB", (W_, H_), _c(w["celemek"]))
        d2 = ImageDraw.Draw(c2)
        d2.rectangle([cx - pg * 0.38, pl_y + hu * 0.15, cx + pg * 0.38, pl_y + hu * 0.55], outline=_c(w["celemek"], 0.8), width=tl)
        _gemb(lapis, celemek, None, W_, H_, tebal=0.22, rim=0.25, seed=9, warna_img=c2)
    # kerudung yang menjuntai menutup dada (di depan badan)
    if w.get("topi") == "kerudung":
        def jilbab(d):
            d.polygon([(cx - p["hw"] * u * 0.4, Y(p["hu"] * 0.85)), (cx + p["hw"] * u * 0.4, Y(p["hu"] * 0.85)),
                       (cx + bahu * 1.02, bahu_y + hu * 0.3), (cx + bahu * 0.75, bahu_y + hu * 1.05),
                       (cx, bahu_y + hu * 1.3), (cx - bahu * 0.75, bahu_y + hu * 1.05), (cx - bahu * 1.02, bahu_y + hu * 0.3)],
                      fill=255)
        c3 = Image.new("RGB", (W_, H_), _c(w["warna_topi"]))
        d3 = ImageDraw.Draw(c3)
        for k in (-0.5, 0, 0.5):
            d3.line([(cx + k * hu * 0.6, bahu_y + hu * 0.1), (cx + k * bahu * 1.2, bahu_y + hu * 1.1)],
                    fill=_c(w["warna_topi"], 0.82), width=max(2, int(hu * 0.03)))
        _gemb(lapis, jilbab, None, W_, H_, tebal=0.25, rim=0.3, seed=11, warna_img=c3)
    return _kecil(lapis, (W_ // SS, H_ // SS))


# ================================================================ KAKI
@lru_cache(maxsize=512)
def _tungkai(nama, H, sisi, sudut):
    """Satu kaki (paha-lutut-betis-telapak) dengan celana/kulit + sandal/sepatu, diputar di pinggul.
    Hasil: (img, px, py) = titik pinggul di gambar."""
    w = _w(nama)
    p = _prop(w)
    u = H * SS
    W_, H_ = int(0.5 * u), int(1.1 * u)
    px, py = W_ / 2, H_ * 0.08
    panjang = (p["mata_kaki_y"] - p["pinggul_y"] + 0.012) * u
    lutut = (p["lutut_y"] - p["pinggul_y"]) * u
    tk = p["tebal_kaki"] * u
    hu = p["hb"] * u          # satuan detail badan
    hk = p["hu"] * u          # tinggi kepala
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    bawahan = w.get("bawahan")
    kulit = _c(w["kulit"], 0.95)
    # warna kulit / celana sepanjang kaki
    c = Image.new("RGB", (W_, H_), kulit)
    dc = ImageDraw.Draw(c)
    if bawahan in ("celana", "celana_gulung", "celana_pendek"):
        batas = {"celana": panjang - hu * 0.06, "celana_gulung": lutut + (panjang - lutut) * 0.55,
                 "celana_pendek": lutut - hu * 0.15}[bawahan]
        dc.rectangle([0, 0, W_, py + batas], fill=_c(w["celana"]))
        if bawahan == "celana_gulung":   # gulungan celana
            dc.rectangle([0, py + batas - hu * 0.14, W_, py + batas], fill=_c(w["celana"], 1.12))
            dc.line([(0, py + batas - hu * 0.07), (W_, py + batas - hu * 0.07)], fill=_c(w["celana"], 0.8), width=max(2, int(hu * 0.02)))
        dc.line([(px + sisi * tk * 0.25, py + lutut * 0.2), (px + sisi * tk * 0.2, py + batas - hu * 0.1)],
                fill=_c(w["celana"], 0.82), width=max(2, int(hu * 0.02)))      # lipatan setrika
        if batas > lutut:            # kerut di lutut & mata kaki
            lip = [[(px - tk * 0.8, py + lutut - tk * 0.3 + k * tk * 0.35), (px + tk * 0.1, py + lutut - tk * 0.1 + k * tk * 0.35),
                    (px + tk * 0.8, py + lutut - tk * 0.35 + k * tk * 0.35)] for k in (0, 1)]
            lip.append([(px - tk * 0.8, py + batas - tk * 0.5), (px + tk * 0.8, py + batas - tk * 0.65)])
            c = _lipatan(c, lip, f=0.78, lebar=tk * 0.12, blur=tk * 0.1, terang=35)
            dc = ImageDraw.Draw(c)
        if w.get("celana") == "#2E3F5E":                                         # jahitan jeans
            dc.line([(px - sisi * tk * 0.6, py), (px - sisi * tk * 0.5, py + batas)], fill=(190, 150, 80), width=max(1, int(hu * 0.012)))

    def kaki(d):
        _kapsul(d, px, py, px, py + lutut, tk * 1.05, tk * 0.82)
        _kapsul(d, px, py + lutut, px, py + panjang - tk * 0.4, tk * 0.85, tk * 0.5)
        _elips(d, px, py + lutut + (panjang - lutut) * 0.3, tk * 0.86, tk * 1.3, 255)    # betis
    _gemb(lapis, kaki, None, W_, H_, tebal=0.4, rim=0.35, bulu=0.02, seed=13 + sisi, warna_img=c)
    # telapak kaki + alas kaki
    fy = py + panjang
    fx = px + sisi * tk * 0.15
    alas = w.get("alas")
    if alas in ("sepatu", "kets", "flat"):
        warna = _c(w.get("sepatu", "#1E1A18"))

        def sepatu(d):
            _elips(d, fx + sisi * tk * 0.18, fy - tk * 0.15, tk * 0.95, tk * (0.62 if alas != "flat" else 0.45), 255)
            d.rectangle([fx - tk * 0.55, fy - tk * 0.85, fx + tk * 0.55, fy - tk * 0.1], fill=255)
        c2 = Image.new("RGB", (W_, H_), warna)
        d2 = ImageDraw.Draw(c2)
        if alas == "kets":
            d2.rectangle([0, fy + tk * 0.15, W_, H_], fill=(250, 250, 250))
            d2.line([(fx - tk * 0.5, fy - tk * 0.55), (fx + tk * 0.6, fy - tk * 0.4)], fill=(200, 60, 50), width=max(2, int(tk * 0.15)))
            for k in range(3):
                d2.line([(fx - tk * 0.3, fy - tk * (0.75 - k * 0.15)), (fx + tk * 0.3, fy - tk * (0.75 - k * 0.15))],
                        fill=(120, 120, 120), width=max(1, int(tk * 0.06)))
        _gemb(lapis, sepatu, None, W_, H_, tebal=0.45, kilap=0.35 if alas == "sepatu" else 0.12, rim=0.3, bulu=0,
              seed=17, warna_img=c2)
    else:   # telapak telanjang + sandal jepit
        def sandal(d):
            _elips(d, fx + sisi * tk * 0.15, fy + tk * 0.05, tk * 0.95, tk * 0.32, 255)
        _gemb(lapis, sandal, _c(w.get("sandal", "#3A3A3A")), W_, H_, tebal=0.5, kilap=0.1, rim=0.2, bulu=0, seed=19)

        def telapak(d):
            _elips(d, fx + sisi * tk * 0.15, fy - tk * 0.2, tk * 0.72, tk * 0.42, 255)
            d.rectangle([fx - tk * 0.45, fy - tk * 0.75, fx + tk * 0.45, fy - tk * 0.2], fill=255)
        _gemb(lapis, telapak, kulit, W_, H_, tebal=0.45, rim=0.3, seed=21)
        g = ImageDraw.Draw(lapis)
        for k in range(5):           # jari kaki
            xx = fx + sisi * tk * 0.15 + (k - 2) * tk * 0.26
            _elips(g, xx, fy - tk * 0.02, tk * 0.12, tk * 0.1, _c(w["kulit"], 0.8, 255))
        g.line([(fx + sisi * tk * 0.1, fy - tk * 0.05), (fx - tk * 0.35, fy - tk * 0.4)], fill=_c(w.get("sandal", "#3A3A3A"), 1, 255),
               width=max(2, int(tk * 0.14)))
        g.line([(fx + sisi * tk * 0.1, fy - tk * 0.05), (fx + tk * 0.4, fy - tk * 0.4)], fill=_c(w.get("sandal", "#3A3A3A"), 1, 255),
               width=max(2, int(tk * 0.14)))
    if sudut:
        lapis, px2, py2 = _putar(lapis, sudut, px, py)
    else:
        px2, py2 = px, py
    bb = lapis.getbbox() or (0, 0, lapis.width, lapis.height)
    bb = (bb[0] // SS * SS, bb[1] // SS * SS, min(lapis.width, (bb[2] + SS - 1) // SS * SS),
          min(lapis.height, (bb[3] + SS - 1) // SS * SS))
    img = lapis.crop(bb)
    return _kecil(img, (max(1, img.width // SS), max(1, img.height // SS))), (px2 - bb[0]) / SS, (py2 - bb[1]) / SS


# ================================================================ LENGAN + TANGAN 5 JARI
def _tangan(d_mask, x, y, arah, panjang, lebar, sisi, kepal=False):
    """Telapak + 4 jari + jempol. (x,y) = pergelangan, arah = sudut (radian) dari pergelangan ke jari."""
    ux, uy = math.cos(arah), math.sin(arah)
    vx, vy = -uy * sisi, ux * sisi                   # ke arah jempol
    tp = panjang * 0.5                               # telapak
    cxp, cyp = x + ux * tp * 0.55, y + uy * tp * 0.55
    d_mask.polygon([(x + vx * lebar * 0.4, y + vy * lebar * 0.4), (x - vx * lebar * 0.4, y - vy * lebar * 0.4),
                    (cxp + ux * tp * 0.45 - vx * lebar * 0.55, cyp + uy * tp * 0.45 - vy * lebar * 0.55),
                    (cxp + ux * tp * 0.45 + vx * lebar * 0.55, cyp + uy * tp * 0.45 + vy * lebar * 0.55)], fill=255)
    _elips(d_mask, cxp, cyp, lebar * 0.55, lebar * 0.55, 255)
    pj = panjang * (0.28 if kepal else 0.5)
    for k, f in enumerate((0.92, 1.0, 0.95, 0.78)):  # telunjuk..kelingking
        o = (k - 1.5) / 1.5 * lebar * 0.42
        bx, by = cxp + ux * tp * 0.45 - vx * o, cyp + uy * tp * 0.45 - vy * o
        _kapsul(d_mask, bx, by, bx + ux * pj * f, by + uy * pj * f, lebar * 0.13, lebar * 0.11)
    # jempol
    jx, jy = x + ux * tp * 0.35 + vx * lebar * 0.42, y + uy * tp * 0.35 + vy * lebar * 0.42
    _kapsul(d_mask, jx, jy, jx + (ux * 0.55 + vx * 0.6) * panjang * 0.32, jy + (uy * 0.55 + vy * 0.6) * panjang * 0.32,
            lebar * 0.16, lebar * 0.12)


@lru_cache(maxsize=1024)
def _lengan(nama, H, sisi, sudut, akimbo=False, kepal=False, tekuk_paksa=None):
    """Lengan atas + siku + lengan bawah + tangan 5 jari, diputar di bahu. sudut (derajat): 0 = tergantung,
    90 = ke samping, 160 = ke atas. Siku menekuk alami sesuai posisi. Hasil: (img, px, py) titik bahu."""
    w = _w(nama)
    p = _prop(w)
    u = H * SS
    L = (p["lengan_atas"] + p["lengan_bawah"] + p["tangan"]) * u
    W_ = H_ = int(2.3 * L)
    px = py = W_ / 2
    a = math.radians(sudut)
    # kepala besar: tangan yang diangkat tetap di samping kepala (tidak menutupi wajah)
    if sudut > 100:
        sudut = 100 + (sudut - 100) * 0.45
    a = math.radians(sudut)
    tekuk = math.radians(-8 + 26 * min(1, max(0, (sudut - 30) / 90)))    # turun: tangan ke paha; angkat: siku menekuk
    if akimbo:                       # tangan di pinggang: siku keluar, telapak kembali ke pinggang
        tekuk = math.radians(-112)
    if tekuk_paksa is not None:
        tekuk = math.radians(tekuk_paksa)
    # arah keluar dari bahu: sisi kanan layar (+1) ke kanan
    def arah(t):
        return math.pi / 2 - sisi * t           # 0 rad = turun; naik ke samping sesuai sisi
    a1 = arah(a)
    sx, sy = px + math.cos(a1) * p["lengan_atas"] * u, py + math.sin(a1) * p["lengan_atas"] * u
    a2 = arah(a + tekuk)
    gx, gy = sx + math.cos(a2) * p["lengan_bawah"] * u, sy + math.sin(a2) * p["lengan_bawah"] * u
    tl = p["tebal_lengan"] * u
    hu = p["hb"] * u          # satuan detail badan
    hk = p["hu"] * u          # tinggi kepala
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    lengan = w.get("lengan", "panjang")
    kulit = _c(w["kulit"])
    # kulit sepanjang lengan
    def kulit_lengan(d):
        _kapsul(d, px, py, sx, sy, tl * 1.0, tl * 0.82)
        _kapsul(d, sx, sy, gx, gy, tl * 0.82, tl * 0.6)
    _gemb(lapis, kulit_lengan, kulit, W_, H_, tebal=0.45, rim=0.35, bulu=0.02, seed=23)
    # lengan baju
    if lengan in ("pendek", "gulung", "panjang"):
        baju = _c(w["baju"] if w.get("atasan") != "jaket" else w["baju"])
        if lengan == "pendek":
            ex, ey = px + (sx - px) * 0.55, py + (sy - py) * 0.55
            seg = lambda d: _kapsul(d, px, py, ex, ey, tl * 1.12, tl * 1.06)
        elif lengan == "gulung":
            ex, ey = sx + (gx - sx) * 0.25, sy + (gy - sy) * 0.25
            seg = lambda d: (_kapsul(d, px, py, sx, sy, tl * 1.08, tl * 1.0), _kapsul(d, sx, sy, ex, ey, tl * 1.06, tl * 1.04))
        else:
            ex, ey = gx - (gx - sx) * 0.05, gy - (gy - sy) * 0.05
            seg = lambda d: (_kapsul(d, px, py, sx, sy, tl * 1.08, tl * 0.98), _kapsul(d, sx, sy, ex, ey, tl * 0.98, tl * 0.84))
        c = Image.new("RGB", (W_, H_), baju)
        dc = ImageDraw.Draw(c)
        if w.get("atasan") == "batik":
            mt = _c(w.get("motif", "#D9A54A"))
            s = hu * 0.32
            for i in range(-12, 13):
                for j in range(-12, 13):
                    _elips(dc, px + i * s, py + j * s, s * 0.16, s * 0.16, mt)
        elif w.get("atasan") == "lurik":
            s = hu * 0.09
            for k in range(-60, 61):
                dc.line([(px + k * s, 0), (px + k * s + W_ * 0.3, H_)], fill=_c(w.get("motif", "#2B2018")), width=max(1, int(s * 0.35)))
        elif w.get("atasan") == "terusan":
            for i in range(-12, 13):
                for j in range(-12, 13):
                    _elips(dc, px + i * hu * 0.28, py + j * hu * 0.28, hu * 0.05, hu * 0.05, _c(w.get("motif", "#FFFFFF")))
        if lengan == "panjang":      # kerutan kain di siku
            arah_x, arah_y = math.cos(a1), math.sin(a1)
            lip = []
            for k in (-1, 0, 1):
                bx, by = sx - arah_x * tl * (0.6 + 0.5 * k), sy - arah_y * tl * (0.6 + 0.5 * k)
                lip.append([(bx - arah_y * tl * 0.9, by + arah_x * tl * 0.9), (bx + arah_y * tl * 0.5 + arah_x * tl * 0.2,
                                                                                by - arah_x * tl * 0.5 + arah_y * tl * 0.2)])
            c = _lipatan(c, lip, f=0.75, lebar=tl * 0.16, blur=tl * 0.12, terang=35)
            dc = ImageDraw.Draw(c)
        if lengan == "gulung":       # gulungan di siku
            dc.ellipse([ex - tl * 1.2, ey - tl * 1.2, ex + tl * 1.2, ey + tl * 1.2], fill=_c(w["baju"], 1.12))
        dc = ImageDraw.Draw(c)
        arah2 = (ex - px, ey - py)
        pj2 = math.hypot(*arah2) or 1
        nx2, ny2 = -arah2[1] / pj2, arah2[0] / pj2
        _jahitan(dc, [(ex - arah2[0] / pj2 * tl * 0.35 + nx2 * tl * 1.1, ey - arah2[1] / pj2 * tl * 0.35 + ny2 * tl * 1.1),
                      (ex - arah2[0] / pj2 * tl * 0.35 - nx2 * tl * 1.1, ey - arah2[1] / pj2 * tl * 0.35 - ny2 * tl * 1.1)],
                 _c(w["baju"], 0.6), tl * 0.08, tl * 0.15)                               # kelim ujung lengan
        c = _tenun(c, 0.07, seed=(hash(nama) + 5) & 0xFF)

        def seg_bahu(d):
            seg(d)
            # pangkal lengan masuk ke dalam badan: sambungan bahu tetap menyatu saat lengan bergerak
            masuk = min(1.0, max(0.0, (sudut - 25) / 55))      # lengan turun: bahu badan sudah menutup sambungan
            if masuk > 0:
                _kapsul(d, px - sisi * tl * 0.95 * masuk, py + tl * 0.45 * masuk, px + (sx - px) * 0.3, py + (sy - py) * 0.3,
                        tl * (1.0 + 0.12 * masuk), tl * 1.08)
        _gemb(lapis, seg_bahu, None, W_, H_, tebal=0.42, rim=0.35, bulu=0.02, seed=25, warna_img=c)
        if lengan == "panjang":      # manset
            g = ImageDraw.Draw(lapis)
            g.line([(ex - math.sin(a2) * tl * 0.9, ey + math.cos(a2) * tl * 0.9),
                    (ex + math.sin(a2) * tl * 0.9, ey - math.cos(a2) * tl * 0.9)],
                   fill=_c(w["baju"], 0.7, 255), width=max(2, int(tl * 0.18)))
    # tangan
    a3 = a2 + sisi * math.radians(-6)
    th = p["tangan"] * u
    _gemb(lapis, lambda d: _tangan(d, gx, gy, a3, th, tl * 1.45, sisi, kepal), kulit, W_, H_, tebal=0.32, rim=0.3,
          bulu=0.01, seed=27)
    g = ImageDraw.Draw(lapis)
    ux, uy = math.cos(a3), math.sin(a3)
    for k in range(3):               # celah antar jari (garis halus)
        o = (k - 1) / 1.5 * tl * 1.45 * 0.42
        bx = gx + ux * th * 0.5 + sisi * uy * o
        by = gy + uy * th * 0.5 - sisi * ux * o
        g.line([(bx, by), (bx + ux * th * 0.42, by + uy * th * 0.42)], fill=_c(w["kulit"], 0.7, 160),
               width=max(1, int(tl * 0.06)))
    for k in range(4):               # kuku jari
        o = (k - 1.5) / 1.5 * tl * 1.45 * 0.42
        pj = th * (0.28 if kepal else 0.5) * (0.92, 1.0, 0.95, 0.78)[k]
        bx = gx + ux * th * 0.5 * 0.55 + ux * th * 0.5 * 0.45 + sisi * uy * o + ux * pj * 0.85
        by = gy + uy * th * 0.5 * 0.55 + uy * th * 0.5 * 0.45 - sisi * ux * o + uy * pj * 0.85
        _elips(g, bx, by, tl * 0.08, tl * 0.08, _c(w["kulit"], 1.1, 140))
    if w.get("jam") and sisi < 0:    # jam tangan
        _kapsul(g, gx - ux * tl * 0.5, gy - uy * tl * 0.5, gx - ux * tl * 0.2, gy - uy * tl * 0.2, tl * 0.66, tl * 0.66,
                fill=(40, 40, 44, 255))
        _elips(g, gx - ux * tl * 0.35, gy - uy * tl * 0.35, tl * 0.38, tl * 0.38, (230, 220, 190, 255))
    if w.get("cincin") and sisi > 0:   # cincin batu akik
        _elips(g, gx + ux * th * 0.62, gy + uy * th * 0.62, tl * 0.2, tl * 0.2, (150, 30, 40, 255))
    if w.get("tongkat") and sisi > 0 and sudut < 40:   # tongkat kayu di tangan kanan
        tg = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        _gemb(tg, lambda d: (_kapsul(d, gx + ux * th * 0.45, gy - th * 0.2, gx + ux * th * 0.45, gy + 0.75 * u * 0.62,
                                     tl * 0.32, tl * 0.28),
                             _elips(d, gx + ux * th * 0.45, gy - th * 0.2, tl * 0.55, tl * 0.42, 255)),
              (112, 72, 38), W_, H_, tebal=0.5, kilap=0.2, rim=0.25, bulu=0.04, seed=29)
        tg.alpha_composite(lapis)
        lapis = tg
    if sudut:
        pass
    bb = lapis.getbbox() or (0, 0, W_, H_)
    bb = (bb[0] // SS * SS, bb[1] // SS * SS, min(W_, (bb[2] + SS - 1) // SS * SS), min(H_, (bb[3] + SS - 1) // SS * SS))
    img = lapis.crop(bb)
    return _kecil(img, (max(1, img.width // SS), max(1, img.height // SS))), (px - bb[0]) / SS, (py - bb[1]) / SS


# ================================================================ KEPALA
def _bentuk_kepala(cx, top, hw, hu, bentuk="oval"):
    """Garis wajah: tempurung bulat + rahang + dagu, beda tiap tokoh (bulat, tembem, kotak, oval, panjang, hati)."""
    pts = []
    cy = top + hu * 0.47
    ry_atas, ry_bawah = hu * 0.47, hu * 0.53
    rx = hw / 2
    for i in range(96):
        t = i / 96 * 2 * math.pi
        s, c = math.sin(t), math.cos(t)
        if s < 0:
            x, y = rx * c, ry_atas * s
        else:
            if bentuk == "kotak":      # rahang lebar & dagu rata
                x = rx * math.copysign(abs(c) ** 0.7, c) * (1 - 0.12 * s ** 3)
                y = ry_bawah * s ** 0.85
            elif bentuk == "tembem":   # pipi menggembung, dagu bulat
                x = rx * c * (1 + 0.07 * math.sin(math.pi * s) - 0.16 * s ** 4)
                y = ry_bawah * s
            elif bentuk == "bulat":
                x = rx * c * (1 - 0.10 * s ** 2)
                y = ry_bawah * s * 0.97
            elif bentuk == "panjang":  # wajah tirus memanjang
                x = rx * c * (1 - 0.18 * s ** 1.5)
                y = ry_bawah * s * 1.08
            elif bentuk == "hati":     # dagu runcing
                x = rx * c * (1 - 0.36 * s ** 1.4)
                y = ry_bawah * s
            else:                      # oval
                x = rx * c * (1 - 0.24 * s ** 1.6)
                y = ry_bawah * s
        pts.append((cx + x, cy + y))
    return pts, cy


def _tekstur_rambut(W_, H_, cx, cy, warna, hu, panjang=1.0, seed=1, arah=0.0):
    """Warna rambut hidup: ratusan helai melengkung dari ubun-ubun (gelap-terang selang-seling) + kilau
    mengkilap melingkar di puncak kepala seperti rambut sungguhan (bukan blok warna rata)."""
    rng = np.random.default_rng(seed)
    base = _rgb(warna)
    gelap = base.mean() < 0.35
    c = Image.new("RGB", (W_, H_), tuple(int(v * 255) for v in base))
    d = ImageDraw.Draw(c)
    for k in range(420):
        a = rng.uniform(-0.75, 0.75) * math.pi / 2 + arah
        pj = hu * panjang * rng.uniform(0.6, 1.25)
        lengkung = rng.uniform(-0.25, 0.25)
        pts = []
        for j in range(9):
            t = j / 8
            aa = a + lengkung * t
            pts.append((cx + math.sin(aa) * pj * t * 0.9, cy + math.cos(aa) * pj * t * (0.35 + 0.65 * t)))
        f = rng.uniform(0.6, 1.0) if rng.random() < 0.5 else rng.uniform(1.15, 1.6 if gelap else 1.25)
        col = tuple(int(min(255, v * 255 * f + (14 if gelap and f > 1 else 0))) for v in base)
        d.line(pts, fill=col, width=max(1, int(hu * rng.uniform(0.004, 0.009))), joint="curve")
    kil = Image.new("L", (W_, H_), 0)               # kilau rambut (cincin terang di puncak)
    ImageDraw.Draw(kil).arc([cx - hu * 0.42, cy + hu * 0.36, cx + hu * 0.42, cy + hu * 0.9], 200, 340,
                            fill=110 if gelap else 70, width=max(2, int(hu * 0.07)))
    kil = _blur(kil, hu * 0.03)
    terang = Image.new("RGB", (W_, H_), (235, 225, 215))
    return Image.composite(terang, c, kil)


def _helai(d, x0, y0, x1, y1, lebar, lengkung=0.0):
    """Satu jumput rambut meruncing (seperti ujung rambut asli) dari (x0,y0) ke ujung (x1,y1)."""
    mx, my = (x0 + x1) / 2 + lengkung, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    pj = math.hypot(dx, dy) or 1
    nx, ny = -dy / pj, dx / pj
    d.polygon([(x0 + nx * lebar, y0 + ny * lebar), (mx + nx * lebar * 0.6, my + ny * lebar * 0.6), (x1, y1),
               (mx - nx * lebar * 0.6, my - ny * lebar * 0.6), (x0 - nx * lebar, y0 - ny * lebar)], fill=255)


@lru_cache(maxsize=96)
def _rambut_belakang(nama, H):
    """Rambut panjang bagian belakang (di belakang leher & badan). Kanvas & acuan sama dengan kepala."""
    return _kepala_dasar(nama, H, belakang=True)


@lru_cache(maxsize=96)
def _kepala_dasar(nama, H, belakang=False):
    """Kepala 3D lengkap tanpa mata/alis/mulut: wajah, hidung, telinga, rambut, topi, kerutan.
    Acuan: titik leher (bawah dagu) di (W/2, 0.78*H_)."""
    w = _w(nama)
    p = _prop(w)
    u = H * SS
    hu, hw = p["hu"] * u, p["hw"] * u
    W_, H_ = int(hu * 3.6), int(hu * 2.6)
    cx = W_ / 2
    top = H_ * 0.78 - hu
    wanita, anak = w.get("jk") == "wanita", w.get("umur") == "anak"
    pts, cy = _bentuk_kepala(cx, top, hw, hu, w.get("wajah", "oval"))
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    rambut = _c(w.get("warna_rambut", "#221C1A"))
    gelap_r = _c(w.get("warna_rambut", "#221C1A"), 0.6)

    def g(gambar, warna, **kw):
        _gemb(lapis, gambar, warna, W_, H_, **kw)

    # rambut belakang (panjang) digambar terpisah di _rambut_belakang (di belakang badan)
    if w.get("rambut") == "panjang" and belakang:
        def rp(d):
            kiri, kanan = [], []
            for j in range(13):            # sisi bergelombang lembut
                t = j / 12
                yy = top + hu * (0.4 + 0.95 * t)
                gel = math.sin(t * 7) * hw * 0.025
                kiri.append((cx - hw * (0.61 - 0.05 * t) + gel, yy))
                kanan.append((cx + hw * (0.61 - 0.05 * t) + gel, yy))
            d.polygon(kiri + kanan[::-1], fill=255)
            _elips(d, cx, top + hu * 0.42, hw * 0.62, hu * 0.5, 255)
            for k in range(9):             # ujung rambut berupa jumputan meruncing
                x0 = cx - hw * 0.54 + k * hw * 0.135
                _helai(d, x0, top + hu * 1.3, x0 + hw * 0.02 * math.sin(k * 2.1), top + hu * (1.5 + 0.05 * (k % 3)), hw * 0.08)
        c = _tekstur_rambut(W_, H_, cx, top - hu * 0.3, w["warna_rambut"], hu, panjang=2.0, seed=31)
        g(rp, None, tebal=0.3, kilap=0.3, rim=0.4, bulu=0.08, seed=31, warna_img=c)
        return _kecil(lapis, (W_ // SS, H_ // SS))
    if belakang:
        return _kecil(lapis, (W_ // SS, H_ // SS))
    if w.get("rambut") == "kuncir":
        for s in (-1, 1):
            def kc(d, s=s):
                _elips(d, cx + s * hw * 0.68, top + hu * 0.62, hw * 0.16, hu * 0.33, 255)
                for k in range(5):          # ujung kuncir berjumput
                    x0 = cx + s * hw * (0.6 + 0.04 * k)
                    _helai(d, x0, top + hu * 0.8, x0 + s * hw * (0.06 + 0.02 * k), top + hu * (1.12 + 0.03 * (k % 2)), hw * 0.06)
            g(kc, None, tebal=0.4, kilap=0.3, rim=0.4, bulu=0.08, seed=33,
              warna_img=_tekstur_rambut(W_, H_, cx + s * hw * 0.68, top + hu * 0.35, w["warna_rambut"], hu, panjang=0.9, seed=33 + s))
    if w.get("topi") == "kerudung":   # bagian belakang kerudung
        g(lambda d: _elips(d, cx, top + hu * 0.46, hw * 0.66, hu * 0.6, 255), _c(w["warna_topi"], 0.92),
          tebal=0.3, rim=0.3, seed=35)
    # telinga
    if w.get("topi") != "kerudung":
        for s in (-1, 1):
            def tel(d, s=s):
                tf = {"besar": 1.22, "kecil": 0.85}.get(w.get("telinga"), 1.0)
                _elips(d, cx + s * hw * (0.49 + 0.02 * tf), top + hu * 0.57, hw * 0.07 * tf, hu * 0.1 * tf, 255)
            g(tel, _c(w["kulit"], 0.92), tebal=0.5, rim=0.3, seed=37)
            gt = ImageDraw.Draw(lapis)
            tf = {"besar": 1.22, "kecil": 0.85}.get(w.get("telinga"), 1.0)
            _elips(gt, cx + s * hw * (0.5 + 0.02 * tf), top + hu * 0.58, hw * 0.03 * tf, hu * 0.055 * tf, _c(w["kulit"], 0.72, 255))
            if w.get("anting"):
                _elips(gt, cx + s * hw * 0.51, top + hu * 0.7, hw * 0.025, hw * 0.025, (230, 200, 90, 255))
    # wajah (dengan bayangan rongga mata, pipi, dll sebagai variasi warna)
    c = Image.new("RGB", (W_, H_), _c(w["kulit"]))
    dc = ImageDraw.Draw(c)
    mata_y = top + hu * 0.5
    for s in (-1, 1):
        _elips(dc, cx + s * hw * 0.2, mata_y - hu * 0.015, hw * 0.13, hu * 0.06, _c(w["kulit"], 0.93))   # rongga mata
        _elips(dc, cx + s * hw * 0.27, top + hu * 0.7, hw * 0.12, hu * 0.06,
               _campur(w["kulit"], "#E0606A", 0.24 if w.get("pipi_merah") else 0.1))                         # pipi
    dc.polygon([(cx - hw * 0.035, mata_y + hu * 0.03), (cx + hw * 0.035, mata_y + hu * 0.03), (cx + hw * 0.06, top + hu * 0.7),
                (cx - hw * 0.06, top + hu * 0.7)], fill=_c(w["kulit"], 1.04))                         # batang hidung terang
    _elips(dc, cx, top + hu * 0.762, hw * 0.08, hu * 0.014, _c(w["kulit"], 0.9))                        # bayang bawah hidung
    if w.get("dagu_ganda"):          # dagu berlipat (gemuk)
        dc.arc([cx - hw * 0.26, top + hu * 0.86, cx + hw * 0.26, top + hu * 1.0], 20, 160, fill=_c(w["kulit"], 0.8),
               width=max(2, int(hu * 0.012)))
    if w.get("jenggot"):             # bayang jenggot tipis (bekas cukur)
        dc.chord([cx - hw * 0.4, top + hu * 0.55, cx + hw * 0.4, top + hu * 1.02], 0, 180, fill=_campur(w["kulit"], "#3A3A3A", 0.28))
    c = _blur(c, (hu * 0.012))
    g(lambda d: d.polygon(pts, fill=255), None, tebal=0.38, kilap=0.1, rim=0.42, bulu=0.015, seed=39, ao=0.25, warna_img=c)
    # hidung 3D
    jenis_h = w.get("hidung", "sedang")
    hid_y = top + hu * {"mancung": 0.71, "pesek": 0.69, "besar": 0.71, "kecil": 0.68}.get(jenis_h, 0.70)
    lebar_h = hw * {"mancung": 0.085, "pesek": 0.13, "besar": 0.14, "kecil": 0.065}.get(jenis_h, 0.1)
    pangkal = top + hu * {"mancung": 0.58, "pesek": 0.63, "besar": 0.6, "kecil": 0.62}.get(jenis_h, 0.6)
    ujung_r = {"mancung": 0.7, "pesek": 0.62, "besar": 0.95, "kecil": 0.7}.get(jenis_h, 0.75)
    g(lambda d: (_elips(d, cx, hid_y, lebar_h * ujung_r, hu * (0.05 if jenis_h != "besar" else 0.065), 255),
                 d.polygon([(cx - lebar_h * 0.22, pangkal), (cx + lebar_h * 0.22, pangkal),
                            (cx + lebar_h * 0.55, hid_y), (cx - lebar_h * 0.55, hid_y)], fill=255)),
      _c(w["kulit"], 1.02), tebal=0.55 if jenis_h != "pesek" else 0.75, kilap=0.18, rim=0.15, seed=41, ao=0.1)
    for s in (-1, 1):
        g(lambda d, s=s: _elips(d, cx + s * lebar_h * 0.78, hid_y + hu * 0.015, lebar_h * 0.36, hu * 0.03, 255),
          _c(w["kulit"], 0.96), tebal=0.6, kilap=0.1, rim=0.1, seed=43, ao=0.1)
    gd = ImageDraw.Draw(lapis)
    for s in (-1, 1):                # lubang hidung
        _elips(gd, cx + s * lebar_h * 0.4, hid_y + hu * 0.033, lebar_h * 0.14, hu * 0.009, _c(w["kulit"], 0.62, 130))
    # tanda khas: bintik pipi, tahi lalat, bekas luka alis
    if w.get("bintik"):
        for s in (-1, 1):
            for k in range(6):
                _elips(gd, cx + s * hw * (0.2 + (k % 3) * 0.06), top + hu * (0.64 + (k // 3) * 0.04 + (k % 2) * 0.015),
                       hu * 0.008, hu * 0.008, _c(w["kulit"], 0.62, 200))
    if w.get("tahi_lalat"):
        tx, ty = w["tahi_lalat"]
        _elips(gd, cx + tx * hw, top + ty * hu, hu * 0.014, hu * 0.014, (40, 26, 22, 255))
    if w.get("luka_alis"):
        gd.line([(cx - hw * 0.26, top + hu * 0.36), (cx - hw * 0.22, top + hu * 0.44)], fill=_c(w["kulit"], 1.15, 255),
                width=max(2, int(hu * 0.012)))
    # kerutan (orang tua)
    kr = w.get("keriput", 0)
    if kr:
        garis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        gg = ImageDraw.Draw(garis)
        warna_k = _c(w["kulit"], 0.66, 150)
        lebar_k = max(1, int(hu * 0.008))
        for k in range(kr + 1):      # dahi
            yy = top + hu * (0.24 + k * 0.045)
            gg.arc([cx - hw * 0.3, yy, cx + hw * 0.3, yy + hu * 0.06], 200, 340, fill=warna_k, width=lebar_k)
        for s in (-1, 1):            # garis senyum (nasolabial) & kaki gagak
            gg.line([(cx + s * hw * 0.13, top + hu * 0.71), (cx + s * hw * 0.17, top + hu * 0.77),
                     (cx + s * hw * 0.19, top + hu * 0.84)], fill=warna_k, width=lebar_k * 2, joint="curve")
            for k in range(kr):
                ex = cx + s * hw * 0.36
                gg.line([(ex, mata_y + (k - 0.5) * hu * 0.03), (ex + s * hw * 0.07, mata_y + (k - 1) * hu * 0.05)],
                        fill=warna_k, width=lebar_k)
            if kr >= 3:              # kantung mata & pipi kendur
                gg.arc([cx + s * hw * 0.2 - hw * 0.1, mata_y + hu * 0.02, cx + s * hw * 0.2 + hw * 0.1, mata_y + hu * 0.09],
                       10, 170, fill=warna_k, width=lebar_k)
                gg.arc([cx + s * hw * 0.3 - hw * 0.12, top + hu * 0.8, cx + s * hw * 0.3 + hw * 0.12, top + hu * 1.0],
                       *((90, 150) if s > 0 else (30, 90)), fill=warna_k, width=lebar_k)
        lapis.alpha_composite(_blur(garis, (max(0.6, hu * 0.003))))
    # jenggot putih tipis (Mbah Kromo)
    if w.get("jenggot_putih"):
        g(lambda d: d.polygon([(cx - hw * 0.1, top + hu * 0.9), (cx + hw * 0.1, top + hu * 0.9),
                               (cx + hw * 0.06, top + hu * 1.02), (cx, top + hu * 1.12), (cx - hw * 0.06, top + hu * 1.02)],
                              fill=255),
          rambut, tebal=0.35, kilap=0.1, rim=0.3, bulu=0.2, seed=45)
        gj = ImageDraw.Draw(lapis)
        for k in range(-4, 5):
            gj.line([(cx + k * hw * 0.02, top + hu * 0.92), (cx + k * hw * 0.008, top + hu * 1.08)], fill=(190, 186, 180, 200),
                    width=max(1, int(hu * 0.004)))
    # rambut depan
    gaya = w.get("rambut")
    if gaya and w.get("topi") not in ("kerudung", "blangkon"):
        arah_r = {"rapi": 0.35}.get(w.get("rambut_gaya", gaya), 0.0)
        c = _tekstur_rambut(W_, H_, cx + (hw * 0.12 if arah_r else 0), top - hu * 0.4, w.get("warna_rambut", "#221C1A"), hu,
                            panjang=1.15 if gaya in ("pendek", "rapi", "modern") else 1.5, seed=hash(nama) & 0xFF, arah=arah_r)
        dc = ImageDraw.Draw(c)
        if w.get("uban_samping"):
            for s in (-1, 1):
                _elips(dc, cx + s * hw * 0.47, top + hu * 0.36, hw * 0.1, hu * 0.14, (175, 170, 165))
        if w.get("rambut_gaya", gaya) == "modern":     # samping dicukur tipis (lebih terang)
            for s in (-1, 1):
                dc.rectangle([min(cx + s * hw * 0.3, cx + s * hw * 0.6), top + hu * 0.12,
                              max(cx + s * hw * 0.3, cx + s * hw * 0.6), top + hu * 0.5],
                             fill=_campur(w.get("warna_rambut", "#221C1A"), w["kulit"], 0.45))

        gaya_r = w.get("rambut_gaya", gaya)

        def garis_rambut(poni_y, belah=0.0, pelipis=0.42, n=40):
            """Tutup kepala: busur atas mengikuti tengkorak, garis rambut melengkung turun di pelipis."""
            pts = []
            for i in range(n + 1):          # busur atas (kiri -> kanan)
                t = math.pi + math.pi * i / n
                pts.append((cx + hw * 0.535 * math.cos(t), top + hu * 0.47 + hu * 0.53 * math.sin(t)))
            for i in range(n + 1):          # garis rambut (kanan -> kiri)
                xr = 1 - 2 * i / n
                y = poni_y + (pelipis - poni_y + top / hu - top / hu) * hu / hu * abs(xr) ** 2.2 * 1.0
                y = top + hu * (poni_y + (pelipis - poni_y) * abs(xr) ** 2.2)
                if belah and abs(xr - belah) < 0.12:
                    y -= hu * 0.05 * (1 - abs(xr - belah) / 0.12)
                pts.append((cx + hw * 0.535 * xr, y))
            return pts

        def jumput(d, poni_y, n, panjang, miring=0.0, lebar_f=1.0, pelipis=0.45):
            """Deretan jumputan rambut di garis rambut supaya tepi poni tidak lurus/kaku."""
            for k in range(n):
                xr = -0.9 + 1.8 * k / (n - 1)
                y0 = top + hu * (poni_y + (pelipis - poni_y) * abs(xr) ** 2.2) - hu * 0.06
                x0 = cx + hw * 0.5 * xr
                pj = hu * panjang * (0.75 + 0.35 * ((k * 37) % 5) / 4)
                _helai(d, x0 - hw * 0.03, y0, x0 + hw * (miring + 0.04 * math.sin(k * 1.7)), y0 + pj,
                       hw * 0.055 * lebar_f, lengkung=hw * 0.03 * math.sin(k * 2.3))

        def depan(d):
            if gaya_r == "jabrik":          # rambut pendek berdiri (anak)
                d.polygon(garis_rambut(0.24, pelipis=0.4), fill=255)
                for k in range(-4, 5):
                    x0 = cx + k * hw * 0.095
                    yb = top + hu * (0.14 + 0.015 * abs(k))
                    _helai(d, x0, yb, x0 + k * hw * 0.02 + hw * 0.02 * math.sin(k * 1.9),
                           top - hu * (0.05 + 0.03 * ((k * 7) % 3)) + abs(k) * hu * 0.02, hw * 0.06,
                           lengkung=hw * 0.03 * math.sin(k * 2.7))
                jumput(d, 0.24, 9, 0.07, miring=0.02, pelipis=0.4)
            elif gaya_r == "pendek":
                d.polygon(garis_rambut(0.19, pelipis=0.44), fill=255)
                jumput(d, 0.19, 9, 0.09, miring=-0.04)
            elif gaya_r == "rapi":          # klimis belah samping, disisir menyamping
                d.polygon(garis_rambut(0.15, belah=-0.4, pelipis=0.42), fill=255)
                _elips(d, cx + hw * 0.1, top + hu * 0.04, hw * 0.42, hu * 0.1, 255)
                for k in range(6):          # sapuan rambut menyamping
                    x0 = cx - hw * 0.25 + k * hw * 0.11
                    _helai(d, x0, top + hu * 0.02, x0 + hw * 0.16, top + hu * 0.2, hw * 0.06, lengkung=-hw * 0.03)
            elif gaya_r == "modern":        # samping tipis, atas bervolume acak
                d.polygon(garis_rambut(0.16, pelipis=0.36), fill=255)
                for k in range(8):          # jambul disapu ke kanan
                    x0 = cx - hw * 0.4 + k * hw * 0.1
                    _helai(d, x0, top + hu * 0.12, x0 + hw * (0.12 + 0.02 * math.sin(k)), top - hu * (0.04 + 0.025 * (k % 3)),
                           hw * 0.065, lengkung=hw * 0.04)
            elif gaya_r in ("sanggul", "panjang", "kuncir"):
                d.polygon(garis_rambut(0.17 if gaya_r != "kuncir" else 0.24, belah=0.0 if gaya_r != "kuncir" else 0,
                                       pelipis=0.5), fill=255)
                if gaya_r == "kuncir":      # poni anak berjumput
                    jumput(d, 0.24, 11, 0.1, pelipis=0.5)
                elif gaya_r == "panjang":   # belah tengah, helai jatuh ke samping
                    for s in (-1, 1):
                        for k in range(4):
                            x0 = cx + s * hw * (0.05 + k * 0.1)
                            _helai(d, x0, top + hu * 0.05, x0 + s * hw * 0.1, top + hu * (0.25 + 0.04 * k), hw * 0.07)
                else:                       # sanggul: rambut disisir ke atas, ada anak rambut
                    jumput(d, 0.17, 7, 0.05, pelipis=0.5, lebar_f=0.7)
                if gaya_r == "panjang":     # untaian jatuh di sisi wajah
                    for s in (-1, 1):
                        d.polygon([(cx + s * hw * 0.4, top + hu * 0.2), (cx + s * hw * 0.56, top + hu * 0.35),
                                   (cx + s * hw * 0.6, top + hu * 1.05), (cx + s * hw * 0.5, top + hu * 1.0),
                                   (cx + s * hw * 0.47, top + hu * 0.5)], fill=255)
                if gaya_r == "sanggul":
                    _elips(d, cx, top - hu * 0.05, hw * 0.3, hu * 0.16, 255)
        g(depan, None, tebal=0.28, kilap=0.32, rim=0.45, bulu=0.1, seed=47, warna_img=c)
        if gaya == "kuncir":         # pita merah
            for s in (-1, 1):
                g(lambda d, s=s: (d.polygon([(cx + s * hw * 0.62, top + hu * 0.4), (cx + s * hw * 0.85, top + hu * 0.28),
                                             (cx + s * hw * 0.85, top + hu * 0.56)], fill=255),
                                  d.polygon([(cx + s * hw * 0.62, top + hu * 0.4), (cx + s * hw * 0.42, top + hu * 0.28),
                                             (cx + s * hw * 0.42, top + hu * 0.56)], fill=255)),
                  _c(w["pita"]), tebal=0.35, kilap=0.3, rim=0.3, seed=49)
    # topi
    topi = w.get("topi")
    if topi == "caping":
        def caping(d):
            d.polygon([(cx - hw * 1.25, top + hu * 0.18), (cx + hw * 1.25, top + hu * 0.18), (cx, top - hu * 0.55)], fill=255)
            _elips(d, cx, top + hu * 0.18, hw * 1.25, hu * 0.08, 255)
        c = Image.new("RGB", (W_, H_), (214, 176, 96))
        dc = ImageDraw.Draw(c)
        for i in range(1, 9):        # anyaman bambu
            t = i / 9
            dc.line([(cx - hw * 1.25 * t, top - hu * 0.55 + hu * 0.73 * t), (cx + hw * 1.25 * t, top - hu * 0.55 + hu * 0.73 * t)],
                    fill=(160, 120, 58), width=max(1, int(hu * 0.012)))
        for k in range(-10, 11):
            dc.line([(cx, top - hu * 0.55), (cx + k * hw * 0.125, top + hu * 0.2)], fill=(190, 150, 76), width=max(1, int(hu * 0.006)))
        g(caping, None, tebal=0.2, kilap=0.12, rim=0.3, bulu=0.06, seed=51, warna_img=c)
    elif topi == "peci":
        g(lambda d: d.rounded_rectangle([cx - hw * 0.52, top - hu * 0.06, cx + hw * 0.52, top + hu * 0.3],
                                        radius=int(hw * 0.08), fill=255), (24, 22, 26), tebal=0.22, kilap=0.35, rim=0.45,
          bulu=0.06, seed=53)
    elif topi == "blangkon":
        def blk(d):
            d.chord([cx - hw * 0.56, top - hu * 0.08, cx + hw * 0.56, top + hu * 0.75], 180, 360, fill=255)
            d.rectangle([cx - hw * 0.56, top + hu * 0.3, cx + hw * 0.56, top + hu * 0.36], fill=255)
        c = Image.new("RGB", (W_, H_), (96, 62, 34))
        dc = ImageDraw.Draw(c)
        for k in range(-12, 13):     # motif batik blangkon
            dc.line([(cx + k * hw * 0.09, top - hu * 0.1), (cx + k * hw * 0.09 + hw * 0.2, top + hu * 0.4)], fill=(150, 110, 60),
                    width=max(1, int(hu * 0.012)))
        dc.rectangle([cx - hw * 0.6, top + hu * 0.29, cx + hw * 0.6, top + hu * 0.37], fill=(60, 38, 22))
        g(blk, None, tebal=0.25, kilap=0.15, rim=0.4, bulu=0.05, seed=55, warna_img=c)
    elif topi == "kerudung":         # bingkai kerudung di sekeliling wajah
        def kd(d):
            d.chord([cx - hw * 0.66, top - hu * 0.14, cx + hw * 0.66, top + hu * 0.95], 180, 360, fill=255)
            for s in (-1, 1):
                d.polygon([(cx + s * hw * 0.66, top + hu * 0.4), (cx + s * hw * 0.47, top + hu * 0.4),
                           (cx + s * hw * 0.4, top + hu * 1.02), (cx + s * hw * 0.62, top + hu * 1.1)], fill=255)
            d.chord([cx - hw * 0.66, top + hu * 0.6, cx + hw * 0.66, top + hu * 1.35], 0, 180, fill=255)
        mask_wajah = Image.new("L", (W_, H_), 0)
        ImageDraw.Draw(mask_wajah).ellipse([cx - hw * 0.42, top + hu * 0.12, cx + hw * 0.42, top + hu * 1.03], fill=255)
        m, cc = _kanvas(W_, H_)
        kd(ImageDraw.Draw(m))
        m = Image.fromarray(np.minimum(np.asarray(m), 255 - np.asarray(mask_wajah)).astype(np.uint8), "L")
        cc.paste(_c(w["warna_topi"]), (0, 0, W_, H_))
        lapis.alpha_composite(gembung(m, cc, tebal=0.28, kilap=0.12, rim=0.35, bulu=0.02, seed=57))
    return _kecil(lapis, (W_ // SS, H_ // SS))


# ================================================================ WAJAH (mata, alis, mulut) per ekspresi
EKSP = {   # buka_mata, alis_naik, alis_miring(+ ujung dalam naik), senyum(+naik / -turun), lebar_mulut
    "normal": (1.0, 0.012, 0.0, 0.15, 1.04),
    "senang": (0.6, 0.03, -0.05, 1.0, 1.15),
    "kaget": (1.25, 0.10, 0.1, 0.0, 0.75),
    "takut": (1.12, 0.07, 0.55, -0.45, 0.9),
    "marah": (0.62, -0.05, -0.7, -0.5, 0.95),
    "sedih": (0.62, 0.03, 0.75, -0.7, 0.9),
    "pusing": (0.5, 0.02, 0.3, -0.25, 0.9),
}


def _almond(ex, ey, rx, ry_atas, ry_bawah, condong=0.0, n=28, sisi=1):
    """Bentuk mata manusia: puncak kelopak atas lebih dekat ke sudut dalam, sudut dalam (kelenjar air mata)
    lebih rendah & runcing, kelopak bawah paling dalam di sisi luar. condong>0 = ujung luar turun (sedih)."""
    atas, bawah = [], []
    for i in range(n + 1):
        t = i / n
        x = ex - rx + 2 * rx * t
        u = t if sisi > 0 else 1 - t          # 0 = sudut dalam (dekat hidung), 1 = sudut luar
        b_atas = math.sin(math.pi * u ** 0.8)
        b_bawah = math.sin(math.pi * u ** 1.2)
        miring = condong * (u - 0.5) * abs(ry_atas) * 1.2
        turun_dalam = abs(ry_atas) * 0.22 * (1 - u) ** 3 - abs(ry_atas) * 0.06 * u ** 3
        atas.append((x, ey - ry_atas * b_atas ** 0.85 + miring + turun_dalam))
        bawah.append((x, ey + ry_bawah * b_bawah ** 1.1 + miring * 0.3 + turun_dalam * 0.6))
    return atas, bawah


@lru_cache(maxsize=256)
def _iris_img(r, warna, pupil, seed=0):
    """Iris realistis (gaya film 3D): serat radial, cincin gelap di tepi, pupil, dua kilau basah."""
    n = max(4, int(r * 2))
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = (n - 1) / 2
    dx, dy = (xx - c) / r, (yy - c) / r
    rr = np.sqrt(dx * dx + dy * dy)
    sudut = np.arctan2(dy, dx)
    rng = np.random.default_rng(seed)
    fase = rng.random(6) * 6.28
    serat = sum(np.sin(sudut * f + fase[k]) * a for k, (f, a) in enumerate(((23, .35), (41, .25), (67, .2), (11, .2))))
    base = np.array(_rgb(warna), np.float32)
    terang = 0.75 + 0.55 * np.clip(rr, 0, 1) ** 0.8 * (rr < 0.82) + 0.12 * serat * (rr > pupil)
    terang = np.where(rr > 0.82, 0.45 + 0.3 * (1 - rr), terang)              # cincin limbal gelap
    terang *= 1 - 0.35 * np.clip((-dy - 0.1), 0, 1)                           # bayang kelopak di atas iris
    rgb = np.clip(base[None, None, :] * terang[..., None] * 1.15, 0, 1)
    rgb = np.where((rr < pupil)[..., None], np.array([0.03, 0.02, 0.02]), rgb)   # pupil
    alpha = np.clip((1.0 - rr) * r, 0, 1)
    im = Image.fromarray(np.dstack([rgb * 255, alpha * 255]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    _elips(d, c - r * 0.34, c - r * 0.36, r * 0.24, r * 0.2, (255, 255, 255, 240))      # kilau utama
    _elips(d, c + r * 0.3, c + r * 0.34, r * 0.1, r * 0.08, (255, 255, 255, 170))       # kilau kecil
    return im


@lru_cache(maxsize=2048)
def _wajah(nama, H, ekspresi, buka, kedip, lirik):
    w = _w(nama)
    p = _prop(w)
    u = H * SS
    hu, hw = p["hu"] * u, p["hw"] * u
    W_, H_ = int(hw * 1.4) // SS * SS, int(hu * 1.42) // SS * SS     # hanya area wajah (cepat)
    cx = W_ / 2
    top = hu * 0.14
    img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bm, an, am, sn, lm = EKSP.get(ekspresi, EKSP["normal"])
    if kedip == 1:
        bm *= 0.45
    elif kedip >= 2:
        bm = 0.0
    anak = w.get("umur") == "anak"
    mata_y = top + hu * 0.5
    jarak = hw * 0.205 * w.get("jarak_mata", 1.0)
    rx = hw * (0.125 if not anak else 0.135)
    ry = hu * (0.058 if not anak else 0.068)
    mt = w.get("mata")
    dasar_condong = 0.0
    if mt == "besar":
        rx, ry = rx * 1.12, ry * 1.3
    elif mt == "sipit":
        rx, ry = rx * 1.05, ry * 0.55
    elif mt == "sayu":
        ry, dasar_condong = ry * 0.92, 0.2
    elif mt == "tajam":
        ry, dasar_condong = ry * 0.88, -0.16
    elif mt == "teduh":
        ry, dasar_condong = ry * 0.95, 0.15
    elif mt == "ceria":
        ry = ry * 0.8
    bawah_f = 1.0
    if ekspresi == "normal":
        sn += max(-0.1, w.get("mulut_dasar", 0.3) + 0.15)   # bawaan: senyum ramah (yang galak pun tidak seram)
        bawah_f = 0.82                              # kelopak bawah sedikit naik: tatapan hangat
        dasar_condong *= 0.6                         # mata tajam/sayu tetap ramah saat santai
    kulit_gelap = _c(w["kulit"], 0.55, 255)
    bulu_mata = (28, 20, 18, 255)
    lebar = max(1, int(hu * 0.012))
    rambut = w.get("warna_rambut", "#221C1A")
    warna_alis = _c("#ECE8E2" if w.get("alis") == "putih" else rambut, 1.0, 255)
    for s in (-1, 1):
        ex = cx + s * jarak
        condong = -s * ((0.35 if ekspresi == "sedih" else -0.25 if ekspresi == "marah" else 0) + dasar_condong)
        senyum_mata = ekspresi == "senang" or (mt == "ceria" and ekspresi in ("normal", "senang"))
        if bm > 0.05:
            atas, bawah = _almond(ex, mata_y, rx, ry * bm * (1.0 if not senyum_mata else 0.9),
                                  ry * (0.55 if not senyum_mata else 0.25) * (1.0 if bm > 0.6 else 0.7) * bawah_f,
                                  condong, sisi=s)
            poli = atas + bawah[::-1]
            # bagian putih mata
            d.polygon(poli, fill=(242, 236, 230, 255))
            putih = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
            dp = ImageDraw.Draw(putih)
            for sisi_x in (ex - rx * 0.95, ex + rx * 0.95):        # sudut mata lebih gelap (bola mata membulat)
                _elips(dp, sisi_x, mata_y, rx * 0.45, ry * 1.3, (170, 150, 150, 110))
            _elips(dp, ex - s * rx * 0.92, mata_y + ry * 0.15, rx * 0.12, ry * 0.3, (215, 130, 130, 200))   # karunkula
            putih = _blur(putih, (rx * 0.12))
            mk0 = Image.new("L", (W_, H_), 0)
            ImageDraw.Draw(mk0).polygon(poli, fill=255)
            putih.putalpha(Image.fromarray(np.minimum(np.asarray(putih.split()[-1]), np.asarray(mk0)).astype(np.uint8)))
            img.alpha_composite(putih)
            d = ImageDraw.Draw(img)
            # iris + pupil (dipotong bentuk mata)
            iris = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
            di = ImageDraw.Draw(iris)
            ir = ry * 1.05 if not anak else ry * 1.15
            ix = ex + (lirik * rx * 0.38 if ekspresi != "pusing" else -s * rx * 0.3)
            iy = mata_y + ry * 0.05
            pup = {"kaget": 0.28, "takut": 0.26, "senang": 0.46, "sedih": 0.44}.get(ekspresi, 0.4)
            ii = _iris_img(int(ir), w.get("iris", "#3E2717"), pup, hash(nama) & 0xFF)
            iris.alpha_composite(ii, (int(ix - ii.width / 2), int(iy - ii.height / 2)))
            mk = Image.new("L", (W_, H_), 0)
            ImageDraw.Draw(mk).polygon(poli, fill=255)
            iris.putalpha(Image.fromarray(np.minimum(np.asarray(iris.split()[-1]), np.asarray(mk)).astype(np.uint8)))
            img.alpha_composite(iris)
            # bayangan kelopak atas di bola mata
            bay = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
            ImageDraw.Draw(bay).line(atas, fill=(60, 40, 35, 65), width=max(2, int(ry * 0.4)))
            bay = _blur(bay, (ry * 0.15))
            bay.putalpha(Image.fromarray(np.minimum(np.asarray(bay.split()[-1]), np.asarray(mk)).astype(np.uint8)))
            img.alpha_composite(bay)
            d = ImageDraw.Draw(img)
            # garis bulu mata atas (tebal) + ujung lentik
            # kelopak atas: kulit di antara bulu mata & lipatan, sedikit lebih gelap (memberi kedalaman)
            kel = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
            lipat = [(x, y - ry * (0.42 + 0.2 * (1.25 - min(1.25, bm)))) for x, y in atas]
            ImageDraw.Draw(kel).polygon(atas + lipat[::-1], fill=_c(w["kulit"], 0.84, 80))
            img.alpha_composite(_blur(kel, ry * 0.12))
            d = ImageDraw.Draw(img)
            tb_bulu = hu * (0.015 if w.get("jk") == "wanita" else 0.012)
            for k in range(len(atas) - 1):          # garis bulu mata menebal ke sudut luar
                u = (k / (len(atas) - 1)) if s > 0 else 1 - k / (len(atas) - 1)
                d.line([atas[k], atas[k + 1]], fill=bulu_mata, width=max(1, int(tb_bulu * (0.45 + 0.85 * u))))
            luar = atas[-1] if s > 0 else atas[0]
            d.line([luar, (luar[0] + s * rx * 0.25, luar[1] - ry * 0.35)], fill=bulu_mata,
                   width=max(1, int(hu * 0.01)))
            if w.get("bulu_mata") or w.get("jk") == "wanita":     # bulu mata lentik: helai pendek melengkung
                jml = 9 if w.get("bulu_mata") else 6
                for k in range(jml):
                    u = 0.3 + 0.68 * k / (jml - 1)
                    i = int(u * (len(atas) - 1)) if s > 0 else int((1 - u) * (len(atas) - 1))
                    bx, by = atas[i]
                    pj = ry * (0.22 + 0.22 * u) * (1.2 if w.get("bulu_mata") else 0.9)
                    d.line([(bx, by), (bx + s * pj * (0.25 + 0.5 * u), by - pj * 0.8), (bx + s * pj * (0.55 + 0.6 * u), by - pj * 1.05)],
                           fill=bulu_mata, width=max(1, int(hu * 0.0045)), joint="curve")
            d.line(bawah, fill=_c(w["kulit"], 0.62, 200), width=max(1, int(hu * 0.006)))
            d.line(bawah[2:-2], fill=(232, 170, 160, 150), width=max(1, int(hu * 0.006)))     # tepi kelopak bawah (basah)
            d.line(bawah[3:-3], fill=(255, 240, 232, 110), width=max(1, int(hu * 0.003)))
            if w.get("jk") == "wanita" or anak:                     # bulu mata bawah halus
                for t in (0.55, 0.68, 0.8, 0.9):
                    i = int(t * (len(bawah) - 1)) if s > 0 else int((1 - t) * (len(bawah) - 1))
                    bx, by = bawah[i]
                    d.line([(bx, by), (bx + s * rx * 0.05, by + ry * 0.14)], fill=(40, 28, 24, 130), width=max(1, int(hu * 0.003)))
            # lipatan kelopak
            lip = [(x, y - ry * (0.45 + 0.2 * (1.25 - min(1.25, bm)))) for x, y in atas[3:-3]]
            d.line(lip, fill=_c(w["kulit"], 0.7, 200), width=max(1, int(hu * 0.007)))
            if senyum_mata:            # pipi naik (mata menyipit tersenyum)
                d.arc([ex - rx * 1.1, mata_y + ry * 0.2, ex + rx * 1.1, mata_y + ry * 2.2], 200, 340,
                      fill=_c(w["kulit"], 0.75, 170), width=max(1, int(hu * 0.006)))
        else:   # mata terpejam
            atas, _ = _almond(ex, mata_y + ry * 0.2, rx, -ry * 0.25, ry * 0.2, sisi=s)
            d.line(atas, fill=bulu_mata, width=max(2, int(hu * 0.012)), joint="curve")
            d.line([(x, y - ry * 0.7) for x, y in atas[3:-3]], fill=_c(w["kulit"], 0.7, 190), width=max(1, int(hu * 0.007)))
        # alis (berbentuk helai menipis ke ujung luar)
        ay = mata_y - ry - hu * (0.075 + an)
        dalam_x, luar_x = ex - s * rx * 0.95, ex + s * rx * 1.25
        dy_dalam = -am * hu * 0.035
        dy_luar = am * hu * 0.02 + hu * 0.012
        tebal = hu * (0.03 if w.get("alis") in ("tebal",) else 0.02 if not anak else 0.018)
        if w.get("alis_bentuk") == "tegas":
            tebal *= 1.25
        if w.get("alis") == "putih":
            tebal = hu * 0.025
        tengah_x = (dalam_x + luar_x) / 2 + s * rx * 0.15
        lengkung = -hu * (0.018 if ekspresi in ("normal", "senang", "kaget") else 0.004)
        ab = w.get("alis_bentuk")
        if ab == "tegas":            # menukik tajam
            lengkung *= 1.6
            dy_luar += hu * 0.015
        elif ab == "lurus":          # datar
            lengkung = 0
        elif ab == "lebat":          # tebal lebat menyatu
            tebal *= 1.6
            dalam_x = ex - s * rx * 0.75
        elif ab == "tipis_tinggi":   # tipis melengkung tinggi
            tebal *= 0.7
            ay -= hu * 0.02
            lengkung *= 1.8
        elif ab == "lengkung":       # lembut melengkung
            lengkung *= 1.4
            tebal *= 0.85
        poli = [(dalam_x, ay + dy_dalam - tebal * 0.5), (tengah_x, ay + (dy_dalam + dy_luar) / 2 + lengkung - tebal * 0.55),
                (luar_x, ay + dy_luar - tebal * 0.15), (luar_x, ay + dy_luar + tebal * 0.1),
                (tengah_x, ay + (dy_dalam + dy_luar) / 2 + lengkung + tebal * 0.45), (dalam_x, ay + dy_dalam + tebal * 0.5)]
        # dasar alis tipis transparan, lalu helai-helai rambut alis yang arahnya mengikuti alis asli
        al = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        da = ImageDraw.Draw(al)
        da.polygon(poli, fill=warna_alis[:3] + (120,))
        al = _blur(al, tebal * 0.12)
        img.alpha_composite(al)
        d = ImageDraw.Draw(img)
        warna_helai = warna_alis[:3] + (235,)
        n_helai = max(14, int(abs(luar_x - dalam_x) / max(1.0, hu * 0.006)))
        for k in range(n_helai):
            t = (k + 0.5) / n_helai
            x0 = dalam_x + (luar_x - dalam_x) * t
            yc = ay + dy_dalam + (dy_luar - dy_dalam) * t + lengkung * math.sin(math.pi * t)
            tb_t = tebal * (1.0 - 0.55 * t ** 1.5)           # menipis ke ujung luar
            for baris in (-0.3, 0.05, 0.35):
                y0 = yc + baris * tb_t
                if abs(baris) * 2 > 1.0:
                    continue
                miring = 0.9 - 0.75 * t                     # helai dalam lebih tegak, luar lebih rebah
                pj = tb_t * (0.75 + 0.2 * ((k * 7 + int(baris * 10)) % 3) / 2)
                d.line([(x0 - s * pj * 0.2, y0 + pj * 0.35 * miring), (x0 + s * pj * (1 - miring * 0.5), y0 - pj * 0.45 * miring)],
                       fill=warna_helai, width=max(1, int(hu * 0.0045)))
        if ekspresi in ("marah", "takut", "sedih"):    # kerut di antara alis
            d.line([(cx + s * hw * 0.04, ay - hu * 0.01), (cx + s * hw * 0.03, ay + hu * 0.04)], fill=_c(w["kulit"], 0.7, 150),
                   width=max(1, int(hu * 0.006)))
    # detail ekspresi pada kulit (lapisan lembut)
    ek = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    de = ImageDraw.Draw(ek)
    garis_k = _c(w["kulit"], 0.62, 170)
    tl_k = max(1, int(hu * 0.008))
    if ekspresi in ("kaget", "takut"):           # dahi berkerut karena alis terangkat
        for k in range(3):
            yy = top + hu * (0.2 + k * 0.045)
            de.arc([cx - hw * 0.26, yy, cx + hw * 0.26, yy + hu * 0.07], 200, 340, fill=garis_k, width=tl_k)
    if ekspresi == "marah":                       # kerut di pangkal hidung & pipi memerah
        for s in (-1, 1):
            de.line([(cx + s * hw * 0.03, top + hu * 0.47), (cx + s * hw * 0.06, top + hu * 0.56)], fill=garis_k, width=tl_k)
            _elips(de, cx + s * hw * 0.27, top + hu * 0.68, hw * 0.12, hu * 0.05, (220, 70, 60, 40))
        de.arc([cx - hw * 0.08, top + hu * 0.58, cx + hw * 0.08, top + hu * 0.64], 200, 340, fill=garis_k, width=tl_k)
    if ekspresi == "senang" or sn > 0.6:         # pipi terangkat & merona
        for s in (-1, 1):
            _elips(de, cx + s * hw * 0.25, top + hu * 0.66, hw * 0.13, hu * 0.06, (255, 225, 210, 45))
            _elips(de, cx + s * hw * 0.27, top + hu * 0.7, hw * 0.11, hu * 0.045, (235, 95, 95, 35))
            de.arc([cx + s * hw * 0.16 - hw * 0.1, top + hu * 0.7, cx + s * hw * 0.16 + hw * 0.1, top + hu * 0.86],
                   *((280, 20) if s > 0 else (160, 260)), fill=garis_k, width=tl_k)
    if ekspresi == "sedih":                       # dagu mengkerut menahan tangis
        de.arc([cx - hw * 0.06, top + hu * 0.9, cx + hw * 0.06, top + hu * 0.96], 200, 340, fill=garis_k, width=tl_k)
    img.alpha_composite(_blur(ek, (hu * 0.01)))
    d = ImageDraw.Draw(img)
    # air mata & keringat
    if ekspresi == "sedih":
        for s in (-1, 1):
            ex = cx + s * jarak
            d.line([(ex + s * rx * 0.3, mata_y + ry * 0.6), (ex + s * rx * 0.45, mata_y + hu * 0.18),
                    (ex + s * rx * 0.4, mata_y + hu * 0.3)], fill=(170, 210, 240, 190), width=max(2, int(hu * 0.018)), joint="curve")
            d.line([(ex + s * rx * 0.28, mata_y + ry * 0.9), (ex + s * rx * 0.4, mata_y + hu * 0.16)],
                   fill=(255, 255, 255, 200), width=max(1, int(hu * 0.005)))                       # kilau air mata
            _elips(d, ex + s * rx * 0.4, mata_y + hu * 0.31, hu * 0.016, hu * 0.022, (190, 225, 250, 220))
            d.line(_almond(ex, mata_y, rx, ry, ry * 0.55, sisi=s)[1][3:-3], fill=(200, 230, 255, 180), width=max(2, int(hu * 0.01)))
    if ekspresi in ("takut", "pusing", "kaget"):   # keringat (tetes dengan kilau)
        for (kx, ky, ks) in ((0.38, 0.26, 1.0), (-0.42, 0.36, 0.7)) if ekspresi != "kaget" else ((0.4, 0.24, 0.9),):
            x0, y0, r0 = cx + kx * hw, top + ky * hu, hu * 0.03 * ks
            d.polygon([(x0, y0 - r0 * 2.0), (x0 - r0, y0), (x0 + r0, y0)], fill=(200, 232, 252, 230))
            _elips(d, x0, y0, r0, r0, (200, 232, 252, 230))
            _elips(d, x0 - r0 * 0.35, y0 - r0 * 0.2, r0 * 0.3, r0 * 0.35, (255, 255, 255, 240))
    # mulut
    my = top + hu * 0.83
    mw = hw * 0.17 * lm * {"mungil": 0.75, "tebal": 1.08, "penuh": 1.0, "tipis": 1.0}.get(w.get("bibir"), 1.0)
    tb = {"tebal": 1.45, "penuh": 1.3, "tipis": 0.65, "mungil": 0.9}.get(w.get("bibir"), 1.0)
    bibir = _campur(w["kulit"], "#B8505A", 0.45 if w.get("jk") == "wanita" and not anak else 0.3)
    bibir_atas = tuple(int(v * 0.8) for v in bibir) + (255,)
    bibir_bawah = bibir + (255,)
    naik = sn * hu * 0.035
    buka_ = buka if buka else (2 if ekspresi == "kaget" else 0)
    if buka_ > 0 or (ekspresi == "senang" and sn > 0.8):
        tinggi = hu * (0.03 + 0.03 * buka_) if buka_ else hu * 0.035
        if buka_ == 1:                 # bunyi "e/i": lebar, tipis
            mw *= 1.08
            tinggi = hu * 0.032
        elif buka_ == 3:               # bunyi "o/u": bulat
            mw *= 0.72
            tinggi = hu * 0.085
        if ekspresi == "kaget":
            mw *= 0.8
            tinggi = max(tinggi, hu * 0.1)
        # rongga mulut
        poli = [(cx - mw, my - naik), (cx - mw * 0.5, my - tinggi * 0.45), (cx + mw * 0.5, my - tinggi * 0.45),
                (cx + mw, my - naik), (cx + mw * 0.55, my + tinggi * 0.9), (cx - mw * 0.55, my + tinggi * 0.9)]
        if sn > 0.5:     # senyum lebar: bawah melengkung
            poli = [(cx - mw * 1.08, my - naik), (cx, my - tinggi * 0.2), (cx + mw * 1.08, my - naik),
                    (cx + mw * 0.6, my + tinggi * 1.2), (cx - mw * 0.6, my + tinggi * 1.2)]
        d.polygon(poli, fill=(74, 22, 28, 255))
        mk = Image.new("L", (W_, H_), 0)
        ImageDraw.Draw(mk).polygon(poli, fill=255)
        isi = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        di = ImageDraw.Draw(isi)
        di.rectangle([cx - mw, my - tinggi * 0.6, cx + mw, my - tinggi * 0.6 + hu * 0.03], fill=(246, 242, 232, 255))  # gigi atas
        if w.get("gigi") == "ompong":      # gigi ompong (sela gelap)
            for k in (-0.55, -0.1, 0.35):
                di.rectangle([cx + k * mw, my - tinggi * 0.6, cx + (k + 0.22) * mw, my - tinggi * 0.6 + hu * 0.03],
                             fill=(74, 22, 28, 255))
        if w.get("gigi") == "kelinci":
            di.rounded_rectangle([cx - hu * 0.034, my - tinggi * 0.6, cx + hu * 0.034, my - tinggi * 0.6 + hu * 0.045],
                                 radius=int(hu * 0.006), fill=(250, 248, 240, 255))
        if buka_ in (1, 2) or sn > 0.5:   # gigi bawah
            di.rectangle([cx - mw * 0.8, my + tinggi * 0.9 - hu * 0.02, cx + mw * 0.8, my + tinggi * 1.3], fill=(236, 230, 218, 255))
        for k in range(-3, 4):             # sela antar gigi
            di.line([(cx + k * mw * 0.22, my - tinggi * 0.6), (cx + k * mw * 0.22, my - tinggi * 0.6 + hu * 0.028)],
                    fill=(205, 196, 185, 255), width=max(1, int(hu * 0.003)))
        _elips(di, cx, my + tinggi * 0.95, mw * 0.6, tinggi * 0.45, (196, 92, 100, 255))   # lidah
        _elips(di, cx, my + tinggi * 0.8, mw * 0.25, tinggi * 0.12, (226, 140, 145, 255))   # kilau lidah
        isi.putalpha(Image.fromarray(np.minimum(np.asarray(isi.split()[-1]), np.asarray(mk)).astype(np.uint8)))
        img.alpha_composite(isi)
        d = ImageDraw.Draw(img)
        d.line(poli + [poli[0]], fill=bibir_atas, width=max(2, int(hu * 0.016)), joint="curve")
    else:
        # bibir tertutup: bibir atas (gelap) + bibir bawah (terang) + garis tengah
        naik_k = naik + (hu * 0.02 if w.get("senyum_miring") and ekspresi == "normal" else 0)   # sudut kanan naik
        poli_atas = [(cx - mw, my - naik), (cx - mw * 0.4, my - hu * 0.022 * tb), (cx, my - hu * 0.016 * tb),
                     (cx + mw * 0.4, my - hu * 0.022 * tb), (cx + mw, my - naik_k), (cx, my + hu * 0.004 - naik * 0.3)]
        poli_bawah = [(cx - mw, my - naik), (cx, my + hu * 0.004 - naik * 0.3), (cx + mw, my - naik_k),
                      (cx + mw * 0.5, my + hu * 0.035 * tb), (cx - mw * 0.5, my + hu * 0.035 * tb)]
        lb = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))     # bibir di lapisan sendiri, tepinya dilembutkan
        dl = ImageDraw.Draw(lb)
        dl.polygon(poli_bawah, fill=bibir_bawah)
        dl.polygon(poli_atas, fill=bibir_atas)
        _elips(dl, cx, my + hu * 0.018 * tb, mw * 0.45, hu * 0.012 * tb, tuple(min(255, int(v * 1.12)) for v in bibir) + (255,))
        img.alpha_composite(_blur(lb, hu * 0.003))
        d = ImageDraw.Draw(img)
        d.line([(cx - mw, my - naik), (cx, my + hu * 0.004 - naik * 0.3), (cx + mw, my - naik_k)], fill=(80, 34, 36, 255),
               width=max(1, int(hu * 0.008)), joint="curve")
        if w.get("gigi") == "kelinci":     # dua gigi depan besar selalu kelihatan
            for s in (-1, 1):
                d.rounded_rectangle([cx + (s - 1) / 2 * hu * 0.034 + s * hu * 0.001, my - hu * 0.006,
                                     cx + (s + 1) / 2 * hu * 0.034 + s * hu * 0.001, my + hu * 0.034],
                                    radius=int(hu * 0.006), fill=(248, 246, 238, 255), outline=(200, 190, 180, 255))
        _elips(d, cx + mw * 0.12, my + hu * 0.02 * tb, mw * 0.16, hu * 0.004, (255, 246, 240, 80))    # kilau bibir
        if sn > 0.3:
            for s in (-1, 1):        # lesung pipi saat tersenyum
                d.arc([cx + s * mw - hu * 0.02, my - naik - hu * 0.02, cx + s * mw + hu * 0.02, my - naik + hu * 0.02],
                      *((300, 60) if s > 0 else (120, 240)), fill=_c(w["kulit"], 0.7, 200), width=max(1, int(hu * 0.006)))
    # kumis
    km = w.get("kumis")
    if km:
        wk = {"tebal": (0.24, 0.05), "tipis": (0.18, 0.025), "rapi": (0.2, 0.035), "putih": (0.22, 0.03)}[km]
        warna_k = (232, 228, 220) if km == "putih" else _c(rambut, 0.9)
        kum = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        dk = ImageDraw.Draw(kum)
        ky = my - hu * 0.045
        for s in (-1, 1):
            ujung = (cx + s * hw * wk[0], ky + hu * (0.05 if km != "rapi" else 0.025))
            dk.polygon([(cx, ky - hu * wk[1] * 0.6), (cx + s * hw * wk[0] * 0.5, ky - hu * wk[1] * 0.9), ujung,
                        (cx + s * hw * wk[0] * 0.55, ky + hu * wk[1] * 0.5), (cx, ky + hu * wk[1] * 0.3)], fill=warna_k + (255,))
            for k in range(12):      # helai kumis
                t = k / 12
                x0 = cx + s * hw * wk[0] * t
                dk.line([(x0, ky - hu * wk[1] * 0.45), (x0 + s * hw * 0.012, ky + hu * wk[1] * 0.3)],
                        fill=tuple(int(v * (0.65 if km != "putih" else 0.85)) for v in warna_k) + (220,), width=max(1, int(hu * 0.004)))
        img.alpha_composite(kum)
    # kacamata
    if w.get("kacamata"):
        bingkai = (40, 32, 28, 255)
        for s in (-1, 1):
            ex = cx + s * jarak
            d.rounded_rectangle([ex - rx * 1.45, mata_y - ry * 1.9, ex + rx * 1.45, mata_y + ry * 1.9],
                                radius=int(ry * 0.9), outline=bingkai, width=max(2, int(hu * 0.013)))
            d.line([(ex - rx * 0.9, mata_y - ry * 1.3), (ex - rx * 0.2, mata_y - ry * 1.6)], fill=(255, 255, 255, 120),
                   width=max(1, int(hu * 0.01)))
            d.line([(ex + s * rx * 1.45, mata_y - ry * 0.8), (cx + s * hw * 0.5, mata_y - ry * 0.4)], fill=bingkai,
                   width=max(2, int(hu * 0.012)))
        d.arc([cx - jarak + rx * 1.45 - hw * 0.02, mata_y - ry * 1.6, cx + jarak - rx * 1.45 + hw * 0.02, mata_y + ry * 0.2],
              200, 340, fill=bingkai, width=max(2, int(hu * 0.012)))
    return _kecil(img, (W_ // SS, H_ // SS))


@lru_cache(maxsize=384)
def _kepala(nama, H, ekspresi, buka, kedip, lirik, deg):
    k = _kepala_dasar(nama, H).copy()
    wj = _wajah(nama, H, ekspresi, buka, kedip, lirik)
    p = _prop(_w(nama))
    hu_s = p["hu"] * H * SS
    top_k = int(hu_s * 2.6) * 0.78 - hu_s                 # ubun-ubun di kanvas kepala (ukuran SS)
    ox = (int(hu_s * 3.6) / 2 - (int(p["hw"] * H * SS * 1.4) // SS * SS) / 2) / SS
    oy = (top_k - hu_s * 0.14) / SS
    k.alpha_composite(wj, (int(round(ox)), int(round(oy))))
    px, py = k.width / 2, k.height * 0.78 + _prop(_w(nama))["hu"] * H * 0.1     # titik leher
    k2, qx, qy = _putar(k, -deg, px, py)
    bb = k2.getbbox() or (0, 0, k2.width, k2.height)
    return k2.crop(bb), qx - bb[0], qy - bb[1]


@lru_cache(maxsize=96)
def _kepala_belakang(nama, H, deg):
    k = _rambut_belakang(nama, H)
    px, py = k.width / 2, k.height * 0.78 + _prop(_w(nama))["hu"] * H * 0.1
    k2, qx, qy = _putar(k, -deg, px, py)
    bb = k2.getbbox() or (0, 0, k2.width, k2.height)
    return k2.crop(bb), qx - bb[0], qy - bb[1]


@lru_cache(maxsize=32)
def _bayang(w, h, a=90):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([w * 0.15, h * 0.2, w * 0.85, h * 0.8], fill=(30, 18, 16, a))
    return _blur(im, (h * 0.25))


# ================================================================ TOKOH LENGKAP
def tokoh(nama, ekspresi="normal", buka=0, kedip=0, tinggi=400, pose=None, lirik=0):
    w = cari(nama)
    if not w:
        raise KeyError(nama)
    nama = w["nama"]
    H = int(tinggi)
    p = _prop(w)
    pose = dict(pose or {})
    if ekspresi not in EKSPRESI:
        ekspresi = "normal"
    buka = max(0, min(3, int(round(float(buka)))))
    kedip = int(kedip)
    lirik_q = int(round(max(-1, min(1, float(lirik or 0))) * 2)) / 2
    W_, H_ = int(1.3 * H), int(1.25 * H)
    kan = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    fx, fy = W_ / 2, H_ * 0.97
    atas = fy - H                       # ubun-ubun

    def tempel(img, x, y):
        kan.alpha_composite(img, (int(round(x)), int(round(y))))

    q = lambda a, s=10: int(round(a / s)) * s
    lk, lr = float(pose.get("lk", 6)), float(pose.get("lr", 6))
    kk, kr = float(pose.get("kk", 0)), float(pose.get("kr", 0))
    bawahan = w.get("bawahan")
    panjang_bawah = bawahan in ("rok", "jarik", "sarung", "terusan")
    # kaki (di belakang badan)
    pinggul_y = atas + p["pinggul_y"] * H
    jarak_kaki = p["pinggul"] * H * (0.5 if not panjang_bawah else 0.42)
    for sisi, sudut in ((-1, kk), (1, kr)):
        sud = q(sudut * (0.3 if panjang_bawah else 0.55), 5)
        img, qx, qy = _tungkai(nama, H, sisi, sud)
        tempel(img, fx + sisi * jarak_kaki - qx, pinggul_y - qy)
    # lengan yang tidak diangkat ada di belakang badan (bahu tertutup lengan baju)
    bahu_y = atas + (p["bahu_y"] + p["hu"] * 0.12) * H
    bahu_x = p["bahu"] * H * 0.86

    def lengan(sisi, sudut):
        diam = sudut < 16
        if diam and ekspresi == "marah":                 # marah: tangan mengepal tegang
            img, qx, qy = _lengan(nama, H, sisi, 14, False, True)
        elif diam and ekspresi == "takut":               # takut: tangan merapat ke dada
            img, qx, qy = _lengan(nama, H, sisi, 30, False, True, -128)
        elif diam and ekspresi == "kaget":               # kaget: tangan terbuka ke samping
            img, qx, qy = _lengan(nama, H, sisi, 40)
        elif diam and ekspresi == "sedih":               # sedih: lengan lunglai
            img, qx, qy = _lengan(nama, H, sisi, 0)
        elif w.get("akimbo") and diam:
            img, qx, qy = _lengan(nama, H, sisi, 50, True)
        else:
            img, qx, qy = _lengan(nama, H, sisi, q(max(0, min(175, sudut)), 5))
        tempel(img, fx + sisi * bahu_x - qx, bahu_y - qy)

    turun = []
    for sisi, sudut in ((-1, lk), (1, lr)):
        if sudut > 100:
            turun.append((sisi, sudut))
    deg = int(round(float(pose.get("kepala", 0)) / 2.0)) * 2
    angguk = float(pose.get("angguk", 0)) * 0.002 * H
    if ekspresi == "sedih":          # kepala tertunduk & miring sedikit
        angguk += 0.012 * H
        deg += 4
    elif ekspresi == "marah":        # dagu maju menantang
        angguk -= 0.006 * H
    turun_bungkuk = p["hu"] * H * {"bungkuk": 0.1, "bungkuk_sedikit": 0.05, "tegap": -0.03}.get(
        "bungkuk" if w.get("bungkuk") else w.get("postur"), 0)
    kepala_y = atas + (p["hu"] + p["hu"] * 0.1) * H + angguk + turun_bungkuk
    if w.get("rambut") == "panjang":     # rambut panjang di belakang badan
        rb, qx, qy = _kepala_belakang(nama, H, deg)
        tempel(rb, fx - qx, kepala_y - qy)
    bd = _badan(nama, H)
    tempel(bd, fx - bd.width / 2, fy - bd.height)
    # bayang dagu di leher & dada (hanya di atas badan)
    bay = Image.new("RGBA", kan.size, (0, 0, 0, 0))
    gelap = _c(w["kulit"], 0.45)
    _elips(ImageDraw.Draw(bay), fx, atas + p["hu"] * H * 1.06, p["hw"] * H * 0.34, p["hu"] * H * 0.09, gelap + (120,))
    bay = _blur(bay, (p["hu"] * H * 0.04))
    bay.putalpha(Image.fromarray((np.asarray(bay.split()[-1], np.float32) * np.asarray(kan.split()[-1], np.float32) / 255).astype(np.uint8)))
    kan.alpha_composite(bay)
    for sisi, sudut in ((-1, lk), (1, lr)):
        if sudut <= 100:
            lengan(sisi, sudut)
    # kepala
    k, qx, qy = _kepala(nama, H, ekspresi, buka, kedip, lirik_q, deg)
    tempel(k, fx - qx, kepala_y - qy)
    for sisi, sudut in turun:          # lengan terangkat di depan
        lengan(sisi, sudut)
    bbox = kan.getbbox() or (0, 0, W_, H_)
    return kan.crop(bbox), fx - bbox[0], fy - bbox[1]
