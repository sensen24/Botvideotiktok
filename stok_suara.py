"""Stok suara: naskah yang SUDAH direkam suara Gemini-nya, disimpan untuk dipakai nanti.

Saat kuota suara Gemini masih ada, bot merekam naskah + semua dialognya lebih dulu.
Saat bikin video (misalnya kuota sedang habis), bot mengambil dari stok ini,
jadi video tetap pakai suara Gemini yang ekspresif, bukan suara cadangan.

Isi folder DATA_DIR/stok_suara/<id>/:
  cerita.json  -> naskah lengkap (sudah diatur sutradara)
  meta.json    -> tema, tokoh utama, pilihan, baris yang belum suara Gemini
  suara_XX.mp3 -> suara tiap adegan (sudah diberi efek khas tokoh)
"""
import json
import shutil
import time

import config

MAKS = 40


def _folder():
    d = config.DATA_DIR / "stok_suara"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _semua():
    hasil = []
    for d in sorted(_folder().iterdir()):
        try:
            if d.is_dir() and (d / "cerita.json").exists():
                meta = json.loads((d / "meta.json").read_text())
                hasil.append((d, meta))
        except Exception:
            continue
    return hasil


def jumlah(lengkap_saja=False):
    return sum(1 for _, m in _semua() if not (lengkap_saja and m.get("kurang")))


def ringkasan():
    """Hitung stok per tema: {'horor': 3, 'lucu': 2, ...}"""
    per = {}
    for _, m in _semua():
        per[m.get("tema", "?")] = per.get(m.get("tema", "?"), 0) + 1
    return per


def simpan(cerita, kerja, n_adegan, tema_minta=None, pilihan=None, kurang=None):
    """Pindahkan naskah + suara dari folder kerja ke stok."""
    if jumlah() >= MAKS:
        return None
    d = _folder() / f"{int(time.time() * 1000)}"
    d.mkdir(parents=True)
    for i in range(n_adegan):
        src = kerja / f"suara_{i:02d}.mp3"
        if src.exists():
            shutil.copy2(src, d / src.name)
    (d / "cerita.json").write_text(json.dumps(cerita, ensure_ascii=False))
    meta = {"tema": cerita.get("tema"), "tema_minta": tema_minta, "utama": cerita.get("utama"),
            "pilihan": pilihan, "judul": cerita.get("judul"), "kurang": list(kurang or []),
            "dibuat": time.strftime("%Y-%m-%d %H:%M")}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
    return d


def _cocok(meta, tema, pilihan):
    if tema and tema not in (meta.get("tema"), meta.get("tema_minta")):
        return False
    if pilihan and pilihan not in (meta.get("pilihan"), meta.get("utama")):
        return False
    return True


def ambil(tema, pilihan, kerja):
    """Ambil 1 stok yang cocok (paling lama dulu, yang lengkap Gemini didahulukan),
    salin suaranya ke folder kerja, lalu hapus dari stok. Hasil: cerita atau None."""
    calon = [(d, m) for d, m in _semua() if _cocok(m, tema, pilihan)]
    if not calon:
        return None
    calon.sort(key=lambda x: (bool(x[1].get("kurang")), x[0].name))
    d, meta = calon[0]
    try:
        cerita = json.loads((d / "cerita.json").read_text())
        for mp3 in d.glob("suara_*.mp3"):
            shutil.copy2(mp3, kerja / mp3.name)
    except Exception as e:
        print("Stok suara rusak, dibuang:", e, flush=True)
        shutil.rmtree(d, ignore_errors=True)
        return None
    shutil.rmtree(d, ignore_errors=True)
    return cerita


def belum_lengkap():
    """Stok yang sebagian dialognya masih suara cadangan (untuk dilengkapi saat kuota ada)."""
    return [(d, m) for d, m in _semua() if m.get("kurang")]


def tandai(d, meta, kurang):
    meta["kurang"] = list(kurang)
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
