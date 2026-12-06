"""Kreasi pengguna: karakter dari foto, ganti nama tokoh, dan tema buatan sendiri.
Semua disimpan di DATA_DIR/kreasi.json supaya tetap ada setelah bot restart."""
import json
import random
import re
import threading

import config
import karakter

FILE = config.DATA_DIR / "kreasi.json"
_kunci = threading.Lock()
DASAR_TEMA = {"horor": "👻 Horor", "lucu": "😂 Lucu", "horor-lucu": "🤡 Horor Lucu"}
MAKS_KARAKTER = 20
MAKS_TEMA = 12
_ASLI = {}   # nama bawaan asli -> objek karakter (untuk ganti nama)


def _baca():
    try:
        d = json.loads(FILE.read_text())
    except Exception:
        d = {}
    d.setdefault("karakter", [])
    d.setdefault("nama", {})
    d.setdefault("tema", {})
    return d


def _tulis(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(FILE)


def _bersihkan_cache():
    try:
        import boneka
        for fn in (boneka.badan, boneka._lengan_dasar, boneka._kaki_dasar, boneka._putar):
            fn.cache_clear()
    except Exception:
        pass


def nama_valid(nama):
    nama = re.sub(r"\s+", " ", str(nama or "")).strip()
    if not (2 <= len(nama) <= 20) or not re.fullmatch(r"[A-Za-z0-9 .'\-]+", nama):
        return None
    if nama.lower() in ("narator", "narrator", "pendongeng", "acak", "giliran"):
        return None
    return nama


# ================================================================ TERAPKAN SAAT BOT MULAI
def muat():
    """Pasang karakter buatan pengguna & nama baru ke daftar karakter. Aman dipanggil berulang."""
    with _kunci:
        d = _baca()
        if not _ASLI:
            for k in karakter.KARAKTER:
                _ASLI[k["nama"]] = k
        # buang karakter buatan lama dari daftar lalu pasang ulang
        karakter.KARAKTER[:] = [k for k in karakter.KARAKTER if not k.get("buatan")]
        for k in _ASLI.values():                 # kembalikan nama asli dulu
            k["nama"] = k.get("nama_asli", k["nama"])
        for i, k in enumerate(d["karakter"]):
            k = dict(k)
            k["buatan"] = True
            k["gemini"] = tuple(k.get("gemini") or ("Schedar", "bicara santai"))
            k["suara"] = tuple(k.get("suara") or ("id-ID-ArdiNeural", "+0Hz", "+0%"))
            karakter.jadikan_realis(k, i + 3)
            karakter.KARAKTER.append(k)
        for asli, baru in d["nama"].items():
            k = _ASLI.get(asli)
            if k and nama_valid(baru):
                k.setdefault("nama_asli", asli)
                k["nama"] = baru
        _bersihkan_cache()


def daftar_buatan():
    return [k for k in karakter.KARAKTER if k.get("buatan")]


# ================================================================ KARAKTER DARI FOTO
PROMPT_FOTO = """Kamu desainer karakter animasi kartun 2.5D semi-realistis. Lihat foto orang ini lalu buat
deskripsi tampilannya supaya karakter kartunnya MIRIP dengan orang di foto. Jangan menilai siapa orangnya,
cukup ciri visual. Balas HANYA JSON:
{{"nama_saran": "nama panggilan Indonesia singkat (1-2 kata) yang cocok",
 "jenis_kelamin": "pria" atau "wanita",
 "kelompok_umur": "anak" | "remaja" | "dewasa" | "tua",
 "sifat": "sifat lucu/menarik untuk tokoh cerita, maks 12 kata",
 "kulit": "#hex warna kulit",
 "rambut": salah satu {rambut},
 "warna_rambut": "#hex",
 "baju": "#hex warna baju utama di foto", "celana": "#hex", "sepatu": "#hex",
 "bentuk_wajah": salah satu ["bulat","lonjong","lebar","kotak","telur","bulat_besar"],
 "mata": salah satu ["sipit","sayu","tajam","titik","besar","bulu"],
 "alis": salah satu ["tebal","tipis","menyatu","naik"],
 "kacamata": true/false,
 "kumis": true/false,
 "ciri": daftar dari ["jenggot","brewok","kumis_tipis","tahi_lalat","tahi_lalat_kiri","tahi_lalat_dagu","bintik","keriput","dagu_ganda","tembem"],
 "badan": "kurus" | "sedang" | "gendut",
 "watak_suara": "cara bicara yang cocok, maks 12 kata"}}
Catatan: jilbab -> rambut "jilbab" dan warna_rambut = warna jilbab. Botak -> "botak". Topi/peci -> "peci"."""


def _warna(v, d):
    return v.strip() if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v.strip()) else d


def rupa_dari_analisis(a, nama):
    """Ubah hasil analisis foto (JSON dari AI) jadi data karakter yang aman dipakai penggambar."""
    jk = "wanita" if str(a.get("jenis_kelamin", "")).lower().startswith(("w", "p", "f")) and \
        not str(a.get("jenis_kelamin", "")).lower().startswith("pria") else "pria"
    umur = a.get("kelompok_umur") if a.get("kelompok_umur") in ("anak", "remaja", "dewasa", "tua") else "dewasa"
    rambut = a.get("rambut") if a.get("rambut") in karakter.RAMBUT and a.get("rambut") not in (
        "kunti", "topi_qing", "gimbal") else ("panjang" if jk == "wanita" else "pendek")
    ciri_ok = {"jenggot", "brewok", "kumis_tipis", "tahi_lalat", "tahi_lalat_kiri", "tahi_lalat_dagu",
               "bintik", "keriput", "dagu_ganda", "tembem"}
    ciri = tuple(c for c in (a.get("ciri") or []) if c in ciri_ok)[:4]
    if umur == "tua" and "keriput" not in ciri:
        ciri += ("keriput",)
    badan = a.get("badan")
    rupa = {
        "kulit": _warna(a.get("kulit"), "#D9A066"),
        "rambut": rambut,
        "warna_rambut": _warna(a.get("warna_rambut"), "#1B1B1F"),
        "baju": _warna(a.get("baju"), "#3F6FB5"),
        "celana": _warna(a.get("celana"), "#2E3A59"),
        "sepatu": _warna(a.get("sepatu"), "#2B2B2B"),
        "wajah": {
            "bentuk": a.get("bentuk_wajah") if a.get("bentuk_wajah") in (
                "bulat", "lonjong", "lebar", "kotak", "telur", "bulat_besar") else "bulat",
            "mata": a.get("mata") if a.get("mata") in ("sipit", "sayu", "tajam", "titik", "besar", "bulu") else "titik",
            "alis": a.get("alis") if a.get("alis") in ("tebal", "tipis", "menyatu", "naik") else "tipis",
            "hidung": "realis",
            "bibir": "#B03A48" if jk == "wanita" else "#1A1A1F",
            "ciri": ciri,
        },
    }
    if a.get("kacamata"):
        rupa["kacamata"] = True
    if a.get("kumis") and jk == "pria":
        rupa["kumis"] = True
    if badan == "gendut":
        rupa["gendut"], rupa["perut"] = True, True
    if umur == "anak":
        rupa["kecil"] = True
    if umur == "tua":
        rupa["tongkat"] = random.random() < 0.4
    acak = random.Random(nama)
    voice = acak.choice(karakter.SUARA_GEMINI[jk])
    umur_teks = {"anak": "anak-anak", "remaja": "remaja", "dewasa": "dewasa", "tua": "orang tua"}[umur]
    return {
        "nama": nama,
        "sifat": f"{umur_teks} {jk}, " + str(a.get("sifat") or "tokoh baru yang penasaran")[:80],
        "gemini": [voice, str(a.get("watak_suara") or "bicara santai dan ekspresif")[:100]],
        "suara": ["id-ID-GadisNeural" if jk == "wanita" else "id-ID-ArdiNeural",
                  "+20Hz" if umur == "anak" else ("-6Hz" if umur == "tua" else "+0Hz"), "+0%"],
        "rupa": rupa,
        "buatan": True,
    }


def buat_dari_foto(foto_bytes, mime="image/jpeg", nama=None, lapor=print):
    """Analisis foto dengan Gemini lalu simpan sebagai karakter baru. Kembalikan data karakter."""
    import story
    if len(daftar_buatan()) >= MAKS_KARAKTER:
        raise ValueError(f"Maksimal {MAKS_KARAKTER} karakter buatan. Hapus salah satu dulu.")
    lapor("🔍 AI sedang mempelajari wajah di foto...")
    teks = story._tanya_gemini(PROMPT_FOTO.format(rambut=list(karakter.RAMBUT)), lapor,
                               gambar=(foto_bytes, mime))
    a = story._baca_json(teks)
    nama = nama_valid(nama) or nama_valid(a.get("nama_saran")) or "Tokoh Baru"
    dasar, n = nama, 2
    while karakter.cari(nama, tanpa_sementara=True) and \
            karakter.cari(nama, tanpa_sementara=True)["nama"].lower() == nama.lower():
        nama = f"{dasar} {n}"[:20]
        n += 1
    k = rupa_dari_analisis(a, nama)
    with _kunci:
        d = _baca()
        d["karakter"].append({x: k[x] for x in ("nama", "sifat", "gemini", "suara", "rupa")})
        _tulis(d)
    muat()
    return karakter.cari(nama, tanpa_sementara=True)


def hapus_karakter(nama):
    with _kunci:
        d = _baca()
        sebelum = len(d["karakter"])
        d["karakter"] = [k for k in d["karakter"] if k["nama"].lower() != str(nama).lower()]
        if len(d["karakter"]) == sebelum:
            return False
        _tulis(d)
    muat()
    return True


# ================================================================ GANTI NAMA
def ganti_nama(lama, baru):
    """Ganti nama tokoh (bawaan maupun buatan). Kembalikan (berhasil, pesan)."""
    baru = nama_valid(baru)
    if not baru:
        return False, "Nama baru harus 2–20 huruf (boleh angka, spasi, titik, tanda hubung)."
    k = karakter.cari(lama, tanpa_sementara=True)
    if not k or k["nama"].lower() != str(lama).strip().lower():
        return False, f"Tokoh '{lama}' tidak ditemukan."
    lain = karakter.cari(baru, tanpa_sementara=True)
    if lain and lain is not k and lain["nama"].lower() == baru.lower():
        return False, f"Nama '{baru}' sudah dipakai tokoh lain."
    with _kunci:
        d = _baca()
        if k.get("buatan"):
            for x in d["karakter"]:
                if x["nama"] == k["nama"]:
                    x["nama"] = baru
        else:
            asli = k.get("nama_asli", k["nama"])
            if baru == asli:
                d["nama"].pop(asli, None)
            else:
                d["nama"][asli] = baru
        _tulis(d)
    lama_nama = k["nama"]
    muat()
    return True, f"{lama_nama} sekarang bernama {baru}."


# ================================================================ TEMA SENDIRI
def daftar_tema():
    return _baca()["tema"]


def ambil_tema(kode):
    t = _baca()["tema"].get(kode)
    if t:
        t = dict(t, kode=kode)
    return t


def tambah_tema(nama, deskripsi, dasar="horor", emoji="✨"):
    nama = re.sub(r"\s+", " ", str(nama or "")).strip()[:24]
    deskripsi = re.sub(r"\s+", " ", str(deskripsi or "")).strip()[:300]
    if len(nama) < 2:
        return None, "Nama tema minimal 2 huruf."
    if len(deskripsi) < 10:
        return None, "Ceritakan temanya minimal 10 huruf, contoh: 'kisah ojol yang ketemu hantu di jalan sepi'."
    dasar = dasar if dasar in DASAR_TEMA else "horor"
    emoji = (str(emoji or "✨").strip() or "✨")[:2]
    with _kunci:
        d = _baca()
        if len(d["tema"]) >= MAKS_TEMA:
            return None, f"Maksimal {MAKS_TEMA} tema. Hapus salah satu dulu."
        kode = "c_" + re.sub(r"[^a-z0-9]+", "", nama.lower())[:12]
        if not kode[2:]:
            kode = "c_tema"
        dasar_kode, n = kode, 2
        while kode in d["tema"]:
            kode = f"{dasar_kode}{n}"
            n += 1
        d["tema"][kode] = {"nama": nama, "deskripsi": deskripsi, "dasar": dasar, "emoji": emoji}
        _tulis(d)
    return kode, f"Tema {emoji} {nama} dibuat."


def hapus_tema(kode):
    with _kunci:
        d = _baca()
        if d["tema"].pop(kode, None) is None:
            return False
        _tulis(d)
    return True


try:
    muat()
except Exception as e:   # jangan sampai bot gagal jalan karena file kreasi rusak
    print("Kreasi gagal dimuat:", e, flush=True)
