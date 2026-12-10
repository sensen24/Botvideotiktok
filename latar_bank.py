"""Bank latar: setiap latar buatan AI disimpan, lalu dipakai ulang kalau AI gambar gagal / kuota habis.
Jadi latar tetap detail seperti hasil AI walau Cloudflare sedang limit.

PENTING: supaya bank tidak hilang saat deploy ulang, pasang Railway Volume ke folder DATA_DIR."""
import json
import re
import shutil
import time

import config

FOLDER = config.DATA_DIR / "latar_bank"
INDEKS = FOLDER / "indeks.json"
MAKS = 600          # jumlah latar maksimal yang disimpan (yang paling lama tidak dipakai dibuang)

_KATA_ABAI = {"the", "a", "an", "of", "with", "and", "at", "in", "on", "to", "for", "di", "dan", "yang", "dengan",
              "night", "day", "sky", "light", "old", "dark", "small", "big", "empty", "scene", "indonesian",
              "visible", "top", "open", "tones", "warm", "cold", "soft", "dim", "indonesia", "java", "javanese",
              "village", "house", "wooden", "tree", "trees", "lamp", "bulb", "yellow", "green", "blue", "red", "orange",
              "purple", "wall", "walls", "floor", "ground", "background", "cartoon", "style", "mood", "eerie",
              "haunted", "spooky", "midnight", "evening", "morning", "fog", "foggy", "misty", "moon", "moonlight"}


def _kata(teks):
    return {w for w in re.findall(r"[a-z]+", str(teks).lower().replace("_", " ")) if len(w) > 2 and w not in _KATA_ABAI}


def _baca():
    try:
        return json.loads(INDEKS.read_text())
    except Exception:
        return []


def _tulis(data):
    FOLDER.mkdir(parents=True, exist_ok=True)
    tmp = INDEKS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(INDEKS)


def simpan(path_gambar, kode, desk, tema, luar, langit):
    """Simpan latar AI yang berhasil dibuat ke bank."""
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        nama = f"{int(time.time() * 1000)}_{re.sub(r'[^a-z0-9]+', '_', str(kode).lower())[:30]}.jpg"
        shutil.copy(path_gambar, FOLDER / nama)
        data = _baca()
        data.append({"file": nama, "kode": kode, "desk": str(desk)[:400], "tema": tema, "luar": bool(luar),
                     "langit": langit or "", "pakai": time.time()})
        if len(data) > MAKS:   # buang yang paling lama tidak dipakai
            data.sort(key=lambda x: x.get("pakai", 0))
            for x in data[:len(data) - MAKS]:
                (FOLDER / x["file"]).unlink(missing_ok=True)
            data = data[len(data) - MAKS:]
        _tulis(data)
    except Exception as e:
        print("Bank latar gagal simpan:", e, flush=True)


def cari_persis(kode, luar, langit):
    """Kisah 3D: cari set tetap yang PERSIS sama (nama set, dalam/luar, waktu). Hasil: path atau None."""
    for x in sorted(_baca(), key=lambda x: -x.get("pakai", 0)):
        if x.get("kode") == kode and bool(x.get("luar")) == bool(luar) and (x.get("langit") or "") == (langit or "") \
                and (FOLDER / x["file"]).exists():
            try:
                data = _baca()
                for y in data:
                    if y["file"] == x["file"]:
                        y["pakai"] = time.time()
                _tulis(data)
            except Exception:
                pass
            return FOLDER / x["file"]
    return None


def cari(kode, desk, tema, luar, langit, hindari=()):
    """Cari latar paling mirip di bank. Hasil: path file atau None."""
    data = _baca()
    if not data:
        return None
    kata_kode, kata_desk = _kata(kode), _kata(desk)
    terbaik, skor_terbaik = None, 0.0
    for x in data:
        if bool(x.get("luar")) != bool(luar) or x["file"] in hindari:
            continue
        if not (FOLDER / x["file"]).exists():
            continue
        kk, kd = _kata(x.get("kode")), _kata(x.get("desk"))
        sama_kode = len(kata_kode & (kk | kd))
        sama_desk = len(kata_desk & kd)
        if sama_kode == 0 and sama_desk < 4:    # harus benar-benar tempat yang sama jenisnya
            continue
        skor = 4.0 * sama_kode + 1.0 * sama_desk
        if (x.get("langit") or "") == (langit or ""):
            skor += 2.5
        seram_a = tema in ("horor", "wonogiri")
        seram_b = x.get("tema") in ("horor", "wonogiri")
        skor += 1.5 if seram_a == seram_b else -2.0
        if skor > skor_terbaik:
            terbaik, skor_terbaik = x, skor
    if terbaik is None or skor_terbaik < 6.0:
        return None
    terbaik["pakai"] = time.time()
    _tulis(data)
    return FOLDER / terbaik["file"]


def jumlah():
    return len(_baca())
