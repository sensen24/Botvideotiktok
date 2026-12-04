"""Alur lengkap: naskah -> suara -> gambar -> video. Hasil: (path_video, cerita)."""
import json
import shutil
import time
from pathlib import Path

import config
import karakter
import media
import story
import video


def buat_video(tema=None, lapor=print, nama_tokoh=None):
    kerja = config.DATA_DIR / f"kerja_{int(time.time())}"
    kerja.mkdir(parents=True, exist_ok=True)
    utama = karakter.pilih_utama(nama_tokoh)

    # 1) Naskah + suara dulu (gratis), ulangi kalau durasinya kurang dari MIN_DETIK
    cerita, suara = None, []
    for coba in range(3):
        cerita = story.buat_cerita(tema, jumlah_adegan=15 + coba * 2, utama=utama,
                                    lapor=lapor)
        lapor(f"📝 Naskah: {cerita['judul']} ({cerita['tema']}, tokoh utama {utama['nama']}, "
              f"{len(cerita['adegan'])} adegan)")
        suara = []
        for i, a in enumerate(cerita["adegan"]):
            p = kerja / f"suara_{i:02d}.mp3"
            media.buat_suara(a["narasi"], p)
            suara.append((p, media.durasi(p)))
        total = sum(d + video.JEDA for _, d in suara)
        lapor(f"🎙️ Durasi suara: {total:.0f} detik")
        if total >= config.MIN_DETIK:
            break

    lama = [d + video.JEDA for _, d in suara]
    kurang = config.MIN_DETIK - sum(lama)
    if kurang > 0:  # masih kurang: perpanjang adegan terakhir
        lama[-1] += kurang + 0.5

    # 2) Gambar (seed sama-ish supaya gaya konsisten)
    lapor(f"🎨 Membuat {len(cerita['adegan'])} gambar adegan...")
    seed = media.seed_acak()
    klip = []
    for i, a in enumerate(cerita["adegan"]):
        g = kerja / f"gambar_{i:02d}.jpg"
        try:
            media.buat_gambar(media.prompt_gambar(cerita, a), seed + i, g)
        except Exception as e:
            if i == 0:
                raise  # gambar pertama pun gagal -> hentikan
            lapor(f"⚠️ Gambar adegan {i + 1} gagal, pakai gambar sebelumnya. ({str(e)[:150]})")
            shutil.copy(kerja / f"gambar_{i - 1:02d}.jpg", g)
        c = kerja / f"klip_{i:02d}.mp4"
        video.klip_adegan(g, suara[i][0], lama[i], c, i)
        klip.append(c)
        if (i + 1) % 5 == 0:
            lapor(f"🎨 Adegan {i + 1}/{len(cerita['adegan'])} selesai")

    # 3) Subtitle + rakit
    data_sub, t = [], 0.0
    for i, a in enumerate(cerita["adegan"]):
        data_sub.append((a["narasi"], t, suara[i][1]))
        t += lama[i]
    sub = kerja / "subtitle.ass"
    video.buat_subtitle(data_sub, sub)

    hasil_dir = config.DATA_DIR / "hasil"
    hasil_dir.mkdir(exist_ok=True)
    nama = f"{time.strftime('%Y%m%d_%H%M')}_{cerita['tema']}.mp4"
    out = hasil_dir / nama
    video.rakit(klip, sub, cerita["tema"], out, kerja)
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
