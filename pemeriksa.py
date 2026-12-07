"""Pekerja pemeriksa (QA): mengecek naskah sebelum dirender dan video sesudah jadi, mencari bug
seperti layar hitam, suara hilang/hening lama, gambar macet, durasi kurang, resolusi salah, dll.

Hasil cek_video(): (lolos: bool, laporan: str). Kalau ada masalah BERAT, upload otomatis dibatalkan."""
import json
import re
import subprocess

import config


def _jalankan(cmd, batas=300):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=batas)
    return r.stdout + r.stderr


def cek_naskah(cerita):
    """Cek & perbaiki naskah sebelum render. Hasil: daftar catatan (sudah diperbaiki otomatis)."""
    catatan = []
    adegan = cerita.get("adegan") or []
    latar = cerita.get("latar") or {}
    kode = list(latar)
    for i, a in enumerate(adegan):
        if a.get("latar") not in latar and kode:
            a["latar"] = adegan[i - 1].get("latar") if i and adegan[i - 1].get("latar") in latar else kode[0]
            catatan.append(f"adegan {i + 1}: latar tidak dikenal → dipindah ke '{a['latar']}'")
        if not str(a.get("narasi", "")).strip():
            catatan.append(f"adegan {i + 1}: narasi kosong")
        tokoh = a.get("tokoh") or []
        if len(tokoh) > 3:
            a["tokoh"] = tokoh[:3]
            catatan.append(f"adegan {i + 1}: tokoh lebih dari 3 → dipangkas")
    # latar "pulau": 1 adegan tiba-tiba di tempat lain lalu balik lagi, padahal tidak ada perpindahan
    pindah = ("lari ke", "pergi ke", "sampai di", "tiba di", "masuk ke", "pindah", "setiba", "menuju", "pulang",
              "kabur ke", "ke arah", "datang ke", "balik ke", "kembali ke", "mampir")
    for i in range(1, len(adegan) - 1):
        a0, a1, a2 = adegan[i - 1], adegan[i], adegan[i + 1]
        if a1.get("latar") != a0.get("latar") and a0.get("latar") == a2.get("latar") and \
                not any(w in str(a1.get("narasi", "")).lower() for w in pindah):
            catatan.append(f"adegan {i + 1}: latar loncat '{a1.get('latar')}' lalu balik → disamakan '{a0.get('latar')}'")
            a1["latar"] = a0["latar"]
    # kalimat narasi (orang ketiga) yang salah diberi suara tokoh -> dibacakan Narator
    try:
        import re as _re
        import karakter as _k
        for i, a in enumerate(adegan):
            kb = _k.cari(a.get("bicara"))
            if not kb or kb.get("narator"):
                continue
            kata = _re.findall(r"[a-z]+", str(a.get("narasi", "")).lower())
            nama = {w for w in _re.findall(r"[a-z]+", kb["nama"].lower()) if len(w) > 2 and w not in ("pak", "mak", "bang", "mas", "nek", "mbak")}
            orang_pertama = any(w in ("aku", "ku", "kami", "kita", "gue", "saya", "gua") or
                                (w.endswith("ku") and len(w) > 4) for w in kata)
            if nama & set(kata) and not orang_pertama:
                a["bicara"] = "Narator"
                catatan.append(f"adegan {i + 1}: kalimat narasi tadinya dibaca {kb['nama']} → dibaca Narator")
    except Exception as e:
        catatan.append(f"cek narator dilewati: {e}")
    # tokoh yang bicara (selain pencerita) harus terlihat di adegannya
    try:
        import karakter
        utama = cerita.get("utama")
        for i, a in enumerate(adegan):
            kb = karakter.cari(a.get("bicara"))
            if not kb or kb.get("narator") or kb["nama"] == utama:
                continue
            tokoh = a.setdefault("tokoh", [])
            if any(isinstance(t, dict) and karakter.cari(t.get("nama")) is kb for t in tokoh):
                continue
            ada = {t.get("posisi") for t in tokoh if isinstance(t, dict)}
            posisi = next((x for x in ("kanan", "kiri", "tengah") if x not in ada), "kanan")
            baru = {"nama": kb["nama"], "posisi": posisi, "ekspresi": "normal", "aksi": "diam"}
            if len(tokoh) >= 3:
                tokoh[-1] = baru
            else:
                tokoh.append(baru)
            catatan.append(f"adegan {i + 1}: {kb['nama']} bicara tapi tidak terlihat → ditampilkan")
    except Exception as e:
        catatan.append(f"cek tokoh dilewati: {e}")
    kata = sum(len(str(a.get("narasi", "")).split()) for a in adegan)
    if kata < 200:
        catatan.append(f"naskah pendek ({kata} kata), video bisa kurang dari target durasi")
    return catatan


def cek_video(path, min_detik=None):
    """Periksa file video hasil render. Hasil: (lolos, laporan_html)."""
    min_detik = min_detik or getattr(config, "MIN_DETIK", 60)
    berat, ringan, oke = [], [], []
    if not path.exists() or path.stat().st_size < 300_000:
        return False, "🧪 <b>Pemeriksa</b>: ❌ file video tidak ada / terlalu kecil."
    info = json.loads(_jalankan(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]) or "{}")
    vid = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    aud = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    durasi = float(info.get("format", {}).get("duration", 0) or 0)

    if not vid:
        berat.append("tidak ada gambar video")
    else:
        w, h = vid.get("width"), vid.get("height")
        (oke if (w, h) in ((1080, 1920), (1920, 1080)) else ringan).append(f"resolusi {w}×{h}")
    if not aud:
        berat.append("tidak ada suara sama sekali")
    if durasi < min_detik:
        berat.append(f"durasi {durasi:.0f} dtk (kurang dari {min_detik} dtk)")
    else:
        oke.append(f"durasi {int(durasi // 60)}:{int(durasi % 60):02d}")

    # SEKALI JALAN: layar hitam, gambar beku, hening, volume (hemat waktu server)
    cmd = ["ffmpeg", "-hide_banner", "-i", str(path), "-vf",
           "scale=270:-2,blackdetect=d=0.8:pix_th=0.06,freezedetect=n=0.002:d=5"]
    if aud:
        cmd += ["-af", "silencedetect=n=-45dB:d=3,volumedetect"]
    semua = _jalankan(cmd + ["-f", "null", "-"], batas=600)
    teks = semua
    hitam = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", teks)]
    hitam = [(a, b) for a, b in hitam if a > 1.0 and b < durasi - 1.0]
    if hitam:
        (berat if sum(b - a for a, b in hitam) > 3 else ringan).append(
            "layar hitam di " + ", ".join(f"{a:.0f}–{b:.0f} dtk" for a, b in hitam[:3]))
    else:
        oke.append("tidak ada layar hitam")

    # gambar macet / beku lama
    beku = re.findall(r"freeze_duration: ([\d.]+)", teks)
    if beku:
        ringan.append(f"gambar diam/macet {len(beku)}× (terlama {max(map(float, beku)):.0f} dtk)")
    else:
        oke.append("animasi bergerak terus")

    if aud:
        # hening panjang di tengah video
        hening = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", teks)]
        total_hening = sum(hening)
        if durasi and total_hening / durasi > 0.3:
            berat.append(f"suara hening {total_hening:.0f} dtk ({total_hening / durasi:.0%} video)")
        elif hening:
            ringan.append(f"ada jeda hening {len(hening)}× (terlama {max(hening):.0f} dtk)")
        else:
            oke.append("suara tidak putus")
        # volume terlalu kecil / pecah
        rata = re.search(r"mean_volume: (-?[\d.]+) dB", teks)
        puncak = re.search(r"max_volume: (-?[\d.]+) dB", teks)
        if rata and float(rata.group(1)) < -32:
            ringan.append(f"suara terlalu pelan ({rata.group(1)} dB)")
        elif puncak and float(puncak.group(1)) >= -0.1:
            ringan.append("suara mungkin pecah (terlalu keras)")
        elif rata:
            oke.append(f"volume pas ({rata.group(1)} dB)")

    lolos = not berat
    judul = "✅ <b>lolos</b>" if lolos and not ringan else ("⚠️ <b>lolos dengan catatan</b>" if lolos else "❌ <b>ADA BUG</b>")
    baris = [f"🧪 <b>Pemeriksa video</b>: {judul} ({len(oke)} cek oke)"]
    baris += [f"❌ {x}" for x in berat] + [f"⚠️ {x}" for x in ringan]
    if not berat and not ringan:
        baris.append("✔️ " + " · ".join(oke))
    if not lolos:
        baris.append("⛔ Upload otomatis dibatalkan supaya video rusak tidak tayang.")
    return lolos, "\n".join(baris)
