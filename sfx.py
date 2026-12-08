"""Efek suara sederhana dibuat dengan kode (tanpa file): whoosh, gedebuk, kaget, petir, hujan, pintu."""
import wave

import numpy as np

SR = 44100
_rng = np.random.default_rng(7)


def _haluskan(x, n):
    """Low-pass sederhana (rata-rata bergerak)."""
    k = np.ones(n) / n
    return np.convolve(x, k, mode="same")


def _env(n, serang=0.01, lepas=0.3):
    t = np.arange(n) / SR
    a = np.clip(t / max(serang, 1e-4), 0, 1)
    return a * np.exp(-t / max(lepas, 1e-4))


def whoosh(lama=0.55):
    n = int(SR * lama)
    noise = _rng.standard_normal(n)
    t = np.linspace(0, 1, n)
    halus = _haluskan(noise, 18) * 0.6 + _haluskan(noise, 5) * 0.4 * t
    env = np.sin(np.pi * t) ** 2
    return halus * env * 0.55


def gedebuk():
    n = int(SR * 0.45)
    t = np.arange(n) / SR
    frek = 85 * np.exp(-t * 6) + 40
    bunyi = np.sin(2 * np.pi * np.cumsum(frek) / SR) * _env(n, 0.002, 0.12)
    tabrak = _haluskan(_rng.standard_normal(n), 30) * _env(n, 0.001, 0.04) * 2.5
    return (bunyi + tabrak) * 0.8


def kaget_horor():
    n = int(SR * 1.4)
    t = np.arange(n) / SR
    tinggi = sum(np.sin(2 * np.pi * f * t) for f in (1244, 1318, 1396)) / 3
    bum = np.sin(2 * np.pi * (55 * np.exp(-t * 2) + 30) * t)
    return (tinggi * 0.35 * _env(n, 0.005, 0.5) + bum * 0.7 * _env(n, 0.003, 0.6)) * 0.6


def boing():
    n = int(SR * 0.5)
    t = np.arange(n) / SR
    frek = 220 + 480 * (1 - np.exp(-t * 8)) + 30 * np.sin(2 * np.pi * 18 * t)
    return np.sin(2 * np.pi * np.cumsum(frek) / SR) * _env(n, 0.005, 0.2) * 0.4


def petir():
    n = int(SR * 2.2)
    noise = _rng.standard_normal(n)
    gemuruh = _haluskan(np.cumsum(noise) * 0.02, 60)
    gemuruh -= _haluskan(gemuruh, 2000)
    retak = _haluskan(noise, 3) * _env(n, 0.001, 0.08)
    sinyal = gemuruh * _env(n, 0.02, 0.9) + retak * 0.6
    return sinyal / (np.abs(sinyal).max() + 1e-6) * 0.6


def pintu():
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    ketuk = np.sin(2 * np.pi * 140 * t) * _env(n, 0.001, 0.06)
    kayu = _haluskan(_rng.standard_normal(n), 12) * _env(n, 0.001, 0.03)
    return (ketuk + kayu) * 0.6


def hujan(lama):
    """Suara hujan yang lembut & natural (bukan desis 'kresek' seperti kaset rusak):
    derau dibuat gelap (frekuensi tinggi dipotong), dengung bawah dibuang, volume pelan di bawah suara
    narator, ada rintik halus acak, lalu muncul & hilang perlahan."""
    n = int(SR * lama)
    if n <= 0:
        return np.zeros(0)
    noise = _rng.standard_normal(n)
    gelap = _haluskan(_haluskan(noise, 9), 5)          # potong desis tinggi (penyebab bunyi kresek)
    gelap -= _haluskan(gelap, 600)                      # buang dengung bawah
    gelap /= (np.sqrt(np.mean(gelap ** 2)) + 1e-9)
    t = np.arange(n) / SR
    gelap *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.13 * t + 1.3)   # deras-pelan alami
    rintik = np.zeros(n)
    jml = int(lama * 14)
    pos = _rng.integers(0, max(1, n - 400), max(0, jml))
    tik = np.sin(2 * np.pi * 2600 * np.arange(300) / SR) * np.exp(-np.arange(300) / SR * 260)
    for p in pos:
        rintik[p:p + 300] += tik * _rng.uniform(0.2, 1.0)
    sinyal = gelap * 0.022 + rintik * 0.010
    pudar = min(n // 2, int(SR * 0.8))
    if pudar > 0:
        sinyal[:pudar] *= np.linspace(0, 1, pudar)
        sinyal[-pudar:] *= np.linspace(1, 0, pudar)
    return sinyal


BUNYI = {"whoosh": whoosh, "gedebuk": gedebuk, "kaget": kaget_horor, "boing": boing,
         "petir": petir, "pintu": pintu}


def campur(path_wav, kejadian):
    """kejadian: [(detik, nama)] atau [(detik, 'hujan', lama)] -> dicampur ke file wav stereo 16-bit."""
    with wave.open(str(path_wav), "rb") as w:
        param = w.getparams()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    ch = param.nchannels
    audio = data.reshape(-1, ch)
    sr = param.framerate
    for item in kejadian:
        mulai = int(max(0.0, item[0]) * sr)
        if mulai >= len(audio):
            continue
        if item[1] == "hujan":
            s = hujan(item[2])
        else:
            s = BUNYI[item[1]]()
        if sr != SR:
            s = np.interp(np.linspace(0, len(s), int(len(s) * sr / SR)), np.arange(len(s)), s)
        s = s[: len(audio) - mulai]
        audio[mulai:mulai + len(s)] += s[:, None]
    puncak = np.abs(audio).max()
    if puncak > 0.98:
        audio *= 0.98 / puncak
    with wave.open(str(path_wav), "wb") as w:
        w.setparams(param)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
