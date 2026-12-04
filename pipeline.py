"""Alur lengkap: naskah -> suara tiap tokoh -> latar -> animasi 2D -> video."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image

import animasi
import config
import karakter
import media
import story
import video

JEDA = 0.30  # jeda antar adegan (detik)


def _kata_berwarna(narasi):
    """'*hujan* deras _hantu_' -> teks bersih untuk TTS & [(kata, warna)] untuk subtitle."""
    hasil = []
    for k in narasi.split():
        warna = (255, 255, 255)
        if re.search(r"\*[^*]+\*", k) or k.startswith("*") or k.endswith("*"):
            warna = animasi.KUNING
        elif re.search(r"_[^_]+_", k) or k.startswith("_") or k.endswith("_"):
            warna = animasi.MERAH
        bersih = k.replace("*", "").replace("_", "")
        if bersih:
            hasil.append((bersih, warna))
    return " ".join(k for k, _ in hasil), hasil


def _waktu_kata(kata_warna, batas, lama_bicara):
    """Gabungkan kata subtitle dengan waktu dari edge-tts (atau dibagi rata kalau tidak ada)."""
    n = len(kata_warna)
    if batas and abs(len(batas) - n) <= max(2, n // 10):
        out = []
        for i, (k, w) in enumerate(kata_warna):
            b = batas[min(i, len(batas) - 1)]
            out.append((k, w, b[0], b[0] + b[1]))
        return out
    total = sum(len(k) + 1 for k, _ in kata_warna) or 1
    t, out = 0.0, []
    for k, w in kata_warna:
        d = lama_bicara * (len(k) + 1) / total
        out.append((k, w, t, t + d))
        t += d
    return out


def _buat_latar(cerita, kerja, lapor):
    latar = {}
    for kode, desk in cerita["latar"].items():
        path = kerja / f"latar_{len(latar)}.jpg"
        prompt = (f"{cerita['gaya_gambar']}, {desk}. Empty scene, no people, no characters, "
                  "no animals, no text, simple clean shapes, eye-level view, floor visible at the bottom, "
                  "vertical composition")
        try:
            media.buat_gambar(prompt, media.seed_acak(), path)
            img = Image.open(path)
        except Exception as e:
            lapor(f"⚠️ Latar '{kode}' gagal dibuat AI, pakai latar sederhana. ({str(e)[:120]})")
            img = animasi.latar_cadangan(kode, cerita["tema"])
        latar[kode] = animasi.siapkan_latar(img, cerita["tema"])
    if not latar:
        latar["_"] = animasi.siapkan_latar(animasi.latar_cadangan("_", cerita["tema"]), cerita["tema"])
    return latar


def buat_video(tema=None, lapor=print, nama_tokoh=None):
    kerja = config.DATA_DIR / f"kerja_{int(time.time())}"
    kerja.mkdir(parents=True, exist_ok=True)
    utama = karakter.pilih_utama(nama_tokoh)
    media._gemini_tts_mati = False

    # 1) Naskah + suara per adegan, ulangi kalau total durasi kurang dari MIN_DETIK
    cerita, data = None, []
    for coba in range(3):
        cerita = story.buat_cerita(tema, jumlah_adegan=16 + coba * 2, utama=utama, lapor=lapor)
        lapor(f"📝 Naskah: {cerita['judul']} ({cerita['tema']}, tokoh utama {utama['nama']}, "
              f"{len(cerita['adegan'])} adegan)")
        data = []
        for i, a in enumerate(cerita["adegan"]):
            teks, kata_warna = _kata_berwarna(a["narasi"])
            k = karakter.cari(a["bicara"]) or utama
            mp3 = kerja / f"suara_{i:02d}.mp3"
            batas = media.suara_tokoh(k, teks, mp3, a.get("gaya", ""), lapor)
            lama = media.durasi(mp3)
            data.append({"mp3": mp3, "lama_bicara": lama, "lama": lama + JEDA,
                         "kata": _waktu_kata(kata_warna, batas, lama)})
        total = sum(d["lama"] for d in data)
        lapor(f"🎙️ Durasi suara: {total:.0f} detik")
        if total >= config.MIN_DETIK:
            break
    kurang = config.MIN_DETIK - sum(d["lama"] for d in data)
    if kurang > 0:
        data[-1]["lama"] += kurang + 0.5

    # 2) Gabung semua suara jadi satu track
    potongan = []
    for i, d in enumerate(data):
        wav = kerja / f"pad_{i:02d}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(d["mp3"]), "-af", "apad",
                        "-t", f"{d['lama']:.3f}", "-ar", "44100", "-ac", "2", str(wav)], check=True)
        potongan.append(wav)
    daftar = kerja / "daftar.txt"
    daftar.write_text("".join(f"file '{p.resolve()}'\n" for p in potongan))
    suara_full = kerja / "narasi.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(daftar),
                    "-c", "copy", str(suara_full)], check=True)

    # 3) Latar tiap tempat
    lapor(f"🏞️ Membuat {len(cerita['latar']) or 1} latar tempat...")
    latar = _buat_latar(cerita, kerja, lapor)

    # 4) Animasi
    lapor("🎬 Menganimasikan adegan...")
    hasil_dir = config.DATA_DIR / "hasil"
    hasil_dir.mkdir(exist_ok=True)
    nama = f"{time.strftime('%Y%m%d_%H%M')}_{cerita['tema']}.mp4"
    out = hasil_dir / nama
    ff = animasi.mulai_ffmpeg(suara_full, video._pilih_musik(cerita["tema"]), out)
    perender = animasi.Perender(cerita["tema"])
    cadangan = next(iter(latar.values()))
    try:
        for i, (a, d) in enumerate(zip(cerita["adegan"], data)):
            n = round(d["lama"] * animasi.FPS)
            mulut = animasi.level_mulut(d["mp3"], n)
            perender.adegan(a, latar.get(a.get("latar"), cadangan), n, mulut, d["kata"], ff.stdin.write)
            if (i + 1) % 5 == 0:
                lapor(f"🎬 Adegan {i + 1}/{len(cerita['adegan'])} selesai")
    finally:
        ff.stdin.close()
        ff.wait()
    if ff.returncode != 0:
        raise RuntimeError("ffmpeg gagal merakit video")

    (hasil_dir / (nama + ".json")).write_text(json.dumps(cerita, ensure_ascii=False, indent=1))
    story.simpan_judul(cerita["judul"])
    shutil.rmtree(kerja, ignore_errors=True)
    _bersihkan(hasil_dir)
    return out, cerita


def _bersihkan(folder, simpan=10):
    """Hapus video lama supaya disk tidak penuh."""
    vids = sorted(folder.glob("*.mp4"))
    for v in vids[:-simpan]:
        v.unlink(missing_ok=True)
        Path(str(v) + ".json").unlink(missing_ok=True)
