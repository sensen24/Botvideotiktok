"""Membuat naskah cerita kartun (horor / lucu) memakai Google Gemini."""
import json
import random
import time

import requests

import config
import karakter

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


BASE = "https://generativelanguage.googleapis.com/v1beta"
_model_aktif = None


def _daftar_model():
    """Ambil daftar model teks 'flash' yang aktif dari Google, terbaru dulu (lite paling akhir)."""
    r = requests.get(f"{BASE}/models", params={"pageSize": 200}, timeout=30,
                     headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    utama, lite = [], []
    for m in r.json().get("models", []):
        nama = m["name"].split("/")[-1]
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if "flash" not in nama or any(x in nama for x in
                                      ("tts", "live", "image", "audio", "exp", "omni", "transcribe")):
            continue
        (lite if "lite" in nama else utama).append(nama)
    utama.sort(reverse=True)
    lite.sort(reverse=True)
    return utama + lite


def _tanya_gemini(prompt, lapor=print):
    """Coba model pilihan dulu. Kalau sibuk (503/429/500) atau tidak ada (404),
    tunggu sebentar lalu pindah ke model Gemini lain."""
    global _model_aktif
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0},
    }
    antrian = [m for m in (_model_aktif, config.GEMINI_MODEL) if m]
    sudah_cari, terakhir = False, ""
    while antrian:
        model = antrian.pop(0)
        for coba in range(3):
            r = requests.post(f"{BASE}/models/{model}:generateContent", json=body, timeout=120,
                              headers={"x-goog-api-key": config.GEMINI_API_KEY})
            if r.status_code == 200:
                _model_aktif = model
                bagian = r.json()["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in bagian if not p.get("thought"))
            terakhir = f"{model}: {r.status_code} {r.text[:200]}"
            print("Gemini gagal ->", terakhir, flush=True)
            if r.status_code in (429, 500, 503):
                lapor(f"⏳ Gemini ({model}) sibuk, mencoba lagi... ({coba + 1}/3)")
            if r.status_code in (429, 500, 503) and coba < 2:
                time.sleep(10 * (coba + 1))  # server sibuk, tunggu lalu coba lagi
                continue
            break
        if r.status_code in (400, 401, 403):
            raise RuntimeError(f"API key Gemini bermasalah: {terakhir}")
        if not sudah_cari:
            sudah_cari = True
            antrian += [m for m in _daftar_model() if m != model and m not in antrian][:5]
    raise RuntimeError(f"Semua model Gemini sedang sibuk, coba lagi nanti. ({terakhir})")


def buat_cerita(tema=None, jumlah_adegan=15, utama=None, lapor=print):
    tema = tema or random.choice(config.TEMA)
    if tema not in GAYA_TEMA:
        tema = "horor"
    hindari = ", ".join(_baca_riwayat()[-25:]) or "-"
    utama = utama or karakter.pilih_utama()
    pemeran = karakter.daftar_teks()

    prompt = f"""Kamu penulis naskah video kartun TikTok berbahasa Indonesia.
Buat {GAYA_TEMA[tema]}

Daftar pemeran (HANYA boleh pakai tokoh dari daftar ini, jangan bikin tokoh baru):
{pemeran}

Tokoh utama cerita ini: {utama['nama']}. Tambahkan 1-3 tokoh lain dari daftar yang cocok.

Aturan:
- Total narasi 260-300 kata (dibacakan sekitar 1 menit 40 detik). JANGAN kurang dari 250 kata.
- Tepat {jumlah_adegan} adegan. Tiap adegan 1-3 kalimat narasi.
- Kalimat pertama harus langsung bikin penasaran (hook), jangan basa-basi.
- Bahasa santai, gaul, mudah dipahami, cocok dibacakan narator.
- Judul baru, JANGAN mirip judul ini: {hindari}
- "tokoh": nama tokoh yang TERLIHAT di adegan itu (0-2 nama, persis seperti di daftar).
- "gambar": deskripsi visual adegan dalam bahasa Inggris (tempat, aksi, ekspresi), tanpa teks/tulisan.
  Sebut tokoh dengan NAMANYA saja, jangan jelaskan bajunya.
- "caption": caption TikTok menarik + 4-6 hashtag (contoh #horor #ceritaseram #kartun #fyp).

Balas HANYA JSON dengan format:
{{"judul": "...", "caption": "...",
  "adegan": [{{"narasi": "...", "tokoh": ["..."], "gambar": "..."}}]}}"""

    lapor("✍️ Menulis naskah dengan AI...")
    teks = _tanya_gemini(prompt, lapor)
    teks = teks.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    cerita = json.loads(teks)

    adegan = [a for a in cerita.get("adegan", []) if a.get("narasi") and a.get("gambar")]
    if len(adegan) < 8:
        raise ValueError("Naskah dari AI terlalu pendek, coba lagi")
    cerita["adegan"] = adegan
    cerita["tema"] = tema
    cerita["gaya_gambar"] = GAYA_GAMBAR[tema]
    return cerita
