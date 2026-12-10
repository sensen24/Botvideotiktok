"""Musik latar orisinal yang dibuat dengan kode (bebas hak cipta):
- horor  : dengung gelap + angin + denting piano minor yang jarang
- lucu   : marimba ceria + bass + ketukan ringan
- legenda: nuansa gamelan (bonang/saron bernada pelog) + gong
Hasil: file wav stereo 44.1 kHz."""
import wave

import numpy as np

SR = 44100


def _env(n, serang=0.005, lepas=0.4):
    t = np.arange(n) / SR
    return np.clip(t / serang, 0, 1) * np.exp(-t / lepas)


def _nada(f, lama, lepas=0.4, harmonik=((1, 1.0),), keras=0.3):
    n = int(SR * lama)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * h * t) for h, a in harmonik if f * h < 7000)   # tanpa nada terlalu tinggi
    env = _env(n, 0.008, lepas)
    ujung = min(n, int(SR * 0.06))                 # 60 ms terakhir memudar ke nol: tanpa bunyi 'klik'
    if ujung > 0:
        env[-ujung:] *= np.linspace(1, 0, ujung) ** 2
    return s * env * keras


def _tambah(buf, sinyal, mulai):
    i = int(mulai * SR)
    if i >= len(buf):
        return
    sinyal = sinyal[: len(buf) - i]
    buf[i:i + len(sinyal)] += sinyal


def _haluskan(x, n):
    return np.convolve(x, np.ones(n) / n, mode="same")


def horor(lama, rng):
    n = int(SR * lama)
    t = np.arange(n) / SR
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)
    dengung = (np.sin(2 * np.pi * 55 * t) + 0.7 * np.sin(2 * np.pi * 55.6 * t)
               + 0.35 * np.sin(2 * np.pi * 82.4 * t)) * 0.10 * lfo
    desir = rng.standard_normal(n)              # angin: hanya frekuensi rendah (tanpa desis 'kresek')
    X = np.fft.rfft(desir)
    X *= 1 / (1 + (np.fft.rfftfreq(n, 1 / SR) / 450) ** 8)
    desir = np.fft.irfft(X, n)
    desir /= np.sqrt(np.mean(desir ** 2)) + 1e-9
    angin = desir * 0.03 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t + 1))
    buf = dengung + angin
    skala = [220.0, 233.1, 261.6, 293.7, 311.1, 349.2, 392.0]  # A frigia (gelap)
    waktu = rng.uniform(2, 5)
    while waktu < lama - 2:
        f = rng.choice(skala) * rng.choice((1, 2))
        _tambah(buf, _nada(f, 3.5, 1.4, ((1, 1), (2, 0.35), (3, 0.12)), 0.10), waktu)
        if rng.random() < 0.3:  # nada disonan menyusul
            _tambah(buf, _nada(f * 1.059, 3, 1.2, ((1, 1), (2, 0.3)), 0.06), waktu + 0.4)
        waktu += rng.uniform(3, 7)
    return buf


def lucu(lama, rng):
    n = int(SR * lama)
    buf = np.zeros(n)
    bpm = 112
    ketuk = 60 / bpm
    akor = [[261.6, 329.6, 392.0], [293.7, 349.2, 440.0], [329.6, 392.0, 493.9], [293.7, 392.0, 493.9]]
    pola = [0, 2, 1, 2, 0, 1, 2, 1]
    marimba = ((1, 1.0), (4, 0.25), (10, 0.05))
    i, waktu = 0, 0.0
    while waktu < lama:
        a = akor[(i // 8) % len(akor)]
        if rng.random() > 0.12:
            _tambah(buf, _nada(a[pola[i % 8]] * 2, 0.5, 0.18, marimba, 0.10), waktu)
        if i % 4 == 0:  # bass
            _tambah(buf, _nada(a[0] / 2, 0.6, 0.25, ((1, 1), (2, 0.4)), 0.16), waktu)
        if i % 2 == 1:  # ketukan ringan
            # ketukan kayu lembut (nada murni, bukan derau -> tidak terdengar "kresek")
            m = int(SR * 0.05)
            tt = np.arange(m) / SR
            klik = np.sin(2 * np.pi * 1650 * tt) * np.exp(-tt * 140) * np.clip(tt / 0.003, 0, 1)
            _tambah(buf, klik * 0.035, waktu)
        waktu += ketuk / 2
        i += 1
    return buf


def legenda(lama, rng):
    n = int(SR * lama)
    buf = np.zeros(n)
    pelog = [293.7, 311.1, 349.2, 415.3, 440.0]   # nuansa pelog
    logam = ((1, 1.0), (2.76, 0.5), (5.4, 0.25), (8.9, 0.1))  # parsial tak harmonis = bunyi logam
    ketuk = 60 / 72
    i, waktu = 0, 0.0
    melodi = [0, 2, 1, 3, 2, 4, 3, 1]
    while waktu < lama:
        f = pelog[melodi[i % 8]]
        _tambah(buf, _nada(f * 2, 1.6, 0.6, logam, 0.06), waktu)            # saron
        if i % 2 == 0:
            _tambah(buf, _nada(f, 2.2, 0.9, logam, 0.05), waktu + ketuk / 2)  # bonang
        if i % 16 == 0:  # gong
            g = _nada(73.4, 6, 2.8, ((1, 1), (1.5, 0.3), (2.0, 0.2)), 0.22)
            g *= 1 + 0.25 * np.sin(2 * np.pi * 3.2 * np.arange(len(g)) / SR)  # dengung bergelombang
            _tambah(buf, g, waktu)
        waktu += ketuk
        i += 1
    return buf


def buat(path, lama, tema, seed=0):
    rng = np.random.default_rng(seed)
    gaya = {"lucu": lucu, "fakta": lucu, "legenda": legenda, "kisah": legenda}.get(tema, horor)
    mono = gaya(lama + 1, rng)
    # sedikit gema biar terasa luas
    tunda = int(SR * 0.23)
    gema = np.zeros_like(mono)
    gema[tunda:] = mono[:-tunda] * 0.35
    kiri = mono + gema
    kanan = mono + np.roll(gema, int(SR * 0.03))
    stereo = np.stack([kiri, kanan], axis=1)
    pudar = int(SR * 1.5)
    stereo[:pudar] *= np.linspace(0, 1, pudar)[:, None]
    stereo[-pudar:] *= np.linspace(1, 0, pudar)[:, None]
    stereo /= max(1e-6, np.abs(stereo).max()) / 0.8
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((stereo * 32767).astype(np.int16).tobytes())
    return path
