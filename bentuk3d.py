"""Mesin bentuk 3D sederhana (tanpa kartu grafis): bentuk 2D "digembungkan" jadi 3D lalu disinari
seperti studio 3D (key light, rim light, ambient occlusion, kilap). Dipakai tokoh bergaya 3D."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2
CAHAYA = np.array([-0.45, -0.62, 0.64], np.float32)
CAHAYA /= np.linalg.norm(CAHAYA)
SETENGAH = CAHAYA + np.array([0, 0, 1], np.float32)
SETENGAH /= np.linalg.norm(SETENGAH)
RIM = np.array([1.0, 0.95, 1.08], np.float32)


def _rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0


def _derau(w, h, seed):
    """Tekstur bulu halus (deterministik)."""
    rng = np.random.default_rng(seed)
    n = rng.random((max(2, h // 3), max(2, w // 3)), dtype=np.float32)
    im = Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255.0


def _konv1d(a, k, sumbu):
    pad = len(k) // 2
    lebar = [(0, 0), (0, 0)]
    lebar[sumbu] = (pad, pad)
    ap = np.pad(a, lebar, mode="constant")
    out = np.zeros_like(a)
    n = a.shape[sumbu]
    for i, w in enumerate(k):
        out += w * (ap[i:i + n, :] if sumbu == 0 else ap[:, i:i + n])
    return out


def _blur_float(m, R):
    """Gaussian blur presisi float (tanpa 'cincin' seperti blur 8-bit) - cukup numpy."""
    h, w = m.shape
    q = max(1, int(R / 5))
    kecil = np.asarray(Image.fromarray(m.astype(np.float32), "F").resize((max(2, w // q), max(2, h // q)),
                                                                        Image.BOX), np.float32)
    sig = R / q
    r = max(1, int(sig * 3))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-x * x / (2 * sig * sig))
    k /= k.sum()
    kecil = _konv1d(_konv1d(kecil, k, 0), k, 1)
    return np.asarray(Image.fromarray(kecil, "F").resize((w, h), Image.BICUBIC), np.float32)


def gembung(mask, warna, tebal=0.32, kilap=0.16, tajam_kilap=26, rim=0.42, ao=0.30, bulu=0.05, seed=1,
            terang=1.0):
    """mask: L (ukuran SS), warna: RGB (ukuran SS). Hasil RGBA ukuran SS yang sudah disinari 3D.
    Pencahayaan (yang berubah halus) dihitung di resolusi setengah lalu diperhalus ke ukuran penuh -> cepat;
    tepi (alpha) & warna tetap resolusi penuh -> tajam."""
    w, h = mask.size
    bb = mask.getbbox()
    if not bb:
        return Image.new("RGBA", mask.size, (0, 0, 0, 0))
    # kerjakan hanya di kotak obyek (+ jarak) -> jauh lebih cepat untuk bagian kecil di kanvas besar
    lebar_obj, tinggi_obj = bb[2] - bb[0], bb[3] - bb[1]
    R = float(max(2.0, tebal * min(lebar_obj, tinggi_obj)))
    pad = int(R * 0.5) + 4
    x0, y0 = max(0, bb[0] - pad), max(0, bb[1] - pad)
    x1, y1 = min(w, bb[2] + pad), min(h, bb[3] + pad)
    mk = mask.crop((x0, y0, x1, y1))
    wk, hk = mk.size
    f = 2 if min(wk, hk) > 40 else 1
    wl, hl = max(2, wk // f), max(2, hk // f)
    ml = np.asarray(mk.resize((wl, hl), Image.BOX), np.float32) / 255.0
    b = _blur_float(ml, R / f)
    kubah = np.sqrt(np.clip((b - 0.18) / 0.82, 0, 1))          # profil membulat
    gy, gx = np.gradient(kubah)
    k = R / f * 1.15
    nx, ny, nz = -gx * k, -gy * k, np.ones_like(gx)
    pj = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / pj, ny / pj, nz / pj
    dif = np.clip(nx * CAHAYA[0] + ny * CAHAYA[1] + nz * CAHAYA[2], 0, 1)
    spek = np.clip(nx * SETENGAH[0] + ny * SETENGAH[1] + nz * SETENGAH[2], 0, 1) ** tajam_kilap * kilap
    tepi = (1 - nz) ** 2.2
    rimv = tepi * rim * np.clip(0.35 + 0.65 * nx, 0, 1)
    v = np.clip((np.arange(hl, dtype=np.float32)[:, None] * f + y0 - bb[1]) / max(1, tinggi_obj), 0, 1)
    oklusi = 1 - ao * (v ** 2.2) - 0.10 * tepi
    terang_ = (0.50 + 0.62 * dif) * oklusi * terang
    pantul = 0.10 * np.clip(-ny, 0, 1)

    def besar(a):
        return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((wk, hk), Image.BICUBIC), np.float32)
    terang_, spek, rimv, pantul = besar(terang_), besar(spek), besar(rimv), besar(pantul)
    if bulu:
        terang_ = terang_ * (1 + bulu * (_derau(wk, hk, seed) - 0.5))
    c = np.asarray(warna.crop((x0, y0, x1, y1)), np.float32) / 255.0
    out = c * (terang_ + pantul)[..., None] + spek[..., None] + rimv[..., None] * RIM
    out = np.clip(out, 0, 1)
    m = np.asarray(mk, np.float32)
    rgba = np.dstack([out * 255, m]).astype(np.uint8)
    hasil = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    hasil.paste(Image.fromarray(rgba, "RGBA"), (x0, y0))
    return hasil


def _kecil(img, ukuran):
    """Perkecil RGBA tanpa tepi gelap (premultiplied)."""
    return img.convert("RGBa").resize(ukuran, Image.LANCZOS).convert("RGBA")


def _elips(d, cx, cy, rx, ry, fill):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill)


# ================================================================ BAGIAN TUBUH (di-cache)
def _kanvas(w, h):
    return Image.new("L", (w, h), 0), Image.new("RGB", (w, h), (0, 0, 0))



def _putar(img, sudut, px, py):
    """Putar gambar di titik (px, py). Hasil: gambar baru + posisi titik itu di gambar baru."""
    if abs(sudut) < 0.3:
        return img, px, py
    w, h = img.size
    r = math.hypot(max(px, w - px), max(py, h - py))
    pad = int(r * 2 + 4)
    kan = Image.new("RGBA", (pad, pad), (0, 0, 0, 0))
    ox, oy = int(pad / 2 - px), int(pad / 2 - py)
    kan.alpha_composite(img, (ox, oy))
    return kan.rotate(sudut, resample=Image.BICUBIC, center=(pad / 2, pad / 2)), pad / 2, pad / 2


