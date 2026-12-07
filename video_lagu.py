"""Alur lengkap 1 video lagu anak: tulis lagu -> rekam nyanyian (ElevenLabs) -> latar AI -> animasi -> sampul.

Hasil disimpan di DATA_DIR/hasil/:
  <nama>.mp4             video 1920x1080 (3,5-4 menit)
  <nama>.mp4.json        data lagu (judul, lirik, deskripsi, tag)
  <nama>.mp4.sampul.jpg  thumbnail YouTube/Facebook 1280x720
  <nama>.mp4.caption     caption Facebook
"""
import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config
import lagu as _lagu
import media
import musikal

GAYA_LATAR = ("bright cute 2D cartoon background for a preschool kids animation (like a children's TV show), "
              "soft rounded shapes, vivid cheerful pastel colors, clean simple shapes, gentle soft shading")


def _prompt_latar(info, kategori):
    desk = info.get("gambar") or "a sunny colorful playground"
    suasana = ("calm night with a big friendly moon and twinkling stars, soft warm glow, cozy"
               if kategori == "tidur" else "sunny happy daytime, bright soft light")
    return (f"{GAYA_LATAR}, {desk}, Indonesian kids setting, {suasana}. Wide horizontal 16:9 composition, "
            "open empty space in the center and lower half for characters to stand, ground floor visible at the "
            "bottom, simple uncluttered background, no people, no characters, no animals in the center, no text, "
            "no letters, no watermark")


def buat_latar(lagu, kerja, lapor):
    hasil = {}

    def satu(item):
        i, (kode, info) = item
        path = kerja / f"latar_{i}.jpg"
        try:
            media.buat_gambar(_prompt_latar(info, lagu.get("kategori")), media.seed_acak(), path)
            return kode, path
        except Exception as e:
            print("Latar lagu gagal:", kode, e, flush=True)
            return kode, None

    with ThreadPoolExecutor(max_workers=2) as ex:
        for kode, path in ex.map(satu, list(enumerate(lagu["latar"].items()))):
            hasil[kode] = path if path else musikal.latar_cadangan(kode)
    ai = sum(1 for v in hasil.values() if isinstance(v, Path))
    lapor(f"🖼️ Latar siap: {ai} gambar AI" + (f", {len(hasil) - ai} latar cadangan" if ai < len(hasil) else ""))
    return hasil


def deskripsi_youtube(lagu):
    nama = musikal.NAMA_CHANNEL.title()
    tag = " ".join("#" + t.replace(" ", "").replace("-", "") for t in lagu["tag"][:3])
    return (f"{lagu['deskripsi']}\n\n🎵 Ayo bernyanyi dan bergerak bersama "
            f"{', '.join(lagu['tokoh'])}!\n✨ Pesan lagu: {lagu.get('pesan', '')}\n\n"
            f"📝 LIRIK:\n{_lagu.lirik_teks(lagu)}\n\n"
            f"Lagu dan animasi asli {nama}. Lagu diciptakan dengan bantuan AI.\n"
            f"Jangan lupa SUBSCRIBE supaya tidak ketinggalan lagu anak terbaru 🔔\n\n{tag}")[:4900]


def buat(kategori=None, ide=None, lapor=print):
    if not _lagu.siap():   # cek dulu sebelum memakai Gemini, supaya tidak buang biaya
        raise RuntimeError("Belum ada kunci ElevenLabs. Isi ELEVENLABS_API_KEY di Railway > Variables, lalu tunggu "
                           "bot restart (±1 menit).")
    kerja = config.DATA_DIR / f"kerja_lagu_{int(time.time())}"
    kerja.mkdir(parents=True, exist_ok=True)
    waktu = {}
    try:
        t0 = time.time()
        lagu = _lagu.tulis_lagu(kategori, ide, lapor)
        waktu["lagu"] = time.time() - t0
        lapor(f"🎼 Lagu: <b>{lagu['judul']}</b> · {lagu['gaya_musik']} · {lagu['bpm']} bpm · "
              f"penyanyi {', '.join(lagu['tokoh'])}")
        # nyanyian & latar dibuat bersamaan supaya cepat
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=2) as ex:
            f_suara = ex.submit(_lagu.nyanyikan, lagu, kerja, lapor)
            f_latar = ex.submit(buat_latar, lagu, kerja, lapor)
            audio, baris = f_suara.result()
            latar = f_latar.result()
        waktu["rekam"] = time.time() - t0
        lapor("🎤 Nyanyian siap" + (" (lirik tersinkron per kata)" if lagu.get("timestamp_asli") else ""))

        hasil_dir = config.DATA_DIR / "hasil"
        hasil_dir.mkdir(exist_ok=True)
        nama = f"{time.strftime('%Y%m%d_%H%M')}_lagu_{lagu['kategori']}.mp4"
        out = hasil_dir / nama
        try:
            kode0 = next((b["latar"] for b in lagu["bagian"] if b["jenis"] == "reff"), list(latar)[0])
            musikal.buat_sampul(lagu, latar.get(kode0) or list(latar.values())[0], hasil_dir / (nama + ".sampul.jpg"))
            lapor("🖼️ Thumbnail dibuat")
        except Exception as e:
            print("Sampul lagu gagal:", e, flush=True)
        t0 = time.time()
        musikal.render(lagu, baris, latar, audio, out, kerja, lapor)
        waktu["animasi"] = time.time() - t0

        lagu["caption"] = lagu["caption"] if lagu["judul"][:15].lower() in lagu["caption"].lower() \
            else f"{lagu['judul_video']}\n{lagu['caption']}"
        lagu["deskripsi_youtube"] = deskripsi_youtube(lagu)
        lagu["baris_waktu"] = baris
        lagu.pop("rencana", None)
        (hasil_dir / (nama + ".json")).write_text(json.dumps(lagu, ensure_ascii=False, indent=1))
        (hasil_dir / (nama + ".caption")).write_text(lagu["caption"])

        def _m(d):
            m, d = divmod(int(d), 60)
            return f"{m}m{d:02d}d" if m else f"{d}d"
        lapor("⏱️ Lama tiap tahap: " + " · ".join(f"{n} {_m(waktu[k])}" for k, n in
              (("lagu", "✍️ lirik"), ("rekam", "🎤 nyanyian+latar"), ("animasi", "🎬 animasi")) if k in waktu))
        try:
            import biaya
            biaya.catat_video()
        except Exception:
            pass
        _bersihkan(hasil_dir)
        return out, lagu
    finally:
        shutil.rmtree(kerja, ignore_errors=True)


def _bersihkan(folder, simpan=8):
    vids = sorted(folder.glob("*.mp4"))
    for v in vids[:-simpan]:
        v.unlink(missing_ok=True)
        for akhir in (".json", ".sampul.jpg", ".caption"):
            Path(str(v) + akhir).unlink(missing_ok=True)
