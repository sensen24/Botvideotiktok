"""10 karakter tetap: sifat (untuk naskah), suara, dan bentuk kartunnya (untuk animasi).
Warna pakai kode hex. Ubah sesukamu."""
import json
import random

import config

KULIT = "#E8995F"

KARAKTER = [
    {"nama": "Raka", "gemini": ("Puck", "remaja cowok heboh, ekspresif, suka lebay"), "sifat": "remaja 17 tahun, sok berani tapi ceroboh",
     "suara": ("id-ID-ArdiNeural", "+0Hz", "+0%"),
     "rupa": {"kulit": KULIT, "rambut": "jabrik", "warna_rambut": "#1B1B1F",
              "baju": "#E0A92B", "celana": "#2E4A7D", "sepatu": "#C0392B"}},
    {"nama": "Sari", "gemini": ("Leda", "remaja cewek ceria, cepat panik, suaranya naik kalau kaget"), "sifat": "remaja 16 tahun, pintar tapi gampang kaget",
     "suara": ("id-ID-GadisNeural", "+0Hz", "+0%"),
     "rupa": {"kulit": KULIT, "rambut": "panjang", "warna_rambut": "#1B1B1F", "bando": "#D63031",
              "baju": "#ECECEC", "celana": "#6C7A89", "sepatu": "#2D3436"}},
    {"nama": "Bang Jali", "gemini": ("Fenrir", "abang ojol logat Betawi, kocak, heboh, suka ngeles"), "sifat": "driver ojol 30-an, gendut, kocak, suka ngeles",
     "suara": ("id-ID-ArdiNeural", "-8Hz", "-3%"),
     "rupa": {"kulit": "#D98850", "rambut": "pendek", "warna_rambut": "#1B1B1F", "helm": "#27AE60",
              "kumis": True, "gendut": True, "baju": "#27AE60", "celana": "#34495E", "sepatu": "#2D3436"}},
    {"nama": "Mak Ijah", "gemini": ("Kore", "emak-emak galak dan cerewet, nada tinggi, ngomel cepat"), "sifat": "emak-emak galak pemilik kos, selalu bawa sapu",
     "suara": ("id-ID-GadisNeural", "-12Hz", "+5%"),
     "rupa": {"kulit": "#D98850", "rambut": "jilbab", "warna_rambut": "#8E44AD",
              "baju": "#9B59B6", "celana": "#9B59B6", "sepatu": "#5D4037", "sapu": True, "gendut": True}},
    {"nama": "Pak RT Darto", "gemini": ("Algenib", "bapak-bapak sok berwibawa, suara berat, tapi gampang gemetar"), "sifat": "ketua RT sok berani padahal penakut",
     "suara": ("id-ID-ArdiNeural", "-18Hz", "-5%"),
     "rupa": {"kulit": "#D98850", "rambut": "peci", "warna_rambut": "#111111", "kumis": True,
              "gendut": True, "baju": "#8D6E63", "celana": "#3E2723", "sepatu": "#1B1B1F"}},
    {"nama": "Dodi", "gemini": ("Zephyr", "anak kecil polos dan kepo, suara imut dan cempreng"), "sifat": "anak 10 tahun, kepo, polos, suka nanya",
     "suara": ("id-ID-ArdiNeural", "+40Hz", "+8%"),
     "rupa": {"kulit": KULIT, "rambut": "mangkok", "warna_rambut": "#2C1E14", "kacamata": True,
              "tas": "#2980B9", "kecil": True, "baju": "#E67E22", "celana": "#2C3E50", "sepatu": "#ECF0F1"}},
    {"nama": "Mbak Kunti", "gemini": ("Achernar", "hantu perempuan, suara lirih mendesah seram, kadang ketawa melengking"), "sifat": "hantu kuntilanak, seram tapi kadang baper dan lucu",
     "suara": ("id-ID-GadisNeural", "+12Hz", "-12%"),
     "rupa": {"kulit": "#E6E9EE", "rambut": "kunti", "warna_rambut": "#0B0B0D", "hantu": "melayang",
              "baju": "#F4F4F4", "celana": "#F4F4F4", "sepatu": "#F4F4F4", "gaun": True}},
    {"nama": "Pocong Ucup", "gemini": ("Umbriel", "hantu pocong yang malah cengeng dan memelas, suara bergetar"), "sifat": "hantu pocong ceroboh, suka jatuh saat melompat",
     "suara": ("id-ID-ArdiNeural", "-10Hz", "+0%"),
     "rupa": {"kulit": "#C9CED6", "rambut": "pocong", "warna_rambut": "#F2F2F2", "hantu": "lompat",
              "baju": "#F2F2F2", "celana": "#F2F2F2", "sepatu": "#F2F2F2", "pocong": True}},
    {"nama": "Tuyul Bobi", "gemini": ("Laomedeia", "tuyul kecil jahil, suara cempreng cepat dan cekikikan"), "sifat": "tuyul kecil jahil, suka mencuri uang receh",
     "suara": ("id-ID-GadisNeural", "+45Hz", "+12%"),
     "rupa": {"kulit": "#9AA5A6", "rambut": "botak", "warna_rambut": "#9AA5A6", "kuping": True,
              "kecil": True, "baju": "#9AA5A6", "celana": "#C0392B", "sepatu": "#9AA5A6"}},
    {"nama": "Nek Warsih", "gemini": ("Gacrux", "nenek tua misterius, suara serak, pelan, dan dalam"), "sifat": "nenek misterius yang tahu banyak cerita gaib",
     "suara": ("id-ID-GadisNeural", "-22Hz", "-15%"),
     "rupa": {"kulit": "#D08B5B", "rambut": "sanggul", "warna_rambut": "#D5D8DC", "tongkat": True,
              "baju": "#8E5B3A", "celana": "#5D4037", "sepatu": "#3E2723"}},
]

_STATE = config.DATA_DIR / "giliran_karakter.json"


def cari(nama):
    nama = str(nama or "").lower().strip()
    if not nama:
        return None
    for k in KARAKTER:
        if nama == k["nama"].lower():
            return k
    for k in KARAKTER:
        if nama in k["nama"].lower() or k["nama"].lower().split()[-1] in nama:
            return k
    return None


def pilih_utama(nama=None):
    """Kalau nama tidak diisi, karakter utama digilir supaya semua kebagian."""
    if nama and cari(nama):
        return cari(nama)
    try:
        i = json.loads(_STATE.read_text())["i"]
    except Exception:
        i = random.randrange(len(KARAKTER))
    _STATE.write_text(json.dumps({"i": (i + 1) % len(KARAKTER)}))
    return KARAKTER[i % len(KARAKTER)]


def daftar_teks():
    return "\n".join(f"{n+1}. {k['nama']} — {k['sifat']}" for n, k in enumerate(KARAKTER))
