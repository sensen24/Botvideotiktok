"""Lagu anak: Gemini menulis lagu (lirik + susunan + siapa yang menyanyi), ElevenLabs Music menyanyikannya.

Lagu SELALU ciptaan baru (bukan lagu orang lain) supaya aman hak cipta dan bisa dimonetisasi di
YouTube & Facebook. Kategori "Nusantara" = lagu baru bertema budaya, permainan, dan alam Indonesia.

Butuh di Railway > Variables:
  ELEVENLABS_API_KEY  = kunci API ElevenLabs (paket Starter ke atas supaya boleh dipakai komersial)
  ELEVEN_MUSIC_MODEL  = (opsional) music_v2 (bawaan) / music_v2_5 / music_v1
"""
import base64
import email
import email.policy
import json
import random
import re
import time

import requests

import config
import karakter

API = "https://api.elevenlabs.io/v1"
MODEL = config.env("ELEVEN_MUSIC_MODEL", "music_v2") if hasattr(config, "env") else "music_v2"
TERPAKAI = config.DATA_DIR / "lagu_terpakai.json"

# ------------------------------------------------------------------ kategori & ide lagu
KATEGORI = {
    "belajar": ("📚", "Belajar Seru", [
        "Berhitung 1 sampai 10 sambil memetik buah", "Mengenal warna pelangi satu per satu",
        "Huruf A sampai E dan benda yang namanya diawali huruf itu", "Mengenal bentuk: bulat, segitiga, kotak",
        "Nama-nama hari dalam seminggu", "Anggota tubuh: kepala, pundak, lutut, kaki (lagu baru)",
        "Mengenal lima indra: mata, telinga, hidung, lidah, kulit", "Mengenal angka dengan menghitung bebek",
        "Besar dan kecil, tinggi dan pendek", "Mengenal arah: kanan, kiri, atas, bawah",
        "Mengenal musim hujan dan kemarau", "Mengenal jam: pagi, siang, sore, malam",
    ]),
    "kebiasaan": ("🪥", "Kebiasaan Baik", [
        "Sikat gigi pagi dan malam", "Cuci tangan pakai sabun sebelum makan", "Ayo makan sayur dan buah",
        "Bangun pagi lalu merapikan tempat tidur", "Membereskan mainan setelah bermain",
        "Antre dengan sabar dan tertib", "Berbagi mainan dengan teman", "Mandi pagi biar segar",
        "Minum air putih yang banyak", "Mengucapkan tolong, maaf, dan terima kasih",
        "Tidur siang biar sehat", "Membuang sampah pada tempatnya", "Sayang ayah dan ibu, membantu di rumah",
        "Berdoa sebelum makan dan tidur", "Hati-hati menyeberang jalan, lihat kanan kiri",
    ]),
    "hewan": ("🐘", "Hewan Lucu", [
        "Suara hewan di kebun kakek: sapi, kambing, ayam, bebek", "Jalan-jalan ke kebun binatang",
        "Ikan-ikan di laut yang biru", "Kupu-kupu dan lebah di taman bunga", "Gajah yang besar dan baik hati",
        "Kucing kecil yang suka bermain bola", "Kura-kura yang pelan tapi pantang menyerah",
        "Burung berkicau di pagi hari", "Komodo, orangutan, dan cendrawasih hewan Indonesia",
        "Anak ayam mencari induknya", "Katak melompat di kolam setelah hujan",
    ]),
    "nusantara": ("🇮🇩", "Nusantara", [
        "Main congklak bersama teman", "Bermain layang-layang di sawah", "Main petak umpet sore hari",
        "Lompat tali dan engklek di halaman", "Alat musik angklung dari Jawa Barat",
        "Naik perahu di sungai Kalimantan", "Jalan-jalan ke pasar tradisional beli jajanan",
        "Pakaian adat dari Sabang sampai Merauke", "Rumah adat Indonesia yang unik-unik",
        "Makanan khas daerah: rendang, gudeg, pempek", "Indonesia negeri ribuan pulau",
        "Naik kereta api keliling Jawa", "Gotong royong membersihkan kampung", "Main gasing dan kelereng",
        "Menari tarian daerah bersama-sama", "Batik, kain cantik dari Indonesia",
    ]),
    "alam": ("🌈", "Alam & Cuaca", [
        "Hujan turun tik tik tik (lagu baru)", "Pelangi muncul sesudah hujan", "Bulan dan bintang di malam hari",
        "Matahari pagi yang hangat", "Menanam pohon bersama-sama", "Bermain pasir di pantai",
        "Mendaki bukit yang hijau", "Awan-awan bentuknya lucu", "Kebun sayur Kakek",
    ]),
    "kendaraan": ("🚌", "Kendaraan", [
        "Roda bus berputar keliling kota (lagu baru)", "Pesawat terbang tinggi di awan",
        "Kereta api tut tut tut berangkat (lagu baru)", "Kapal laut berlayar ke pulau seberang",
        "Mobil pemadam kebakaran penolong", "Naik sepeda keliling kompleks", "Truk sampah yang rajin",
    ]),
    "tidur": ("🌙", "Lagu Tidur", [
        "Nina bobo bintang kecil (lagu baru yang lembut)", "Selamat malam semua mainan",
        "Bulan menemani tidur", "Mimpi indah naik awan", "Domba-domba melompat pagar",
    ]),
}
NAMA_KATEGORI = {k: f"{v[0]} {v[1]}" for k, v in KATEGORI.items()}

# gaya musik (dipilih acak supaya tiap video tidak terdengar sama)
# (nama, deskripsi aransemen untuk ElevenLabs, rentang bpm)
GAYA_MUSIK = [
    ("ceria pop anak", "modern upbeat children's pop, bright ukulele, glockenspiel melody, punchy kick, hand claps, "
     "warm bass guitar, sparkling piano", (112, 124)),
    ("riang dangdut anak", "playful Indonesian kids dangdut-pop, tight kendang groove, sweet suling flute melody, "
     "clean electric bass, claps, light keyboard strings", (104, 116)),
    ("ceria marching", "happy kids marching band pop, crisp snare rolls, toy trumpet and brass section, xylophone, "
     "tuba bass, whistles, claps", (108, 120)),
    ("lembut akustik", "warm acoustic children's folk-pop, fingerpicked acoustic guitar, soft grand piano, "
     "light shaker and tambourine, cello", (92, 104)),
    ("gembira keroncong anak", "cheerful kids keroncong-pop, cak and cuk ukulele, pizzicato cello bass, bright flute, "
     "soft violin, light percussion", (100, 112)),
    ("disko anak", "fun kids funk-disco pop, groovy slap bass, clean funky guitar, bright synth pads, brass stabs, "
     "four-on-the-floor kick, claps", (116, 126)),
    ("ceria orkestra", "joyful children's orchestral pop, pizzicato strings, bells and celesta, woodwinds, "
     "light timpani, warm piano, claps", (100, 114)),
]
GAYA_TIDUR = ("lembut nina bobo", "soft lullaby, delicate music box, gentle harp arpeggios, warm felt piano, "
              "soft strings pad, very calm", (68, 80))
NADA_DASAR = ["C major", "D major", "F major", "G major", "A major", "B-flat major"]   # nada mayor = ceria & mudah dinyanyikan anak

TARGET_DETIK = (190, 235)     # durasi lagu 3:10 - 3:55 (+ intro judul & penutup = 3,5-4 menit video)


# ------------------------------------------------------------------ penulis lagu
def _pilih_ide(kategori):
    try:
        dipakai = json.loads(TERPAKAI.read_text())
    except Exception:
        dipakai = []
    semua = [(k, i) for k, v in KATEGORI.items() for i in v[2] if not kategori or k == kategori]
    sisa = [x for x in semua if x[1] not in dipakai] or semua
    k, ide = random.choice(sisa)
    try:
        TERPAKAI.write_text(json.dumps((dipakai + [ide])[-300:], ensure_ascii=False))
    except Exception:
        pass
    return k, ide


def _ketukan(bpm):
    return 60.0 / bpm


def _atur_durasi(lagu):
    """Durasi tiap bagian dihitung dari tempo (2 birama per baris lirik) supaya pas dinyanyikan,
    lalu total lagu disesuaikan ke 3-4 menit (tambah reff / jeda joget kalau kurang)."""
    bpm = int(lagu["bpm"])
    birama = 4 * _ketukan(bpm)
    for b in lagu["bagian"]:
        n = len(b.get("baris") or [])
        if n:
            b["detik"] = round(n * 2 * birama + birama, 2)
        else:   # bagian instrumental (intro / jeda joget / outro)
            b["detik"] = round((4 if b["jenis"] == "intro" else 8 if b["jenis"] == "joget" else 4) * birama, 2)
    total = sum(b["detik"] for b in lagu["bagian"])
    reff = next((b for b in lagu["bagian"] if b["jenis"] == "reff"), None)
    tambah = 0
    while total < TARGET_DETIK[0] and tambah < 4:
        if reff and tambah % 2 == 0:
            baru = dict(reff, nama="Reff Akhir" if tambah == 0 else f"Reff Lagi {tambah // 2 + 1}", penyanyi=["semua"], gerak=random.choice(["lompat", "tepuk", "goyang"]))
        else:
            baru = {"nama": f"Joget Bareng {tambah // 2 + 1}", "jenis": "joget", "baris": [], "penyanyi": ["semua"],
                    "gerak": random.choice(["goyang", "putar", "tepuk"]), "ekspresi": "senang",
                    "latar": lagu["bagian"][-1].get("latar"), "detik": round(8 * birama, 2)}
        pos = max(1, len(lagu["bagian"]) - 1)    # sebelum outro
        lagu["bagian"].insert(pos, baru)
        total += baru["detik"]
        tambah += 1
    while total > TARGET_DETIK[1] + 5 and len(lagu["bagian"]) > 6:
        hapus = next((i for i in range(len(lagu["bagian"]) - 2, 0, -1)
                      if lagu["bagian"][i]["jenis"] in ("joget", "bait")), None)
        if hapus is None:
            break
        total -= lagu["bagian"].pop(hapus)["detik"]
    lagu["total_detik"] = round(sum(b["detik"] for b in lagu["bagian"]), 2)
    return lagu


def tulis_lagu(kategori=None, ide=None, lapor=print):
    import story
    if kategori not in KATEGORI:
        kategori = None
    if not ide:
        kategori, ide = _pilih_ide(kategori)
    kategori = kategori or "belajar"
    gaya = GAYA_TIDUR if kategori == "tidur" else random.choice(GAYA_MUSIK)
    bpm = random.randint(*gaya[2])
    nada = random.choice(NADA_DASAR[:4] if kategori == "tidur" else NADA_DASAR)
    pemeran = karakter.daftar_anak_teks()
    lapor(f"✍️ Menulis lagu: {ide}")
    prompt = f"""Kamu penulis lagu anak profesional Indonesia (seperti lagu anak yang ceria, mudah dihafal, dan mendidik).
Tulis LAGU ANAK BARU (100% ciptaan baru, BUKAN lagu yang sudah ada, jangan meniru lirik lagu terkenal) dengan ide:
"{ide}" (kategori: {NAMA_KATEGORI[kategori]}).

Penyanyi (tokoh kartun anak) yang boleh dipakai:
{pemeran}

ATURAN LIRIK:
- Bahasa Indonesia sederhana untuk anak 2-7 tahun. Kalimat pendek (5-9 suku kata per baris), berirama a-a-a-a atau a-b-a-b.
- Reff WAJIB sangat catchy, diulang, ada kata/bunyi yang gampang ditiru anak (contoh pola: "ayo-ayo...", "tik-tik-tik", "la-la-la", tepuk tangan).
- Isi mendidik dan positif. Tidak ada kata kasar, menakutkan, sedih berlebihan, merek dagang, atau nama orang asli.
- Tiap bait membahas hal BERBEDA (jangan mengulang isi bait), ada ajakan bergerak (tepuk tangan, lompat, putar badan).
- Tulis angka dengan huruf (satu, dua, tiga) supaya dinyanyikan benar.
- KUALITAS PENULISAN LAGU (wajib, seperti penulis lagu anak profesional):
  * Jumlah suku kata tiap baris dalam satu bagian HAMPIR SAMA (selisih maks 2) supaya ritmenya rapi dan enak dinyanyikan.
  * Akhir baris berima jelas. Bait 1, 2, 3 memakai pola ritme yang SAMA (melodinya diulang).
  * Reff memuat judul lagu, baris 1 dan 3 (atau 1 dan 2) mirip/diulang sebagai "hook" yang gampang diingat.
  * Hindari kata yang sulit dilafalkan anak dan singkatan. Tanpa tanda baca aneh, tanpa emoji di lirik.

SUSUNAN (urut): intro (tanpa lirik) -> bait 1 -> reff -> bait 2 -> reff -> jembatan (ajakan bergerak, 2-4 baris) -> bait 3 -> reff -> reff akhir -> outro (tanpa lirik atau 1-2 baris penutup).
- bait: 4 baris, reff: 4 baris, jembatan: 2-4 baris.
- "penyanyi": daftar nama tokoh yang menyanyi bagian itu, atau ["semua"]. Bait dinyanyikan bergantian 1-2 tokoh berbeda; reff = ["semua"].
- "gerak" salah satu: tepuk, lompat, goyang, lambai, putar, tunjuk, jalan, tidur (untuk lagu tidur pakai goyang/lambai/tidur).
- "ekspresi": senang / kaget / normal / sedih (sedih hanya sebentar, misal "aduh giginya sakit").
- "latar": kode tempat dari daftar latar di bawah. Pakai 2-4 tempat yang cocok dengan isi lagu, berganti sesuai bait.

JSON SAJA:
{{
 "judul": "judul lagu pendek & lucu (maks 5 kata)",
 "judul_video": "judul YouTube menarik untuk orang tua, contoh: 'Lagu Sikat Gigi 🪥 | Lagu Anak Indonesia Ceria'",
 "teks_sampul": "2-4 kata besar untuk thumbnail",
 "pesan": "nilai/pelajaran lagu dalam 1 kalimat",
 "tokoh": ["2-4 nama tokoh dari daftar"],
 "latar": {{"kode_tempat": {{"gambar": "english description of a bright cute kids-cartoon place, matching the song", "luar": true}}}},
 "bagian": [
  {{"nama": "Intro", "jenis": "intro", "baris": [], "penyanyi": ["semua"], "gerak": "lambai", "ekspresi": "senang", "latar": "kode_tempat"}},
  {{"nama": "Bait 1", "jenis": "bait", "baris": ["...", "...", "...", "..."], "penyanyi": ["Kiki"], "gerak": "tepuk", "ekspresi": "senang", "latar": "kode_tempat"}},
  {{"nama": "Reff", "jenis": "reff", "baris": ["...", "...", "...", "..."], "penyanyi": ["semua"], "gerak": "lompat", "ekspresi": "senang", "latar": "kode_tempat"}}
 ],
 "deskripsi": "deskripsi YouTube 3-5 kalimat untuk orang tua: isi lagu, manfaat, ajakan bernyanyi bersama",
 "tag": ["lagu anak", "lagu anak indonesia", "...8-15 tag relevan"],
 "caption": "caption Facebook singkat + 4-6 hashtag (#laguanak #laguanakindonesia ...)"
}}
"jenis" salah satu: intro, bait, reff, jembatan, outro."""
    lagu = story._baca_json(story._tanya_gemini(prompt, lapor))
    lagu = _rapikan(lagu, kategori, ide, gaya, bpm)
    lagu["nada"] = nada
    return _atur_durasi(lagu)


def _rapikan(lagu, kategori, ide, gaya, bpm):
    anak = [k["nama"] for k in karakter.ANAK]
    tokoh = [n for n in (lagu.get("tokoh") or []) if karakter.cari_anak(n)]
    if len(tokoh) < 2:
        tokoh = random.sample(anak[:4], 3)
    tokoh = [karakter.cari_anak(n)["nama"] for n in tokoh][:4]
    latar = lagu.get("latar") or {}
    if not isinstance(latar, dict) or not latar:
        latar = {"taman": {"gambar": "a sunny colorful playground park with flowers", "luar": True}}
    latar = {str(k): (v if isinstance(v, dict) else {"gambar": str(v), "luar": True}) for k, v in list(latar.items())[:4]}
    kode = list(latar)
    bagian = []
    for i, b in enumerate(lagu.get("bagian") or []):
        if not isinstance(b, dict):
            continue
        jenis = str(b.get("jenis", "bait")).lower()
        jenis = jenis if jenis in ("intro", "bait", "reff", "jembatan", "outro") else "bait"
        baris = [re.sub(r"\s+", " ", str(x)).strip() for x in (b.get("baris") or []) if str(x).strip()][:6]
        peny = b.get("penyanyi") or ["semua"]
        if isinstance(peny, str):
            peny = [peny]
        peny = ["semua"] if any(str(p).lower() in ("semua", "all") for p in peny) else \
            [karakter.cari_anak(p)["nama"] for p in peny if karakter.cari_anak(p)] or [tokoh[i % len(tokoh)]]
        for p in peny:
            if p != "semua" and p not in tokoh:
                tokoh.append(p)
        gerak = str(b.get("gerak", "goyang")).lower()
        bagian.append({"nama": str(b.get("nama") or jenis.title()), "jenis": jenis, "baris": baris, "penyanyi": peny,
                       "gerak": gerak if gerak in GERAK else "goyang",
                       "ekspresi": str(b.get("ekspresi", "senang")).lower(),
                       "latar": b.get("latar") if b.get("latar") in latar else kode[min(i // 3, len(kode) - 1)]})
    if not any(b["baris"] for b in bagian):
        raise RuntimeError("Lagu dari AI kosong (tidak ada lirik). Coba lagi.")
    if bagian[0]["jenis"] != "intro":
        bagian.insert(0, {"nama": "Intro", "jenis": "intro", "baris": [], "penyanyi": ["semua"], "gerak": "lambai",
                          "ekspresi": "senang", "latar": bagian[0]["latar"]})
    if bagian[-1]["jenis"] != "outro":
        bagian.append({"nama": "Outro", "jenis": "outro", "baris": [], "penyanyi": ["semua"], "gerak": "lambai",
                       "ekspresi": "senang", "latar": bagian[-1]["latar"]})
    judul = str(lagu.get("judul") or ide)[:60]
    tag = [str(t) for t in (lagu.get("tag") or []) if str(t).strip()][:15]
    for t in ("lagu anak", "lagu anak indonesia", "kartun anak", "lagu anak-anak"):
        if t not in tag:
            tag.append(t)
    return {"jenis_video": "lagu", "tema": "anak", "kategori": kategori, "ide": ide, "judul": judul,
            "judul_video": str(lagu.get("judul_video") or f"{judul} | Lagu Anak Indonesia")[:95],
            "teks_sampul": str(lagu.get("teks_sampul") or judul)[:40],
            "pesan": str(lagu.get("pesan") or ""), "tokoh": tokoh[:5], "latar": latar, "bagian": bagian,
            "gaya_musik": gaya[0], "gaya_musik_en": gaya[1], "bpm": bpm,
            "deskripsi": str(lagu.get("deskripsi") or ""), "tag": tag,
            "caption": str(lagu.get("caption") or f"{judul} 🎶 #laguanak #laguanakindonesia #kartunanak")}


GERAK = ("tepuk", "lompat", "goyang", "lambai", "putar", "tunjuk", "jalan", "tidur")


def lirik_teks(lagu):
    """Lirik lengkap (untuk deskripsi YouTube)."""
    out = []
    for b in lagu["bagian"]:
        if b["baris"]:
            out.append(f"[{b['nama']}]\n" + "\n".join(b["baris"]))
    return "\n\n".join(out)


# ------------------------------------------------------------------ ElevenLabs Music
class SaldoMusikHabis(RuntimeError):
    pass


def siap():
    return bool(getattr(config, "ELEVENLABS_API_KEY", ""))


def _vokal(lagu, b):
    # nyanyian anak yang ENAK didengar: manis, hangat, tepat nada, artikulasi jelas, tidak melengking/teriak
    halus = "sweet warm in-tune singing, clear diction, soft and smooth, not shrill, not shouting"
    if b["penyanyi"] == ["semua"]:
        return f"group of happy children singing together in unison with a warm kids choir, {halus}"
    suara = [karakter.cari_anak(p).get("vokal", "cheerful child voice") for p in b["penyanyi"]]
    return " and ".join(suara) + (" singing as a duet" if len(suara) > 1 else " singing solo") + f", {halus}"


# arahan aransemen per bagian: lagu dibangun bertahap (bait tipis -> reff penuh -> reff akhir paling megah)
_ARAHAN = {
    "intro": "instrumental intro that plays the chorus melody hook, inviting and bright",
    "bait": "verse with lighter arrangement so the lead vocal is clear, steady groove",
    "reff": "full arrangement chorus, big catchy hook, layered kids backing vocals and harmonies, hand claps",
    "jembatan": "breakdown bridge, call-and-response vocals, claps and stomps building up into the chorus",
    "joget": "instrumental dance break, lead instrument plays a fun melody, groovy and energetic",
    "outro": "outro reprises the chorus hook softly then ends cleanly on a final tonic chord that rings out",
}


def _ringkas(rencana):
    """Cadangan kalau API menolak rencana yang terlalu panjang: gaya dipersingkat, isi lirik tetap."""
    pendek = lambda xs, n: [x[:90] for x in xs[:n]]
    return {"positive_global_styles": pendek(rencana["positive_global_styles"], 5),
            "negative_global_styles": pendek(rencana["negative_global_styles"], 8),
            "sections": [dict(sc, positive_local_styles=pendek(sc["positive_local_styles"], 2),
                              negative_local_styles=pendek(sc["negative_local_styles"], 2))
                         for sc in rencana["sections"]]}


def rencana_musik(lagu):
    tidur = lagu.get("kategori") == "tidur"
    nada = lagu.get("nada") or "C major"
    global_pos = [lagu["gaya_musik_en"], "Indonesian children's song sung in Bahasa Indonesia",
                  f"{lagu['bpm']} bpm steady tempo", f"in {nada}",
                  "professional studio production, polished radio-ready mix and master",
                  "lead vocal upfront, warm, sweet, intelligible and perfectly in tune",
                  "gentle on the ears, smooth balanced mix",
                  "simple memorable sing-along melody repeated across verses",
                  "calm, warm and soothing" if tidur else "happy, bright and friendly"]
    global_neg = ["explicit", "dark", "scary", "sad minor key", "aggressive", "heavy distortion", "screaming",
                  "adult romance", "rap", "heavy autotune", "English lyrics", "off-key", "out of tune",
                  "muddy mix", "lo-fi", "tape hiss", "noise", "mumbled lyrics", "spoken word",
                  "shrill vocals", "harsh high frequencies", "nasal vocals", "vocal strain", "clipping"]
    seksi = []
    jml_reff = sum(1 for b in lagu["bagian"] if b["jenis"] == "reff")
    ke_reff = 0
    ke_bait = 0
    for b in lagu["bagian"]:
        lokal = []
        jenis = b["jenis"]
        if b["baris"]:
            lokal.append(_vokal(lagu, b))
        elif jenis not in ("intro", "joget", "outro"):
            lokal.append("instrumental, no vocals")
        arah = _ARAHAN.get(jenis, "")
        if jenis == "bait":
            ke_bait += 1
            if ke_bait >= 2:
                arah = "verse with fuller groove than the first verse, bass and drums added, same melody as verse one"
        if jenis == "reff":
            ke_reff += 1
            if ke_reff == jml_reff and jml_reff >= 3 and not tidur:
                arah = "final chorus, biggest energy, key change up one step, extra harmonies, everyone sings loud and happy"
        if tidur:
            arah = arah.replace("full arrangement", "gentle full arrangement").replace("hand claps", "soft hums") \
                .replace("claps and stomps building up", "soft hums gently flowing").replace("groovy and energetic", "slow and dreamy")
        lokal.append(arah)
        seksi.append({"section_name": b["nama"][:60], "positive_local_styles": [x for x in lokal if x],
                      "negative_local_styles": ["vocals", "singing"] if not b["baris"] else ["off-key"],
                      "duration_ms": int(max(3000, min(120000, b["detik"] * 1000))),
                      "lines": b["baris"]})
    return {"positive_global_styles": global_pos, "negative_global_styles": global_neg, "sections": seksi}


def _bagi_multipart(r):
    """Jawaban /music/detailed: multipart/mixed (JSON + audio) atau JSON berisi audio base64."""
    ct = r.headers.get("content-type", "")
    meta, audio = {}, None
    if "multipart" in ct:
        msg = email.message_from_bytes(b"Content-Type: " + ct.encode() + b"\r\n\r\n" + r.content,
                                       policy=email.policy.default)
        for part in msg.iter_parts() if msg.is_multipart() else []:
            isi = part.get_payload(decode=True) or b""
            jenis = part.get_content_type()
            if "json" in jenis:
                try:
                    meta = json.loads(isi.decode("utf-8", "ignore"))
                except Exception:
                    pass
            elif jenis.startswith("audio") or jenis == "application/octet-stream" or len(isi) > 50_000:
                audio = isi
    elif "json" in ct:
        meta = r.json()
        a = meta.get("audio") or meta.get("audio_base64")
        if isinstance(a, str):
            audio = base64.b64decode(a)
    else:
        audio = r.content
    return meta, audio


def _kata_waktu(meta):
    """Cari daftar kata bertimestamp di metadata (nama kolom bisa berbeda-beda)."""
    hasil = []

    def jelajah(x):
        if isinstance(x, list) and x and all(isinstance(i, dict) for i in x[:3]):
            kunci = set(x[0])
            kt = next((k for k in ("word", "text", "token", "w") if k in kunci), None)
            ks = next((k for k in ("start_ms", "start", "start_time", "startTime", "start_s") if k in kunci), None)
            ke = next((k for k in ("end_ms", "end", "end_time", "endTime", "end_s") if k in kunci), None)
            if kt and ks:
                mentah = []
                for i in x:
                    try:
                        s = float(i[ks])
                        e = float(i.get(ke, s)) if ke else s
                    except Exception:
                        continue
                    mentah.append((str(i[kt]), s, e))
                ms = "ms" in ks or (mentah and max(m[1] for m in mentah) > 1000)   # satuan milidetik?
                hasil.extend((w, s / 1000, e / 1000) if ms else (w, s, e) for w, s, e in mentah)
                return True
        if isinstance(x, dict):
            for v in x.values():
                if jelajah(v):
                    return True
        if isinstance(x, list):
            for v in x:
                if jelajah(v):
                    return True
        return False

    jelajah(meta)
    return hasil


def _norm(k):
    return re.sub(r"[^a-z0-9]", "", k.lower())


def susun_waktu(lagu, kata=None):
    """Waktu mulai/selesai tiap baris lirik. Pakai timestamp kata dari ElevenLabs kalau ada & cocok,
    kalau tidak, perkiraan dari tempo (2 birama per baris)."""
    birama = 4 * _ketukan(lagu["bpm"])
    baris, t = [], 0.0
    for bi, b in enumerate(lagu["bagian"]):
        b["t0"], b["t1"] = round(t, 3), round(t + b["detik"], 3)
        n = len(b["baris"])
        if n:
            mulai = t + birama * 0.5
            per = (b["detik"] - birama) / n
            for i, teks in enumerate(b["baris"]):
                baris.append({"teks": teks, "bagian": bi, "penyanyi": b["penyanyi"],
                              "t0": round(mulai + i * per, 3), "t1": round(mulai + (i + 1) * per - 0.15, 3),
                              "kata": None})
        t += b["detik"]
    if kata:
        _cocokkan_kata(baris, kata)
    return baris


def _cocokkan_kata(baris, kata):
    """Sejajarkan kata lirik dengan kata bertimestamp (urut, toleran salah ketik/kata hilang)."""
    tk = [(_norm(w), s, e) for w, s, e in kata if _norm(w)]
    if len(tk) < 10:
        return
    j, cocok = 0, 0
    total = 0
    for br in baris:
        kata_br = [w for w in br["teks"].split() if _norm(w)]
        total += len(kata_br)
        waktu = []
        for w in kata_br:
            nw = _norm(w)
            ditemukan = None
            for k in range(j, min(j + 6, len(tk))):
                if tk[k][0] == nw or (len(nw) > 3 and (tk[k][0].startswith(nw[:4]) or nw.startswith(tk[k][0][:4]))):
                    ditemukan = k
                    break
            if ditemukan is not None:
                waktu.append((tk[ditemukan][1], tk[ditemukan][2]))
                j = ditemukan + 1
                cocok += 1
            else:
                waktu.append(None)
        br["_w"] = waktu
    if total == 0 or cocok / total < 0.6:
        for br in baris:
            br.pop("_w", None)
        return
    for br in baris:
        w = br.pop("_w")
        ada = [x for x in w if x]
        if len(ada) >= max(1, len(w) // 2):
            br["t0"], br["t1"] = round(ada[0][0], 3), round(ada[-1][1], 3)
            # kata yang tidak ketemu diisi rata di antaranya
            isi, terakhir = [], br["t0"]
            for i, x in enumerate(w):
                if x:
                    isi.append(x)
                    terakhir = x[1]
                else:
                    isi.append((terakhir, terakhir + 0.25))
            br["kata"] = [round(x[0], 3) for x in isi]


def nyanyikan(lagu, folder, lapor=print):
    """Minta ElevenLabs menyanyikan lagu. Hasil: (path_mp3, baris_berwaktu)."""
    if not siap():
        raise RuntimeError("Belum ada kunci ElevenLabs. Isi ELEVENLABS_API_KEY di Railway > Variables.")
    rencana = rencana_musik(lagu)
    lagu["rencana"] = rencana
    sebelum = kredit()
    lapor(f"🎤 Merekam lagu ({int(lagu['total_detik'] // 60)}:{int(lagu['total_detik'] % 60):02d}) dengan ElevenLabs Music…")
    body = {"composition_plan": rencana, "model_id": MODEL, "with_timestamps": True}
    terakhir = ""
    for coba in range(3):
        try:
            r = requests.post(f"{API}/music/detailed", headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                              params={"output_format": "mp3_44100_192"},
                              json={k: v for k, v in body.items() if not k.startswith("_")}, timeout=600)
        except requests.exceptions.RequestException as e:
            terakhir = f"{type(e).__name__}"
            time.sleep(10 * (coba + 1))
            continue
        if r.status_code == 200:
            meta, audio = _bagi_multipart(r)
            if not audio or len(audio) < 20_000:
                terakhir = "jawaban tanpa audio"
                continue
            path = folder / "lagu.mp3"
            path.write_bytes(audio)
            kata = _kata_waktu(meta)
            lagu["timestamp_asli"] = bool(kata)
            baris = susun_waktu(lagu, kata)
            _catat_biaya(lagu["total_detik"], sebelum)
            return path, baris
        teks = r.text[:300]
        if r.status_code in (401, 403):
            raise RuntimeError(f"Kunci ElevenLabs ditolak ({r.status_code}): {teks}")
        if r.status_code == 402 or "quota" in teks.lower() or "credits" in teks.lower():
            raise SaldoMusikHabis("Kredit ElevenLabs habis. Isi ulang / naikkan paket di elevenlabs.io › Subscription.")
        if r.status_code in (400, 422) and "with_timestamps" in teks and "with_timestamps" in body:
            body.pop("with_timestamps", None)
            continue
        if r.status_code in (400, 422) and "model" in teks.lower() and body.get("model_id") != "music_v1":
            body["model_id"] = "music_v1"   # model belum tersedia untuk akun ini
            continue
        if r.status_code in (400, 422) and not body.get("_ringkas") and \
                any(k in teks.lower() for k in ("style", "too long", "max", "length", "composition_plan")):
            body["composition_plan"] = _ringkas(rencana)   # rencana terlalu panjang -> versi ringkas
            body["_ringkas"] = True
            continue
        terakhir = f"HTTP {r.status_code}: {teks}"
        if r.status_code == 400 and ("terms" in teks.lower() or "copyright" in teks.lower() or "lyrics" in teks.lower()):
            raise RuntimeError(f"ElevenLabs menolak lirik: {teks}")
        time.sleep(15 * (coba + 1))
    raise RuntimeError(f"ElevenLabs Music gagal: {terakhir}")


# ------------------------------------------------------------------ kredit & biaya
def kredit():
    """(terpakai, batas, reset_unix) kredit ElevenLabs dari akun, atau None."""
    if not siap():
        return None
    try:
        r = requests.get(f"{API}/user/subscription", headers={"xi-api-key": config.ELEVENLABS_API_KEY}, timeout=20)
        if r.status_code != 200:
            return None
        d = r.json()
        return (int(d.get("character_count", 0)), int(d.get("character_limit", 0)),
                int(d.get("next_character_count_reset_unix") or 0), str(d.get("tier", "")))
    except Exception:
        return None


def _catat_biaya(detik, sebelum):
    try:
        import biaya
        sesudah = kredit()
        pakai = (sesudah[0] - sebelum[0]) if (sebelum and sesudah and sesudah[0] >= sebelum[0]) else None
        biaya.catat_musik(detik, pakai)
    except Exception as e:
        print("Catat biaya musik gagal:", e, flush=True)
