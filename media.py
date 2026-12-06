"""Membuat suara narator (edge-tts) dan gambar adegan (Pollinations / Replicate)."""
import asyncio
import random
import re
import subprocess
import time
import urllib.parse

import requests

import config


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


# ---------------- SUARA ----------------
def _tambah_rate(rate):
    """Gabungkan kecepatan karakter dengan KECEPATAN_SUARA global (mis. '+5%')."""
    try:
        a = int(rate.rstrip("%"))
        b = int(config.KECEPATAN_SUARA.rstrip("%"))
        return f"{a + b:+d}%"
    except Exception:
        return rate


async def _tts(teks, path, suara, pitch, rate):
    import edge_tts
    try:
        com = edge_tts.Communicate(teks, suara, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:  # edge-tts versi lama
        com = edge_tts.Communicate(teks, suara, rate=rate, pitch=pitch)
    kata = []
    with open(path, "wb") as f:
        async for c in com.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                kata.append((c["offset"] / 1e7, c["duration"] / 1e7, c["text"]))
    return kata


def buat_suara(teks, path, suara=None, pitch="+0Hz", rate="+0%"):
    """Simpan mp3, kembalikan daftar waktu kata [(mulai, lama, kata)] (bisa kosong)."""
    suara = suara or config.SUARA
    for coba in range(3):
        try:
            hasil = asyncio.run(_tts(teks, path, suara, pitch, _tambah_rate(rate)))
            tmp = path.with_name(path.stem + "_n.mp3")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af",
                            "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-b:a", "160k", str(tmp)],
                           check=True)
            tmp.replace(path)
            return hasil
        except Exception:
            if coba == 2:
                raise
            time.sleep(3)


# ---------------- SUARA EKSPRESIF (Gemini TTS) ----------------
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
_tts_model = None
_gemini_tts_mati = False


# ---------------- PANTAU KUOTA HARIAN (suara Gemini & latar Cloudflare) ----------------
import json as _json
from datetime import datetime as _dt, timedelta as _td
from zoneinfo import ZoneInfo as _ZI

_FILE_KUOTA = config.DATA_DIR / "kuota.json"
WIB, PT = _ZI("Asia/Jakarta"), _ZI("America/Los_Angeles")


def _muat_kuota():
    try:
        return _json.loads(_FILE_KUOTA.read_text())
    except Exception:
        return {}


_kuota = _muat_kuota()


def _simpan_kuota():
    try:
        _FILE_KUOTA.write_text(_json.dumps(_kuota))
    except Exception as e:
        print("Gagal simpan kuota:", e, flush=True)


def reset_suara():
    """Kuota harian Gemini reset jam 00:00 waktu Pasifik (AS) = 15.00 WIB (14.00 WIB saat musim panas AS)."""
    besok = (_dt.now(PT) + _td(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return besok.timestamp()


def reset_latar():
    """Kuota harian Cloudflare reset jam 00:00 UTC = 07.00 WIB."""
    return (int(time.time()) // 86400 + 1) * 86400


def catat_habis(jenis):
    _kuota[f"{jenis}_habis_sampai"] = reset_suara() if jenis == "suara" else reset_latar()
    _simpan_kuota()


def catat_pakai(jenis, n=1):
    hari = _dt.now(PT if jenis == "suara" else _ZI("UTC")).strftime("%Y-%m-%d")
    if _kuota.get(f"{jenis}_hari") != hari:
        _kuota[f"{jenis}_hari"], _kuota[f"{jenis}_jumlah"] = hari, 0
    _kuota[f"{jenis}_jumlah"] = _kuota.get(f"{jenis}_jumlah", 0) + n
    _simpan_kuota()


def habis(jenis):
    return time.time() < _kuota.get(f"{jenis}_habis_sampai", 0)


def status_kuota():
    """Info siap/tidak untuk suara & latar, jam siap (WIB), dan pemakaian hari ini."""
    hasil = {}
    for jenis in ("suara", "latar"):
        sampai = _kuota.get(f"{jenis}_habis_sampai", 0)
        siap = time.time() >= sampai
        jam_reset = reset_suara() if jenis == "suara" else reset_latar()
        target = jam_reset if siap else sampai
        hari = _dt.now(PT if jenis == "suara" else _ZI("UTC")).strftime("%Y-%m-%d")
        hasil[jenis] = {"siap": siap, "jam": _dt.fromtimestamp(target, WIB).strftime("%H.%M"),
                        "menit": max(0, int((target - time.time()) // 60)),
                        "dipakai": _kuota.get(f"{jenis}_jumlah", 0) if _kuota.get(f"{jenis}_hari") == hari else 0}
    return hasil


_tts_daftar = []        # semua model TTS yang tersedia, dipakai bergiliran
_tts_habis = set()      # model yang kuota hariannya sudah habis


def _cari_model_tts():
    """Daftar model Gemini TTS (flash dulu, lalu lite). Masing-masing punya kuota harian sendiri."""
    global _tts_daftar
    if _tts_daftar:
        return _tts_daftar
    if config.GEMINI_TTS_MODEL:
        _tts_daftar = [config.GEMINI_TTS_MODEL]
        return _tts_daftar
    r = requests.get(f"{GEMINI_BASE}/models", params={"pageSize": 200}, timeout=30,
                     headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    nama = [m["name"].split("/")[-1] for m in r.json().get("models", [])
            if "tts" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
    if not nama:
        raise RuntimeError("Tidak ada model Gemini TTS")
    nama.sort(key=lambda n: ("pro" in n, "lite" in n, [-int(x) for x in re.findall(r"\d+", n)[:2]]))
    _tts_daftar = nama
    print("Model TTS:", nama, flush=True)
    return _tts_daftar


class KuotaHabis(Exception):
    pass


def _gemini_sekali(prompt, voice, speaker_config=None):
    """Kirim 1 permintaan TTS. Kalau kuota harian 1 model habis, pindah ke model TTS lain."""
    import base64
    speech = speaker_config or {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}
    for model in _cari_model_tts():
        if model in _tts_habis:
            continue
        for coba in range(3):
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", json=body, timeout=180,
                              headers={"x-goog-api-key": config.GEMINI_API_KEY})
            if r.status_code == 200:
                catat_pakai("suara")
                bagian = r.json()["candidates"][0]["content"]["parts"]
                return base64.b64decode(next(p["inlineData"]["data"] for p in bagian if "inlineData" in p))
            teks = r.text
            if r.status_code == 429 and ("per_day" in teks or "PerDay" in teks or "daily" in teks.lower()
                                         or "RPD" in teks or coba == 2):
                _tts_habis.add(model)       # kuota harian model ini habis -> model berikutnya
                print("Kuota TTS habis:", model, flush=True)
                break
            if r.status_code in (429, 500, 503):
                time.sleep(22 * (coba + 1))  # batas per menit / server sibuk
                continue
            raise RuntimeError(f"Gemini TTS {r.status_code}: {teks[:200]}")
    raise KuotaHabis("Kuota suara Gemini hari ini habis di semua model")


def _rapikan_audio(pcm_bytes, path, sr=24000):
    """PCM mentah -> mp3: buang hening di awal/akhir, samakan volume, sedikit lebih jernih."""
    pcm = path.with_suffix(".pcm")
    pcm.write_bytes(pcm_bytes)
    saring = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
              "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse,"
              "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1",
                    "-i", str(pcm), "-af", saring, "-ar", "44100", "-b:a", "160k", str(path)], check=True)
    pcm.unlink(missing_ok=True)


def suara_gemini(teks, path, voice, watak, gaya):
    """Suara ekspresif Gemini. Simpan mp3. Kembalikan [] (tanpa waktu per kata).
    Dijaga supaya AI tidak ikut membacakan arahan gayanya."""
    n_kata = max(1, len(teks.split()))
    batas_wajar = n_kata / 1.6 + 1.8          # detik maksimal yang masuk akal untuk kalimat ini
    arahan = f"Ucapkan dengan {gaya or 'ekspresif dan natural'} ({watak})"
    for prompt in (f"{arahan}:\n\"{teks}\"", teks):   # kalau kepanjangan, ulangi tanpa arahan
        _rapikan_audio(_gemini_sekali(prompt, voice), path)
        if durasi(path) <= batas_wajar:
            return []
        print(f"TTS terlalu panjang ({durasi(path):.1f}s > {batas_wajar:.1f}s), ulangi", flush=True)
    raise RuntimeError("Suara Gemini tidak sesuai teks")


def _potong_di_jeda(pcm_bytes, n, sr=24000):
    """Potong audio jadi n bagian di n-1 jeda hening terpanjang. None kalau tidak meyakinkan."""
    import numpy as np
    a = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32)
    hop = int(sr * 0.02)
    m = len(a) // hop
    if m < n * 10:
        return None
    rms = np.sqrt(np.mean(a[:m * hop].reshape(m, hop) ** 2, axis=1) + 1e-6)
    sunyi = rms < max(np.percentile(rms, 95) * 0.06, 120)
    jeda, i = [], 0
    while i < m:  # kumpulkan rentang hening
        if sunyi[i]:
            j = i
            while j < m and sunyi[j]:
                j += 1
            if i > 0 and j < m:
                jeda.append((j - i, i, j))
            i = j
        else:
            i += 1
    if len(jeda) < n - 1:
        return None
    pilih = sorted(sorted(jeda, reverse=True)[:n - 1], key=lambda x: x[1])
    if n > 1 and pilih[-1][0] * 0.02 < 0.35:  # jeda antar kalimat harus jelas (>0.35 detik)
        return None
    titik = [0] + [(x[1] + x[2]) // 2 * hop for x in pilih] + [len(a)]
    return [a[titik[k]:titik[k + 1]].astype(np.int16).tobytes() for k in range(n)]


def suara_tokoh_hemat(k, kalimat, paths, lapor=print):
    """Buat suara SEMUA kalimat milik 1 tokoh dengan 1 permintaan Gemini (hemat kuota).
    Hasil: daftar True/False per kalimat (False = harus dibuat ulang satu-satu)."""
    global _gemini_tts_mati
    hasil = [False] * len(kalimat)
    if config.MESIN_SUARA != "gemini" or _gemini_tts_mati or habis("suara") or not k.get("gemini") or not kalimat:
        return hasil
    voice, watak = k["gemini"]
    for mulai in range(0, len(kalimat), 10):          # maks 10 kalimat per permintaan
        grup = kalimat[mulai:mulai + 10]
        teks = "\n\n".join(f"{x.strip()}" for x in grup)
        prompt = (f"Kamu adalah {watak}. Bacakan baris-baris berikut dalam bahasa Indonesia dengan "
                  f"ekspresif dan natural. Diam selama 1,5 detik di antara setiap baris. Jangan membaca "
                  f"apa pun selain baris-baris ini:\n\n{teks}")
        try:
            pcm = _gemini_sekali(prompt, voice)
        except KuotaHabis:
            _gemini_tts_mati = True
            catat_habis("suara")
            lapor("⚠️ Kuota suara Gemini hari ini habis, sisa kalimat pakai suara cadangan.")
            return hasil
        except Exception as e:
            print("TTS hemat gagal:", e, flush=True)
            continue
        potong = _potong_di_jeda(pcm, len(grup))
        if not potong:
            print("TTS hemat: jeda tidak jelas, dibuat per kalimat", flush=True)
            continue
        for j, bagian in enumerate(potong):
            idx = mulai + j
            _rapikan_audio(bagian, paths[idx])
            n_kata = max(1, len(grup[j].split()))
            d = durasi(paths[idx])
            if n_kata / 6.0 <= d <= n_kata / 1.3 + 2.0:   # panjang suaranya masuk akal untuk teks ini
                hasil[idx] = True
    return hasil


def suara_tokoh(k, teks, path, gaya="", lapor=print):
    """Pakai Gemini TTS (ekspresif). Kalau gagal/kuota habis -> edge-tts."""
    global _gemini_tts_mati
    if config.MESIN_SUARA == "gemini" and not _gemini_tts_mati and not habis("suara") and k.get("gemini"):
        try:
            voice, watak = k["gemini"]
            return suara_gemini(teks, path, voice, watak, gaya)
        except Exception as e:
            print("Gemini TTS gagal ->", e, flush=True)
            if isinstance(e, KuotaHabis) or "429" in str(e) or "quota" in str(e).lower():
                _gemini_tts_mati = True  # kuota harian habis, sisa video pakai edge-tts
                catat_habis("suara")
                lapor("⚠️ Kuota suara Gemini habis, sisa adegan pakai suara cadangan.")
    suara, pitch, rate = k["suara"]
    return buat_suara(teks, path, suara, pitch, rate)


def waktu_kata_dari_audio(path, kata):
    """Perkirakan waktu tiap kata dari suara: cari bagian yang bersuara (bukan jeda),
    lalu bagi kata menurut jumlah suku kata HANYA di bagian bersuara. Jauh lebih pas daripada dibagi rata."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if len(a) < 1600 or not kata:
        return []
    hop = 160  # 10 ms
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-6)
    ambang = max(np.percentile(rms, 95) * 0.12, 200)
    bunyi = rms > ambang
    # tutup jeda pendek (< 0.12 s) supaya tidak memecah satu kata
    i = 0
    while i < n:
        if not bunyi[i]:
            j = i
            while j < n and not bunyi[j]:
                j += 1
            if 0 < i and j < n and (j - i) < 12:
                bunyi[i:j] = True
            i = j
        else:
            i += 1
    idx = np.flatnonzero(bunyi)
    if len(idx) == 0:
        return []
    # bobot tiap kata = jumlah suku kata (vokal) + jeda kecil setelah tanda baca
    def bobot(k):
        v = sum(1 for c in k.lower() if c in "aiueo")
        return max(1, v) + (0.8 if k[-1:] in ",.!?" else 0)
    b = np.array([bobot(k) for k in kata], dtype=float)
    batas = np.concatenate([[0], np.cumsum(b) / b.sum()]) * (len(idx) - 1)
    hasil = []
    for w in range(len(kata)):
        m = idx[int(batas[w])] * 0.01
        s_ = idx[int(batas[w + 1])] * 0.01
        hasil.append((m, max(0.08, s_ - m), kata[w]))
    return hasil


def durasi(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


# ---------------- GAMBAR ----------------
def _pollinations(prompt, seed, path):
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
           + f"?width=1080&height=1920&seed={seed}&model=flux&nologo=true")
    headers = {}
    if config.POLLINATIONS_TOKEN:
        headers["Authorization"] = f"Bearer {config.POLLINATIONS_TOKEN}"
    r = requests.get(url, headers=headers, timeout=180)
    r.raise_for_status()
    if not r.headers.get("content-type", "").startswith("image"):
        raise RuntimeError("Pollinations tidak mengirim gambar")
    path.write_bytes(r.content)


def _replicate(prompt, seed, path):
    r = requests.post(
        "https://api.replicate.com/v1/models/black-forest-labs/flux-schnell/predictions",
        headers={"Authorization": f"Bearer {config.REPLICATE_API_TOKEN}", "Prefer": "wait"},
        json={"input": {"prompt": prompt, "aspect_ratio": "9:16", "seed": seed,
                        "output_format": "jpg", "num_outputs": 1}},
        timeout=180)
    r.raise_for_status()
    data = r.json()
    while data.get("status") not in ("succeeded", "failed", "canceled"):
        time.sleep(2)
        data = requests.get(data["urls"]["get"], timeout=60, headers={
            "Authorization": f"Bearer {config.REPLICATE_API_TOKEN}"}).json()
    if data["status"] != "succeeded":
        raise RuntimeError(f"Replicate gagal: {data.get('error')}")
    out = data["output"]
    img = requests.get(out[0] if isinstance(out, list) else out, timeout=120)
    img.raise_for_status()
    path.write_bytes(img.content)


_cf_habis_sampai = 0.0   # kuota harian Cloudflare habis -> lewati sampai reset (00:00 UTC = 07:00 WIB)


class KuotaGambarHabis(RuntimeError):
    pass


def _cloudflare(prompt, seed, path):
    import base64
    global _cf_habis_sampai
    url = (f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}"
           "/ai/run/@cf/black-forest-labs/flux-1-schnell")
    r = requests.post(url, timeout=120,
                      headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"},
                      json={"prompt": prompt[:2000], "steps": config.CF_STEPS})
    if r.status_code == 429:
        teks = r.text.lower()
        if any(k in teks for k in ("4006", "daily", "neuron", "allocation", "quota")):
            _cf_habis_sampai = reset_latar()
            catat_habis("latar")
            raise KuotaGambarHabis("Cloudflare: kuota gambar gratis hari ini habis (reset jam 07:00 WIB)")
        raise RuntimeError(f"Cloudflare 429 (terlalu cepat): {r.text[:150]}")
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:200]}")
    path.write_bytes(base64.b64decode(r.json()["result"]["image"]))
    catat_pakai("latar")


def _huggingface(prompt, seed, path):
    """Hugging Face (token gratis di huggingface.co > Settings > Access Tokens)."""
    r = requests.post(
        f"https://router.huggingface.co/hf-inference/models/{getattr(config, 'HF_MODEL', '') or 'black-forest-labs/FLUX.1-schnell'}",
        headers={"Authorization": f"Bearer {config.HF_TOKEN}"},
        json={"inputs": prompt[:1500], "parameters": {"width": 768, "height": 1344, "seed": seed}}, timeout=180)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
        raise RuntimeError(f"HuggingFace {r.status_code}: {r.text[:150]}")
    path.write_bytes(r.content)


def _penyedia():
    """Latar belakang HANYA dibuat oleh Cloudflare Workers AI."""
    if not (config.CF_ACCOUNT_ID and config.CF_API_TOKEN):
        raise RuntimeError("Belum ada kunci Cloudflare. Isi CF_ACCOUNT_ID dan CF_API_TOKEN di Railway > Variables.")
    if time.time() < _cf_habis_sampai or habis("latar"):
        raise KuotaGambarHabis("Cloudflare: kuota gambar gratis hari ini habis (reset jam 07:00 WIB)")
    return [("cloudflare", _cloudflare)]

KATA_SENSITIF = ["blood", "bloody", "gore", "dead", "death", "die", "dying", "corpse", "body",
                 "kill", "murder", "knife", "weapon", "naked", "nude", "skull", "grave", "zombie",
                 "scream", "terrified", "horror", "creepy", "scary", "demon", "bed", "shower"]


def _aman(prompt):
    """Versi prompt yang lebih lembut kalau filter NSFW salah tangkap."""
    teks = prompt
    for k in KATA_SENSITIF:
        teks = re.sub(rf"\b{k}\w*", "", teks, flags=re.I)
    return "Cute family friendly 2D cartoon, kid-safe. " + re.sub(r"\s+", " ", teks)


def buat_gambar(prompt, seed, path):
    error = []
    try:
        return _coba_semua(prompt, seed, path, error)
    except Exception:
        if not any("NSFW" in e or "nsfw" in e for e in error):
            raise
    print("Prompt kena filter, coba versi aman", flush=True)
    return _coba_semua(_aman(prompt), seed + 99, path, error)


def _coba_semua(prompt, seed, path, error):
    for nama, fungsi in _penyedia():
        for coba in range(3):
            try:
                fungsi(prompt, seed + coba, path)
                return path
            except Exception as e:
                error.append(f"{nama}: {e}")
                print("Gambar gagal ->", error[-1], flush=True)
                teks = str(e)
                if isinstance(e, KuotaGambarHabis) or any(k in teks for k in ("400", "401", "402", "403")):
                    break  # kuota habis / kunci salah / harus bayar -> langsung coba penyedia lain
                time.sleep((15 if "429" in teks else 5) * (coba + 1))   # 429 = terlalu cepat, tunggu lebih lama
    raise RuntimeError("Cloudflare gagal: " + " | ".join(error[-3:])[:600])


def prompt_gambar(cerita, adegan):
    import karakter
    tokoh = []
    for nama in (adegan.get("tokoh") or [])[:2]:
        k = karakter.cari(str(nama))
        if k:
            tokoh.append(f"{k['nama']} is a {k['tampilan']}")
    pemeran = (" Characters: " + "; ".join(tokoh) + ".") if tokoh else ""
    return (f"{cerita['gaya_gambar']}.{pemeran} "
            f"Scene: {adegan['gambar']}. Vertical 9:16 composition, no text, no watermark.")


def seed_acak():
    return random.randint(1, 2_000_000_000)
