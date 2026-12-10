"""Musik latar orisinal yang dibuat dengan kode (bebas hak cipta):
- horor  : dengung gelap + angin + denting piano minor yang jarang
- lucu   : marimba ceria + bass + ketukan ringan
- legenda: nuansa gamelan (bonang/saron bernada pelog) + gong
- kisah  : (Kisah 3D) piano/string/petikan yang berganti mengikuti perasaan cerita (sedih/hangat/ceria/tegang)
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


# ================================================================ KISAH 3D: musik mengikuti perasaan cerita
# Setiap adegan punya "suasana" (sedih/lega/tegang/lucu/...). Musik dibuat per bagian perasaan dan
# disambung dengan crossfade halus. Supaya tidak kaku: tempo & kekuatan tiap nada sedikit acak (seperti
# dimainkan orang), akor berganti mengikuti progresi, melodi berfrasa (naik-turun lalu istirahat), dan ada gema ruang.
SUASANA_MUSIK = {"sedih": "sedih", "lega": "hangat", "lucu": "ceria", "heboh": "ceria",
                 "tegang": "tegang", "seram": "tegang"}

_F = lambda m: 440.0 * 2 ** ((m - 69) / 12)          # nomor nada MIDI -> Hz

# (bpm, progresi akor [nada MIDI], skala melodi [MIDI], peluang melodi, gaya iringan)
_GAYA_KISAH = {
    "sedih":  (64, [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]],          # Am F C G
               [69, 71, 72, 74, 76, 79, 81], 0.55, "piano"),
    "hangat": (76, [[48, 52, 55], [55, 59, 62], [57, 60, 64], [53, 57, 60]],          # C G Am F
               [72, 74, 76, 79, 81, 84], 0.6, "piano"),
    "ceria":  (108, [[53, 57, 60], [58, 62, 65], [48, 52, 55], [53, 57, 60]],         # F Bb C F
               [72, 74, 77, 79, 81, 84], 0.75, "petik"),
    "tegang": (88, [[50, 53, 57], [50, 53, 57], [46, 50, 53], [49, 52, 57]],          # Dm Dm Bb A
               [62, 64, 65, 69, 70], 0.25, "denyut"),
}
_PIANO = ((1, 1.0), (2, 0.45), (3, 0.18), (4, 0.08), (5, 0.04))
_PETIK = ((1, 1.0), (2, 0.3), (3, 0.22), (5, 0.06))


def _pad(frek, lama, keras):
    """Lapisan 'string' lembut: beberapa sinus sedikit sumbang + naik-turun pelan (tanpa derau)."""
    n = int(SR * lama)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f in frek:
        for d in (-0.12, 0.0, 0.13):
            s += np.sin(2 * np.pi * f * (1 + d / 100) * t + d * 7) * (1 + 0.25 * np.sin(2 * np.pi * 0.21 * t + f))
            s += 0.25 * np.sin(2 * np.pi * 2 * f * (1 + d / 100) * t)
    serang = min(1.2, lama / 3)
    env = np.clip(t / serang, 0, 1) * np.clip((lama - t) / serang, 0, 1)
    return s * env ** 1.5 * keras / (len(frek) * 3)


def _gema(x):
    """Gema ruang halus: respons impuls derau yang meluruh & sudah diredam frekuensi tingginya."""
    rng = np.random.default_rng(7)
    m = int(SR * 2.2)
    ir = rng.standard_normal(m) * np.exp(-np.arange(m) / (SR * 0.55))
    ir = _haluskan(_haluskan(ir, 9), 5)                  # redam frekuensi tinggi -> hangat, tanpa desis
    ir[: int(SR * 0.02)] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    n = len(x) + m
    L = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[: len(x)]
    return x * 0.8 + y * 0.35


def _trek_kisah(jenis, lama, rng):
    bpm, akor, skala, p_mel, iring = _GAYA_KISAH[jenis]
    ketuk = 60 / bpm
    birama = ketuk * 4
    buf = np.zeros(int(SR * (lama + 3)))
    manusia = lambda: rng.normal(0, 0.012)            # sedikit meleset seperti pemain sungguhan
    kuat = lambda a: a * rng.uniform(0.75, 1.1)
    b, waktu = 0, 0.0
    mel_i = rng.integers(0, len(skala))
    while waktu < lama:
        ak = akor[b % len(akor)]
        # lapisan pad sepanjang satu birama (bersambung, jadi terasa mengalir)
        if jenis != "ceria" or b % 2 == 0:
            _tambah(buf, _pad([_F(m) for m in ak], birama * (1 if jenis != "ceria" else 2) + 0.6,
                              0.05 if jenis == "ceria" else 0.075), waktu)
        # bass
        _tambah(buf, _nada(_F(ak[0] - 12), birama * 0.9, birama * 0.5, ((1, 1), (2, 0.3)),
                           kuat(0.11 if jenis != "tegang" else 0.13)), waktu + manusia() + 0.05)
        # iringan
        if iring == "piano":           # arpeggio pecah, pola sedikit berubah tiap birama
            pola = [0, 1, 2, 1] if rng.random() < 0.6 else [0, 2, 1, 2]
            for k in range(4 if jenis == "sedih" else 8):
                langkah = ketuk if jenis == "sedih" else ketuk / 2
                if rng.random() < 0.1:
                    continue
                m = ak[pola[k % 4]] + 12
                _tambah(buf, _nada(_F(m), 2.4, 1.1, _PIANO, kuat(0.05)), waktu + k * langkah + manusia() + 0.05)
        elif iring == "petik":         # petikan riang + 'tok' kayu lembut di ketukan 2 & 4
            for k in range(8):
                if rng.random() < 0.15:
                    continue
                m = ak[[0, 2, 1, 2][k % 4]] + 12 + (12 if k in (3, 7) and rng.random() < 0.4 else 0)
                _tambah(buf, _nada(_F(m), 0.6, 0.22, _PETIK, kuat(0.06)), waktu + k * ketuk / 2 + manusia() + 0.05)
            for k in (1, 3):
                mm = int(SR * 0.05)
                tt = np.arange(mm) / SR
                tok = np.sin(2 * np.pi * 1400 * tt) * np.exp(-tt * 120) * np.clip(tt / 0.003, 0, 1)
                _tambah(buf, tok * kuat(0.025), waktu + k * ketuk + 0.05)
        else:                          # tegang: denyut rendah berulang yang makin rapat
            rapat = 8 if b % 4 < 3 else 12
            for k in range(rapat):
                _tambah(buf, _nada(_F(ak[0] - 12 + (0 if k % 4 else 12)), 0.4, 0.16, ((1, 1), (2, 0.5), (3, 0.2)),
                                   kuat(0.055 + 0.02 * (k / rapat))), waktu + k * birama / rapat + 0.05)
        # melodi: frasa 2 birama lalu kadang istirahat, bergerak selangkah-selangkah (enak didengar)
        if rng.random() < p_mel and b % 4 != 3:
            jml = {"sedih": 3, "hangat": 4, "ceria": 6, "tegang": 2}[jenis]
            for k in range(jml):
                if k == 0:
                    pilihan = [i for i, m in enumerate(skala) if (m - ak[0]) % 12 in [(x - ak[0]) % 12 for x in ak]]
                    mel_i = rng.choice(pilihan) if pilihan else mel_i
                else:
                    mel_i = int(np.clip(mel_i + rng.choice([-2, -1, -1, 1, 1, 2]), 0, len(skala) - 1))
                lama_n = birama / jml
                inst = _PIANO if jenis != "ceria" else _PETIK
                _tambah(buf, _nada(_F(skala[mel_i]), lama_n * 1.6 + 0.4, lama_n * 0.9, inst,
                                   kuat(0.07 if jenis != "tegang" else 0.045)),
                        waktu + k * lama_n + manusia() + 0.05)
        waktu += birama * rng.uniform(0.985, 1.015)     # tempo bernapas sedikit
        b += 1
    return buf[: int(SR * lama)]


def _rapikan_bagian(bagian, lama):
    """Gabung adegan berurutan yang suasananya sama; bagian < 7 detik ikut bagian sebelumnya
    (supaya musik tidak loncat-loncat tiap kalimat)."""
    hasil = []
    for mulai, dur, s in bagian:
        jenis = SUASANA_MUSIK.get((s or "").strip().lower(), "hangat")
        if hasil and hasil[-1][2] == jenis:
            hasil[-1][1] += dur
        else:
            hasil.append([mulai, dur, jenis])
    i = 0
    while len(hasil) > 1 and i < len(hasil):
        if hasil[i][1] < 7:
            j = i - 1 if i > 0 else i + 1
            a, c = (hasil[j], hasil[i]) if j < i else (hasil[i], hasil[j])
            hasil[j][1] += hasil[i][1]
            hasil[j][0] = min(a[0], c[0])
            hasil.pop(i)
            # gabung lagi kalau sekarang tetangganya sama
            k = 0
            while k < len(hasil) - 1:
                if hasil[k][2] == hasil[k + 1][2]:
                    hasil[k][1] += hasil[k + 1][1]
                    hasil.pop(k + 1)
                else:
                    k += 1
            i = 0
            continue
        i += 1
    if hasil:
        hasil[0][0] = 0.0
        hasil[-1][1] = max(hasil[-1][1], lama - hasil[-1][0])
    return hasil or [[0.0, lama, "hangat"]]


# kata-kata yang menandakan cerita bernuansa tradisi Jawa -> boleh ada gamelan
KATA_GAMELAN = ("gamelan", "wayang", "keraton", "kraton", "adat", "ritual", "sesaji", "slametan", "selametan",
                "kenduri", "legenda", "leluhur", "pusaka", "keris", "tirakat", "zaman dulu", "jaman dulu", "sinden",
                "dalang", "tembang", "nyadran", "sedekah bumi", "bersih desa", "upacara", "jathilan", "kuda lumping",
                "reog", "tari jawa", "pendopo", "pendapa", "mitos", "kutukan", "pesugihan")


def perlu_gamelan(teks):
    t = (teks or "").lower()
    return any(k in t for k in KATA_GAMELAN)


def _gamelan_lembut(lama, rng):
    """Gamelan pelan & lembut (hanya untuk kisah bertema tradisi), menggantikan bagian 'hangat'."""
    return legenda(lama, rng) * 0.85


def kisah_emosi(lama, rng, bagian, gamelan=False):
    n = int(SR * lama)
    buf = np.zeros(n)
    silang = 2.5                                         # detik crossfade antar perasaan
    for mulai, dur, jenis in _rapikan_bagian(bagian, lama):
        a = max(0.0, mulai - silang / 2)
        z = min(lama, mulai + dur + silang / 2)
        trek = _gamelan_lembut(z - a, rng) if (gamelan and jenis == "hangat") else _trek_kisah(jenis, z - a, rng)
        env = np.ones(len(trek))
        f = int(SR * silang)
        if a > 0:
            env[:f] = np.sin(np.linspace(0, np.pi / 2, min(f, len(env)))) ** 2
        if z < lama:
            env[-f:] *= np.cos(np.linspace(0, np.pi / 2, min(f, len(env)))) ** 2
        _tambah(buf, trek * env, a)
    return _gema(buf)


def buat(path, lama, tema, seed=0, bagian=None, gamelan=False):
    rng = np.random.default_rng(seed)
    if tema in ("kisah", "kisah-kartun") and bagian:     # Kisah 3D & Kisah Kartun: musik ikut perasaan cerita
        mono = kisah_emosi(lama + 1, rng, bagian, gamelan)
    else:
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
