"""10 karakter tetap. Ubah nama / sifat / tampilan sesukamu.
'tampilan' ditulis dalam bahasa Inggris supaya AI gambar paham dan wajahnya konsisten."""
import json
import random

import config

KARAKTER = [
    {"nama": "Raka", "sifat": "remaja 17 tahun, sok berani tapi ceroboh, tokoh utama",
     "tampilan": "17 year old Indonesian boy, messy black hair, oversized yellow hoodie, blue jeans, red sneakers"},
    {"nama": "Sari", "sifat": "remaja 16 tahun, pintar tapi gampang kaget, sahabat Raka",
     "tampilan": "16 year old Indonesian girl, long straight black hair with red hairband, white and grey school uniform"},
    {"nama": "Bang Jali", "sifat": "driver ojol 30-an, gendut, kocak, suka ngeles",
     "tampilan": "chubby Indonesian man in his 30s, thin mustache, green motorcycle-taxi jacket, green helmet"},
    {"nama": "Mak Ijah", "sifat": "emak-emak galak pemilik kos, selalu bawa sapu",
     "tampilan": "Indonesian woman in her 50s, floral hijab, purple batik house dress, holding a broom"},
    {"nama": "Pak RT Darto", "sifat": "ketua RT sok berani padahal penakut",
     "tampilan": "Indonesian man in his 50s, thick mustache, black peci cap, brown batik shirt, round belly"},
    {"nama": "Dodi", "sifat": "anak 10 tahun, kepo, polos, suka nanya",
     "tampilan": "10 year old Indonesian boy, round glasses, bowl haircut, orange t-shirt, big blue backpack"},
    {"nama": "Mbak Kunti", "sifat": "hantu kuntilanak, seram tapi kadang baper dan lucu",
     "tampilan": "cartoon kuntilanak ghost woman, very long messy black hair covering one eye, pale skin, long white dress, floating"},
    {"nama": "Pocong Ucup", "sifat": "hantu pocong yang ceroboh, suka jatuh saat melompat",
     "tampilan": "cartoon pocong ghost, wrapped in white shroud tied on top of head, round pale face, big eyes, hopping"},
    {"nama": "Tuyul Bobi", "sifat": "tuyul kecil jahil, suka mencuri uang receh",
     "tampilan": "small cartoon tuyul ghost child, bald head, big pointy ears, grey skin, mischievous grin, red shorts"},
    {"nama": "Nek Warsih", "sifat": "nenek misterius yang tahu banyak cerita gaib",
     "tampilan": "old Indonesian grandmother, white hair in a bun, brown kebaya, batik sarong, wooden walking stick"},
]

_STATE = config.DATA_DIR / "giliran_karakter.json"


def cari(nama):
    nama = nama.lower()
    for k in KARAKTER:
        if nama in k["nama"].lower():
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
