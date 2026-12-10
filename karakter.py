"""10 karakter tetap: sifat (untuk naskah), suara, dan bentuk kartunnya (untuk animasi).
Warna pakai kode hex. Ubah sesukamu."""
import json
import random

import config

KULIT = "#E8995F"
GARIS_DEF = "#1A1A1F"

KARAKTER = [
    {"nama": "Raka", "gemini": ("Puck", "remaja cowok heboh, ekspresif, suka lebay"), "sifat": "remaja 17 tahun, sok berani tapi ceroboh",
     "suara": ("jv-ID-DimasNeural", "+0Hz", "+4%"),
     "rupa": {"wajah": {"bentuk": "bulat", "mata": "besar", "alis": "tebal", "hidung": "titik", "mulut": 1.1, "ciri": ("plester",)},
              "kulit": "#C68A5E", "rambut": "jabrik", "warna_rambut": "#1B1B1F",
              "pakaian": "kaos", "baju": "#E0A92B", "celana": "#2E4A7D", "sepatu": "#C0392B"}},
    {"nama": "Sari", "gemini": ("Leda", "remaja cewek ceria, cepat panik, suaranya naik kalau kaget"), "sifat": "remaja 16 tahun, pintar tapi gampang kaget",
     "suara": ("id-ID-GadisNeural", "+0Hz", "+0%"),
     "rupa": {"wajah": {"bentuk": "telur", "mata": "bulu", "alis": "tipis", "hidung": "titik", "bibir": "#B4566A", "mulut": 0.9, "ciri": ("bintik",)},
              "kulit": "#D9A47A", "pipi": (236, 120, 140), "rambut": "panjang", "warna_rambut": "#1B1B1F", "bando": "#D63031",
              "pakaian": "seragam", "baju": "#ECECEC", "celana": "#6C7A89", "sepatu": "#2D3436"}},
    {"nama": "Bang Jali", "gemini": ("Fenrir", "abang ojol logat Betawi, kocak, heboh, suka ngeles"), "sifat": "driver ojol 30-an, gendut, kocak, suka ngeles",
     "suara_kunci": True, "suara": ("id-ID-ArdiNeural", "-8Hz", "-3%"),
     "rupa": {"wajah": {"bentuk": "lebar", "mata": "titik", "alis": "tebal", "hidung": "bulat", "mulut": 1.3, "ciri": ("jenggot", "tembem")},
              "kulit": "#B27448", "rambut": "pendek", "warna_rambut": "#1B1B1F", "helm": "#27AE60",
              "kumis": True, "gendut": True, "pakaian": "jaket_ojol", "baju": "#27AE60", "celana": "#34495E", "sepatu": "#2D3436"}},
    {"nama": "Mak Ijah", "gemini": ("Kore", "emak-emak galak dan cerewet, nada tinggi, ngomel cepat"), "sifat": "emak-emak galak pemilik kos, selalu bawa sapu",
     "suara": ("ms-MY-YasminNeural", "-6Hz", "+6%"),
     "rupa": {"wajah": {"bentuk": "bulat", "mata": "tajam", "alis": "miring", "hidung": "bulat", "bibir": "#A33440", "ciri": ("tahi_lalat",)},
              "kulit": "#BF8257", "rambut": "jilbab", "warna_rambut": "#8E44AD",
              "pakaian": "gamis", "baju": "#9B59B6", "celana": "#9B59B6", "sepatu": "#5D4037", "sapu": True, "gendut": True}},
    {"nama": "Pak RT Darto", "gemini": ("Algenib", "bapak-bapak sok berwibawa, suara berat, tapi gampang gemetar"), "sifat": "ketua RT sok berani padahal penakut",
     "suara_kunci": True, "suara": ("id-ID-ArdiNeural", "-18Hz", "-5%"),
     "rupa": {"wajah": {"bentuk": "kotak", "mata": "sayu", "alis": "menyatu", "hidung": "mancung", "mulut": 1.0, "ciri": ("keriput",)},
              "kulit": "#A86E45", "rambut": "peci", "warna_rambut": "#111111", "kumis": True, "sarung": "#2E5E8C",
              "gendut": True, "pakaian": "batik", "baju": "#8D6E63", "celana": "#3E2723", "sepatu": "#1B1B1F"}},
    {"nama": "Dodi", "gemini": ("Zephyr", "anak kecil polos dan kepo, suara imut dan cempreng"), "sifat": "anak 10 tahun, kepo, polos, suka nanya",
     "suara_kunci": True, "efek_suara": "anak", "suara": ("id-ID-ArdiNeural", "+40Hz", "+8%"),
     "rupa": {"wajah": {"bentuk": "kecil", "mata": "besar", "alis": "naik", "hidung": "titik", "gigi": True, "mulut": 0.8, "ciri": ("bintik",)},
              "kulit": "#CB9064", "pipi": (240, 140, 120), "rambut": "mangkok", "warna_rambut": "#16110D", "kacamata": True,
              "tas": "#2980B9", "kecil": True, "pakaian": "kaos_garis", "baju": "#E67E22", "celana": "#2C3E50", "sepatu": "#ECF0F1"}},
    {"nama": "Mbak Kunti", "gemini": ("Achernar", "hantu perempuan, suara lirih mendesah seram, kadang ketawa melengking"), "sifat": "hantu kuntilanak, seram tapi kadang baper dan lucu",
     "efek_suara": "kunti", "suara": ("su-ID-TutiNeural", "+10Hz", "-12%"),
     "rupa": {"helai": True, "sisi_tutup": 1, "wajah": {"bentuk": "lonjong", "mata": "hantu", "sklera": "#ECE8DE", "pupil_putih": True, "bukaan": 7.5, "rongga": 1.3, "air_mata_darah": True, "kulit_hantu": True, "mulut_hantu": True, "mulut": 0.9, "bibir_hantu": "#6E5A64"},
              "kulit": "#E6E9EE", "rambut": "kunti", "warna_rambut": "#0B0B0D", "hantu": "melayang",
              "baju": "#F4F4F4", "celana": "#F4F4F4", "sepatu": "#F4F4F4", "gaun": True}},
    {"nama": "Pocong Ucup", "gemini": ("Umbriel", "hantu pocong yang malah cengeng dan memelas, suara bergetar"), "sifat": "hantu pocong ceroboh, suka jatuh saat melompat",
     "efek_suara": "pocong", "suara": ("su-ID-JajangNeural", "-6Hz", "-4%"),
     "rupa": {"wajah": {"bentuk": "bulat", "mata": "hantu", "sklera": "#E2DED0", "pupil_putih": True, "bukaan": 7.0, "rongga": 1.5, "kulit_hantu": True, "mulut_hantu": True, "mulut": 0.8, "bibir_hantu": "#5E5A52"},
              "kulit": "#C9CED6", "rambut": "pocong", "warna_rambut": "#F2F2F2", "hantu": "lompat",
              "baju": "#F2F2F2", "celana": "#F2F2F2", "sepatu": "#F2F2F2", "pocong": True}},
    {"nama": "Tuyul Bobi", "gemini": ("Laomedeia", "tuyul kecil jahil, suara cempreng cepat dan cekikikan"), "sifat": "tuyul mungil botak bertelinga lancip, cuma pakai cawat putih, jahil, suka mencuri uang receh",
     "efek_suara": "tuyul", "suara": ("id-ID-GadisNeural", "+45Hz", "+12%"),
     "rupa": {"wajah": {"bentuk": "lebar", "mata": "hantu", "sklera": "#F2EEE0", "iris": "#C0141C", "iris_r": 6, "menyala": True, "bukaan": 10.5, "rongga": 0.35, "kulit_hantu": True, "urat": False, "mulut": 1.3, "gigi_tajam": True, "hidung": "titik"},
              "kulit": "#9AA5A6", "rambut": "botak", "warna_rambut": "#9AA5A6", "kuping": "runcing",
              "kecil": True, "skala": 0.48, "telanjang": True, "cawat": "#EFEBDD", "koin": True,
              "baju": "#9AA5A6", "celana": "#9AA5A6", "sepatu": "#9AA5A6"}},
    {"nama": "Nek Warsih", "gemini": ("Gacrux", "nenek tua misterius, suara serak, pelan, dan dalam"), "sifat": "nenek misterius yang tahu banyak cerita gaib",
     "efek_suara": "nenek", "suara": ("jv-ID-SitiNeural", "-20Hz", "-15%"),
     "rupa": {"wajah": {"bentuk": "telur", "mata": "sipit", "alis": "tipis", "hidung": "bulat", "mulut": 0.8, "ciri": ("keriput", "tahi_lalat")},
              "kulit": "#B98058", "rambut": "sanggul", "warna_rambut": "#D5D8DC", "tongkat": True,
              "pakaian": "kebaya", "baju": "#8E5B3A", "celana": "#5D4037", "sepatu": "#3E2723"}},
    {"nama": "Mas Gendeng", "gemini": ("Orus", "orang gila kampung yang kocak, ngomong ngawur, cepat lalu tiba-tiba pelan, suka ketawa sendiri"),
     "sifat": "orang gila kampung yang kucel dan bajunya robek-robek, ngomong ngawur, suka ketawa sendiri, tapi omongannya kadang malah benar",
     "suara": ("ms-MY-OsmanNeural", "+4Hz", "+8%"),
     "rupa": {"wajah": {"bentuk": "lonjong", "mata": "besar", "alis": "naik", "hidung": "bulat", "gigi": True, "mulut": 1.2,
                        "ciri": ("brewok", "kantung_mata")},
              "kulit": "#9C6440", "rambut": "gimbal", "warna_rambut": "#3B2A1E", "robek": True, "kotor": True,
              "sandal_jepit": True, "baju": "#9C9A7A", "celana": "#6B5B45", "sepatu": "#3F7FBF"}},
    {"nama": "Ustad Gopur", "gemini": ("Achird", "ustad gadungan sok berwibawa: suaranya dibuat-buat berat dan berwibawa ala penceramah, tapi langsung cempreng panik kalau setan muncul"),
     "sifat": "ustad gadungan yang sok sakti, selalu mengaku bisa mengusir setan dengan jurus dan mantra karangannya sendiri, tapi selalu gagal total dan malah kabur paling duluan (jangan pakai ayat Al-Qur'an atau doa asli, pakai mantra karangan yang lucu)",
     "suara": ("jv-ID-DimasNeural", "-6Hz", "-6%"),
     "rupa": {"wajah": {"bentuk": "lonjong", "mata": "sayu", "alis": "tebal", "hidung": "mancung", "mulut": 1.0,
                        "ciri": ("jenggot_lancip", "kumis_tipis", "tahi_lalat")},
              "kulit": "#A86B45", "rambut": "peci", "warna_rambut": "#F4F1E8", "tasbih": True, "sorban": "#FFFFFF",
              "pakaian": "koko", "baju": "#E6D8B8", "celana": "#2E4D3F", "sarung": "#2F6B4F", "sepatu": "#5D4037"}},
    {"nama": "Mbah Suro", "gemini": ("Charon", "dukun kampung tua Jawa: suara berat serak, pelan dan misterius, suka bergumam, tapi gampang panik dan latah"),
     "sifat": "dukun kampung nyentrik yang sok sakti; ritualnya aneh (kemenyan, kembang tujuh rupa, jampi-jampi karangan sendiri), ramalannya sering meleset dan malah bikin masalah makin kacau (jangan pakai doa atau ayat agama asli)",
     "suara": ("jv-ID-DimasNeural", "-22Hz", "-14%"),
     "rupa": {"wajah": {"bentuk": "lonjong", "mata": "tajam", "alis": "tebal", "hidung": "mancung", "mulut": 0.9,
                        "ciri": ("jenggot_panjang", "keriput", "kantung_mata")},
              "kulit": "#8D5A3B", "rambut": "blangkon", "warna_rambut": "#6B3E1F", "kumis": True, "warna_kumis": "#E6E6E2",
              "dupa": True, "akik": True, "pakaian": "beskap", "baju": "#1E1B18", "celana": "#3E2A1C",
              "sarung": "#6B4423", "sepatu": "#3E2723"}},
    {"nama": "Kuyang", "sifat": "hantu kepala terbang dari Kalimantan, rambut panjang, ekor cahaya merah, mengincar ibu hamil dan bayi",
     "gemini": ("Despina", "hantu perempuan berbisik serak, mendesis, lalu tertawa melengking panjang"),
     "efek_suara": "kuyang", "suara": ("ms-MY-YasminNeural", "+8Hz", "-15%"), "bisa_utama": False,
     "rupa": {"helai": True, "sisi_tutup": -1, "wajah": {"bentuk": "lonjong", "mata": "hantu", "sklera": "#E4D5C2", "iris": "#C0141C", "menyala": True, "bukaan": 7.0, "rongga": 1.3, "air_mata_darah": True, "kulit_hantu": True, "mulut_hantu": True, "gigi_runcing": True, "darah_mulut": True, "bibir_hantu": "#6A3E48"},
              "kulit": "#D5DAE0", "rambut": "kunti", "warna_rambut": "#08080A", "hantu": "melayang",
              "kepala_terbang": True, "baju": "#D5DAE0", "celana": "#D5DAE0", "sepatu": "#D5DAE0"}},
    {"nama": "Genderuwo", "sifat": "makhluk raksasa berbulu hitam, mata merah, suka menyamar dan menakut-nakuti",
     "gemini": ("Enceladus", "makhluk besar bersuara sangat berat, menggeram, napas berat"),
     "efek_suara": "genderuwo", "suara": ("su-ID-JajangNeural", "-30Hz", "-15%"), "bisa_utama": False,
     "rupa": {"wajah": {"bentuk": "lebar", "mata": "hantu", "sklera": "#D8C9A8", "iris": "#E0201E", "iris_r": 6, "menyala": True, "bukaan": 5.5, "rongga": 1.6, "kulit_hantu": True, "urat": False, "mulut_hantu": True, "taring_hantu": True, "gigi_runcing": True, "mulut": 1.3, "bibir_hantu": "#3A2A24"},
              "kulit": "#3A2A22", "rambut": "gimbal", "warna_rambut": "#1C130F", "hantu": "jalan",
              "besar": True, "gendut": True, "bulu": True, "taring": True,
              "baju": "#2B1E18", "celana": "#2B1E18", "sepatu": "#1C130F"}},
    {"nama": "Wewe Gombel", "sifat": "hantu nenek tinggi berambut panjang kusut yang suka menculik anak nakal",
     "gemini": ("Vindemiatrix", "nenek hantu, suara serak, pelan, membujuk dengan nada mengerikan"),
     "efek_suara": "wewe", "suara": ("jv-ID-SitiNeural", "-28Hz", "-20%"), "bisa_utama": False,
     "rupa": {"helai": True, "sisi_tutup": 1, "wajah": {"bentuk": "lonjong", "mata": "hantu", "sklera": "#E2D6B6", "iris": "#C9A227", "iris_r": 4.5, "menyala": True, "bukaan": 6.0, "rongga": 1.4, "kulit_hantu": True, "mulut_hantu": True, "mulut": 1.1, "bibir_hantu": "#5E4E4A", "ciri": ("keriput",)},
              "kulit": "#B9AFA6", "rambut": "kunti", "warna_rambut": "#8F8F8F", "hantu": "melayang",
              "besar": True, "gaun": True, "baju": "#2E2626", "celana": "#2E2626", "sepatu": "#2E2626"}},
    {"nama": "Banaspati", "sifat": "hantu bola api berwajah yang terbang mengejar orang di malam hari",
     "gemini": ("Alnilam", "makhluk api, suara menggelegar berdesis seperti api"),
     "efek_suara": "api", "suara": ("ms-MY-OsmanNeural", "-20Hz", "-10%"), "bisa_utama": False,
     "rupa": {"wajah": {"bentuk": "bulat", "mata": "hantu", "sklera": "#FFE9A8", "iris": "#FF6A00", "menyala": True, "bukaan": 7.0, "rongga": 1.6, "urat_mata": False, "mulut_hantu": True, "gigi_runcing": True, "mulut": 1.2, "bibir_hantu": "#8A2A08"},
              "kulit": "#FF7A1A", "rambut": "botak", "warna_rambut": "#FF7A1A", "hantu": "melayang",
              "bola_api": True, "baju": "#FF7A1A", "celana": "#FF7A1A", "sepatu": "#FF7A1A"}},
    {"nama": "Babi Ngepet", "sifat": "orang pesugihan yang menjelma babi berjubah hitam untuk mencuri uang",
     "gemini": ("Algieba", "makhluk licik, suara mendengus dan berbisik serakah"),
     "efek_suara": "babi", "suara": ("jv-ID-DimasNeural", "-14Hz", "+0%"), "bisa_utama": False,
     "rupa": {"wajah": {"bentuk": "lebar", "mata": "hantu", "sklera": "#E6D2C0", "iris": "#2A0E0E", "iris_r": 4, "bukaan": 4.5, "rongga": 0.9, "hidung": "babi", "mulut_hantu": True, "gigi_runcing": True, "bibir_hantu": "#8A4E58"},
              "kulit": "#3E3438", "rambut": "botak", "warna_rambut": "#3E3438", "hantu": "melayang",
              "kuping_babi": True, "gaun": True, "baju": "#121214", "celana": "#121214", "sepatu": "#121214"}},
    {"nama": "Leak", "sifat": "hantu kepala terbang dari Bali, mata melotot, lidah menjulur, taring tajam",
     "gemini": ("Rasalgethi", "makhluk gaib Bali, suara berat bergema dan tertawa mengerikan"),
     "efek_suara": "leak", "suara": ("su-ID-JajangNeural", "-18Hz", "-12%"), "bisa_utama": False,
     "rupa": {"wajah": {"bentuk": "bulat", "mata": "hantu", "sklera": "#F0E6D2", "iris": "#B0141A", "iris_r": 6, "menyala": True, "bukaan": 11.0, "rongga": 1.2, "kulit_hantu": True, "mulut_hantu": True, "lidah_panjang": True, "taring_hantu": True, "gigi_runcing": True, "mulut": 1.3, "bibir_hantu": "#5A3038"},
              "kulit": "#C9B39C", "rambut": "gimbal", "warna_rambut": "#E6E6E6", "hantu": "melayang",
              "kepala_terbang": True, "taring": True, "baju": "#C9B39C", "celana": "#C9B39C", "sepatu": "#C9B39C"}},
    {"nama": "Vampir China", "sifat": "mayat hidup (jiangshi) gendut berperut buncit, jubah pejabat Qing, jimat kuning di dahi, melompat dengan tangan lurus ke depan",
     "gemini": ("Iapetus", "mayat hidup, suara serak tercekik, menggeram pelan dan berat"),
     "efek_suara": "vampir", "suara": ("ms-MY-OsmanNeural", "-26Hz", "-18%"), "bisa_utama": False,
     "rupa": {"wajah": {"bentuk": "bulat_besar", "mata": "realis_merah", "alis": "realis", "hidung": "realis",
                        "realis": True, "mulut_realis": True,
                        "ciri": ("dagu_ganda", "tahi_lalat_dagu")},
              "besar": True, "lebar_badan": 124, "perut_lebar": 1.14, "lengan_tebal": 1.6, "jam_tangan": True,
              "kacamata": "kotak", "poni": True,
              "kulit": "#D3A27F", "rambut": "topi_qing", "warna_rambut": "#141414", "hantu": "lompat",
              "gendut": True, "perut": True, "lencana": True, "jimat": "samping", "tangan_lurus": True,
              "gaun": True, "taring": True, "baju": "#1F3B4D", "celana": "#1F3B4D", "sepatu": "#111111"}},
]

_STATE = config.DATA_DIR / "giliran_karakter.json"

# Pendongeng untuk cerita legenda (hanya suara, tidak tampil di layar)
NARATOR = {"nama": "Narator", "sifat": "pendongeng", "narator": True,
           "gemini": ("Sadaltager", "pendongeng Indonesia yang hangat, dramatis, dan penuh penghayatan"),
           "suara": ("id-ID-ArdiNeural", "-4Hz", "-6%"), "rupa": {}}

SEMENTARA = []   # tokoh khusus cerita legenda (dibuat AI, berlaku untuk 1 video)

SUARA_GEMINI = {   # untuk tokoh legenda: suara yang belum dipakai tokoh tetap didahulukan
    # hanya suara yang TIDAK dipakai tokoh tetap, jadi tokoh legenda tidak pernah sama suaranya
    "pria": ["Schedar", "Zubenelgenubi", "Sadachbia"],
    "wanita": ["Aoede", "Sulafat", "Callirrhoe", "Autonoe", "Erinome", "Pulcherrima"],
}
RAMBUT = ("jabrik", "pendek", "panjang", "mangkok", "sanggul", "peci", "jilbab", "botak", "blangkon", "kunti",
          "gimbal", "topi_qing")


def daftarkan_sementara(daftar):
    """Daftarkan tokoh buatan AI (untuk legenda). Nilai yang aneh diganti nilai aman."""
    import boneka
    import re as _re
    SEMENTARA.clear()
    warna = lambda v, d: v if isinstance(v, str) and _re.fullmatch(r"#[0-9a-fA-F]{6}", v.strip()) else d
    for i, t in enumerate(daftar or []):
        nama = str(t.get("nama") or "").strip()[:30]
        if not nama or cari(nama, tanpa_sementara=True):
            continue
        r = t.get("rupa") or {}
        jk = "wanita" if str(t.get("jenis_kelamin", "")).lower().startswith(("w", "p", "f")) and \
             not str(t.get("jenis_kelamin", "")).lower().startswith("pria") else "pria"
        pakai = {k["gemini"][0] for k in SEMENTARA}
        voice = t.get("suara") if t.get("suara") in sum(SUARA_GEMINI.values(), []) and t.get("suara") not in pakai else \
            next((v for v in SUARA_GEMINI[jk] if v not in pakai), SUARA_GEMINI[jk][i % len(SUARA_GEMINI[jk])])
        rupa = {
            "kulit": warna(r.get("kulit"), KULIT),
            "rambut": r.get("rambut") if r.get("rambut") in RAMBUT else ("panjang" if jk == "wanita" else "pendek"),
            "warna_rambut": warna(r.get("warna_rambut"), "#1B1B1F"),
            "baju": warna(r.get("baju"), "#8E5B3A"),
            "celana": warna(r.get("celana"), "#5D4037"),
            "sepatu": warna(r.get("sepatu"), "#3E2723"),
        }
        acak = random.Random(nama)  # wajah khas per nama tokoh legenda
        rupa["wajah"] = {
            "bentuk": acak.choice(["bulat", "lonjong", "lebar", "telur", "kotak"]),
            "mata": "tajam" if rupa.get("taring") else acak.choice(["titik", "besar", "sayu", "bulu" if jk == "wanita" else "tajam"]),
            "alis": acak.choice(["tebal", "tipis", "miring", "naik"]) if jk == "pria" else acak.choice(["tipis", "naik"]),
            "hidung": acak.choice(["titik", "bulat", "mancung"]),
            "bibir": "#B03A48" if jk == "wanita" else GARIS_DEF,
            "ciri": tuple(x for x in (("keriput",) if r.get("tongkat") else ()) +
                          (("jenggot",) if jk == "pria" and acak.random() < 0.3 else ())),
        }
        for flag in ("mahkota", "kumis", "gendut", "kecil", "besar", "tanduk", "taring", "tongkat", "gaun"):
            if r.get(flag):
                rupa[flag] = True
        SEMENTARA.append({
            "nama": nama, "sifat": str(t.get("sifat", ""))[:80], "sementara": True,
            "gemini": (voice, str(t.get("watak_suara") or t.get("sifat") or "tokoh legenda")[:120]),
            "suara": ("id-ID-GadisNeural" if jk == "wanita" else "id-ID-ArdiNeural",
                      "-15Hz" if rupa.get("besar") else "+0Hz", "+0%"),
            "rupa": rupa,
        })
    for i, k in enumerate(SEMENTARA):
        jadikan_realis(k, i)
    # gambar tokoh lama di cache harus dibuang (nama bisa sama, rupa beda)
    for fn in (boneka.badan, boneka._lengan_dasar, boneka._kaki_dasar, boneka._putar):
        fn.cache_clear()


def cari(nama, tanpa_sementara=False):
    nama = str(nama or "").lower().strip()
    if not nama:
        return None
    if nama in ("narator", "narrator", "pendongeng"):
        return NARATOR
    semua = KARAKTER + ([] if tanpa_sementara else SEMENTARA)
    for k in semua + list(globals().get("ANAK", [])) + list(globals().get("WARGA_3D", [])):
        if nama == k["nama"].lower():          # tokoh lagu anak & warga 3D dicari terpisah (bukan pemeran cerita biasa)
            return k
    for k in semua:   # nama lama tokoh yang sudah diganti pengguna tetap dikenali
        if k.get("nama_asli") and nama == k["nama_asli"].lower():
            return k
    w3 = cari_3d(nama)          # warga Kisah 3D ("Pak Wiryo" -> Juragan Wiryo) sebelum sebutan umum
    if w3:
        return w3
    # sebutan umum dari naskah AI ("Nenek", "Kakek", "Emak", "Kuntilanak"...) -> tokoh yang tepat,
    # supaya suaranya sesuai (nenek = suara perempuan tua, bukan suara tokoh utama laki-laki)
    for kata, target in ALIAS:
        if nama == kata or nama.startswith(kata + " ") or nama.endswith(" " + kata):
            t = next((k for k in semua if k["nama"] == target or k.get("nama_asli") == target), None)
            if t:
                return t
    for k in semua:
        if nama in k["nama"].lower() or k["nama"].lower().split()[-1] in nama:
            return k
    return None


ALIAS = [   # (sebutan, nama tokoh)
    ("nenek", "Nek Warsih"), ("nek", "Nek Warsih"), ("mbah putri", "Nek Warsih"), ("eyang putri", "Nek Warsih"),
    ("oma", "Nek Warsih"), ("nini", "Nek Warsih"), ("simbah", "Mbah Suro"), ("kakek", "Mbah Suro"),
    ("mbah", "Mbah Suro"), ("eyang", "Mbah Suro"), ("dukun", "Mbah Suro"), ("opa", "Mbah Suro"),
    ("emak", "Mak Ijah"), ("mak", "Mak Ijah"), ("ibu kos", "Mak Ijah"), ("ibu", "Mak Ijah"), ("bu", "Mak Ijah"),
    ("pak rt", "Pak RT Darto"), ("pak", "Pak RT Darto"), ("bapak", "Pak RT Darto"),
    ("ojol", "Bang Jali"), ("abang", "Bang Jali"), ("bang", "Bang Jali"),
    ("adik", "Dodi"), ("bocah", "Dodi"), ("anak kecil", "Dodi"),
    ("kuntilanak", "Mbak Kunti"), ("kunti", "Mbak Kunti"), ("pocong", "Pocong Ucup"), ("tuyul", "Tuyul Bobi"),
    ("ustad", "Ustad Gopur"), ("ustadz", "Ustad Gopur"), ("orang gila", "Mas Gendeng"),
    ("wewe", "Wewe Gombel"), ("genderuwo", "Genderuwo"), ("vampir", "Vampir China"), ("jiangshi", "Vampir China"),
]

EFEK_SETAN = {"tuyul", "kunti", "pocong", "kuyang", "genderuwo", "wewe", "api", "babi", "leak", "vampir"}


def adalah_setan(k):
    """True untuk tokoh hantu/setan (kunti, pocong, tuyul, dll)."""
    r = k.get("rupa") or {}
    return bool(r.get("hantu") or k.get("efek_suara") in EFEK_SETAN or r.get("pocong") or r.get("kepala_terbang")
                or r.get("bola_api"))


def pilih_utama(nama=None):
    """Kalau nama tidak diisi, karakter utama digilir supaya semua kebagian."""
    if nama and cari(nama):
        return cari(nama)
    # pilihan acak/giliran: setan TIDAK PERNAH jadi tokoh utama (tetap bisa dipilih manual)
    calon = [k for k in KARAKTER if k.get("bisa_utama", True) and not adalah_setan(k)]
    try:
        i = json.loads(_STATE.read_text())["i"]
    except Exception:
        i = random.randrange(len(calon))
    _STATE.write_text(json.dumps({"i": (i + 1) % len(calon)}))
    return calon[i % len(calon)]


# ciri khas cara bicara tiap tokoh (logat + kalimat andalan) supaya tiap tokoh terasa beda & ikonik
CIRI_BICARA = {
    "Raka": "gaul anak muda, sok berani padahal penakut; andalan: \"Santai, bro, aman... EH EH EH APAAN TUH!\"",
    "Sari": "cerdas dan logis, suka menjelaskan; andalan: \"Secara logika ya...\" lalu logikanya kalah",
    "Bang Jali": "logat Betawi (aye, ente, kagak, ngapa); andalan: \"Sabar, Cing, ini mah cobaan!\"",
    "Mak Ijah": "emak galak cerewet tukang gosip; andalan: \"Astagfirullah! Mak sabet pakai sapu nih!\"",
    "Pak RT Darto": "bapak resmi lebay pakai bahasa pengumuman; andalan: \"Atas nama ketenteraman warga RT 03!\"",
    "Dodi": "anak polos jujur kebablasan; andalan: \"Kata Mama...\" dan \"Auto...!\"",
    "Mbak Kunti": "hantu baper suka curhat soal jomblo; ketawa khas \"Hihihihi...\" lalu tiba-tiba nangis",
    "Pocong Ucup": "pocong melas yang selalu minta tolong; andalan: \"Tolong lepasin talinya dong...\"",
    "Tuyul Bobi": "cempreng, mata duitan; andalan: \"Duit... duit... duit!\", takut kepiting",
    "Nek Warsih": "logat Jawa medok (le, nduk, wis, ojo); andalan: \"Wis tak bilangin, ojo ngeyel...\"",
    "Mas Gendeng": "ngomong ngelantur tapi sering paling benar; ketawa \"Hehehe...\" dan pantun aneh",
    "Ustad Gopur": "sok berwibawa; andalan: \"Jurus pamungkas Gopur!\" lalu gagal dan kabur paling duluan",
    "Mbah Suro": "logat Jawa medok, bergumam misterius; andalan: \"Hmmm... Mbah wis weruh kabeh...\" lalu ramalannya salah total",
    "Genderuwo": "suara berat, jarang bicara, menggeram \"Hmmmm...\"",
    "Wewe Gombel": "nenek manis yang menyeramkan; andalan: \"Cu... sini sama Nenek...\"",
    "Kuyang": "melengking, suka mengancam tapi gampang panik",
    "Banaspati": "pemarah panas; andalan: \"Panas! Panas! Minggir!\"",
    "Babi Ngepet": "panik terus; andalan: \"Jangan tiup lilinnya!\"",
    "Leak": "tawa melengking menyeramkan, logat Bali sedikit",
}


def daftar_teks(tanpa_setan=False):
    baris = []
    for n, k in enumerate([k for k in KARAKTER if not (tanpa_setan and adalah_setan(k))]):
        ciri = k.get("ciri_bicara") or CIRI_BICARA.get(k["nama"])
        baris.append(f"{n+1}. {k['nama']} — {k['sifat']}" + (f" | CIRI BICARA: {ciri}" if ciri else ""))
    return "\n".join(baris)


WATAK_NARATOR = {
    "kisah": "pendongeng kisah desa yang hangat dan menyentuh, tempo tenang, penuh penghayatan, kadang lirih saat sedih",
    "fakta": "pembawa acara pengetahuan yang antusias, ceria, dan bikin penasaran, seperti host acara sains anak",
    "horor": "pendongeng horor bersuara dalam dan misterius, kadang berbisik, membuat merinding",
    "kisah-kartun": "pendongeng kisah kampung yang hangat dan jenaka, tempo santai, lirih saat haru, ceria saat lucu",
    "lucu": "narator komedi yang heboh dan jenaka seperti pembawa acara lawak, banyak penekanan lucu",
    "horor-lucu": "narator dramatis yang sok seram tapi kocak, suka berlebihan lalu menahan tawa",
    "legenda": "pendongeng Indonesia yang hangat, dramatis, dan penuh penghayatan",
    "wonogiri": "pendongeng misteri Jawa yang pelan, dalam, dan membuat penasaran",
}


def atur_narator(tema):
    """Gaya suara narator mengikuti tema (warna suaranya tetap sama)."""
    NARATOR["gemini"] = (NARATOR["gemini"][0], WATAK_NARATOR.get(tema, WATAK_NARATOR["legenda"]))


# ================================================================ GAYA REALISTIS
BUKAAN = {"besar": 12.0, "bulu": 11.6, "sayu": 10.0, "tajam": 10.4, "sipit": 10.0, "titik": 11.0,
          "nakal": 10.8, "kecil": 10.4, "kosong": 11.0}   # mata terbuka lebar (tidak sipit)
IRIS = ("#2A1A12", "#32200F", "#24160E", "#3A2416", "#2E1C12")   # cokelat tua khas Indonesia


def jadikan_realis(k, i=0):
    """Ubah wajah kartun tokoh manusia jadi semi-realistis (mata beriris, alis helai, hidung & bibir asli),
    tapi tetap mempertahankan ciri khas masing-masing (bentuk muka, kacamata, tahi lalat, kumis, dll)."""
    r = k["rupa"]
    w = r.setdefault("wajah", {})
    if r.get("hantu") or w.get("mulut_seram") or w.get("mulut_hantu") or \
            str(w.get("mata", "")).startswith(("seram", "realis", "melotot", "hantu", "imut")):
        return
    mata = w.get("mata", "titik")
    w["bukaan"] = BUKAAN.get(mata, 11.0)
    w["bulu_mata"] = mata == "bulu" or w.get("bulu_mata", False)
    w["iris"] = IRIS[i % len(IRIS)]
    w["mata"] = "realis"
    alis = w.get("alis", "tipis")
    w["alis"] = {"tebal": "realis", "tipis": "realis_tipis"}.get(alis, alis)   # menyatu/miring/naik tetap khas
    if w.get("hidung") not in ("babi",):
        w["hidung"] = "nusantara"   # hidung khas orang Indonesia
    # bibir berwarna hanya kalau tokoh memang punya
    w["mulut_realis"] = bool(w.get("bibir") and w["bibir"] != GARIS_DEF)
    muda = r.get("kecil") or any(x in k.get("sifat", "") for x in ("remaja", "anak", "tahun"))
    w["realis"] = "halus" if muda else True


def terapkan_realis():
    import config
    if not getattr(config, "GAYA_REALIS", True):
        return
    for i, k in enumerate(KARAKTER):
        jadikan_realis(k, i)


terapkan_realis()


# ================================================================ PEMERAN LAGU ANAK
# Tokoh kartun anak bergaya imut (mata besar berkilau). "vokal" = gaya suara nyanyian untuk ElevenLabs Music.
ANAK = [
    {"nama": "Kiki", "sifat": "anak perempuan 6 tahun, ceria, suka menyanyi dan menari",
     "vokal": "sweet bright little girl voice (about 6 years old)",
     "suara": ["id-ID-GadisNeural", "+30Hz", "+0%"], "gemini": ["Leda", "anak perempuan ceria"],
     "rupa": {"wajah": {"bentuk": "bulat_besar", "mata": "imut", "alis": "tipis", "hidung": "titik", "mulut": 0.8,
                        "bulu_mata": True, "iris": "#7A4A22"},
              "kulit": "#EDBE95", "pipi": [255, 130, 150], "rambut": "kuncir_dua", "warna_rambut": "#3A2216",
              "ikat": "#FF5E8A", "pakaian": "kaos", "baju": "#FFD23F", "rok": "#FF7AA8", "celana": "#FF7AA8",
              "sepatu": "#FF5E8A"}},
    {"nama": "Bima", "sifat": "anak laki-laki 7 tahun, aktif, suka melompat dan bercanda",
     "vokal": "cheerful energetic young boy voice (about 7 years old)",
     "suara": ["id-ID-ArdiNeural", "+40Hz", "+5%"], "gemini": ["Puck", "anak laki-laki aktif"],
     "rupa": {"wajah": {"bentuk": "bulat_besar", "mata": "imut", "alis": "naik", "hidung": "titik", "mulut": 0.8,
                        "gigi": True, "iris": "#5A3418"},
              "kulit": "#D9A273", "pipi": [245, 140, 120], "rambut": "poni_anak", "warna_rambut": "#1E1410",
              "pakaian": "kaos_garis", "baju": "#3DA5FF", "celana": "#2C3E50", "sepatu": "#FFFFFF"}},
    {"nama": "Lala", "sifat": "anak perempuan 5 tahun, lucu, polos, suka binatang",
     "vokal": "tiny cute high-pitched little girl voice (about 5 years old)",
     "suara": ["id-ID-GadisNeural", "+45Hz", "+0%"], "gemini": ["Aoede", "anak kecil lucu"],
     "rupa": {"wajah": {"bentuk": "bulat_besar", "mata": "imut", "alis": "tipis", "hidung": "titik", "mulut": 0.8,
                        "bulu_mata": True, "iris": "#4A2A14"},
              "kulit": "#C98E62", "pipi": [250, 120, 140], "rambut": "bob", "warna_rambut": "#24160E",
              "bando": "#9B59B6", "pakaian": "kaos", "baju": "#2ECC71", "rok": "#9B59B6", "celana": "#9B59B6",
              "sepatu": "#F1C40F"}},
    {"nama": "Dafa", "sifat": "anak laki-laki 5 tahun, gembul, doyan makan, lucu",
     "vokal": "playful chubby little boy voice, slightly husky and funny",
     "suara": ["id-ID-ArdiNeural", "+30Hz", "+0%"], "gemini": ["Fenrir", "anak gembul lucu"],
     "rupa": {"wajah": {"bentuk": "lebar", "mata": "imut", "alis": "tebal", "hidung": "titik", "mulut": 0.9,
                        "iris": "#3E2412"},
              "kulit": "#E0A877", "pipi": [250, 130, 110], "rambut": "mangkok", "warna_rambut": "#2A1A10",
              "gendut": True, "pakaian": "kaos", "baju": "#FF6B3D", "celana": "#1F6FB2", "sepatu": "#2D3436"}},
    {"nama": "Kak Nina", "sifat": "kakak perempuan 17 tahun, ramah, pemandu acara, suka mengajak bernyanyi",
     "vokal": "warm friendly young woman voice, kids TV presenter, clear and gentle",
     "suara": ["id-ID-GadisNeural", "+0Hz", "+0%"], "gemini": ["Kore", "kakak ramah pemandu acara anak"],
     "rupa": {"wajah": {"bentuk": "telur", "mata": "imut", "alis": "tipis", "hidung": "titik", "mulut": 0.9,
                        "bulu_mata": True, "iris": "#5B3820"},
              "kulit": "#E6B28A", "pipi": [245, 140, 150], "rambut": "panjang", "warna_rambut": "#2B1A10",
              "bando": "#FF8FB1", "pakaian": "kaos", "baju": "#8E7CFF", "rok": "#FFB347", "celana": "#FFB347",
              "sepatu": "#FFFFFF"}},
]
for _k in ANAK:   # TIDAK dimasukkan ke KARAKTER supaya cerita horor/lucu tidak memakai tokoh anak ini
    _k["tampilan"] = _k["sifat"]


def cari_anak(nama):
    n = str(nama or "").lower().strip()
    for k in ANAK:
        if n == k["nama"].lower() or (len(n) >= 3 and n in k["nama"].lower()):
            return k
    return None


def daftar_anak_teks():
    return "\n".join(f"- {k['nama']}: {k['sifat']}" for k in ANAK)


# ================================================================ PEMERAN "KISAH 3D" (warga desa gaya 3D)
try:
    import warga3d as _w3d
    WARGA_3D = [dict(w, rupa={"kecil": w.get("umur") == "anak", "skala": w.get("skala")} if w.get("umur") == "anak"
                     else {}, gaya3d=True) for w in _w3d.WARGA]
except Exception as _e:
    WARGA_3D = []
    print("warga3d tidak tersedia:", _e, flush=True)
_STATE_3D = config.DATA_DIR / "utama_3d.json"


def pilih_utama_3d(nama=None):
    if nama:
        k = next((w for w in WARGA_3D if w["nama"].lower() == str(nama).lower()), None)
        if k:
            return k
    calon = [w for w in WARGA_3D if w.get("umur") != "anak"] or WARGA_3D
    try:
        i = json.loads(_STATE_3D.read_text())["i"]
    except Exception:
        i = random.randrange(len(calon))
    try:
        _STATE_3D.write_text(json.dumps({"i": (i + 1) % len(calon)}))
    except Exception:
        pass
    return calon[i % len(calon)]


def cari_3d(nama):
    """Cari hanya di antara warga Kisah 3D (exact, sebagian nama, atau nama belakang)."""
    n = str(nama or "").lower().strip()
    if len(n) < 3:
        return None
    for w in globals().get("WARGA_3D", []):
        if n == w["nama"].lower():
            return w
    for w in globals().get("WARGA_3D", []):
        akhir = w["nama"].lower().split()[-1]
        if (len(n) >= 4 and n in w["nama"].lower()) or (len(akhir) >= 4 and akhir in n.split()):
            return w
    return None


def daftar_teks_3d():
    return "\n".join(f"{n + 1}. {w['nama']} — {w['sifat']}" + (f" (hubungan: {w['hubungan']})" if w.get("hubungan") else "")
                     for n, w in enumerate(WARGA_3D))
