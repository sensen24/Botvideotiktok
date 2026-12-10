"""Tokoh WARGA DESA bergaya animasi 3D low-poly (kepala bulat besar, wajah digambar simpel) untuk tema
"Kisah 3D". Bentuk tubuh digembungkan & disinari 3D lewat bentuk3d.gembung, wajahnya digambar rapi
(mata hitam berkilau, alis tebal melengkung, kumis, air mata saat sedih), bisa berkedip & bicara.

Antarmuka sama dengan boneka.tokoh(): tokoh(nama, ekspresi, buka, kedip, tinggi, pose, lirik)
-> (RGBA, ax, ay) dengan (ax, ay) = titik kaki di tanah. Desain selalu sama untuk masukan yang sama.
"""
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from bentuk3d import SS, _elips, _kanvas, _kecil, _putar, _rgb, gembung

# ================================================================ PEMERAN
# topi: caping | peci | blangkon | kerudung | None ; rambut: pendek | sanggul | panjang | botak | None
WARGA = [
    {"nama": "Pak Karto", "sifat": "petani tua yang jujur & sederhana, kumis tebal, selalu pakai caping",
     "gemini": ("Schedar", "bapak petani desa Jawa berumur 50-an, jujur dan sederhana, suara hangat agak berat, "
                "pelan dan tulus"),
     "kulit": "#E2B48A", "baju": "#6E8B4E", "celana": "#5A4634", "topi": "caping", "rambut": "pendek",
     "kumis": "tebal", "alis": "tebal", "jk": "pria", "umur": "tua"},
    {"nama": "Juragan Wiryo", "sifat": "juragan beras kaya yang terkenal pelit & galak, berkacamata, peci hitam",
     "gemini": ("Zubenelgenubi", "juragan kaya di desa yang galak dan pelit, suara berat berwibawa, ketus, "
                "tapi sebenarnya berhati baik"),
     "kulit": "#EBC9A4", "baju": "#8B5A2B", "celana": "#3A3530", "topi": "peci", "rambut": "pendek",
     "kumis": "tipis", "kacamata": True, "alis": "tebal", "jk": "pria", "umur": "tua", "rompi": "#5C3B1E"},
    {"nama": "Tole", "sifat": "anak laki-laki desa 10 tahun yang polos, rajin, dan banyak tanya",
     "gemini": ("Sadachbia", "anak laki-laki desa umur 10 tahun, polos, lincah, suara imut dan ceria"),
     "kulit": "#D9A57C", "baju": "#E8E2D0", "celana": "#C0392B", "topi": None, "rambut": "pendek",
     "alis": "tipis", "jk": "pria", "umur": "anak", "efek_suara": "anak", "skala": 0.78},
    {"nama": "Mbok Darmi", "sifat": "pemilik warung kopi yang ramah, cerewet, tahu semua gosip desa",
     "gemini": ("Sulafat", "ibu pemilik warung kopi di desa Jawa, ramah, cerewet, logat Jawa medok, suara hangat"),
     "kulit": "#D8A982", "baju": "#B5476B", "celana": "#6B4A2E", "topi": None, "rambut": "sanggul",
     "alis": "tipis", "jk": "wanita", "umur": "tua", "rok": True},
    {"nama": "Bu Ningsih", "sifat": "istri Pak Karto yang sabar dan penyayang, berkerudung",
     "gemini": ("Callirrhoe", "ibu rumah tangga desa yang sabar dan lembut, suara tenang penuh kasih sayang"),
     "kulit": "#E6BC94", "baju": "#5B8FB0", "celana": "#4A3A30", "topi": "kerudung", "warna_topi": "#8FBF7A",
     "rambut": None, "alis": "tipis", "jk": "wanita", "umur": "dewasa", "rok": True},
    {"nama": "Lastri", "sifat": "gadis desa yang pintar dan berani, anak Pak Karto",
     "gemini": ("Autonoe", "gadis desa umur 17 tahun, pintar, berani, ceria, suara jernih dan cerah"),
     "kulit": "#E9C19C", "baju": "#F2C14E", "celana": "#7A4E9C", "topi": None, "rambut": "panjang",
     "alis": "tipis", "jk": "wanita", "umur": "muda", "rok": True, "skala": 0.92},
]
_PETA = {w["nama"].lower(): w for w in WARGA}
EKSPRESI = ("normal", "senang", "takut", "kaget", "marah", "sedih", "pusing")
GAYA_LATAR_3D = ("stylized low poly 3D render like a Blender animated short film, simple clean shapes, soft "
                 "warm lighting, gentle ambient occlusion, muted natural colors, Indonesian Javanese village")


def cari(nama):
    return _PETA.get(str(nama or "").strip().lower())


def _w(nama):
    return _PETA[nama.lower()]


def _c(h, f=1.0):
    return tuple(int(min(255, v * 255 * f)) for v in _rgb(h))


# ================================================================ BAGIAN TUBUH
@lru_cache(maxsize=128)
def _badan(nama, H):
    """Badan (baju/rok) + kaki. Acuan: titik kaki di (W/2, bawah)."""
    w = _w(nama)
    W_, H_ = int(0.62 * H * SS), int(0.56 * H * SS)
    u = H * SS
    fx, fy = W_ / 2, H_ - 0.01 * u
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    # kaki (celana) + sandal
    for s in (-1, 1):
        m, c = _kanvas(W_, H_)
        d = ImageDraw.Draw(m)
        x = fx + s * 0.065 * u
        d.rounded_rectangle([x - 0.036 * u, fy - 0.2 * u, x + 0.036 * u, fy - 0.01 * u], radius=int(0.03 * u), fill=255)
        c.paste(_c(w["kulit"] if w.get("rok") else w["celana"]), (0, 0, W_, H_))
        lapis.alpha_composite(gembung(m, c, tebal=0.45, rim=0.3, bulu=0.02, seed=3))
        m, c = _kanvas(W_, H_)
        _elips(ImageDraw.Draw(m), x + s * 0.008 * u, fy - 0.012 * u, 0.05 * u, 0.022 * u, 255)
        c.paste((70, 52, 40), (0, 0, W_, H_))
        lapis.alpha_composite(gembung(m, c, tebal=0.45, kilap=0.25, bulu=0, seed=5))
    # badan
    m, c = _kanvas(W_, H_)
    d = ImageDraw.Draw(m)
    atas, bawah = fy - 0.47 * u, fy - 0.16 * u
    if w.get("rok"):     # kebaya + rok/jarik (melebar ke bawah)
        d.rounded_rectangle([fx - 0.14 * u, atas, fx + 0.14 * u, fy - 0.27 * u], radius=int(0.07 * u), fill=255)
        d.polygon([(fx - 0.13 * u, fy - 0.32 * u), (fx + 0.13 * u, fy - 0.32 * u),
                   (fx + 0.17 * u, fy - 0.08 * u), (fx - 0.17 * u, fy - 0.08 * u)], fill=255)
        d.rounded_rectangle([fx - 0.17 * u, fy - 0.14 * u, fx + 0.17 * u, fy - 0.07 * u], radius=int(0.03 * u), fill=255)
    else:
        d.rounded_rectangle([fx - 0.15 * u, atas, fx + 0.15 * u, bawah], radius=int(0.08 * u), fill=255)
        d.rounded_rectangle([fx - 0.12 * u, bawah - 0.05 * u, fx + 0.12 * u, bawah + 0.02 * u],
                            radius=int(0.03 * u), fill=255)      # pinggul celana
    c.paste(_c(w["baju"]), (0, 0, W_, H_))
    dc = ImageDraw.Draw(c)
    if w.get("rok"):
        rok = _c(w["celana"])
        dc.polygon([(fx - 0.13 * u, fy - 0.32 * u), (fx + 0.13 * u, fy - 0.32 * u),
                    (fx + 0.17 * u, fy - 0.07 * u), (fx - 0.17 * u, fy - 0.07 * u)], fill=rok)
        for i in range(-3, 4):          # motif batik/jarik sederhana
            _elips(dc, fx + i * 0.045 * u, fy - 0.2 * u + (i % 2) * 0.05 * u, 0.012 * u, 0.012 * u, _c(w["celana"], 1.35))
    else:
        dc.rectangle([fx - 0.15 * u, bawah - 0.05 * u, fx + 0.15 * u, bawah + 0.03 * u], fill=_c(w["celana"]))
        if w.get("rompi"):
            rp = _c(w["rompi"])
            dc.polygon([(fx - 0.15 * u, atas + 0.04 * u), (fx - 0.035 * u, atas + 0.02 * u),
                        (fx - 0.02 * u, bawah - 0.05 * u), (fx - 0.15 * u, bawah - 0.05 * u)], fill=rp)
            dc.polygon([(fx + 0.15 * u, atas + 0.04 * u), (fx + 0.035 * u, atas + 0.02 * u),
                        (fx + 0.02 * u, bawah - 0.05 * u), (fx + 0.15 * u, bawah - 0.05 * u)], fill=rp)
        for k in range(3):              # kancing
            _elips(dc, fx, atas + 0.08 * u + k * 0.06 * u, 0.009 * u, 0.009 * u, _c(w["baju"], 0.6))
    # kerah V
    dc.polygon([(fx - 0.05 * u, atas + 0.005 * u), (fx + 0.05 * u, atas + 0.005 * u), (fx, atas + 0.06 * u)],
               fill=_c(w["kulit"]))
    lapis.alpha_composite(gembung(m, c, tebal=0.33, rim=0.35, bulu=0.03, seed=7))
    return _kecil(lapis, (W_ // SS, H_ // SS))


@lru_cache(maxsize=1024)
def _lengan(nama, H, sudut):
    """Lengan (lengan baju + tangan bulat) yang sudah diputar, baru disinari. Titik putar = bahu."""
    w = _w(nama)
    L = int(0.32 * H * SS)
    W_ = H_ = 2 * L
    m, c = _kanvas(W_, H_)
    d, dc = ImageDraw.Draw(m), ImageDraw.Draw(c)
    px = py = L
    u = H * SS
    panjang = 0.21 * u
    d.rounded_rectangle([px - 0.032 * u, py - 0.02 * u, px + 0.032 * u, py + panjang], radius=int(0.032 * u), fill=255)
    _elips(d, px, py + panjang, 0.042 * u, 0.042 * u, 255)
    c.paste(_c(w["kulit"]), (0, 0, W_, H_))
    dc.rounded_rectangle([px - 0.04 * u, py - 0.03 * u, px + 0.04 * u, py + panjang * (0.55 if w.get("rok") else 0.5)],
                         radius=int(0.035 * u), fill=_c(w["baju"]))
    if sudut:
        m = m.rotate(sudut, resample=Image.BICUBIC, center=(px, py))
        c = c.rotate(sudut, resample=Image.BICUBIC, center=(px, py))
    img = gembung(m, c, tebal=0.42, rim=0.32, bulu=0.02, seed=11)
    bb = img.getbbox() or (0, 0, W_, H_)
    bb = (bb[0] // SS * SS, bb[1] // SS * SS, min(W_, (bb[2] + SS - 1) // SS * SS), min(H_, (bb[3] + SS - 1) // SS * SS))
    img = img.crop(bb)
    return _kecil(img, (max(1, img.width // SS), max(1, img.height // SS))), (px - bb[0]) / SS, (py - bb[1]) / SS


@lru_cache(maxsize=128)
def _kepala_dasar(nama, H):
    """Kepala bulat + rambut + topi. Acuan: tengah kepala di (W/2, 0.6*H_)."""
    w = _w(nama)
    W_, H_ = int(0.9 * H * SS), int(0.85 * H * SS)
    u = H * SS
    cx, cy = W_ / 2, H_ * 0.6
    r = 0.27 * u
    lapis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    rambut_c = (34, 28, 26)

    def bentuk(gambar, warna, tebal=0.35, kilap=0.16, seed=1, rim=0.4):
        m, c = _kanvas(W_, H_)
        gambar(ImageDraw.Draw(m))
        c.paste(warna, (0, 0, W_, H_))
        lapis.alpha_composite(gembung(m, c, tebal=tebal, kilap=kilap, rim=rim, bulu=0.02, seed=seed))

    if w.get("rambut") == "panjang":       # rambut panjang di belakang kepala
        bentuk(lambda d: d.rounded_rectangle([cx - r * 1.04, cy - r * 0.6, cx + r * 1.04, cy + r * 0.95],
                                             radius=int(r * 0.5), fill=255), rambut_c, seed=13)
    if w.get("rambut") == "sanggul":
        bentuk(lambda d: _elips(d, cx + r * 0.0, cy - r * 1.05, r * 0.38, r * 0.3, 255), rambut_c, seed=15)
    if w.get("topi") == "kerudung":        # kerudung membungkus kepala
        bentuk(lambda d: (_elips(d, cx, cy - r * 0.05, r * 1.16, r * 1.14, 255),
                          d.polygon([(cx - r * 1.1, cy + r * 0.3), (cx + r * 1.1, cy + r * 0.3),
                                     (cx + r * 0.75, cy + r * 1.3), (cx - r * 0.75, cy + r * 1.3)], fill=255)),
               _c(w.get("warna_topi", "#8FBF7A")), tebal=0.3, seed=17)
    # kepala
    bentuk(lambda d: _elips(d, cx, cy, r * 1.03, r, 255), _c(w["kulit"]), tebal=0.4, kilap=0.12, seed=19, rim=0.45)
    # telinga kecil
    if w.get("topi") != "kerudung":
        for s in (-1, 1):
            bentuk(lambda d, s=s: _elips(d, cx + s * r * 1.0, cy + r * 0.05, r * 0.13, r * 0.18, 255),
                   _c(w["kulit"], 0.95), tebal=0.5, seed=21)
    if w.get("topi") == "kerudung":        # bingkai wajah kerudung di depan dahi
        bentuk(lambda d: d.chord([cx - r * 1.12, cy - r * 1.15, cx + r * 1.12, cy + r * 0.2], 180, 360, fill=255),
               _c(w.get("warna_topi", "#8FBF7A")), tebal=0.28, seed=23)
    # rambut depan
    if w.get("rambut") in ("pendek", "sanggul", "panjang") and w.get("topi") not in ("caping", "kerudung"):
        def poni(d):
            d.chord([cx - r * 1.04, cy - r * 1.04, cx + r * 1.04, cy + r * 0.32], 180, 360, fill=255)
        bentuk(poni, rambut_c, tebal=0.25, kilap=0.25, seed=25)
    # topi
    if w.get("topi") == "caping":
        def caping(d):
            d.polygon([(cx - r * 1.75, cy - r * 0.5), (cx + r * 1.75, cy - r * 0.5), (cx, cy - r * 1.55)], fill=255)
            _elips(d, cx, cy - r * 0.5, r * 1.75, r * 0.2, 255)
        bentuk(caping, (222, 184, 92), tebal=0.22, kilap=0.1, seed=27)
        # anyaman bambu tipis
        garis = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
        dg = ImageDraw.Draw(garis)
        for i in range(1, 6):
            t = i / 6
            dg.line([(cx - r * 1.75 * t, cy - r * 1.55 + r * 1.05 * t), (cx + r * 1.75 * t, cy - r * 1.55 + r * 1.05 * t)],
                    fill=(150, 112, 50, 110), width=max(1, int(0.004 * u)))
        lapis.alpha_composite(garis)
    elif w.get("topi") == "peci":
        bentuk(lambda d: d.rounded_rectangle([cx - r * 0.66, cy - r * 1.24, cx + r * 0.66, cy - r * 0.74],
                                             radius=int(r * 0.1), fill=255), (30, 28, 34), tebal=0.25, kilap=0.3, seed=29)
    elif w.get("topi") == "blangkon":
        bentuk(lambda d: d.chord([cx - r * 1.05, cy - r * 1.1, cx + r * 1.05, cy + r * 0.2], 180, 360, fill=255),
               (92, 60, 32), tebal=0.3, seed=31)
    return _kecil(lapis, (W_ // SS, H_ // SS))


@lru_cache(maxsize=1024)
def _wajah(nama, H, ekspresi, buka, kedip, lirik):
    """Wajah digambar (gaya 2D di atas kepala 3D): mata, alis, mulut, kumis, kacamata, air mata."""
    w = _w(nama)
    W_, H_ = int(0.9 * H * SS), int(0.85 * H * SS)
    u = H * SS
    cx, cy = W_ / 2, H_ * 0.6
    r = 0.27 * u
    img = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    hitam = (26, 22, 22, 255)
    jarak = r * 0.36
    mata_y = cy - r * 0.02
    gx = lirik * r * 0.06
    ex_r, ey_r = r * 0.085, r * 0.11
    if ekspresi == "kaget":
        ex_r, ey_r = r * 0.13, r * 0.15
    lebar = max(2, int(0.011 * u))
    for s in (-1, 1):
        ex = cx + s * jarak
        if ekspresi == "pusing":
            for k in range(3):
                rr = ex_r * (1.3 - k * 0.4)
                d.arc([ex - rr, mata_y - rr, ex + rr, mata_y + rr], 30 * k, 30 * k + 300, fill=hitam, width=lebar)
        elif kedip >= 2 or (ekspresi == "senang" and buka == 0):
            d.arc([ex - ex_r * 1.2, mata_y - ey_r * 0.7, ex + ex_r * 1.2, mata_y + ey_r * 0.9], 200, 340,
                  fill=hitam, width=lebar)
        elif ekspresi in ("kaget", "takut"):
            _elips(d, ex, mata_y, ex_r, ey_r, (255, 255, 255, 255))
            d.ellipse([ex - ex_r, mata_y - ey_r, ex + ex_r, mata_y + ey_r], outline=hitam, width=max(1, lebar // 2))
            _elips(d, ex + gx, mata_y, ex_r * 0.38, ey_r * 0.38, hitam)
        else:
            py = 0.45 if kedip == 1 else 1.0
            _elips(d, ex + gx, mata_y, ex_r * 0.8, ey_r * py, hitam)
            _elips(d, ex + gx - ex_r * 0.25, mata_y - ey_r * 0.35 * py, ex_r * 0.26, ey_r * 0.22 * py,
                   (255, 255, 255, 235))
        # alis
        naik, miring = {"senang": (0.04, -0.1), "kaget": (0.14, 0), "takut": (0.1, 0.35), "sedih": (0.05, 0.45),
                        "marah": (-0.02, -0.5), "pusing": (0.05, 0.2)}.get(ekspresi, (0, 0))
        ay = mata_y - ey_r - r * (0.16 + naik)
        tebal = int((0.022 if w.get("alis") == "tebal" else 0.013) * u)
        dalam = (ex - s * ex_r * 0.9, ay - miring * r * 0.12)       # sedih: ujung dalam naik; marah: turun
        luar = (ex + s * ex_r * 1.3, ay + miring * r * 0.12 + r * 0.02)
        if ekspresi in ("normal", "senang", "kaget"):     # alis melengkung santai
            tengah = ((dalam[0] + luar[0]) / 2, min(dalam[1], luar[1]) - r * 0.035)
            d.line([dalam, tengah, luar], fill=hitam, width=tebal, joint="curve")
        else:                                             # marah/sedih/takut: alis lurus miring
            d.line([dalam, luar], fill=hitam, width=tebal)
        for p in (dalam, luar):
            _elips(d, p[0], p[1], tebal / 2, tebal / 2, hitam)
        if w.get("alis") == "tebal" and ekspresi in ("normal", "senang"):   # ujung alis melingkar khas
            d.arc([luar[0] - r * 0.05, luar[1] - r * 0.02, luar[0] + r * 0.05, luar[1] + r * 0.08],
                  200 if s > 0 else 250, 330 if s > 0 else 20, fill=hitam, width=max(1, tebal // 2))
    # air mata saat sedih (seperti kartun)
    if ekspresi == "sedih":
        for s in (-1, 1):
            ex = cx + s * jarak
            d.rounded_rectangle([ex - r * 0.04, mata_y + ey_r * 0.6, ex + r * 0.04, mata_y + r * 0.5],
                                radius=int(r * 0.04), fill=(110, 180, 240, 210))
    if ekspresi == "takut":     # tetes keringat
        _elips(d, cx + r * 0.75, cy - r * 0.45, r * 0.05, r * 0.08, (150, 210, 250, 230))
    # mulut
    my = cy + r * 0.42
    mlebar = r * 0.2
    if buka > 0 or ekspresi == "kaget":
        tinggi = r * ([0.06, 0.1, 0.15, 0.2][max(1, buka)] if buka else 0.14)
        lb = mlebar * (0.75 if ekspresi == "kaget" else 1.0)
        _elips(d, cx, my + tinggi * 0.3, lb, tinggi, (110, 34, 40, 255))
        _elips(d, cx, my + tinggi * 0.75, lb * 0.55, tinggi * 0.35, (232, 120, 130, 255))
    else:
        if ekspresi in ("sedih", "takut", "marah"):
            d.arc([cx - mlebar, my, cx + mlebar, my + r * 0.22], 200, 340, fill=hitam, width=lebar)
        elif ekspresi == "senang":
            d.chord([cx - mlebar, my - r * 0.1, cx + mlebar, my + r * 0.16], 0, 180, fill=(110, 34, 40, 255))
        else:
            d.arc([cx - mlebar * 0.8, my - r * 0.12, cx + mlebar * 0.8, my + r * 0.06], 20, 160, fill=hitam, width=lebar)
    # kumis (di atas mulut): 2 lengkung tebal yang ujungnya naik
    if w.get("kumis"):
        tk = int((0.05 if w["kumis"] == "tebal" else 0.03) * r * 2.2)
        warna_k = (44, 34, 30, 255)
        for s in (-1, 1):
            x0, x1 = (cx - r * 0.36, cx + r * 0.02) if s < 0 else (cx - r * 0.02, cx + r * 0.36)
            d.arc([x0, my - r * 0.36, x1, my - r * 0.04], 0, 180, fill=warna_k, width=tk)
    if w.get("kacamata"):
        for s in (-1, 1):
            ex = cx + s * jarak
            d.ellipse([ex - r * 0.17, mata_y - r * 0.15, ex + r * 0.17, mata_y + r * 0.15], outline=(30, 30, 30, 255),
                      width=max(2, int(0.008 * u)))
        d.line([(cx - jarak + r * 0.17, mata_y), (cx + jarak - r * 0.17, mata_y)], fill=(30, 30, 30, 255),
               width=max(2, int(0.008 * u)))
    # pipi merona tipis
    pipi = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    dp = ImageDraw.Draw(pipi)
    for s in (-1, 1):
        _elips(dp, cx + s * r * 0.62, cy + r * 0.28, r * 0.14, r * 0.08, (230, 120, 110, 70))
    img.alpha_composite(pipi.filter(ImageFilter.GaussianBlur(r * 0.05)))
    return _kecil(img, (W_ // SS, H_ // SS))


@lru_cache(maxsize=192)
def _kepala(nama, H, ekspresi, buka, kedip, lirik, deg):
    k = _kepala_dasar(nama, H).copy()
    k.alpha_composite(_wajah(nama, H, ekspresi, buka, kedip, lirik))
    px, py = k.width / 2, k.height * 0.6 + 0.24 * H         # titik leher
    k2, qx, qy = _putar(k, -deg, px, py)
    bb = k2.getbbox() or (0, 0, k2.width, k2.height)
    return k2.crop(bb), qx - bb[0], qy - bb[1]


@lru_cache(maxsize=32)
def _bayang_leher(w, h):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([w * 0.15, h * 0.2, w * 0.85, h * 0.8], fill=(40, 20, 20, 90))
    return im.filter(ImageFilter.GaussianBlur(h * 0.25))


def tokoh(nama, ekspresi="normal", buka=0, kedip=0, tinggi=400, pose=None, lirik=0):
    w = cari(nama)
    if not w:
        raise KeyError(nama)
    nama = w["nama"]
    H = int(tinggi)
    pose = dict(pose or {})
    if ekspresi not in EKSPRESI:
        ekspresi = "normal"
    buka = max(0, min(3, int(round(float(buka)))))
    kedip = int(kedip)
    lirik_q = int(round(max(-1, min(1, float(lirik or 0))) * 2)) / 2
    W_, H_ = int(1.6 * H), int(1.7 * H)
    kan = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    fx, fy = W_ / 2, H_ * 0.95

    def tempel(img, x, y):
        kan.alpha_composite(img, (int(round(x)), int(round(y))))

    lk, lr = float(pose.get("lk", 7)), float(pose.get("lr", 7))
    q = lambda a: int(round(a / 10.0)) * 10
    bahu_y = fy - 0.43 * H
    bahu_x = 0.155 * H

    def lengan(sisi, sudut):
        a = q(sudut if sisi > 0 else -sudut)
        img, qx, qy = _lengan(nama, H, a)
        tempel(img, fx + sisi * bahu_x - qx, bahu_y - qy)

    bd = _badan(nama, H)
    tempel(bd, fx - bd.width / 2, fy - bd.height)
    for sisi, sudut in ((-1, lk), (1, lr)):
        if sudut <= 110:
            lengan(sisi, sudut)
    bl = _bayang_leher(int(0.36 * H), int(0.1 * H))
    tempel(bl, fx - bl.width / 2, fy - 0.47 * H - bl.height / 2)
    deg = int(round(float(pose.get("kepala", 0)) / 2.0)) * 2
    k, qx, qy = _kepala(nama, H, ekspresi, buka, kedip, lirik_q, deg)
    angguk = float(pose.get("angguk", 0)) * 0.004 * H
    tempel(k, fx - qx, fy - 0.44 * H - qy + angguk)
    for sisi, sudut in ((-1, lk), (1, lr)):      # lengan terangkat (melambai) di depan samping kepala
        if sudut > 110:
            lengan(sisi, sudut)
    bbox = kan.getbbox() or (0, 0, W_, H_)
    return kan.crop(bbox), fx - bbox[0], fy - bbox[1]
