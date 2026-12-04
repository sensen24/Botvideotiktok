"""Membuat suara narator (edge-tts) dan gambar adegan (Pollinations / Replicate)."""
import asyncio
import random
import subprocess
import time
import urllib.parse

import requests

import config


# ---------------- SUARA ----------------
async def _tts(teks, path):
    import edge_tts
    com = edge_tts.Communicate(teks, config.SUARA, rate=config.KECEPATAN_SUARA)
    await com.save(str(path))


def buat_suara(teks, path):
    for coba in range(3):
        try:
            asyncio.run(_tts(teks, path))
            return path
        except Exception:
            if coba == 2:
                raise
            time.sleep(3)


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
                      json={"prompt": prompt[:2000], "seed": seed % 2_000_000_000,
                            "steps": config.CF_STEPS})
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


def buat_gambar(prompt, seed, path):
    error = []
    for nama, fungsi in _penyedia():
        for coba in range(3):
            try:
                fungsi(prompt, seed + coba, path)
                return path
            except Exception as e:
                error.append(f"{nama}: {e}")
                print("Gambar gagal ->", error[-1], flush=True)
                teks = str(e)
                if any(k in teks for k in ("401", "402", "403")):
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
