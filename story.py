"""Membuat naskah cerita kartun (horor / lucu) memakai Google Gemini."""
import json
import random

import requests

import config

RIWAYAT = config.DATA_DIR / "riwayat_judul.json"

GAYA_TEMA = {
    "horor": (
        "cerita HOROR kartun ala Indonesia (hantu lokal seperti kuntilanak, pocong, "
        "genderuwo, tuyul, rumah kosong, sekolah malam, kos angker). Seram dan bikin "
        "merinding tapi TANPA darah atau kekerasan sadis. Ending twist yang bikin kaget."
    ),
    "lucu": (
        "cerita LUCU / KOMEDI kartun sehari-hari di Indonesia (kos-kosan, sekolah, "
        "emak-emak, ojol, warung, kantor). Banyak kejadian konyol dan ending punchline "
        "yang bikin ngakak."
    ),
    "horor-lucu": (
        "cerita HOROR KOMEDI kartun: awalnya seram (hantu lokal Indonesia) tapi ternyata "
        "konyol dan lucu. Tanpa darah atau kekerasan."
    ),
}

GAYA_GAMBAR = {
    "horor": "2D cartoon illustration, spooky dark atmosphere, moody blue and green lighting, "
             "cute-creepy style, cinematic, no blood, no gore",
    "lucu": "2D cartoon illustration, bright vibrant colors, funny exaggerated expressions, "
            "cinematic, clean lineart",
    "horor-lucu": "2D cartoon illustration, spooky but comedic, exaggerated funny expressions, "
                  "moody lighting, no blood, no gore",
}


def _baca_riwayat():
    try:
        return json.loads(RIWAYAT.read_text())
    except Exception:
        return []


def simpan_judul(judul):
    data = _baca_riwayat()
    data.append(judul)
    RIWAYAT.write_text(json.dumps(data[-100:], ensure_ascii=False, indent=1))


def buat_cerita(tema=None, jumlah_adegan=15):
    tema = tema or random.choice(config.TEMA)
    if tema not in GAYA_TEMA:
        tema = "horor"
    hindari = ", ".join(_baca_riwayat()[-25:]) or "-"

    prompt = f"""Kamu penulis naskah video kartun TikTok berbahasa Indonesia.
Buat {GAYA_TEMA[tema]}

Aturan:
- Total narasi 260-300 kata (dibacakan sekitar 1 menit 40 detik). JANGAN kurang dari 250 kata.
- Tepat {jumlah_adegan} adegan. Tiap adegan 1-3 kalimat narasi.
- Kalimat pertama harus langsung bikin penasaran (hook), jangan basa-basi.
- Bahasa santai, gaul, mudah dipahami, cocok dibacakan narator.
- Judul baru, JANGAN mirip judul ini: {hindari}
- "karakter": deskripsi FISIK tokoh utama dalam bahasa Inggris (umur, rambut, baju, warna) supaya gambarnya konsisten.
- "gambar": deskripsi visual adegan dalam bahasa Inggris (tempat, aksi, ekspresi), tanpa teks/tulisan.
- "caption": caption TikTok menarik + 4-6 hashtag (contoh #horor #ceritaseram #kartun #fyp).

Balas HANYA JSON dengan format:
{{"judul": "...", "caption": "...", "karakter": "...",
  "adegan": [{{"narasi": "...", "gambar": "..."}}]}}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0},
    }
    r = requests.post(url, json=body, timeout=120,
                      headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    teks = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    cerita = json.loads(teks)

    adegan = [a for a in cerita.get("adegan", []) if a.get("narasi") and a.get("gambar")]
    if len(adegan) < 8:
        raise ValueError("Naskah dari AI terlalu pendek, coba lagi")
    cerita["adegan"] = adegan
    cerita["tema"] = tema
    cerita["gaya_gambar"] = GAYA_GAMBAR[tema]
    return cerita
