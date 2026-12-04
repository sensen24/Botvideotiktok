"""Membuat suara narator (edge-tts) dan gambar adegan (Pollinations / Replicate)."""
import asyncio
import random
import re
import subprocess
import time
import urllib.parse

import requests

import config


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
            return asyncio.run(_tts(teks, path, suara, pitch, _tambah_rate(rate)))
        except Exception:
            if coba == 2:
                raise
            time.sleep(3)


# ---------------- SUARA EKSPRESIF (Gemini TTS) ----------------
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
_tts_model = None
_gemini_tts_mati = False


def _cari_model_tts():
    global _tts_model
    if config.GEMINI_TTS_MODEL:
        _tts_model = config.GEMINI_TTS_MODEL
        return _tts_model
    r = requests.get(f"{GEMINI_BASE}/models", params={"pageSize": 200}, timeout=30,
                     headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    nama = [m["name"].split("/")[-1] for m in r.json().get("models", [])
            if "tts" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
    if not nama:
        raise RuntimeError("Tidak ada model Gemini TTS")
    # urutkan: flash (bukan lite/pro) dulu, versi terbaru dulu
    nama.sort(key=lambda n: ("lite" in n, "pro" in n, [-int(x) for x in re.findall(r"\d+", n)[:2]]))
    _tts_model = nama[0]
    print("Model TTS:", _tts_model, flush=True)
    return _tts_model


def suara_gemini(teks, path, voice, watak, gaya):
    """Suara ekspresif Gemini. Simpan mp3. Kembalikan [] (tanpa waktu per kata)."""
    import base64
    model = _tts_model or _cari_model_tts()
    arahan = f"Kamu adalah {watak}. Ucapkan dalam bahasa Indonesia gaul"
    if gaya:
        arahan += f", dengan gaya {gaya}"
    body = {
        "contents": [{"parts": [{"text": f"{arahan}:\n{teks}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    for coba in range(4):
        r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", json=body, timeout=120,
                          headers={"x-goog-api-key": config.GEMINI_API_KEY})
        if r.status_code == 200:
            bagian = r.json()["candidates"][0]["content"]["parts"]
            data = next(p["inlineData"]["data"] for p in bagian if "inlineData" in p)
            pcm = path.with_suffix(".pcm")
            pcm.write_bytes(base64.b64decode(data))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                            "-i", str(pcm), "-af", "silenceremove=start_periods=1:start_threshold=-50dB",
                            "-b:a", "128k", str(path)], check=True)
            pcm.unlink(missing_ok=True)
            return []
        if r.status_code in (429, 500, 503) and coba < 3:
            time.sleep(20 * (coba + 1))  # kuota per menit habis / server sibuk
            continue
        raise RuntimeError(f"Gemini TTS {r.status_code}: {r.text[:200]}")


def suara_tokoh(k, teks, path, gaya="", lapor=print):
    """Pakai Gemini TTS (ekspresif). Kalau gagal/kuota habis -> edge-tts."""
    global _gemini_tts_mati
    if config.MESIN_SUARA == "gemini" and not _gemini_tts_mati and k.get("gemini"):
        try:
            voice, watak = k["gemini"]
            return suara_gemini(teks, path, voice, watak, gaya)
        except Exception as e:
            print("Gemini TTS gagal ->", e, flush=True)
            if "429" in str(e) or "quota" in str(e).lower():
                _gemini_tts_mati = True  # kuota harian habis, sisa video pakai edge-tts
                lapor("⚠️ Kuota suara Gemini habis, sisa adegan pakai suara cadangan.")
    suara, pitch, rate = k["suara"]
    return buat_suara(teks, path, suara, pitch, rate)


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


def _cloudflare(prompt, seed, path):
    import base64
    url = (f"https://api.cloudflare.com/client/v4/accounts/{config.CF_ACCOUNT_ID}"
           "/ai/run/@cf/black-forest-labs/flux-1-schnell")
    r = requests.post(url, timeout=120,
                      headers={"Authorization": f"Bearer {config.CF_API_TOKEN}"},
                      json={"prompt": prompt[:2000], "steps": config.CF_STEPS})
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:200]}")
    path.write_bytes(base64.b64decode(r.json()["result"]["image"]))


def _penyedia():
    """Urutan penyedia gambar yang dicoba. IMAGE_PROVIDER=auto -> pakai yang kuncinya ada."""
    semua = {
        "cloudflare": (_cloudflare, bool(config.CF_ACCOUNT_ID and config.CF_API_TOKEN)),
        "replicate": (_replicate, bool(config.REPLICATE_API_TOKEN)),
        "pollinations": (_pollinations, bool(config.POLLINATIONS_TOKEN)),
    }
    pilihan = config.IMAGE_PROVIDER
    if pilihan in semua:
        urutan = [pilihan] + [n for n in semua if n != pilihan]
    else:
        urutan = list(semua)
    hasil = [(n, semua[n][0]) for n in urutan if semua[n][1]]
    if not hasil:
        raise RuntimeError("Belum ada kunci AI gambar. Isi CF_ACCOUNT_ID dan CF_API_TOKEN "
                           "(Cloudflare, gratis) di Railway > Variables.")
    return hasil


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
                if any(k in teks for k in ("400", "401", "402", "403")):
                    break  # kunci salah / harus bayar -> langsung coba penyedia lain
                time.sleep(5 * (coba + 1))
    raise RuntimeError("Semua AI gambar gagal: " + " | ".join(error[-3:])[:600])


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
