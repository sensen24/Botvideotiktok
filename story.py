"""Membuat naskah cerita kartun (horor / lucu) memakai Google Gemini."""
import json
import random
import time

import requests

import config
import karakter

RIWAYAT = config.DATA_DIR / "riwayat_judul.json"

GAYA_TEMA = {
    "legenda": (
        "cerita LEGENDA / CERITA RAKYAT INDONESIA yang diceritakan ulang dengan seru dan dramatis untuk "
        "anak muda. Setia pada inti legenda aslinya (tokoh, kejadian penting, akhir cerita, dan pesan "
        "moralnya), tapi dibawakan hidup: banyak dialog, ketegangan, emosi, dan momen ajaib. "
        "Tanpa darah atau kekerasan sadis. Tutup dengan pesan moral singkat."
    ),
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

IDE = {
    "legenda": [
        "Malin Kundang (Sumatera Barat) - anak durhaka dikutuk jadi batu",
        "Sangkuriang dan Dayang Sumbi (Jawa Barat) - asal-usul Gunung Tangkuban Perahu",
        "Timun Mas dan Buto Ijo (Jawa Tengah) - gadis kecil kabur dari raksasa",
        "Roro Jonggrang dan Bandung Bondowoso (Jawa Tengah) - seribu candi dalam semalam",
        "Asal-usul Danau Toba (Sumatera Utara) - nelayan dan ikan ajaib",
        "Bawang Merah Bawang Putih - saudara tiri yang jahat dan labu ajaib",
        "Keong Mas (Jawa Timur) - putri yang dikutuk jadi keong",
        "Lutung Kasarung (Jawa Barat) - pangeran berwujud kera",
        "Jaka Tarub dan Tujuh Bidadari (Jawa Tengah) - selendang bidadari yang dicuri",
        "Asal-usul Banyuwangi (Jawa Timur) - air sungai yang menjadi harum",
        "Batu Menangis (Kalimantan Barat) - gadis cantik yang durhaka",
        "Ande-Ande Lumut dan Klenting Kuning (Jawa Timur)",
        "Si Kancil dan Buaya - kancil cerdik menyeberangi sungai",
        "Legenda Tangkuban Perahu versi petualangan Sangkuriang mencari ibunya",
        "Asal-usul Selat Bali - Manik Angkeran dan naga Basuki",
        "Si Pitung (Betawi) - jagoan Betawi pembela rakyat kecil",
    ],
    "horor": [
        "pesanan ojek online ke alamat yang ternyata rumah kosong bertahun-tahun",
        "chat WhatsApp dari nomor teman yang sudah pindah jauh, minta dibukain pintu jam 2 pagi",
        "kos baru yang murah banget, tapi ada satu kamar yang dilarang dibuka",
        "pulang les malam, angkot terakhir penumpangnya diam semua dan wajahnya pucat",
        "lomba uji nyali di sekolah, tapi jumlah peserta bertambah satu",
        "nenek di kampung selalu menyiapkan satu piring lebih saat makan malam",
        "rekaman CCTV warung menunjukkan ada yang belanja tengah malam tanpa bayangan",
        "suara ketukan dari dalam lemari kamar yang baru dipindah",
        "jalan pintas lewat kebun bambu yang tidak pernah ada ujungnya",
        "boneka di rumah peninggalan kakek yang posisinya selalu pindah",
    ],
    "lucu": [
        "salah kirim pesan curhat ke grup keluarga",
        "pura-pura sakit biar nggak sekolah, tapi emak terlalu peka",
        "ikut lomba 17-an dan semuanya kacau",
        "ngutang di warung yang bukunya dipegang emak-emak paling teliti sekampung",
        "pertama kali naik ojol dan salah naik motor orang",
        "kerja kelompok yang cuma satu orang yang kerja",
        "kondangan tapi salah gedung",
        "rebutan remote TV dengan nenek yang ternyata jago main game",
        "ngirit akhir bulan dengan cara paling absurd",
        "salah paham dengan tetangga baru yang ternyata artis",
    ],
    "horor-lucu": [
        "hantu kos yang ternyata takut sama ibu kos",
        "pocong yang tidak bisa pulang karena lupa jalan",
        "kuntilanak yang ikut audisi nyanyi",
        "tuyul yang bangkrut karena semua orang pakai e-wallet",
        "uji nyali tapi hantunya malah curhat soal kerjaan",
        "rumah angker yang hantunya minta dibayarin listrik",
        "hantu yang ketakutan lihat video TikTok manusia",
        "ronda malam yang semua pesertanya ternyata penakut",
        "pocong yang ikut lomba balap karung 17-an",
        "kuntilanak yang salah alamat dan nyasar ke kos cowok",
    ],
}

SUASANA = [
    "Variasikan waktu antar tempat (senja ungu, tengah malam biru, subuh berkabut, sore oranye).",
    "Gunakan palet warna berbeda tiap tempat (hijau toska, ungu, oranye hangat, biru dingin, kuning lampu).",
    "Campur tempat dalam ruangan dan luar ruangan.",
    "Tambahkan suasana cuaca berbeda (hujan, gerimis, kabut, langit cerah berbintang).",
]

RESEP_SERU = """Resep cerita yang SERU (wajib diikuti):
1. HOOK 3 detik pertama: kalimat pembuka yang bikin penasaran/kaget
   (contoh: "Jam dua belas malam, ada yang ngetok pintu kosku... padahal aku tinggal di lantai tiga.").
2. Perkenalan singkat situasi (maks 2 adegan), langsung masuk masalah.
3. Konflik naik bertahap: tiap 2-3 adegan ada kejutan/kejadian baru yang lebih parah.
4. BANYAK DIALOG: minimal 45% adegan berisi omongan langsung antar tokoh (bukan narasi),
   saling sahut, ada reaksi lebay, teriakan, bisikan, celetukan lucu.
5. Detail yang relate dan spesifik (nama makanan, merek umum, kebiasaan orang Indonesia).
6. Klimaks: momen paling tegang / paling kacau.
7. Ending TWIST atau PUNCHLINE yang tak terduga, lalu 1 kalimat penutup yang bikin orang
   pengen komen (contoh: "Kalian pernah ngalamin juga nggak?").
Kalimat pendek-pendek dan bertenaga. Hindari kalimat datar dan penjelasan bertele-tele.

ALUR HARUS NYAMBUNG (sangat penting):
- Tiap adegan adalah lanjutan langsung dari adegan sebelumnya (sebab-akibat jelas), jangan loncat.
- Kalau pindah tempat, narasi menjelaskan perpindahannya (contoh: "Aku langsung lari ke rumah Pak RT.").
- Dialog menjawab/menanggapi kalimat sebelumnya. Tokoh yang bicara harus ada di adegan itu.
- Tiap "narasi" berisi kalimat UTUH (jangan memotong satu kalimat jadi dua adegan).
- Konsisten pakai kata "aku" (bukan gue/saya), nama tokoh tidak berubah-ubah.
- Sebelum menjawab, baca ulang seluruh cerita dan perbaiki bagian yang tidak nyambung."""

GAYA_GAMBAR = {  # gaya gambar LATAR saja; suasana/warna/waktu diambil dari deskripsi tiap tempat
    "legenda": "flat 2D vector cartoon background illustration, ancient Indonesian kingdom era, traditional "
               "architecture, clean bold shapes, soft gradients, detailed props, magical folklore atmosphere",
    "horor": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
             "detailed props, slightly eerie atmosphere",
    "lucu": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
            "detailed props, cheerful atmosphere",
    "horor-lucu": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
                  "detailed props, mysterious but playful atmosphere",
}


def _jadikan_legenda(prompt, utama):
    """Ubah prompt biasa jadi prompt legenda (pemeran dibuat AI, dibawakan narator)."""
    awal = prompt.index("Daftar pemeran")
    akhir = prompt.index(RESEP_SERU)
    pem = PEMERAN_LEGENDA.format(suara=", ".join(sum(karakter.SUARA_GEMINI.values(), [])),
                                 rambut="|".join(karakter.RAMBUT))
    prompt = prompt[:awal] + pem + "\n\n" + prompt[akhir:]
    prompt = prompt.replace(
        f'- Bagian narasi dibacakan tokoh utama ("bicara": "{utama['nama']}").',
        '- Bagian narasi dibacakan pendongeng ("bicara": "Narator"), sudut pandang orang ketiga.')
    prompt = prompt.replace("Bahasa santai, gaul.", "Bahasa bercerita yang hidup, dramatis, mudah dipahami.")
    prompt = prompt.replace('- Konsisten pakai kata "aku" (bukan gue/saya), nama tokoh tidak berubah-ubah.',
                            '- Narator memakai sudut pandang orang ketiga; nama tokoh tidak berubah-ubah.')
    prompt = prompt.replace('(contoh: "Aku langsung lari ke rumah Pak RT.")', '(contoh: "Timun Mas pun berlari ke hutan.")')
    prompt = prompt.replace("Total narasi 270-320 kata", "Total narasi 300-360 kata")
    prompt = prompt.replace("Wajib nuansa INDONESIA asli: rumah genteng merah, tembok cat kusam, tiang listrik "
                            "dengan kabel\n  kusut,", "Wajib nuansa INDONESIA ZAMAN DULU (tanpa listrik/kendaraan "
                            "modern): rumah adat (joglo, rumah gadang, rumah panggung), keraton, candi, kampung "
                            "nelayan, perahu kayu, hutan tropis, gunung berapi, sawah, sungai, laut, gua,\n  ")
    prompt = prompt.replace('{"judul": "...", "caption": "... #hashtag (4-6)",',
                            '{"judul": "...", "caption": "... #hashtag (4-6)", "pemeran": [...],')
    return prompt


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


PEMERAN_LEGENDA = """Buat SENDIRI daftar "pemeran" (2-5 tokoh asli legenda itu) dengan format:
{{"nama": "...", "jenis_kelamin": "pria|wanita", "sifat": "...",
  "watak_suara": "deskripsi cara bicara, contoh: raksasa bersuara berat menggelegar dan rakus",
  "suara": salah satu dari {suara},
  "rupa": {{"kulit": "#hex", "rambut": salah satu dari {rambut},
            "warna_rambut": "#hex", "baju": "#hex", "celana": "#hex", "sepatu": "#hex",
            "mahkota": true/false (raja/ratu/putri/pangeran), "kumis": true/false,
            "gendut": true/false, "kecil": true/false (anak/hewan kecil), "besar": true/false (raksasa),
            "tanduk": true/false, "taring": true/false (raksasa/makhluk sakti),
            "tongkat": true/false (orang tua/pertapa), "gaun": true/false (wanita bangsawan)}}}}
Pilih warna yang khas: pakaian adat (kebaya, beskap, batik, songket), raksasa Buto Ijo kulit hijau, dll.
Narasi dibacakan "Narator" (pendongeng, sudut pandang orang ketiga), dialog dibacakan tokohnya."""


def buat_cerita(tema=None, jumlah_adegan=16, utama=None, lapor=print, legenda=None):
    tema = tema or random.choice(config.TEMA)
    if tema not in GAYA_TEMA:
        tema = "horor"
    hindari = ", ".join(_baca_riwayat()[-25:]) or "-"
    utama = utama or karakter.pilih_utama()
    pemeran = karakter.daftar_teks()

    ide = random.choice(IDE[tema])
    if tema == "legenda" and legenda:
        ide = legenda
    suasana = random.choice(SUASANA)
    prompt = f"""Kamu penulis naskah video ANIMASI kartun 2D TikTok berbahasa Indonesia.
Buat {GAYA_TEMA[tema]}

Daftar pemeran (HANYA boleh pakai tokoh dari daftar ini, tulis namanya PERSIS):
{pemeran}

Tokoh utama: {utama['nama']}. Dia yang bercerita dengan sudut pandang "aku".
Tambahkan 1-3 tokoh lain dari daftar yang cocok.

{RESEP_SERU}

Ide awal (kembangkan dengan kreatif, boleh diubah asal tetap seru): {ide}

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
- "latar": kode tempat dari daftar "latar". Cerita harus PINDAH-PINDAH tempat: total 4-6 tempat
  BERBEDA, ganti tempat tiap 2-4 adegan mengikuti alur cerita.
- "shot": variasikan ukuran kamera seperti film:
  "lebar" = seluruh tempat & badan tokoh kecil (pembuka tempat baru),
  "sedang" = tokoh dari lutut ke atas (paling sering, untuk ngobrol),
  "dekat" = close-up wajah (reaksi kaget/takut/punchline). Jangan 2x berturut-turut sama.
- "tokoh": 1-3 tokoh yang terlihat, masing-masing:
   {{"nama", "posisi": kiri|tengah|kanan, "dari": (opsional), "ke": (opsional),
     "ekspresi": normal|senang|takut|kaget|marah|sedih|pusing, "aksi": ...}}
   "dari"/"ke" boleh: luar-kiri, kiri, tengah, kanan, luar-kanan (untuk tokoh berpindah).
   "aksi" — buat tokoh HIDUP dan BERGERAK, jangan cuma diam:
     jalan  = berjalan dari "dari" ke "ke" (contoh masuk layar: dari luar-kiri ke kiri)
     lari   = berlari (kabur, ngejar, panik)
     masuk  = jalan ke pintu lalu masuk ke rumah/ruangan (pintu ada di posisi "ke")
     keluar = muncul dari pintu lalu jalan ke "ke"
     jatuh  = tersandung, jatuh, terkapar, lalu bangun (lucu!)
     lompat = melompat-lompat (pocong selalu lompat)
     melayang = hantu melayang (kunti)
     gemetar = ketakutan, tangan di depan muka
     kaget  = loncat kaget, tangan ke atas
     lambai = melambaikan tangan, tunjuk = menunjuk, joget = joget senang
     diam   = berdiri (tangan tetap bergerak saat bicara)
   Minimal separuh adegan pakai aksi selain "diam". Adegan pindah tempat biasanya dibuka
   dengan tokoh jalan/lari masuk layar. Kalau ada aksi masuk/keluar, latar tempat itu
   HARUS punya pintu atau rumah di tengah (tulis "with a door in the center" di deskripsinya).
- "efek": daftar dari: hujan, kabut, petir (sambaran petir + guntur, hanya di luar), goyang,
  gelap, kedip (boleh kosong). Pakai petir/hujan untuk momen menegangkan.
- "kartu": opsional, teks pendek yang muncul di layar (isi chat HP, rating, papan nama, jam).
  Pakai "\\n" untuk baris baru. Kosongkan "" kalau tidak perlu.

Daftar "latar": deskripsi tempat dalam bahasa Inggris untuk gambar latar KOSONG tanpa orang.
  Tiap tempat HARUS beda jelas (jenis ruangan, warna dominan, waktu, cahaya, benda khas),
  sesuai cerita & suasana Indonesia. Tulis 20-35 kata, sebut: tempat + 3-4 benda khas + waktu + cahaya + warna.
  Contoh: "narrow Indonesian boarding house corridor at midnight, green painted walls, row of
  wooden doors, flickering fluorescent tube light, plastic slippers on the floor, cold teal tones".
  {suasana}
  Wajib nuansa INDONESIA asli: rumah genteng merah, tembok cat kusam, tiang listrik dengan kabel
  kusut, gang sempit, ruko, warung kayu, masjid berkubah di kejauhan, pohon pisang/kelapa/beringin,
  motor parkir, jemuran, spanduk, lampu jalan kuning, pos ronda, sawah, dll (pilih yang cocok).
  Tempat LUAR ruangan: isi "luar": true, "langit": malam|senja|siang|mendung|subuh, dan tulis
  "open sky visible at the top" di deskripsi. Tempat DALAM ruangan: "luar": false.
  JANGAN pakai kata: blood, dead, corpse, kill, body, knife, naked, scream, people, person.

Balas HANYA JSON:
{{"judul": "...", "caption": "... #hashtag (4-6)",
  "latar": [{{"kode": "warung", "luar": true, "langit": "malam", "gambar": "..."}}],
  "adegan": [{{"bicara": "...", "gaya": "...", "narasi": "...", "latar": "warung", "shot": "lebar",
              "tokoh": [{{"nama": "...", "posisi": "kiri", "ekspresi": "normal", "aksi": "diam"}}],
              "efek": ["hujan"], "kartu": ""}}]}}"""

    if tema == "legenda":
        prompt = _jadikan_legenda(prompt, utama)

    lapor("✍️ Menulis naskah dengan AI...")
    teks = _tanya_gemini(prompt, lapor)
    teks = teks.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    cerita = json.loads(teks)

    adegan = [a for a in cerita.get("adegan", []) if a.get("narasi")]
    if len(adegan) < 8:
        raise ValueError("Naskah dari AI terlalu pendek, coba lagi")
    if tema == "legenda":
        karakter.daftarkan_sementara(cerita.get("pemeran"))
        if not karakter.SEMENTARA:
            raise ValueError("AI tidak membuat daftar pemeran legenda, coba lagi")
    pengisi = karakter.SEMENTARA[0]["nama"] if tema == "legenda" else utama["nama"]
    for a in adegan:
        if not karakter.cari(a.get("bicara")):
            a["bicara"] = "Narator" if tema == "legenda" else utama["nama"]
        if not a.get("tokoh"):
            nama = a["bicara"] if a["bicara"] != "Narator" else pengisi
            a["tokoh"] = [{"nama": nama, "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"}]
        a["tokoh"] = [t if isinstance(t, dict) else {"nama": t, "posisi": "tengah"} for t in a["tokoh"]]
        for t in a["tokoh"]:  # rapikan nilai posisi dari AI
            for kunci in ("posisi", "dari", "ke"):
                if isinstance(t.get(kunci), str):
                    t[kunci] = t[kunci].strip().lower().replace(" ", "-").replace("_", "-")
    cerita["adegan"] = adegan
    cerita["latar"] = {
        l.get("kode"): {"gambar": l.get("gambar", ""), "luar": bool(l.get("luar")),
                        "langit": str(l.get("langit") or "").lower()}
        for l in cerita.get("latar", []) if l.get("kode")}
    cerita["tema"] = tema
    cerita["utama"] = pengisi
    cerita["gaya_gambar"] = GAYA_GAMBAR[tema]
    return cerita
