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
        "cerita HOROR kartun ala Indonesia yang bikin merinding (hantu lokal: kuntilanak, pocong, "
        "tuyul, genderuwo; tempat: kos angker, sekolah malam, rumah nenek, jalan sepi, warung tengah "
        "malam). Ketegangan naik pelan-pelan, ada momen jumpscare, dan ENDING TWIST yang bikin "
        "penonton merinding atau mikir ulang. Tanpa darah/kekerasan sadis."
    ),
    "lucu": (
        "cerita KOMEDI kartun sehari-hari Indonesia yang relate (anak kos, emak-emak, ojol, sekolah, "
        "tetangga julid, kerja, nongkrong). Banyak salah paham, kejadian konyol beruntun, dialog "
        "nyeleneh, dan PUNCHLINE di akhir yang bikin ngakak."
    ),
    "horor-lucu": (
        "cerita HOROR KOMEDI kartun: awalnya benar-benar seram dan tegang (hantu lokal Indonesia), "
        "lalu berbalik jadi konyol — hantunya ternyata punya masalah receh, salah paham, atau "
        "malah takut sama manusia. Ending punchline yang lucu. Tanpa darah/kekerasan."
    ),
}

RESEP_SERU = """Resep cerita yang SERU (wajib diikuti):
1. HOOK 3 detik pertama: kalimat pembuka yang bikin penasaran/kaget
   (contoh: "Jam dua belas malam, ada yang ngetok pintu kos gue... padahal gue tinggal di lantai tiga.").
2. Perkenalan singkat situasi (maks 2 adegan), langsung masuk masalah.
3. Konflik naik bertahap: tiap 2-3 adegan ada kejutan/kejadian baru yang lebih parah.
4. BANYAK DIALOG: minimal 45% adegan berisi omongan langsung antar tokoh (bukan narasi),
   saling sahut, ada reaksi lebay, teriakan, bisikan, celetukan lucu.
5. Detail yang relate dan spesifik (nama makanan, merek umum, kebiasaan orang Indonesia).
6. Klimaks: momen paling tegang / paling kacau.
7. Ending TWIST atau PUNCHLINE yang tak terduga, lalu 1 kalimat penutup yang bikin orang
   pengen komen (contoh: "Kalian pernah ngalamin juga nggak?").
Kalimat pendek-pendek dan bertenaga. Hindari kalimat datar dan penjelasan bertele-tele."""

GAYA_GAMBAR = {  # gaya gambar LATAR (tanpa tokoh, tokoh digambar oleh mesin animasi)
    "horor": "flat 2D vector cartoon background, night, dark blue moody lighting, warm lamp glow",
    "lucu": "flat 2D vector cartoon background, bright cheerful colors, daytime",
    "horor-lucu": "flat 2D vector cartoon background, night, moody blue lighting, warm lamp glow",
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


def buat_cerita(tema=None, jumlah_adegan=16, utama=None, lapor=print):
    tema = tema or random.choice(config.TEMA)
    if tema not in GAYA_TEMA:
        tema = "horor"
    hindari = ", ".join(_baca_riwayat()[-25:]) or "-"
    utama = utama or karakter.pilih_utama()
    pemeran = karakter.daftar_teks()

    prompt = f"""Kamu penulis naskah video ANIMASI kartun 2D TikTok berbahasa Indonesia.
Buat {GAYA_TEMA[tema]}

Daftar pemeran (HANYA boleh pakai tokoh dari daftar ini, tulis namanya PERSIS):
{pemeran}

Tokoh utama: {utama['nama']}. Dia yang bercerita dengan sudut pandang "aku".
Tambahkan 1-3 tokoh lain dari daftar yang cocok.

{RESEP_SERU}

Aturan naskah:
- Total narasi 270-320 kata (sekitar 1 menit 45 detik). JANGAN kurang dari 260 kata.
- Tepat {jumlah_adegan} adegan, tiap adegan 1-2 kalimat pendek.
- Kalimat pertama langsung bikin penasaran (hook). Bahasa santai, gaul.
- Bagian narasi dibacakan tokoh utama ("bicara": "{utama['nama']}").
  Kalau tokoh lain ngomong, buat adegan sendiri dan isi "bicara" dengan nama tokoh itu
  (tulis langsung omongannya, tanpa "kata dia").
- "gaya": cara mengucapkan kalimat itu, singkat (contoh: "berbisik ketakutan", "teriak panik",
  "ngomel cepat", "ketawa ngakak", "lirih seram", "polos penasaran", "lebay dramatis").
- Tandai 1-2 kata penting per adegan: *kata* = kuning, _kata_ = merah (untuk yang seram).
- Judul baru, JANGAN mirip: {hindari}

Aturan visual tiap adegan:
- "latar": kode tempat dari daftar "latar" (tempat yang sama pakai kode yang sama, total 3-5 tempat).
- "shot": "lebar" (terlihat seluruh tempat) atau "dekat" (close-up wajah yang bicara). Selang-seling.
- "tokoh": 1-3 tokoh yang terlihat: {{"nama", "posisi": kiri|tengah|kanan,
   "ekspresi": normal|senang|takut|kaget|marah|sedih, "aksi": diam|jalan|lompat|melayang|gemetar}}
- "efek": daftar dari: hujan, kabut, kilat, goyang, gelap, kedip (boleh kosong).
- "kartu": opsional, teks pendek yang muncul di layar (isi chat HP, rating, papan nama, jam).
  Pakai "\\n" untuk baris baru. Kosongkan "" kalau tidak perlu.

Daftar "latar": deskripsi tempat dalam bahasa Inggris untuk gambar latar KOSONG tanpa orang,
  contoh "small street food tent stall at night with a wooden bench and a hanging lamp".
  JANGAN pakai kata: blood, dead, corpse, kill, body, knife, naked, scream, people, person.

Balas HANYA JSON:
{{"judul": "...", "caption": "... #hashtag (4-6)",
  "latar": [{{"kode": "warung", "gambar": "..."}}],
  "adegan": [{{"bicara": "...", "gaya": "...", "narasi": "...", "latar": "warung", "shot": "lebar",
              "tokoh": [{{"nama": "...", "posisi": "kiri", "ekspresi": "normal", "aksi": "diam"}}],
              "efek": ["hujan"], "kartu": ""}}]}}"""

    lapor("✍️ Menulis naskah dengan AI...")
    teks = _tanya_gemini(prompt, lapor)
    teks = teks.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    cerita = json.loads(teks)

    adegan = [a for a in cerita.get("adegan", []) if a.get("narasi")]
    if len(adegan) < 8:
        raise ValueError("Naskah dari AI terlalu pendek, coba lagi")
    for a in adegan:
        if not karakter.cari(a.get("bicara")):
            a["bicara"] = utama["nama"]
        if not a.get("tokoh"):
            a["tokoh"] = [{"nama": a["bicara"], "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"}]
        a["tokoh"] = [t if isinstance(t, dict) else {"nama": t, "posisi": "tengah"} for t in a["tokoh"]]
    cerita["adegan"] = adegan
    cerita["latar"] = {l.get("kode"): l.get("gambar", "") for l in cerita.get("latar", []) if l.get("kode")}
    cerita["tema"] = tema
    cerita["utama"] = utama["nama"]
    cerita["gaya_gambar"] = GAYA_GAMBAR[tema]
    return cerita
