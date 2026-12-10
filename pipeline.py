"""Alur lengkap: naskah -> suara tiap tokoh -> latar -> animasi 2D -> video."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image

import animasi
import latar_bank
try:
    import stok_suara
except ImportError:   # file stok_suara.py belum di-upload -> bot tetap jalan tanpa stok suara
    stok_suara = None
import pemeriksa
import sutradara
import config
import karakter
try:
    import kreasi  # karakter buatan, nama baru, tema sendiri
except Exception as _e:
    print('kreasi tidak dimuat:', _e)
import media
import story

try:   # modul tambahan: kalau filenya belum di-upload, video tetap jadi (tanpa musik/efek suara)
    import musik_latar
except Exception:
    musik_latar = None
try:
    import sfx
except Exception:
    sfx = None
import video

# Pengaman: kalau config.py di server masih versi lama, isi pengaturan baru dengan nilai bawaan
import os as _os
for _nama, _bawaan in {"NAMA_CHANNEL": "", "MUSIK_OTOMATIS": True, "MESIN_SUARA": "gemini",
                       "GEMINI_TTS_MODEL": "", "CF_ACCOUNT_ID": "", "CF_API_TOKEN": "", "CF_STEPS": 6}.items():
    if not hasattr(config, _nama):
        _isi = _os.getenv(_nama, "").strip()
        if isinstance(_bawaan, bool):
            _isi = (_isi or "1") == "1"
        elif isinstance(_bawaan, int):
            _isi = int(_isi or _bawaan)
        setattr(config, _nama, _isi or _bawaan if not isinstance(_bawaan, bool) else _isi)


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


def _kejadian_sfx(cerita, data):
    """Tentukan kapan efek suara diputar, berdasarkan isi tiap adegan."""
    ev, mulai = [], 0.0
    horor = cerita["tema"] not in ("lucu", "fakta", "kisah")
    for i, (a, d) in enumerate(zip(cerita["adegan"], data)):
        lama = d["lama"]
        if a.get("teaser"):
            ev.append((0.02, "kaget" if horor else "boing"))
            ev.append((lama - 0.3, "whoosh"))
            mulai += lama
            continue
        if i > 0 and a.get("latar") != cerita["adegan"][i - 1].get("latar") and not cerita["adegan"][i - 1].get("teaser"):
            ev.append((mulai - 0.25, "whoosh"))
        aksi = {t.get("aksi") for t in a.get("tokoh", [])}
        ekspresi = {t.get("ekspresi") for t in a.get("tokoh", [])}
        efek = set(a.get("efek") or [])
        if "jatuh" in aksi:
            ev.append((mulai + lama * 0.40, "gedebuk"))
        if "masuk" in aksi:
            ev.append((mulai + lama * 0.85, "pintu"))
        if "keluar" in aksi:
            ev.append((mulai + 0.05, "pintu"))
        if "kaget" in aksi or "kaget" in ekspresi:
            ev.append((mulai + 0.02, "kaget" if horor else "boing"))
        if "lompat" in aksi and not horor:
            ev.append((mulai + 0.1, "boing"))
        if "kilat" in efek or "petir" in efek:
            ev.append((mulai + 0.5, "petir"))
        if "hujan" in efek:
            ev.append((mulai, "hujan", lama))
        mulai += lama
    return ev


def _buat_latar(cerita, kerja, lapor):
    latar = {}
    terpakai = set()   # supaya 2 tempat berbeda tidak memakai gambar bank yang sama
    rencana = []
    kode_set, pakai_ulang = {}, set()   # Kisah 3D: set tetap (rumah Pak Karto, warung, dll.)
    for kode, info in cerita["latar"].items():
        if isinstance(info, str):
            info = {"gambar": info, "luar": False, "langit": ""}
        desk = info["gambar"]
        path = kerja / f"latar_{len(rencana)}.jpg"
        langit = {"malam": "night sky with stars", "senja": "orange purple dusk sky",
                  "siang": "bright blue daytime sky", "mendung": "dark stormy cloudy sky",
                  "subuh": "pale misty dawn sky"}.get(info.get("langit"), "")
        seram = cerita.get("tema") not in ("lucu", "legenda", "fakta", "kisah") and info.get("langit") in ("malam", "subuh", "", None)
        import tempat as _tempat
        tempat_khusus = _tempat.cocokkan(f"{kode} {desk}", bool(info.get("luar")))
        if cerita.get("tema") == "legenda":
            detail = ""
        elif tempat_khusus:   # tempat spesifik (stasiun, apotek, sungai...): detail asli Indonesia tanpa memaksa rumah kampung
            detail = (", authentic everyday Indonesian details, realistic local signage shapes without readable text, "
                      "worn textures, small props that tell a story")
            if seram:
                detail += ", eerie mood: dim flickering light, deep shadows, thin fog"
        elif info.get("luar"):
            detail = (", authentic Indonesian kampung details: old Javanese village houses with mossy red clay "
                      "roof tiles, cracked whitewashed walls with peeling paint, wooden window shutters, "
                      "woven bamboo walls and fences, banana and coconut trees, crooked power poles with "
                      "tangled cables, narrow cracked concrete alley")
            if seram:
                detail += (", haunted mood: giant banyan tree with hanging roots, frangipani tree, old Javanese "
                           "tombstones, single dim yellow bulb, thin ground fog, deep shadows")
        else:
            detail = (", authentic old Indonesian house interior: faded painted walls with water stains, "
                      "patterned old floor tiles, wooden jalousie windows, old calendar and framed photo on "
                      "the wall, plastic chairs, woven mat")
            if seram:
                detail += ", haunted mood: single dim bulb, dark corners, dusty cobwebs, slightly open door"
        cahaya = {"malam": "cinematic moonlit night, glowing warm lanterns against deep blue shadows, strong teal and orange contrast",
                  "senja": "cinematic golden hour, glowing orange and purple light, long soft shadows",
                  "siang": "bright cheerful sunlight, vivid saturated colors, crisp shadows",
                  "mendung": "moody overcast light, dramatic clouds, muted colors with one warm light source",
                  "subuh": "pale blue dawn light, soft mist, gentle glow on the horizon"}.get(
            info.get("langit"), "dramatic cinematic lighting with a warm glowing light source and deep shadows")
        prompt = (f"{cerita['gaya_gambar']}, Indonesian setting, {desk}{detail}"
                  f"{', ' + langit if info.get('luar') and langit else ''}, {cahaya}. Beautiful animated film "
                  "background art, strong depth with foreground, midground and background layers, atmospheric "
                  "perspective, rich storytelling props, striking color palette, highly detailed. Empty scene, "
                  + ("no people, no humans, no text, " if cerita.get("tema") == "fakta" else
                     "no people, no characters, no animals, no text, ")
                  + "eye-level view, ground visible at the bottom, vertical composition")
        if cerita.get("tema") == "kisah":     # Kisah 3D: ruangan/tempat 3D tetap yang serasi dengan tokoh 3D
            import set3d
            nama_set = set3d.cocok(f"{kode} {desk}")
            desk_3d = (set3d.deskripsi(nama_set, bool(info.get("luar"))) + ", " + desk) if nama_set else desk
            prompt = set3d.prompt(desk_3d, cahaya, langit, bool(info.get("luar")))
            if nama_set:
                kode_set[path] = set3d.kode_bank(nama_set, bool(info.get("luar")))
                lama = latar_bank.cari_persis(kode_set[path], info.get("luar"), info.get("langit"))
                if lama:                      # set ini sudah pernah dibuat: pakai lagi supaya konsisten
                    import shutil
                    shutil.copy(lama, path)
                    pakai_ulang.add(path)
                    lapor(f"🏠 Set 3D '{nama_set}' dipakai lagi (sama seperti video sebelumnya)")
        rencana.append((kode, info, desk, path, prompt))

    # gambar AI semua tempat dibuat bersamaan (2 sekaligus) supaya lebih cepat
    def _gambar_ai(item):
        kode, info, desk, path, prompt = item
        if path in pakai_ulang:
            return None
        try:
            media.buat_gambar(prompt, media.seed_acak(), path)
            return None
        except Exception as e:
            return e
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        hasil_ai = list(ex.map(_gambar_ai, rencana))

    for (kode, info, desk, path, prompt), galat in zip(rencana, hasil_ai):
        dari_ai = True
        try:
            if galat is not None:
                raise galat
            img = Image.open(path)
            if path not in pakai_ulang:
                latar_bank.simpan(path, kode_set.get(path, kode), desk, cerita["tema"], info.get("luar"), info.get("langit"))
        except Exception as e:
            # 1) pakai latar AI yang mirip dari bank (tetap detail), 2) baru latar gambar kode
            lama = latar_bank.cari(kode, desk, cerita["tema"], info.get("luar"), info.get("langit"), hindari=terpakai)
            if lama:
                terpakai.add(lama.name)
                lapor(f"♻️ Latar '{kode}': AI gambar sedang limit, pakai latar AI mirip dari bank.")
                img = Image.open(lama)
            else:
                lapor(f"⚠️ Latar '{kode}' gagal dibuat AI, pakai latar gambar kode. ({str(e)[:100]})")
                img = animasi.latar_cadangan(kode, cerita["tema"], bool(info.get("luar")), desk, info.get("langit"))
                dari_ai = False
        latar[kode] = animasi.siapkan_latar(img, cerita["tema"])
        latar[kode]["meta"] = {"luar": info.get("luar"), "langit": info.get("langit"), "ai": dari_ai}
    if not latar:
        latar["_"] = animasi.siapkan_latar(animasi.latar_cadangan("_", cerita["tema"]), cerita["tema"])
    return latar


def _durasi_aman(mp3):
    try:
        if not mp3.exists() or mp3.stat().st_size < 500:
            return None
        d = media.durasi(mp3)
        return d if d > 0.2 else None
    except Exception:
        return None


def _suara_aman(fungsi):
    try:
        return fungsi() or []
    except Exception as e:
        print("Suara gagal:", e, flush=True)
        return []


def _hening(mp3, lama):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{lama:.2f}", "-b:a", "128k", str(mp3)], check=True)


def _naskah_dan_suara(tema, utama, nama_tokoh, lanjutan, kerja, lapor, wajib_gemini=False):
    """Tulis naskah lalu rekam suara semua adegan. Hasil: (cerita, data, gemini_per_adegan).
    Diulang (maks 3x) kalau total durasi kurang dari MIN_DETIK."""
    cerita, data = None, []
    for coba in range(3):
        t0 = time.time()
        cerita = story.buat_cerita(tema, jumlah_adegan=16 + coba * 2, utama=utama, lapor=lapor,
                                   legenda=nama_tokoh if tema in ("legenda", "wonogiri", "fakta", "kisah") and not lanjutan
                                   else None, lanjutan=lanjutan)
        lapor(f"📝 Naskah: {cerita['judul']} ({cerita['tema']}, tokoh utama {cerita['utama']}, "
              f"{len(cerita['adegan'])} adegan)")
        try:   # pekerja pemeriksa naskah + sutradara (tata kamera, akting, efek)
            for c in pemeriksa.cek_naskah(cerita):
                print("Pemeriksa naskah:", c, flush=True)
            sutradara.arahkan(cerita, lapor)
        except Exception as e:
            print("Sutradara/pemeriksa naskah dilewati:", e, flush=True)
        data = []
        gemini = []
        siap = []  # (teks, kata_warna, tokoh, path)
        ekspresi = []  # ekspresi wajah tokoh yang bicara di tiap adegan (dipakai untuk emosi suara)
        for i, a in enumerate(cerita["adegan"]):
            teks, kata_warna = _kata_berwarna(a["narasi"])
            k = karakter.cari(a["bicara"]) or utama
            siap.append((teks, kata_warna, k, kerja / f"suara_{i:02d}.mp3"))
            ekspresi.append(next((t.get("ekspresi", "") for t in a.get("tokoh") or []
                                  if isinstance(t, dict) and karakter.cari(t.get("nama")) is k), ""))

        _waktu["naskah"] = _waktu.get("naskah", 0) + time.time() - t0
        t0 = time.time()
        media.konteks_cerita = _konteks(cerita)
        media.tema_cerita = cerita.get("tema", "")
        if hasattr(karakter, "atur_narator"):   # aman walau karakter.py versi lama
            karakter.atur_narator(cerita.get("tema", ""))
        # Hemat kuota: semua kalimat milik 1 tokoh dibuat dengan 1 permintaan suara
        sudah = [False] * len(siap)
        per_tokoh = {}
        for i, (_, _, k, _) in enumerate(siap):
            per_tokoh.setdefault(k["nama"], []).append(i)
        batas_el = {}
        if config.MESIN_SUARA == "elevenlabs" and getattr(config, "ELEVENLABS_API_KEY", "") \
                and hasattr(media, "suara_eleven"):
            # ELEVENLABS: tiap kalimat direkam dengan suara tetap milik tokohnya + emosi sesuai adegan,
            # 3 kalimat sekaligus. Waktu per kata ikut didapat (subtitle pas dengan suara).
            lapor("🎙️ Merekam suara tokoh (ElevenLabs)...")
            sudah_cek = set()
            for _, _, k_i, _ in siap:          # siapkan suara tetap tiap tokoh dulu (klon Gemini kalau belum ada)
                if k_i["nama"] not in sudah_cek:
                    sudah_cek.add(k_i["nama"])
                    try:
                        media.suara_el_tokoh(k_i, lapor)
                    except Exception as e:
                        print("Siapkan suara tokoh gagal:", e, flush=True)

            def _satu_el(i):
                teks_i, _, k_i, mp3_i = siap[i]
                if not teks_i.strip():
                    return i, None
                a_i = cerita["adegan"][i]
                try:
                    return i, media.suara_eleven(teks_i, mp3_i, k_i, a_i.get("gaya", ""), ekspresi[i],
                                                 a_i.get("suasana", ""))
                except media.ElevenGagal:
                    return i, None
                except Exception as e:
                    print(f"Suara ElevenLabs adegan {i} gagal:", e, flush=True)
                    return i, None
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=3) as ex:
                for i, b in ex.map(_satu_el, range(len(siap))):
                    if b is not None:
                        sudah[i] = True
                        batas_el[i] = b
            if media._el_mati:
                lapor(f"⚠️ {media._el_alasan}. Kalimat yang belum bersuara memakai suara cadangan.")
            elif not all(sudah):
                gagal = [i for i, v in enumerate(sudah) if not v and siap[i][0].strip()]
                for i in gagal:              # coba sekali lagi satu per satu
                    i, b = _satu_el(i)
                    if b is not None:
                        sudah[i], batas_el[i] = True, b
            per_tokoh = {}
        elif getattr(config, "GEMINI_BERBAYAR", False) and config.MESIN_SUARA == "gemini":
            # BERBAYAR: tiap kalimat direkam sendiri. Rekaman pendek = suara bersih (rekaman panjang Gemini
            # sering pecah/kresek di tengah), emosi pas per kalimat. Warna suara tetap sama karena tiap tokoh
            # selalu memakai suara Gemini & model yang sama. 4 kalimat sekaligus supaya cepat.
            def _satu(i):
                teks_i, _, k_i, mp3_i = siap[i]
                if not k_i.get("gemini") or not teks_i.strip() or media._gemini_tts_mati:
                    return i, False
                a_i = cerita["adegan"][i]
                try:
                    media.suara_gemini(teks_i, mp3_i, k_i["gemini"][0], k_i["gemini"][1],
                                       media.arahan_bicara(a_i.get("gaya", ""), ekspresi[i], a_i.get("suasana", "")))
                    return i, True
                except media.KuotaHabis:
                    media._gemini_tts_mati = True
                    media.catat_habis("suara")
                    return i, False
                except Exception as e:
                    print(f"Suara Gemini adegan {i} gagal:", e, flush=True)
                    return i, False
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as ex:
                for i, v in ex.map(_satu, range(len(siap))):
                    sudah[i] = v
            if getattr(media, "_gemini_tts_mati", False) is False:
                for i in [i for i, v in enumerate(sudah) if not v and siap[i][0].strip()]:
                    sudah[i] = _satu(i)[1]          # yang gagal dicoba sekali lagi
            per_tokoh = {}
        for nama, idx in per_tokoh.items():
            k = siap[idx[0]][2]
            ok = media.suara_tokoh_hemat(k, [siap[i][0] for i in idx], [siap[i][3] for i in idx], lapor,
                                         [media.arahan_bicara(cerita["adegan"][i].get("gaya", ""), ekspresi[i],
                                                             cerita["adegan"][i].get("suasana", "")) for i in idx])
            for i, v in zip(idx, ok):
                sudah[i] = v

        for i, a in enumerate(cerita["adegan"]):
            teks, kata_warna, k, mp3 = siap[i]
            media.mesin_terakhir = "edge"
            batas = batas_el.get(i, []) if sudah[i] else _suara_aman(lambda: media.suara_tokoh(k, teks, mp3, f'{a.get("gaya", "")} {a.get("suasana", "")}', lapor, ekspresi[i]))
            gemini.append(bool(sudah[i] or media.mesin_terakhir == "gemini"))
            if _durasi_aman(mp3):
                # suara ElevenLabs/Gemini sudah membawakan emosinya sendiri: cukup efek khas tokoh (alami)
                media.terapkan_efek(mp3, k, f'{a.get("gaya", "")} {a.get("suasana", "")}', ekspresi[i],
                                    alami=i in batas_el, tanpa_emosi=gemini[-1])
            lama = _durasi_aman(mp3)
            if lama is None:  # file suara rusak/kosong -> buat ulang pakai suara cadangan
                gemini[-1] = False
                print(f"Suara adegan {i} rusak, buat ulang dengan edge-tts", flush=True)
                suara, pitch, rate = k["suara"]
                batas = _suara_aman(lambda: media.buat_suara(teks or "...", mp3, suara, pitch, rate))
                lama = _durasi_aman(mp3)
            if lama is None:  # tetap gagal -> pakai suara cadangan default
                batas = _suara_aman(lambda: media.buat_suara(teks or "Hmm...", mp3))
                lama = _durasi_aman(mp3)
            if lama is None:  # terakhir: hening sepanjang perkiraan waktu baca, video tetap jadi
                lama = max(1.5, len(teks.split()) * 0.38)
                _hening(mp3, lama)
                batas = []
            if not batas:  # suara Gemini tidak memberi waktu per kata -> hitung dari suaranya
                batas = media.waktu_kata_dari_audio(mp3, [kw for kw, _ in kata_warna])
            data.append({"mp3": mp3, "lama_bicara": lama, "lama": lama + JEDA,
                         "kata": _waktu_kata(kata_warna, batas, lama)})
        _waktu["suara"] = _waktu.get("suara", 0) + time.time() - t0
        if wajib_gemini and not all(gemini):
            # sebagian dialog belum dapat suara Gemini: simpan ke stok (dilengkapi otomatis saat kuota siap)
            kurang = [i for i, g in enumerate(gemini) if not g]
            if stok_suara and len(kurang) < len(gemini):
                stok_suara.simpan(cerita, kerja, len(cerita["adegan"]), tema_minta=tema, pilihan=nama_tokoh,
                                  kurang=kurang)
                raise SuaraGeminiHabis(f"Suara Gemini habis di tengah jalan ({len(kurang)} dari {len(gemini)} "
                                       "dialog belum bersuara Gemini). Naskah & suara yang sudah jadi disimpan ke "
                                       "stok, dan akan dilengkapi otomatis begitu kuota siap.")
            raise SuaraGeminiHabis("Suara Gemini tidak tersedia, jadi video tidak dibuat dengan suara cadangan.")
        total = sum(d["lama"] for d in data)
        lapor(f"🎙️ Durasi suara: {total:.0f} detik")
        if total >= config.MIN_DETIK:
            break
        if config.MESIN_SUARA == "elevenlabs" and total >= config.MIN_DETIK * 0.55:
            break   # ElevenLabs berbayar per huruf: jangan rekam ulang semua hanya karena kurang sedikit
    return cerita, data, gemini


def _konteks(cerita):
    """Satu kalimat suasana cerita untuk pengisi suara (tema + judul + ringkasan singkat)."""
    suasana = {"horor": "cerita horor yang mencekam", "lucu": "cerita komedi yang kocak",
               "fakta": "video fakta unik yang seru, ceria, dan bikin penasaran",
               "horor-lucu": "cerita horor-komedi: seram tapi lucu", "legenda": "dongeng legenda Indonesia",
               "wonogiri": "cerita horor misteri dari Wonogiri",
               "kisah-kartun": "kisah kampung yang menyentuh, hangat, dan lucu"}
    t = suasana.get(cerita.get("tema"), f"cerita {cerita.get('tema', '')}")
    ringkas = str(cerita.get("ringkasan") or "")[:160]
    return f"Ini {t} berjudul \"{str(cerita.get('judul', ''))[:60]}\". {ringkas} ".replace("  ", " ")


def _data_dari_suara(cerita, kerja):
    """Susun ulang data waktu (durasi & waktu kata) dari file suara yang sudah ada (stok suara)."""
    data = []
    for i, a in enumerate(cerita["adegan"]):
        teks, kata_warna = _kata_berwarna(a["narasi"])
        mp3 = kerja / f"suara_{i:02d}.mp3"
        lama = _durasi_aman(mp3)
        if lama is None:
            return [None]
        batas = media.waktu_kata_dari_audio(mp3, [kw for kw, _ in kata_warna])
        data.append({"mp3": mp3, "lama_bicara": lama, "lama": lama + JEDA,
                     "kata": _waktu_kata(kata_warna, batas, lama)})
    return data


sedang_video = False       # True selama video dibuat (rekam stok menunggu supaya tidak rebutan kuota)
izinkan_cadangan = False   # False = video TIDAK boleh pakai suara cadangan (edge-tts); diatur dari main.py


class SuaraGeminiHabis(Exception):
    """Suara Gemini tidak tersedia dan video tidak boleh memakai suara cadangan."""


_waktu = {}      # lama tiap tahap pembuatan video (untuk laporan)
_RENDER = None   # data adegan untuk proses render paralel (diwarisi lewat fork)


def _render_potongan(tugas):
    """Render beberapa adegan berurutan ke 1 file potongan video (dijalankan di proses terpisah)."""
    idx, seg, f_awal = tugas
    cerita, data, latar = _RENDER
    cadangan = next(iter(latar.values()))
    awal_cerita = 1 if cerita["adegan"] and cerita["adegan"][0].get("teaser") else 0
    perender = animasi.Perender(cerita["tema"])
    perender.f_global = f_awal
    ff = animasi.mulai_segmen(seg)
    try:
        for i in idx:
            a, d = cerita["adegan"][i], data[i]
            n = d["n_frame"]
            mulut = animasi.level_mulut(d["mp3"], n)
            sebelum = cerita["adegan"][i - 1].get("latar") if i > 0 else None
            sesudah = cerita["adegan"][i + 1].get("latar") if i + 1 < len(cerita["adegan"]) else None
            perender.adegan(a, latar.get(a.get("latar"), cadangan), n, mulut, d["kata"], ff.stdin.write, i,
                            judul=cerita["judul"] if i == awal_cerita else None,
                            outro=(i == len(cerita["adegan"]) - 1),
                            fade_in=(i > 0 and (a.get("latar") != sebelum or i == awal_cerita)),
                            fade_out=(sesudah is not None and (a.get("latar") != sesudah or a.get("teaser"))))
    finally:
        ff.stdin.close()
        ff.wait()
    if ff.returncode != 0:
        raise RuntimeError("ffmpeg gagal merakit potongan video")
    return len(idx)


SAMPUL_AWAL = 0.3   # detik sampul di awal video (jadi foto utama/cover di TikTok)


def _render_video(cerita, data, latar, kerja, suara_full, lagu, out, lapor, sampul_path=None):
    """Animasikan semua adegan. Dibagi ke beberapa proses sekaligus (sesuai jumlah CPU server)
    supaya jauh lebih cepat, lalu potongannya digabung tanpa encode ulang."""
    global _RENDER
    _RENDER = (cerita, data, latar)
    n_adegan = len(cerita["adegan"])
    proses = max(1, min(animasi.jumlah_cpu(), int(getattr(config, "RENDER_PROSES", 4)), n_adegan))
    # bagi adegan jadi potongan berurutan dengan jumlah frame seimbang
    total = sum(d["n_frame"] for d in data)
    jml_potong = 1 if proses == 1 else min(n_adegan, proses * 2)
    potong, isi, jalan = [], [], 0
    for i, d in enumerate(data):
        isi.append(i)
        jalan += d["n_frame"]
        if jalan >= total * (len(potong) + 1) / jml_potong and len(potong) < jml_potong - 1:
            potong.append(isi)
            isi = []
    if isi:
        potong.append(isi)
    tugas, f_awal = [], 0
    for j, idx in enumerate(potong):
        tugas.append((idx, kerja / f"potong_{j:02d}.mp4", f_awal))
        f_awal += sum(data[i]["n_frame"] for i in idx)
    lapor(f"🎬 Menganimasikan {n_adegan} adegan ({proses} proses sekaligus)...")
    selesai = 0
    if proses > 1:
        try:
            import multiprocessing as _mp
            from concurrent.futures import ProcessPoolExecutor, as_completed
            with ProcessPoolExecutor(max_workers=proses, mp_context=_mp.get_context("fork")) as ex:
                for fut in as_completed([ex.submit(_render_potongan, t) for t in tugas]):
                    selesai += fut.result()
                    lapor(f"🎬 Adegan {selesai}/{n_adegan} selesai")
        except Exception as e:
            print("Render paralel gagal, ulang satu per satu:", e, flush=True)
            lapor("⚠️ Render paralel gagal, dilanjutkan satu per satu...")
            proses = 1
    if proses == 1:
        selesai = 0
        for t in tugas:
            selesai += _render_potongan(t)
            lapor(f"🎬 Adegan {selesai}/{n_adegan} selesai")
    segmen = [t[1] for t in tugas]
    tunda_awal = 0
    if sampul_path:
        try:   # sampul juga jadi frame PERTAMA video (TikTok memakai frame pertama sebagai foto utama)
            segmen.insert(0, animasi.segmen_gambar(sampul_path, kerja / "potong_sampul_awal.mp4", SAMPUL_AWAL))
            tunda_awal = SAMPUL_AWAL
        except Exception as e:
            print("Sampul awal gagal:", e, flush=True)
        try:
            segmen.append(animasi.segmen_gambar(sampul_path, kerja / "potong_sampul.mp4", 0.5))
        except Exception as e:
            print("Segmen sampul gagal:", e, flush=True)
    animasi.gabung_segmen(segmen, suara_full, lagu, out, tunda=tunda_awal)
    _RENDER = None


def buat_video(tema=None, lapor=print, nama_tokoh=None, lanjutan=None):
    # PROYEK LAGU ANAK: tema "anak" (lagu acak) atau kategori lagu -> animasi lagu anak
    try:
        import lagu as _lagu
        kategori_lagu = tuple(_lagu.KATEGORI)
    except ImportError:
        kategori_lagu = ()
    if tema == "anak" or tema in kategori_lagu:
        import video_lagu
        return video_lagu.buat(None if tema == "anak" else tema, nama_tokoh, lapor)
    if lanjutan:  # mode seri: tema & tokoh utama sama dengan part sebelumnya
        tema = lanjutan.get("tema") or tema
        nama_tokoh = lanjutan.get("utama") or nama_tokoh
    kerja = config.DATA_DIR / f"kerja_{int(time.time())}"
    kerja.mkdir(parents=True, exist_ok=True)
    if lanjutan and karakter.cari(lanjutan.get("utama") or ""):
        utama = karakter.cari(lanjutan["utama"])   # seri: tokoh utama tetap sama
    elif tema == "legenda":
        utama = karakter.KARAKTER[0]
    elif tema in ("wonogiri", "fakta"):
        utama = karakter.pilih_utama(None)   # nama_tokoh = pilihan tempat, bukan nama tokoh
    elif tema == "kisah":
        utama = karakter.pilih_utama_3d(None)   # Kisah 3D: pemeran warga desa 3D
    else:
        utama = karakter.pilih_utama(nama_tokoh)
    _waktu.clear()
    t_mulai = time.time()
    media._gemini_tts_mati = False   # tiap video baru: coba lagi suara Gemini (kuota mungkin sudah kembali)
    if hasattr(media, "_el_mati"):
        media._el_mati = False       # tiap video baru: coba lagi ElevenLabs (saldo mungkin sudah diisi)
    media._alasan_dilapor = False
    media._tts_habis.clear()

    # 1) Naskah + suara. Ambil dulu dari STOK SUARA (naskah yang sudah direkam suara Gemini-nya)
    cerita, data = None, []
    if not lanjutan and stok_suara and config.MESIN_SUARA == "gemini":   # stok berisi suara Gemini
        try:
            cerita = stok_suara.ambil(tema, nama_tokoh, kerja,
                                      lengkap_saja=config.MESIN_SUARA == "gemini" and not izinkan_cadangan)
        except Exception as e:
            print("Stok suara dilewati:", e, flush=True)
            cerita = None
    if cerita and cerita.get("tema") == "fakta" and story.ada_setan(cerita):
        cerita = None   # stok lama fakta yang masih memakai tokoh hantu tidak dipakai
    if cerita and cerita.get("tema") == "legenda":
        karakter.daftarkan_sementara(cerita.get("pemeran") or [])   # tokoh khusus cerita ini
    if cerita:
        lapor(f"📦 Pakai stok suara: {cerita['judul']} ({cerita['tema']}, tokoh utama {cerita['utama']}) · "
              f"sisa stok {stok_suara.jumlah()}")
        data = _data_dari_suara(cerita, kerja)
        if sum(d["lama"] for d in data) < config.MIN_DETIK * 0.6 or any(d is None for d in data):
            lapor("⚠️ Stok suara tidak lengkap, bikin naskah baru.")
            cerita, data = None, []
    if not cerita:
        wajib = config.MESIN_SUARA == "gemini" and not izinkan_cadangan
        if wajib and media.habis("suara") and not media.cek_suara_nyata():   # cek langsung ke Gemini dulu
            raise SuaraGeminiHabis("Kuota suara Gemini hari ini sudah habis dan stok suara yang cocok kosong.")
        cerita, data, _ = _naskah_dan_suara(tema, utama, nama_tokoh, lanjutan, kerja, lapor, wajib_gemini=wajib)
    # Video kurang panjang: tambah jeda napas kecil yang merata di antara adegan (maks 0,45 dtk/adegan).
    # TIDAK lagi menambah hening panjang di adegan terakhir (dulu bikin gambar diam lama di akhir video).
    kurang = config.MIN_DETIK - sum(d["lama"] for d in data)
    if kurang > 0 and data:
        tambah = min(0.45, kurang / len(data))
        for d in data:
            d["lama"] += tambah

    # AWAL VIDEO: beri jeda 0,35 dtk sebelum kalimat pertama + suara masuk halus, supaya suku kata pertama
    # tidak "kepotong" (pemutar TikTok/HP sering memakan awal audio) dan judul sempat tampil dulu.
    if data and not getattr(config, "HOOK_PEMBUKA", False):
        awal = 0.35
        try:
            d0 = data[0]
            mp3a = kerja / "suara_awal.mp3"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(d0["mp3"]), "-af",
                            f"afade=t=in:d=0.04,adelay={int(awal * 1000)}:all=1", "-b:a", "192k", str(mp3a)],
                           check=True)
            d0["mp3"] = mp3a
            d0["lama"] += awal
            d0["kata"] = [(k_[0], k_[1], k_[2] + awal, k_[3] + awal) for k_ in d0.get("kata") or []]
        except Exception as e:
            print("Jeda awal dilewati:", e, flush=True)

    # HOOK: buka video dengan cuplikan 2 detik momen klimaks + teks pemancing, lalu cerita mulai dari awal
    if getattr(config, "HOOK_PEMBUKA", True) and len(cerita["adegan"]) > 4:
        import copy
        ip = min(cerita.get("puncak", len(data) - 2), len(data) - 1)
        cuplik = copy.deepcopy(cerita["adegan"][ip])
        cuplik["teaser"] = True
        cuplik["teks_hook"] = cerita.get("teks_hook", "Tunggu sampai akhir...")
        if cuplik.get("tokoh"):
            cuplik["shot"] = "dekat"
        d_cuplik = dict(data[ip])
        # potong cuplikan tepat di akhir kata (bukan di tengah kata) + suara memudar halus
        batas = min(2.6, data[ip]["lama_bicara"] + 0.2)
        akhir_kata = [k_[3] for k_ in data[ip].get("kata") or [] if k_[3] <= 2.6]
        if akhir_kata and data[ip]["lama_bicara"] > 2.6:
            batas = max(1.4, akhir_kata[-1] + 0.12)
        d_cuplik["lama"] = batas
        d_cuplik["kata"] = []
        try:
            mp3c = kerja / "suara_cuplik.mp3"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(data[ip]["mp3"]), "-t", f"{batas:.2f}",
                            "-af", f"afade=t=out:st={max(0.0, batas - 0.25):.2f}:d=0.25",
                            "-b:a", "192k", str(mp3c)], check=True)
            d_cuplik["mp3"] = mp3c
        except Exception as e:
            print("Cuplikan suara dilewati:", e, flush=True)
        cerita["adegan"].insert(0, cuplik)
        data.insert(0, d_cuplik)
    # Kunci ke frame: durasi suara tiap adegan = tepat n_frame / FPS, dihitung dari waktu kumulatif
    # supaya pembulatan tidak menumpuk (suara & teks tidak bergeser di akhir video)
    jalan, frame_lalu = 0.0, 0
    for d in data:
        jalan += d["lama"]
        frame_akhir = round(jalan * animasi.FPS)
        d["n_frame"] = max(1, frame_akhir - frame_lalu)
        d["lama"] = d["n_frame"] / animasi.FPS
        frame_lalu = frame_akhir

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

    # 2b) Efek suara (whoosh pindah tempat, gedebuk jatuh, kaget, petir, hujan, pintu)
    try:
        if sfx:
            sfx.campur(suara_full, _kejadian_sfx(cerita, data))
    except Exception as e:
        print("SFX gagal:", e, flush=True)

    # 3) Latar tiap tempat
    lapor(f"🏞️ Membuat {len(cerita['latar']) or 1} latar tempat...")
    t0 = time.time()
    latar = _buat_latar(cerita, kerja, lapor)
    _waktu["latar"] = time.time() - t0

    # 4) Animasi
    hasil_dir = config.DATA_DIR / "hasil"
    hasil_dir.mkdir(exist_ok=True)
    nama = f"{time.strftime('%Y%m%d_%H%M')}_{cerita['tema']}.mp4"
    out = hasil_dir / nama
    lagu = video._pilih_musik(cerita["tema"])   # musik milikmu di folder musik/ (kalau ada)
    if not lagu and config.MUSIK_OTOMATIS and musik_latar:
        try:
            bagian = None
            if cerita["tema"] in ("kisah", "kisah-kartun"):   # musik ikut perasaan tiap adegan (sedih/senang/tegang)
                bagian, t_ = [], SAMPUL_AWAL
                for a_, d_ in zip(cerita["adegan"], data):
                    bagian.append((t_, d_["lama"], a_.get("suasana", "")))
                    t_ += d_["lama"]
            lagu = musik_latar.buat(kerja / "musik.wav", sum(d["lama"] for d in data) + (SAMPUL_AWAL if bagian else 0),
                                    cerita["tema"], seed=int(time.time()), bagian=bagian,
                                    gamelan=bool(bagian) and musik_latar.perlu_gamelan(
                                        " ".join([str(cerita.get("judul", "")), str(cerita.get("ringkasan", ""))]
                                                 + [str(a_.get("narasi", "")) for a_ in cerita["adegan"]])))
        except Exception as e:
            print("Musik gagal:", e, flush=True)
    # SAMPUL: gambar menarik (tokoh kaget + teks besar) untuk thumbnail TikTok/Facebook
    sampul_path = None
    try:
        import sampul
        ip = min(max(0, int(cerita.get("puncak", 0) or 0)), len(cerita["adegan"]) - 1)
        kode = cerita["adegan"][ip].get("latar")
        bg = (latar.get(kode) or next(iter(latar.values())))["lebar"]
        sampul_path = sampul.buat(cerita, bg, hasil_dir / (nama + ".sampul.jpg"))
        lapor("🖼️ Sampul video dibuat")
    except Exception as e:
        print("Sampul gagal:", e, flush=True)
    t_anim = time.time()
    _render_video(cerita, data, latar, kerja, suara_full, lagu, out, lapor, sampul_path)
    if sampul_path:   # sampul ditempel 0,5 detik di akhir video -> dipakai sebagai cover TikTok
        cerita["sampul_ms"] = 100   # sampul ada di awal video
    _waktu["animasi"] = time.time() - t_anim

    def _mnt(d):
        m, d = divmod(int(d), 60)
        return f"{m}m{d:02d}d" if m else f"{d}d"
    try:
        import biaya
        biaya.catat_video()
    except Exception:
        pass
    lapor("⏱️ Lama tiap tahap: " + " · ".join(f"{n} {_mnt(_waktu[k])}" for k, n in
          (("naskah", "📝 naskah"), ("suara", "🎙️ suara"), ("latar", "🖼️ latar"), ("animasi", "🎬 animasi"))
          if k in _waktu) + f" · total {_mnt(time.time() - t_mulai)}")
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
        Path(str(v) + ".sampul.jpg").unlink(missing_ok=True)


def isi_bank(jumlah=20, lapor=print):
    """Buat latar AI untuk banyak tempat sekaligus & simpan ke bank (pakai saat kuota AI gambar masih ada).
    Berhenti sendiri kalau AI gambar sudah limit."""
    import random as _r
    import story
    import tempat as _tempat
    sudah = {x.get("kode") for x in latar_bank._baca()}
    calon = []
    for item in _tempat.TOKO + _tempat.ALAM:
        calon.append((item[0][0].replace(" ", "_"), True))
    for item in _tempat.DALAM:
        calon.append((item[0][0].replace(" ", "_"), False))
    calon += [("gang_kampung", True), ("pemakaman_desa", True), ("pos_ronda", True), ("sawah", True), ("pantai", True),
              ("hutan_jati", True), ("pasar", True), ("masjid", True), ("sekolah", True), ("warung", True),
              ("kamar", False), ("dapur", False), ("ruang_tamu", False), ("kelas", False)]
    kerja = config.DATA_DIR / "kerja_bank"
    kerja.mkdir(parents=True, exist_ok=True)
    dibuat, gagal_beruntun = 0, 0
    _r.shuffle(calon)
    for kode, luar in calon:
        if dibuat >= jumlah:
            break
        for tema, langit in (("horor", "malam"), ("lucu", "siang" if luar else "")):
            kunci = f"{kode}|{tema}"
            if kunci in sudah:
                continue
            sebelum = latar_bank.jumlah()
            cerita = {"tema": tema, "gaya_gambar": story.GAYA_GAMBAR[tema],
                      "latar": {kunci: {"gambar": kode.replace("_", " ") + " in Indonesia", "luar": luar, "langit": langit}}}
            try:
                _buat_latar(cerita, kerja, lambda *_: None)
            except Exception as e:
                print("isi_bank:", e, flush=True)
            if latar_bank.jumlah() > sebelum:
                dibuat += 1
                gagal_beruntun = 0
                if dibuat % 5 == 0:
                    lapor(f"🖼️ Bank latar: {dibuat}/{jumlah} dibuat...")
            else:
                gagal_beruntun += 1
                if gagal_beruntun >= 3:
                    lapor(f"⏸️ AI gambar sedang limit. Berhenti di {dibuat} latar baru. Total bank: {latar_bank.jumlah()}")
                    return dibuat
            if dibuat >= jumlah:
                break
    lapor(f"✅ Selesai: {dibuat} latar baru. Total bank: {latar_bank.jumlah()} latar.")
    return dibuat


# ================================================================ STOK SUARA
_kunci_stok = __import__("threading").Lock()


def _lengkapi_stok(lapor):
    """Ganti baris yang masih suara cadangan di stok dengan suara Gemini (kalau kuota ada)."""
    import json as _j
    if stok_suara is None:
        return
    for d, meta in stok_suara.belum_lengkap():
        if media.habis("suara") or media._gemini_tts_mati:
            return
        try:
            cerita = _j.loads((d / "cerita.json").read_text())
        except Exception:
            continue
        kurang = [i for i in meta.get("kurang", []) if i < len(cerita["adegan"])]
        media.konteks_cerita = _konteks(cerita)
        if hasattr(karakter, "atur_narator"):   # aman walau karakter.py versi lama
            karakter.atur_narator(cerita.get("tema", ""))
        media.tema_cerita = cerita.get("tema", "")
        per_tokoh = {}
        for i in kurang:
            k = karakter.cari(cerita["adegan"][i].get("bicara")) or karakter.cari(cerita.get("utama")) or karakter.KARAKTER[0]
            per_tokoh.setdefault(k["nama"], (k, []))[1].append(i)
        sisa = set(kurang)
        for nama, (k, idx) in per_tokoh.items():
            baru = [d / f"baru_{i:02d}.mp3" for i in idx]
            teks = [_kata_berwarna(cerita["adegan"][i]["narasi"])[0] for i in idx]
            ek = [next((t.get("ekspresi", "") for t in cerita["adegan"][i].get("tokoh") or []
                        if isinstance(t, dict) and karakter.cari(t.get("nama")) is k), "") for i in idx]
            arah = [media.arahan_bicara(cerita["adegan"][i].get("gaya", ""), e, cerita["adegan"][i].get("suasana", ""))
                    for i, e in zip(idx, ek)]
            ok = media.suara_tokoh_hemat(k, teks, baru, lapor, arah)
            for i, v, b, e in zip(idx, ok, baru, ek):
                if v and _durasi_aman(b):
                    media.terapkan_efek(b, k, f'{cerita["adegan"][i].get("gaya", "")} {cerita["adegan"][i].get("suasana", "")}', e)
                    b.replace(d / f"suara_{i:02d}.mp3")
                    sisa.discard(i)
                elif b.exists():
                    b.unlink()
        stok_suara.tandai(d, meta, sorted(sisa))


def isi_stok(jumlah=5, tema=None, lapor=print):
    """Rekam naskah + suara Gemini sebanyak `jumlah` selagi kuota suara masih ada, simpan ke stok.
    Berhenti sendiri kalau kuota suara Gemini habis."""
    if stok_suara is None:
        lapor("⚠️ File stok_suara.py belum di-upload ke GitHub.")
        return 0
    if not _kunci_stok.acquire(blocking=False):
        lapor("⏳ Perekaman stok suara sedang berjalan.")
        return 0
    try:
        media._gemini_tts_mati = False
        media._tts_habis.clear()
        _lengkapi_stok(lambda *_: None)
        dibuat = 0
        tema_list = [tema] if tema else None
        while dibuat < jumlah:
            while sedang_video:     # video sedang dibuat -> stok mengalah dulu
                time.sleep(20)
            if media.habis("suara") or media._gemini_tts_mati:
                lapor(f"⏸️ Kuota suara Gemini habis. Berhenti di {dibuat} naskah baru. "
                      f"Total stok: {stok_suara.jumlah()}")
                return dibuat
            if stok_suara.jumlah() >= stok_suara.MAKS:
                lapor(f"📦 Stok suara sudah penuh ({stok_suara.MAKS}).")
                return dibuat
            if tema_list:
                t = tema_list[dibuat % len(tema_list)]
            else:   # isi tema yang stoknya paling sedikit, supaya pilihan tema apa pun ada stoknya
                per = stok_suara.ringkasan()
                t = min(list(dict.fromkeys(config.TEMA + ["horor-lucu"])), key=lambda x: per.get(x, 0))
            kerja = config.DATA_DIR / f"stok_kerja_{int(time.time())}"
            kerja.mkdir(parents=True, exist_ok=True)
            try:
                utama = karakter.KARAKTER[0] if t == "legenda" else karakter.pilih_utama(None)
                cerita, data, gemini = _naskah_dan_suara(t, utama, None, None, kerja, lambda *_: None)
                total = sum(d["lama"] for d in data)
                kurang = [i for i, g in enumerate(gemini) if not g]
                if total >= config.MIN_DETIK * 0.8 and len(kurang) < len(gemini):   # minimal ada suara Gemini
                    stok_suara.simpan(cerita, kerja, len(cerita["adegan"]), tema_minta=t, kurang=kurang)
                    dibuat += 1
                    lapor(f"🎙️ Stok suara {dibuat}/{jumlah}: <b>{cerita['judul']}</b> ({cerita['tema']}, "
                          f"{cerita['utama']}, {total:.0f} detik)" + (f" · {len(kurang)} baris menunggu kuota" if kurang else ""))
                elif media._gemini_tts_mati:
                    continue   # kuota habis di tengah jalan, dicek di awal putaran
                else:
                    lapor("⚠️ Naskah dilewati (suara terlalu pendek).")
            except Exception as e:
                print("isi_stok:", e, flush=True)
                lapor(f"⚠️ Gagal merekam 1 naskah: {str(e)[:120]}")
                if "kuota" in str(e).lower() or "quota" in str(e).lower():
                    return dibuat
            finally:
                shutil.rmtree(kerja, ignore_errors=True)
        lapor(f"✅ Selesai: {dibuat} naskah bersuara baru. Total stok suara: {stok_suara.jumlah()}")
        return dibuat
    finally:
        _kunci_stok.release()
