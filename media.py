"""Membuat suara narator (edge-tts) dan gambar adegan (Pollinations / Replicate)."""
import asyncio
import random
import re
import subprocess
import time
import urllib.parse

import requests
from pathlib import Path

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


# Suara cadangan (edge-tts) yang bisa membaca bahasa Indonesia dengan logat Nusantara.
SUARA_EDGE_WANITA = {"id-ID-GadisNeural", "jv-ID-SitiNeural", "su-ID-TutiNeural", "ms-MY-YasminNeural"}


def buat_suara(teks, path, suara=None, pitch="+0Hz", rate="+0%"):
    """Simpan mp3, kembalikan daftar waktu kata [(mulai, lama, kata)] (bisa kosong)."""
    suara = suara or config.SUARA
    for coba in range(3):
        if coba == 2 and not suara.startswith("id-ID"):   # suara daerah/Malaysia gagal -> suara Indonesia
            suara = "id-ID-GadisNeural" if suara in SUARA_EDGE_WANITA else "id-ID-ArdiNeural"
        try:
            hasil = asyncio.run(_tts(teks, path, suara, pitch, _tambah_rate(rate)))
            tmp = path.with_name(path.stem + "_n.mp3")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af",
                            "afftdn=nf=-32:tn=1,highpass=f=75,loudnorm=I=-16:TP=-1.5:LRA=11",
                            "-ar", "44100", "-b:a", "192k", str(tmp)],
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
    nama.sort(key=lambda n: ("pro" in n, "lite" in n,   # flash dulu: warna suara sama seperti video sebelumnya
                             [-int(x) for x in re.findall(r"\d+", n)[:2]]))
    _tts_daftar = nama
    print("Model TTS:", nama, flush=True)
    return _tts_daftar


class KuotaHabis(Exception):
    pass


def _info_429(r):
    """Baca error 429 Google: (harian?, detik tunggu). Batas PER MENIT bukan berarti kuota habis."""
    teks = r.text
    harian = any(x in teks for x in ("PerDay", "per_day", "per day", "RequestsPerDay", "daily"))
    tunggu = 0
    try:
        for d in r.json().get("error", {}).get("details", []):
            if "retryDelay" in d:
                tunggu = float(str(d["retryDelay"]).rstrip("s") or 0)
            for v in d.get("violations", []):
                q = str(v.get("quotaId", "")) + str(v.get("quotaMetric", ""))
                if "PerDay" in q or "per_day" in q:
                    harian = True
                elif "PerMinute" in q or "per_minute" in q:
                    harian = harian and "PerDay" in q
    except Exception:
        pass
    return harian, tunggu


class SaldoHabis(KuotaHabis):
    """Saldo prepay Gemini $0 (HTTP 402)."""


_kunci_tts = __import__("threading").Semaphore(3 if config.GEMINI_BERBAYAR else 1)   # gratis: 1 sekaligus
_tts_terakhir = [0.0]


def _gemini_sekali(prompt, voice, speaker_config=None):
    """Kirim 1 permintaan TTS. Batas per menit -> tunggu lalu coba lagi. Kuota HARIAN 1 model habis ->
    pindah ke model TTS lain. Hanya kalau semua model benar-benar habis harian -> KuotaHabis."""
    import base64
    speech = speaker_config or {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}
    galat_lain = None
    with _kunci_tts:
        for model in _cari_model_tts():
            if model in _tts_habis:
                continue
            for coba in range(6):
                jeda = time.time() - _tts_terakhir[0]
                if jeda < 4 and not config.GEMINI_BERBAYAR:
                    time.sleep(4 - jeda)
                _tts_terakhir[0] = time.time()
                try:
                    r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", json=body, timeout=180,
                                      headers={"x-goog-api-key": config.GEMINI_API_KEY})
                except requests.exceptions.RequestException as e:   # koneksi putus/lambat: tunggu & ulangi
                    galat_lain = f"koneksi: {type(e).__name__}"
                    print("TTS koneksi gagal, ulangi:", e, flush=True)
                    time.sleep(5 * (coba + 1))
                    continue
                if r.status_code == 200:
                    catat_pakai("suara")
                    try:
                        import biaya
                        biaya.catat_gemini(model, r.json().get("usageMetadata"))
                    except Exception as e:
                        print("Catat biaya gagal:", e, flush=True)
                    bagian = r.json()["candidates"][0]["content"]["parts"]
                    return base64.b64decode(next(p["inlineData"]["data"] for p in bagian if "inlineData" in p))
                teks = r.text
                if r.status_code == 402:      # saldo prepay Gemini habis
                    try:
                        import biaya
                        biaya.tandai_habis()
                    except Exception:
                        pass
                    raise SaldoHabis("Saldo Gemini habis (402 Payment Required). Isi ulang di AI Studio.")
                if r.status_code == 429:
                    harian, tunggu = _info_429(r)
                    if harian:
                        _tts_habis.add(model)       # kuota harian model ini habis -> model berikutnya
                        print("Kuota HARIAN TTS habis:", model, flush=True)
                        break
                    print(f"TTS batas per menit, tunggu {tunggu or 25:.0f} dtk", flush=True)
                    time.sleep(min(70, (tunggu or 25) + 2))
                    galat_lain = f"429 batas per menit: {teks[:150]}"
                    continue
                if r.status_code in (500, 502, 503, 504):
                    time.sleep(10 * (coba + 1))  # server sibuk
                    galat_lain = f"{r.status_code}: {teks[:150]}"
                    continue
                raise RuntimeError(f"Gemini TTS {r.status_code}: {teks[:200]}")
            else:
                # 6x gagal karena sibuk/batas per menit: BUKAN kuota harian habis
                raise RuntimeError(f"Gemini TTS sedang sibuk ({galat_lain})")
    raise KuotaHabis("Kuota suara Gemini hari ini habis di semua model")


def cek_suara_nyata():
    """Tes 1 permintaan kecil ke Gemini TTS. Kalau berhasil, tanda 'kuota habis' dihapus.
    Hasil: True (suara Gemini bisa dipakai) / False."""
    global _gemini_tts_mati
    if config.MESIN_SUARA != "gemini" or not config.GEMINI_API_KEY:
        return False
    _tts_habis.clear()
    try:
        _gemini_sekali("Ucapkan dengan santai: Tes.", "Puck")
    except KuotaHabis:
        catat_habis("suara")
        return False
    except Exception as e:
        print("Cek suara Gemini gagal:", e, flush=True)
        return False
    _kuota.pop("suara_habis_sampai", None)
    try:
        _simpan_kuota()
    except Exception:
        pass
    _gemini_tts_mati = False
    return True


def _rapikan_audio(pcm_bytes, path, sr=24000):
    """PCM mentah -> mp3: buang hening di awal/akhir, samakan volume, sedikit lebih jernih."""
    pcm = path.with_suffix(".pcm")
    pcm.write_bytes(pcm_bytes)
    saring = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
              "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,"
              "afade=t=in:d=0.02,areverse,afade=t=in:d=0.008,"     # ujung potongan halus (tanpa klik)
              "adeclick,adeclip,highpass=f=70,lowpass=f=12000,"   # buang klik & suara pecah (kresek)
              "loudnorm=I=-16:TP=-1.5:LRA=11")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1",
                    "-i", str(pcm), "-af", saring, "-ar", "44100", "-b:a", "192k", str(path)], check=True)
    pcm.unlink(missing_ok=True)


def suara_gemini(teks, path, voice, watak, gaya):
    """Suara ekspresif Gemini. Simpan mp3. Kembalikan [] (tanpa waktu per kata).
    Dijaga supaya AI tidak ikut membacakan arahan gayanya."""
    n_kata = max(1, len(teks.split()))
    batas_wajar = n_kata / 1.4 + 2.4          # detik maksimal (ekspresif boleh ada jeda dramatis)
    emosi = gaya or "ekspresif dan natural"
    arahan = (f"Kamu aktor pengisi suara film kartun Indonesia yang sangat ekspresif. Karaktermu: {watak}. "
              f"{konteks_cerita}EMOSI kalimat ini: {emosi}. Bawakan emosinya dengan KUAT dan jelas terdengar, "
              f"jangan datar seperti membaca: mainkan tinggi-rendah nada, cepat-lambat, keras-pelan, tekanan "
              f"di kata penting, napas, desahan, tawa kecil, getar, atau bisikan bila sesuai emosinya. "
              f"{JAGA_SUARA} JANGAN ucapkan arahan ini, ucapkan HANYA kalimatnya persis")
    pendek = f"Ucapkan dengan {emosi}, ekspresif seperti aktor kartun"
    polos = "Bacakan kalimat ini dengan natural"
    terbaik = None
    for prompt in (f"{arahan}:\n\"{teks}\"", f"{pendek}:\n\"{teks}\"", f"{polos}:\n\"{teks}\""):
        _rapikan_audio(_gemini_sekali(prompt, voice), path)
        if durasi(path) > batas_wajar:
            _padatkan_jeda(path)          # jeda dramatis kepanjangan dipersingkat (suaranya tetap utuh)
        d = durasi(path)
        if d <= batas_wajar:
            return []
        print(f"TTS terlalu panjang ({d:.1f}s > {batas_wajar:.1f}s), ulangi", flush=True)
        if d <= batas_wajar * 1.35 and (terbaik is None or d < terbaik[0]):
            terbaik = (d, path.read_bytes())   # sedikit lebih panjang: masih layak dipakai
    if terbaik:                            # lebih baik suara Gemini yang agak lambat daripada suara cadangan
        path.write_bytes(terbaik[1])
        return []
    raise RuntimeError("Suara Gemini tidak sesuai teks")


def _padatkan_jeda(path):
    """Persingkat jeda hening panjang (>0,5 dtk) di tengah kalimat jadi ±0,35 dtk."""
    tmp = path.with_name(path.stem + "_jeda.mp3")
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af",
                        "silenceremove=stop_periods=-1:stop_duration=0.5:stop_threshold=-42dB:stop_silence=0.35",
                        "-b:a", "192k", str(tmp)], check=True)
        if durasi(tmp) > 0.3:
            tmp.replace(path)
    except Exception as e:
        print("Padatkan jeda gagal:", e, flush=True)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------- EMOSI & EFEK SUARA KHAS TOKOH ----------------
EMOSI = [   # (kata kunci di gaya/ekspresi, arahan untuk Gemini, (pitch Hz, rate %) untuk suara cadangan)
    (("teriak", "panik", "jerit", "histeris", "kaget"), "berteriak panik dengan napas terengah", (18, 10)),
    (("bisik", "lirih", "pelan"), "berbisik pelan dan tegang", (-6, -10)),
    (("takut", "gemetar", "merinding", "ngeri"), "dengan suara gemetar ketakutan", (6, -4)),
    (("ketawa", "ngakak", "senang", "girang", "bangga", "joget"), "sambil tertawa riang", (10, 6)),
    (("marah", "ngomel", "kesal", "bentak", "galak"), "dengan nada marah dan ketus", (-4, 8)),
    (("sedih", "nangis", "menangis", "pasrah", "memelas"), "dengan suara sedih hampir menangis", (-10, -12)),
    (("bingung", "pusing", "heran"), "dengan nada bingung dan heran", (0, -3)),
    (("seram", "menyeramkan", "mengerikan", "menyeringai"), "dengan suara dingin menyeramkan", (-8, -10)),
]


def _emosi(gaya="", ekspresi=""):
    t = f"{gaya} {ekspresi}".lower()
    for kata, arahan, prosodi in EMOSI:
        if any(k in t for k in kata):
            return arahan, prosodi
    return None, (0, 0)


SUASANA_SUARA = {"seram": "di tengah suasana seram yang mencekam", "tegang": "dalam suasana tegang",
                 "lucu": "dengan nuansa kocak", "heboh": "dalam suasana heboh", "sedih": "dalam suasana sedih",
                 "lega": "dengan rasa lega"}


def arahan_bicara(gaya="", ekspresi="", suasana=""):
    """Kalimat arahan cara bicara untuk Gemini, gabungan gaya naskah + ekspresi wajah + suasana adegan."""
    arahan, _ = _emosi(gaya, ekspresi)
    g = str(gaya or "").strip()
    if arahan and g and g.lower() not in arahan:
        hasil = f"{g}, {arahan}"
    else:
        hasil = arahan or g or "ekspresif dan natural"
    s = SUASANA_SUARA.get(str(suasana or "").strip().lower())
    return f"{hasil}, {s}" if s else hasil


def _geser_nada(f):   # ubah tinggi suara tanpa mengubah durasi
    return f"asetrate=44100*{f},aresample=44100,atempo={1 / f:.4f}"


EFEK_SUARA = {   # efek khas tiap tokoh (dipakai untuk Gemini maupun suara cadangan)
    "anak": _geser_nada(1.06),          # Dodi: sedikit lebih imut, suara aslinya tetap terdengar
    "tuyul": _geser_nada(1.28) + ",chorus=0.6:0.9:25:0.4:0.25:2",
    "kunti": "highpass=f=180,aecho=0.8:0.75:70|140:0.35|0.22,lowpass=f=7000",
    "pocong": "vibrato=f=6:d=0.35,aecho=0.8:0.6:50:0.2",
    "nenek": _geser_nada(0.95) + ",vibrato=f=5:d=0.18,lowpass=f=5200",
    "kuyang": "aecho=0.8:0.7:90|180:0.35|0.2,flanger=delay=3:depth=2",
    "genderuwo": _geser_nada(0.74) + ",lowpass=f=3200,aecho=0.8:0.6:35:0.3",
    "wewe": _geser_nada(0.9) + ",vibrato=f=4.5:d=0.2,aecho=0.8:0.7:80:0.3",
    "api": _geser_nada(0.85) + ",aecho=0.8:0.6:40:0.25,chorus=0.5:0.9:30:0.4:0.25:2",   # tanpa acrusher (bunyi kresek)
    "babi": _geser_nada(0.9) + ",chorus=0.5:0.9:40:0.4:0.3:1.5",
    "leak": _geser_nada(0.84) + ",aecho=0.8:0.8:200:0.35",
    "vampir": _geser_nada(0.82) + ",lowpass=f=3600,vibrato=f=4:d=0.12",
}


# Efek untuk suara ElevenLabs (klon Gemini): suaranya sudah sesuai karakter, jadi TIDAK diturunkan nadanya
# untuk tokoh perempuan (dulu nada diturunkan -> suara nenek terdengar seperti laki-laki).
EFEK_ALAMI = dict(EFEK_SUARA)
EFEK_ALAMI.update({
    "anak": "",                                                   # klon suara anak sudah imut
    "nenek": "vibrato=f=5:d=0.08",                                # gemetar tua halus, nada tetap perempuan
    "wewe": "vibrato=f=4.5:d=0.12,aecho=0.8:0.7:80:0.25",
    "kunti": "aecho=0.8:0.72:70|140:0.3|0.18",
    "tuyul": _geser_nada(1.12) + ",chorus=0.6:0.9:25:0.4:0.25:2",
})


def terapkan_efek(path, k, gaya="", ekspresi="", alami=False, tanpa_emosi=False):
    """Tambahkan efek khas tokoh + nuansa emosi (gemetar, bisik, teriak) ke file suara.
    alami=True (suara ElevenLabs): emosi sudah dibawakan oleh suaranya sendiri, jadi hanya efek khas tokoh
    (gaung kunti, suara berat genderuwo, dll) yang ditambahkan, tanpa mengubah tinggi nada."""
    saring = []
    efek = (EFEK_ALAMI if alami else EFEK_SUARA).get(k.get("efek_suara"))
    if efek:
        saring.append(efek)
    t = f"{gaya} {ekspresi}".lower()
    if alami or tanpa_emosi:
        t = ""                 # emosi sudah dibawakan suaranya sendiri (ElevenLabs/Gemini): nada tidak diolah lagi
    # tinggi-rendah suara mengikuti emosi tokoh & suasana cerita (lebih tinggi saat panik/senang,
    # lebih berat saat marah/sedih/seram), tanpa mengubah durasi
    f = 1.0
    for kata, kali in NADA_EMOSI:
        if any(x in t for x in kata):
            f = kali
            break
    if alami or tanpa_emosi:
        pass
    elif tema_cerita in ("horor", "wonogiri") and f <= 1.0:
        f *= 0.98                     # suasana horor: sedikit lebih berat & gelap
    elif tema_cerita in ("lucu", "fakta") and f >= 1.0:
        f *= 1.02                     # suasana kocak: sedikit lebih ringan
    if abs(f - 1) > 0.005:
        saring.append(_geser_nada(round(f, 3)))
    if any(x in t for x in ("takut", "gemetar", "merinding")) and k.get("efek_suara") not in ("pocong", "nenek"):
        saring.append("vibrato=f=7:d=0.12")                       # suara bergetar ketakutan
    if any(x in t for x in ("bisik", "lirih")):
        saring.append("highpass=f=260,volume=0.8")                 # bisikan lebih tipis
    elif any(x in t for x in ("teriak", "panik", "jerit", "marah", "bentak")):
        saring.append("volume=1.18,alimiter=limit=0.95")           # teriakan lebih keras
    if not saring:
        return
    tmp = path.with_name(path.stem + "_fx.mp3")
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af", ",".join(saring),
                        "-ar", "44100", "-b:a", "192k", str(tmp)], check=True, timeout=120)
        tmp.replace(path)
    except Exception as e:
        print("Efek suara dilewati:", e, flush=True)
        tmp.unlink(missing_ok=True)


def _suku_kata(teks):
    """Perkiraan jumlah suku kata (jumlah kelompok huruf vokal) - untuk memperkirakan lama bicara."""
    import re as _re
    return max(1, len(_re.findall(r"[aiueoAIUEO]+", str(teks))))


def _potong_di_jeda(pcm_bytes, n, sr=24000, kalimat=None):
    """Potong audio berisi n kalimat jadi n bagian, tepat di jeda ANTAR kalimat.
    Tidak sekadar memilih jeda terpanjang (jeda dramatis di tengah kalimat bisa lebih panjang),
    tapi memilih kombinasi jeda yang membuat lama bicara tiap bagian paling cocok dengan panjang
    teksnya (jumlah suku kata). Kalau hasilnya tetap tidak meyakinkan -> None (dibuat per kalimat)."""
    import numpy as np
    a = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32)
    hop = int(sr * 0.02)
    m = len(a) // hop
    if m < n * 10:
        return None
    rms = np.sqrt(np.mean(a[:m * hop].reshape(m, hop) ** 2, axis=1) + 1e-6)
    sunyi = rms < max(np.percentile(rms, 95) * 0.06, 120)
    if n == 1:
        return [a.astype(np.int16).tobytes()]
    jeda, i = [], 0
    while i < m:  # kumpulkan rentang hening (min 0,25 detik)
        if sunyi[i]:
            j = i
            while j < m and sunyi[j]:
                j += 1
            if i > 0 and j < m and (j - i) >= 13:
                jeda.append((j - i, i, j))
            i = j
        else:
            i += 1
    if len(jeda) < n - 1:
        return None
    bersuara = np.concatenate([[0], np.cumsum(~sunyi)])        # jumlah frame bersuara kumulatif
    total = bersuara[-1]
    if total <= 0:
        return None
    suku = [_suku_kata(k) for k in (kalimat or ["a"] * n)]
    harap = [total * x / sum(suku) for x in suku]              # lama bicara yang diharapkan tiap kalimat
    tengah = [(x[1] + x[2]) // 2 for x in jeda]
    K = len(jeda)

    def biaya(awal, akhir, ke):     # bagian ke-`ke` dari frame awal..akhir
        v = bersuara[akhir] - bersuara[awal]
        if v <= 0:
            return 1e9
        return float(np.log(v / harap[ke]) ** 2)

    bonus = [min(x[0] * 0.02, 1.5) * 0.15 for x in jeda]      # jeda lebih panjang sedikit lebih disukai
    INF = 1e18
    # dp[c][k] = biaya terkecil kalau potongan ke-c (0-based) ada di jeda k
    dp = [[INF] * K for _ in range(n - 1)]
    asal = [[-1] * K for _ in range(n - 1)]
    for k in range(K):
        dp[0][k] = biaya(0, tengah[k], 0) - bonus[k]
    for c in range(1, n - 1):
        for k in range(c, K):
            for kk in range(c - 1, k):
                v = dp[c - 1][kk]
                if v >= INF:
                    continue
                v += biaya(tengah[kk], tengah[k], c) - bonus[k]
                if v < dp[c][k]:
                    dp[c][k], asal[c][k] = v, kk
    terbaik, kb = INF, -1
    for k in range(n - 2, K):
        if dp[n - 2][k] >= INF:
            continue
        v = dp[n - 2][k] + biaya(tengah[k], m, n - 1)
        if v < terbaik:
            terbaik, kb = v, k
    if kb < 0:
        return None
    pilih = [kb]
    for c in range(n - 2, 0, -1):
        pilih.append(asal[c][pilih[-1]])
    pilih.reverse()
    batas = [0] + [tengah[k] for k in pilih] + [m]
    # periksa: lama bicara tiap bagian harus masuk akal dibanding panjang teksnya
    for ke in range(n):
        v = bersuara[batas[ke + 1]] - bersuara[batas[ke]]
        rasio = v / harap[ke]
        if not (0.6 <= rasio <= 1.65):
            print(f"TTS hemat: bagian {ke + 1} tidak cocok dengan teksnya (rasio {rasio:.2f})", flush=True)
            return None
    titik = [x * hop for x in batas[:-1]] + [len(a)]
    return [a[titik[k]:titik[k + 1]].astype(np.int16).tobytes() for k in range(n)]


def _tag_pendek(a):
    """Arahan emosi singkat (maks 4 kata) supaya tidak ikut terbaca oleh AI suara."""
    a = str(a or "natural").split(",")[0].strip()
    return " ".join(a.split()[:4]) or "natural"


def suara_tokoh_hemat(k, kalimat, paths, lapor=print, arahan=None):
    """Buat suara SEMUA kalimat milik 1 tokoh dengan 1 permintaan Gemini (hemat kuota).
    Hasil: daftar True/False per kalimat (False = harus dibuat ulang satu-satu)."""
    global _gemini_tts_mati
    hasil = [False] * len(kalimat)
    if config.MESIN_SUARA != "gemini" or _gemini_tts_mati or habis("suara") or not k.get("gemini") or not kalimat:
        return hasil
    voice, watak = k["gemini"]
    for mulai in range(0, len(kalimat), 6):           # maks 6 kalimat per permintaan (potongan lebih akurat)
        grup = kalimat[mulai:mulai + 6]
        arah = (arahan or [None] * len(kalimat))[mulai:mulai + 6]
        teks = "\n\n".join(f"[{_tag_pendek(a)}] {x.strip()}" for x, a in zip(grup, arah))
        prompt = (f"Kamu adalah {watak}. {konteks_cerita}Bacakan baris-baris berikut dalam bahasa Indonesia seperti aktor "
                  f"pengisi suara film kartun: penuh emosi dan berbeda-beda di tiap baris. {JAGA_SUARA} Setiap baris diawali "
                  f"arahan cara bicara di dalam kurung siku: IKUTI emosinya tetapi JANGAN ucapkan arahan itu. "
                  f"Diam selama 1,5 detik di antara setiap baris, dan JANGAN berhenti lama di tengah baris. "
                  f"Bacakan semua baris persis sesuai urutan, jangan menambah atau melewatkan kata:"
                  f"\n\n{teks}")
        try:
            pcm = _gemini_sekali(prompt, voice)
        except KuotaHabis:
            _gemini_tts_mati = True
            catat_habis("suara")
            lapor("⚠️ Kuota suara Gemini hari ini habis, sisa kalimat pakai suara cadangan.")
            return hasil
        except Exception as e:
            print("TTS hemat gagal:", e, flush=True)
            global _alasan_dilapor
            if not _alasan_dilapor:
                _alasan_dilapor = True
                lapor(f"⚠️ Suara Gemini gagal: {str(e)[:160]}")
            continue
        potong = _potong_di_jeda(pcm, len(grup), kalimat=grup)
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


tema_cerita = ""          # tema cerita yang sedang dibuat (mempengaruhi nada suara)
NADA_EMOSI = [   # (kata kunci, pengali tinggi suara)
    (("teriak", "panik", "jerit", "histeris", "kaget"), 1.06),
    (("ketawa", "ngakak", "senang", "girang", "bangga", "joget", "heboh", "lucu"), 1.04),
    (("takut", "gemetar", "merinding", "ngeri", "tegang"), 1.03),
    (("marah", "ngomel", "kesal", "bentak", "galak"), 0.95),
    (("sedih", "nangis", "menangis", "pasrah", "memelas"), 0.96),
    (("seram", "menyeramkan", "mengerikan", "menyeringai", "bisik", "lirih"), 0.94),
]
konteks_cerita = ""       # ringkasan cerita yang sedang dibuat, supaya intonasi cocok dengan suasana
JAGA_SUARA = ("Pertahankan warna dan tinggi suara aslimu yang sama dari awal sampai akhir; "
              "yang berubah hanya emosi, intonasi, tempo, dan napas sesuai ekspresi tokoh dan suasana cerita.")
_alasan_dilapor = False   # alasan gagal Gemini dilaporkan sekali per video
mesin_terakhir = "edge"   # mesin suara yang dipakai suara_tokoh() terakhir kali ("gemini"/"edge")


def suara_tokoh(k, teks, path, gaya="", lapor=print, ekspresi=""):
    """Pakai Gemini TTS (ekspresif). Kalau gagal/kuota habis -> edge-tts."""
    global _gemini_tts_mati
    global mesin_terakhir
    mesin_terakhir = "edge"
    if config.MESIN_SUARA == "gemini" and not _gemini_tts_mati and not habis("suara") and k.get("gemini"):
        try:
            voice, watak = k["gemini"]
            hasil = suara_gemini(teks, path, voice, watak, arahan_bicara(gaya, ekspresi))
            mesin_terakhir = "gemini"
            return hasil
        except Exception as e:
            print("Gemini TTS gagal ->", e, flush=True)
            global _alasan_dilapor
            if not _alasan_dilapor:
                _alasan_dilapor = True
                lapor(f"⚠️ Suara Gemini gagal: {str(e)[:160]}")
            if isinstance(e, KuotaHabis):   # hanya kuota HARIAN; batas per menit/sibuk bukan habis
                _gemini_tts_mati = True  # kuota harian habis, sisa video pakai edge-tts
                catat_habis("suara")
                lapor("⚠️ Kuota suara Gemini habis, sisa adegan pakai suara cadangan.")
    suara, pitch, rate = k["suara"]
    _, (dp, dr) = _emosi(gaya, ekspresi)          # suara cadangan juga ikut emosi
    try:
        pitch = f"{int(pitch.rstrip('Hz')) + dp:+d}Hz"
        rate = f"{int(rate.rstrip('%')) + dr:+d}%"
    except Exception:
        pass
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
            raise KuotaGambarHabis("Cloudflare: kuota gambar hari ini habis (reset jam 07:00 WIB)"
                                   + (" - padahal CF_BERBAYAR=1: cek paket Workers Paid di dashboard Cloudflare"
                                      if config.CF_BERBAYAR else ""))
        raise RuntimeError(f"Cloudflare 429 (terlalu cepat): {r.text[:150]}")
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:200]}")
    path.write_bytes(base64.b64decode(r.json()["result"]["image"]))
    try:
        import biaya
        biaya.catat_cf(4 * 4.8 + config.CF_STEPS * 9.6)   # flux-1-schnell 1024x1024: 4 petak + per langkah
    except Exception as e:
        print("Catat biaya CF gagal:", e, flush=True)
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
    if not config.CF_BERBAYAR and (time.time() < _cf_habis_sampai or habis("latar")):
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


# ================================================================ SUARA ELEVENLABS (proyek cerita)
# Tiap tokoh mendapat 1 suara ElevenLabs yang TETAP (disimpan), dipilih supaya mirip watak suara Gemini-nya:
#   1) pilihan sendiri (/suaratokoh atau variable ELEVENLABS_SUARA)
#   2) suara berbahasa Indonesia dari Voice Library ElevenLabs yang cocok (jenis kelamin, umur, watak)
#   3) suara bawaan ElevenLabs (multibahasa) yang paling mirip
# Emosi tiap kalimat memakai "audio tag" ElevenLabs v3 ([excited], [whispers], [laughs], ...).
import base64 as _b64
import json as _json
import threading as _threading

EL_API = "https://api.elevenlabs.io/v1"
_EL_FILE = config.DATA_DIR / "suara_elevenlabs.json"
_el_kunci = _threading.Lock()
_el_mati = False            # kunci salah / saldo habis -> berhenti mencoba di video ini
_el_alasan = ""

# suara bawaan ElevenLabs (bisa bahasa Indonesia lewat model multibahasa/v3)
_PREMADE = {
    "liam": "TX3LPaxmHKxFdv7VOQHJ", "will": "bIHbv24MWmeRgasZH58o", "chris": "iP95p4xoKVk53GoZ742B",
    "charlie": "IKne3meq5aSn9XLyUdCD", "eric": "cjVigY5qzO86Huf0OWal", "roger": "CwhRBWXzGAHq8TQ4Fs17",
    "brian": "nPczCjzI2devNBz1zQrb", "george": "JBFqnCBsd6RMkjVDRZzb", "callum": "N2lVS1w4EtoT3dr4eOWO",
    "bill": "pqHfZKP75CvOlQylNhV4", "daniel": "onwK4e9ZLuTAKqWW03F9", "jessica": "cgSgspJ2msm6clMCkdW9",
    "laura": "FGY2WhTYpPnrIDTdsKH5", "sarah": "EXAVITQu4vr4xnSDxMaL", "matilda": "XrExE9yKIg1WjnnlVkGX",
    "alice": "Xb7hH8MSUJpSbSDYk0k2", "lily": "pFZP5JQG7iQjIQuC4Bku", "river": "SAz9YHcvj6GT2YYXdXww",
}
# profil suara Gemini -> (jenis kelamin, umur, kata kunci watak, cadangan bawaan berurutan)
PROFIL_EL = {
    "Puck": ("male", "young", ["energetic", "excited", "upbeat", "playful", "young"], ["liam", "will"]),
    "Leda": ("female", "young", ["cheerful", "bright", "youthful", "energetic", "playful"], ["jessica", "laura"]),
    "Fenrir": ("male", "middle_aged", ["funny", "energetic", "casual", "excited", "comedic"], ["charlie", "chris"]),
    "Kore": ("female", "middle_aged", ["firm", "sassy", "strong", "loud", "confident"], ["alice", "matilda"]),
    "Algenib": ("male", "middle_aged", ["deep", "gravelly", "authoritative", "husky"], ["roger", "brian"]),
    "Zephyr": ("male", "young", ["child", "kid", "cute", "cartoon", "boy"], ["will", "liam"]),
    "Achernar": ("female", "young", ["soft", "breathy", "whisper", "eerie", "calm"], ["sarah", "lily"]),
    "Umbriel": ("male", "young", ["whiny", "soft", "shy", "nervous"], ["chris", "will"]),
    "Laomedeia": ("female", "young", ["child", "kid", "squeaky", "playful", "cartoon"], ["laura", "jessica"]),
    "Gacrux": ("female", "old", ["old", "grandma", "raspy", "mature", "wise"], ["matilda", "lily"]),
    "Orus": ("male", "middle_aged", ["quirky", "funny", "crazy", "comedic", "character"], ["callum", "charlie"]),
    "Achird": ("male", "middle_aged", ["deep", "friendly", "warm", "preacher", "calm"], ["eric", "roger"]),
    "Charon": ("male", "old", ["old", "deep", "raspy", "mysterious", "wise"], ["bill", "george"]),
    "Despina": ("female", "middle_aged", ["whisper", "raspy", "creepy", "eerie"], ["lily", "sarah"]),
    "Enceladus": ("male", "middle_aged", ["deep", "growl", "monster", "dark"], ["brian", "daniel"]),
    "Vindemiatrix": ("female", "old", ["creepy", "raspy", "old", "witch"], ["lily", "matilda"]),
    "Alnilam": ("male", "middle_aged", ["deep", "villain", "powerful", "dark"], ["daniel", "brian"]),
    "Algieba": ("male", "middle_aged", ["sly", "whisper", "villain", "smooth"], ["callum", "eric"]),
    "Rasalgethi": ("male", "middle_aged", ["deep", "villain", "booming", "dark"], ["george", "daniel"]),
    "Iapetus": ("male", "old", ["raspy", "zombie", "creepy", "old"], ["bill", "callum"]),
    "Sadaltager": ("male", "middle_aged", ["narrator", "storyteller", "warm", "narration", "deep"], ["george", "brian"]),
    "Schedar": ("male", "middle_aged", ["calm", "even", "warm"], ["eric", "roger"]),
    "Zubenelgenubi": ("male", "young", ["casual", "friendly"], ["chris", "will"]),
    "Sadachbia": ("male", "young", ["lively", "energetic"], ["liam", "charlie"]),
    "Aoede": ("female", "young", ["breezy", "light", "friendly"], ["sarah", "jessica"]),
    "Sulafat": ("female", "middle_aged", ["warm", "gentle"], ["matilda", "lily"]),
    "Callirrhoe": ("female", "young", ["easy-going", "calm"], ["sarah", "river"]),
    "Autonoe": ("female", "young", ["bright", "clear"], ["jessica", "alice"]),
    "Erinome": ("female", "middle_aged", ["clear", "elegant"], ["alice", "lily"]),
    "Pulcherrima": ("female", "middle_aged", ["forward", "confident"], ["alice", "matilda"]),
}


class ElevenGagal(Exception):
    """Kunci salah / saldo habis: hentikan ElevenLabs untuk video ini."""


def _el_hdr():
    return {"xi-api-key": config.ELEVENLABS_API_KEY}


def _el_muat():
    try:
        return _json.loads(_EL_FILE.read_text())
    except Exception:
        return {}


def _el_simpan(d):
    try:
        _EL_FILE.write_text(_json.dumps(d, ensure_ascii=False, indent=1))
    except Exception as e:
        print("Simpan suara ElevenLabs gagal:", e, flush=True)


def atur_suara_tokoh(nama, voice_id):
    """Pilih suara ElevenLabs sendiri untuk 1 tokoh (dari /suaratokoh). voice_id kosong = pilih otomatis lagi."""
    with _el_kunci:
        d = _el_muat()
        if voice_id:
            d[nama] = {"id": voice_id.strip(), "sumber": "pilihan", "nama_suara": "pilihan sendiri"}
        else:
            d.pop(nama, None)
        _el_simpan(d)


def daftar_suara_tokoh():
    return _el_muat()


def _profil(k):
    g = (k.get("gemini") or ("", ""))[0]
    if g in PROFIL_EL:
        return PROFIL_EL[g]
    watak = f"{(k.get('gemini') or ('', ''))[1]} {k.get('sifat', '')}".lower()
    cewek = any(x in watak for x in ("perempuan", "wanita", "cewek", "emak", "nenek", "ibu", "putri", "ratu"))
    tua = any(x in watak for x in ("tua", "nenek", "kakek", "mbah", "raja"))
    return ("female" if cewek else "male", "old" if tua else "middle_aged", ["character", "expressive"],
            ["matilda", "lily"] if cewek else ["george", "eric"])


def _skor(v, kunci):
    teks = " ".join(str(v.get(x) or "") for x in ("descriptive", "description", "use_case", "name", "accent")).lower()
    s = sum(3 for kk in kunci if kk in teks)
    if any(x in teks for x in ("character", "animation", "narrative", "story", "conversational")):
        s += 2
    if "indonesia" in teks or "jakarta" in teks:
        s += 2
    return s


def _cari_library(nama, profil, dipakai):
    """Cari suara bahasa Indonesia yang paling cocok di Voice Library, tambahkan ke akun."""
    jk, umur, kunci, _ = profil
    for params in ({"language": "id", "gender": jk, "age": umur}, {"language": "id", "gender": jk}):
        try:
            r = requests.get(f"{EL_API}/shared-voices", headers=_el_hdr(), timeout=40,
                             params={**params, "page_size": 100, "sort": "usage_character_count_1y"})
            if r.status_code != 200:
                print("Voice Library:", r.status_code, r.text[:150], flush=True)
                return None
            calon = [v for v in r.json().get("voices", []) if v.get("voice_id") and v.get("public_owner_id")
                     and v["voice_id"] not in dipakai]
        except Exception as e:
            print("Voice Library gagal:", e, flush=True)
            return None
        if not calon:
            continue
        calon.sort(key=lambda v: -_skor(v, kunci))
        for v in calon[:3]:
            try:
                r = requests.post(f"{EL_API}/voices/add/{v['public_owner_id']}/{v['voice_id']}", headers=_el_hdr(),
                                  json={"new_name": f"Dragon {nama}"[:40]}, timeout=40)
                if r.status_code == 200:
                    return {"id": r.json().get("voice_id") or v["voice_id"], "sumber": "library",
                            "nama_suara": str(v.get("name", ""))[:40]}
                print("Tambah suara library ditolak:", r.status_code, r.text[:150], flush=True)
                if r.status_code in (400, 403) and "limit" in r.text.lower():
                    return None          # slot suara penuh -> pakai suara bawaan
            except Exception as e:
                print("Tambah suara gagal:", e, flush=True)
    return None


# ---------------- KLON SUARA GEMINI -> ElevenLabs
# Supaya tiap tokoh terdengar SAMA seperti suara Gemini-nya (yang sudah disukai), suara Gemini tokoh itu
# direkam sekali (contoh ±40 detik), lalu "dikloning" di ElevenLabs (Instant Voice Cloning).
# Hasilnya disimpan & dipakai terus -> suara tiap tokoh berbeda, mirip Gemini, dan tidak berubah-ubah.
SAMPEL_KLON = ("Halo semuanya, apa kabar? Hari ini aku mau cerita sesuatu yang seru banget. "
               "Eh, tunggu dulu! Kamu dengar suara itu nggak? Kok aneh ya... "
               "Aduh, jangan bercanda dong, aku jadi deg-degan nih! "
               "Hahaha, ternyata cuma kucing tetangga! Ya ampun, bikin kaget saja. "
               "Serius, kamu tahu nggak? Ini fakta yang bikin aku melongo. "
               "Ayo kita lihat sama-sama, pelan-pelan saja. "
               "Wah, keren banget! Aku nggak nyangka bisa begini. "
               "Pokoknya kalian harus nonton sampai habis, ya!")


VERSI_KLON = 2   # naikkan kalau cara kloning diperbaiki -> klon lama dibuat ulang sekali


def _hapus_suara(voice_id):
    """Hapus klon lama dari akun ElevenLabs supaya slot suara tidak penuh."""
    try:
        requests.delete(f"{EL_API}/voices/{voice_id}", headers=_el_hdr(), timeout=30)
    except Exception:
        pass


def _kunci_el(k):
    voice = (k.get("gemini") or ("", ""))[0]
    return f"{k.get('nama', 'Narator')}|{voice}" if voice else k.get("nama", "Narator")


def _nada(path):
    """Perkiraan tinggi nada rata-rata suara (Hz) - untuk memastikan suara perempuan tidak jadi laki-laki."""
    try:
        import numpy as np
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, timeout=60).stdout
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        sr, nada = 16000, []
        for i in range(0, len(a) - 1024, 800):
            x = a[i:i + 1024]
            if np.sqrt(np.mean(x * x)) < 0.03:
                continue
            x = x - x.mean()
            c = np.correlate(x, x, "full")[1023:]
            lo, hi = sr // 500, sr // 70
            j = int(np.argmax(c[lo:hi])) + lo
            if c[j] > 0.35 * c[0]:
                nada.append(sr / j)
        return float(np.median(nada)) if len(nada) > 20 else 0.0
    except Exception:
        return 0.0


def _gender_cocok(k, path):
    jk = _profil(k)[0]
    f0 = _nada(path)
    if not f0:
        return True
    if jk == "female" and f0 < 155:
        print(f"Sampel {k['nama']} terlalu rendah ({f0:.0f} Hz) untuk suara perempuan -> ditolak", flush=True)
        return False
    if jk == "male" and f0 > 300 and "anak" not in str(k.get("efek_suara")):
        print(f"Sampel {k['nama']} terlalu tinggi ({f0:.0f} Hz) untuk suara laki-laki -> ditolak", flush=True)
        return False
    return True


def _sampel_gemini(k, path):
    voice, watak = k["gemini"]
    jk, umur = _profil(k)[0], _profil(k)[1]
    siapa = ("PEREMPUAN" if jk == "female" else "LAKI-LAKI") + (" tua" if umur == "old" else "")
    watak = watak.replace("dan dalam", "dan lembut") if jk == "female" else watak
    prompt = (f"Kamu adalah {watak} (suaramu suara {siapa}, pertahankan itu). Bacakan teks berikut dengan suara aslimu yang khas seperti aktor pengisi "
              f"suara film kartun: natural, ekspresif, jelas, jangan mengubah warna suaramu dari awal sampai "
              f"akhir, dan beri jeda alami di antara kalimat:\n\"{SAMPEL_KLON}\"")
    _rapikan_audio(_gemini_sekali(prompt, voice), path)
    return [path] if durasi(path) >= 10 and _gender_cocok(k, path) else []


def _sampel_stok(k, folder):
    """Ambil rekaman suara Gemini tokoh ini dari stok suara (gratis, tanpa kuota)."""
    if k.get("efek_suara"):
        return []            # rekaman stok sudah berefek (gaung dll) -> kurang bersih untuk kloning
    hasil, total = [], 0.0
    try:
        import json as _j
        akar = config.DATA_DIR / "stok_suara"
        for d in sorted(akar.iterdir()) if akar.exists() else []:
            try:
                cer = _j.loads((d / "cerita.json").read_text())
                meta = _j.loads((d / "meta.json").read_text())
            except Exception:
                continue
            kurang = set(meta.get("kurang") or [])
            for i, a in enumerate(cer.get("adegan", [])):
                if i in kurang or a.get("teaser") or str(a.get("bicara", "")).lower() != k["nama"].lower():
                    continue
                f = d / f"suara_{i:02d}.mp3"
                if f.exists():
                    lama = durasi(f)
                    if 1.5 <= lama <= 12:
                        tujuan = folder / f"stok_{len(hasil):02d}.mp3"
                        tujuan.write_bytes(f.read_bytes())
                        hasil.append(tujuan)
                        total += lama
                if total >= 45:
                    return hasil
    except Exception as e:
        print("Sampel stok gagal:", e, flush=True)
    if total >= 15 and hasil and not _gender_cocok(k, hasil[0]):
        return []
    return hasil if total >= 15 else []


def klon_gemini(k, lapor=print):
    """Buat suara ElevenLabs hasil kloning suara Gemini tokoh k. Hasil: voice_id atau None."""
    import tempfile
    if not k.get("gemini"):
        return None
    folder = Path(tempfile.mkdtemp(prefix="klon_"))
    sampel = []
    if config.GEMINI_API_KEY and not habis("suara"):
        try:
            sampel = _sampel_gemini(k, folder / "gemini.mp3")
        except Exception as e:
            print(f"Sampel Gemini {k['nama']} gagal:", e, flush=True)
    if not sampel:
        sampel = _sampel_stok(k, folder)
    if not sampel:
        return None
    lapor(f"🎭 Membuat suara {k['nama']} dari suara Gemini-nya (sekali saja, lalu dipakai terus)...")
    try:
        berkas = [("files", (p.name, p.read_bytes(), "audio/mpeg")) for p in sampel]
        r = requests.post(f"{EL_API}/voices/add", headers=_el_hdr(), files=berkas, timeout=120,
                          data={"name": f"Dragon {k['nama']} (Gemini {k['gemini'][0]})"[:60],
                                "description": f"Klon suara Gemini {k['gemini'][0]}: {k['gemini'][1]}"[:450],
                                "remove_background_noise": "false"})
        if r.status_code != 200:
            print("Kloning suara ditolak:", r.status_code, r.text[:200], flush=True)
            if r.status_code in (401, 403) or "plan" in r.text.lower() or "subscription" in r.text.lower():
                lapor("⚠️ ElevenLabs menolak kloning suara (perlu paket Starter ke atas / izin Voices). "
                      "Sementara pakai suara mirip dari Voice Library.")
            return None
        js = r.json()
        if js.get("requires_verification"):
            return None
        return js.get("voice_id")
    except Exception as e:
        print("Kloning suara gagal:", e, flush=True)
        return None
    finally:
        for p in folder.glob("*"):
            p.unlink(missing_ok=True)
        try:
            folder.rmdir()
        except Exception:
            pass


def suara_el_tokoh(k, lapor=print):
    """voice_id ElevenLabs untuk tokoh k (tetap sama di semua video).
    Urutan: pilihan sendiri -> klon suara Gemini -> (sementara) suara mirip dari Voice Library/bawaan."""
    nama = k.get("nama", "Narator")
    kunci = _kunci_el(k)
    with _el_kunci:
        d = _el_muat()
        try:
            pilihan = _json.loads(config.ELEVENLABS_SUARA) if getattr(config, "ELEVENLABS_SUARA", "") else {}
        except Exception:
            pilihan = {}
        if pilihan.get(nama):
            return pilihan[nama]
        lama = d.get(kunci) or (d.get(nama) if d.get(nama, {}).get("sumber") == "pilihan" else None)
        if lama and lama.get("sumber") == "pilihan" and lama.get("id"):
            return lama["id"]
        if lama and lama.get("sumber") == "klon_gemini" and lama.get("id") and lama.get("v", 1) >= VERSI_KLON:
            return lama["id"]
        if lama and lama.get("sumber") == "klon_gemini" and not lama.get("klon_gagal"):
            lama = dict(lama, klon_gagal=0, ganti=lama["id"])     # klon versi lama -> dibuat ulang sekali
        # belum ada klon Gemini: coba kloning (paling lama sekali tiap 6 jam kalau gagal)
        coba_lagi = time.time() - float((lama or {}).get("klon_gagal", 0)) > 6 * 3600
        if getattr(config, "KLON_GEMINI", True) and k.get("gemini") and coba_lagi and not k.get("sementara"):
            vid = klon_gemini(k, lapor)
            if vid:
                if (lama or {}).get("ganti"):
                    _hapus_suara(lama["ganti"])
                d[kunci] = {"id": vid, "sumber": "klon_gemini", "nama_suara": f"klon Gemini {k['gemini'][0]}",
                            "v": VERSI_KLON}
                _el_simpan(d)
                print(f"Suara ElevenLabs {nama}: klon Gemini {vid}", flush=True)
                return vid
            if lama:
                lama["klon_gagal"] = time.time()
                d[kunci] = lama
                _el_simpan(d)
        if lama and lama.get("id"):
            return lama["id"]
        if d.get(nama, {}).get("id"):          # simpanan versi lama (per nama)
            d[kunci] = dict(d[nama], klon_gagal=time.time())
            _el_simpan(d)
            return d[nama]["id"]
        profil = _profil(k)
        dipakai = {x.get("id") for x in d.values()}
        hasil = _cari_library(nama, profil, dipakai)
        if not hasil:
            bawaan = [_PREMADE[x] for x in profil[3]]
            vid = next((x for x in bawaan if x not in dipakai), bawaan[0])
            hasil = {"id": vid, "sumber": "bawaan", "nama_suara": next(n for n, i in _PREMADE.items() if i == vid)}
        hasil["klon_gagal"] = time.time()
        d[kunci] = hasil
        _el_simpan(d)
        print(f"Suara ElevenLabs {nama}: {hasil}", flush=True)
        return hasil["id"]


def klon_semua(lapor=print):
    """Kloning suara Gemini semua tokoh tetap (+ narator) sekarang. Berhenti kalau kuota Gemini habis."""
    import karakter
    daftar = list(karakter.KARAKTER) + [karakter.NARATOR]
    ok, lewat = 0, 0
    for k in daftar:
        kunci = _kunci_el(k)
        ada = _el_muat().get(kunci, {})
        if ada.get("sumber") == "pilihan" or (ada.get("sumber") == "klon_gemini" and ada.get("v", 1) >= VERSI_KLON):
            lewat += 1
            continue
        vid = klon_gemini(k, lapor)
        if vid:
            with _el_kunci:
                d = _el_muat()
                if d.get(kunci, {}).get("sumber") == "klon_gemini":
                    _hapus_suara(d[kunci]["id"])
                d[kunci] = {"id": vid, "sumber": "klon_gemini", "nama_suara": f"klon Gemini {k['gemini'][0]}",
                            "v": VERSI_KLON}
                _el_simpan(d)
            ok += 1
            lapor(f"✅ {k['nama']}: suara Gemini {k['gemini'][0]} berhasil dikloning")
        else:
            lapor(f"⏸️ {k['nama']}: belum bisa dikloning (kuota Gemini habis / ditolak). Dicoba lagi otomatis nanti.")
            if habis("suara"):
                break
    return ok, lewat


TAG_V3 = [   # (kata kunci gaya/ekspresi/suasana, audio tag ElevenLabs v3)
    (("teriak", "jerit", "histeris", "bentak"), "[shouting]"),
    (("panik", "kaget", "heboh", "lebay"), "[excited]"),
    (("bisik", "lirih"), "[whispers]"),
    (("takut", "gemetar", "merinding", "ngeri"), "[nervous]"),
    (("ketawa", "ngakak", "tertawa", "cekikikan"), "[laughs]"),
    (("senang", "girang", "bangga", "joget", "riang", "ceria"), "[happy]"),
    (("marah", "ngomel", "kesal", "galak", "ketus"), "[angry]"),
    (("sedih", "nangis", "menangis", "memelas", "pasrah"), "[sad]"),
    (("bingung", "heran", "penasaran", "polos", "kepo"), "[curious]"),
    (("seram", "menyeramkan", "mengerikan", "menyeringai", "misterius"), "[mysterious]"),
    (("sinis", "ngeles", "ngejek", "sok"), "[sarcastic]"),
    (("dramatis",), "[dramatic]"),
    (("tegang",), "[nervous]"),
    (("lucu", "kocak", "jahil", "usil"), "[playful]"),
]


def _tag_emosi(gaya="", ekspresi="", suasana=""):
    t = f"{gaya} {ekspresi} {suasana}".lower()
    for kata, tag in TAG_V3:
        if any(x in t for x in kata):
            return tag
    return ""


def _kata_dari_alignment(al):
    """Waktu per kata dari alignment karakter ElevenLabs. Audio tag [..] dilewati."""
    if not al:
        return []
    ch = al.get("characters") or []
    st = al.get("character_start_times_seconds") or []
    en = al.get("character_end_times_seconds") or []
    kata, buf, t0, t1, dalam_tag = [], "", None, None, False
    for c, a, b in zip(ch, st, en):
        if c == "[":
            dalam_tag = True
        if dalam_tag:
            if c == "]":
                dalam_tag = False
            continue
        if c.isspace():
            if buf:
                kata.append((t0, max(0.05, t1 - t0), buf))
            buf, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        buf += c
        t1 = b
    if buf:
        kata.append((t0, max(0.05, t1 - t0), buf))
    return kata


def _el_pengaturan(model):
    if model == "eleven_v3":
        return {"stability": 0.5, "similarity_boost": 0.9}          # "Natural": ekspresif, warna suara tetap
    return {"stability": 0.38, "similarity_boost": 0.8, "style": 0.45, "use_speaker_boost": True}


def suara_eleven(teks, path, k, gaya="", ekspresi="", suasana=""):
    """Rekam 1 kalimat dengan suara ElevenLabs tokoh k. Kembalikan waktu per kata [(mulai, lama, kata)]."""
    global _el_mati, _el_alasan
    if _el_mati:
        raise ElevenGagal(_el_alasan)
    vid = suara_el_tokoh(k)
    model = getattr(config, "ELEVENLABS_TTS_MODEL", "") or "eleven_v3"
    tag = _tag_emosi(gaya, ekspresi, suasana)
    n_kata = max(1, len(teks.split()))
    percobaan = []
    if model == "eleven_v3":
        percobaan += [("eleven_v3", True, True), ("eleven_v3", True, False), ("eleven_v3", False, False)]
    percobaan.append(("eleven_multilingual_v2", False, False))
    terakhir = ""
    for mdl, pakai_tag, kode_bahasa in percobaan:
        body = {"text": (f"{tag} {teks}" if pakai_tag and tag else teks), "model_id": mdl,
                "voice_settings": _el_pengaturan(mdl)}
        if kode_bahasa:
            body["language_code"] = "id"
        for coba in range(3):
            try:
                r = requests.post(f"{EL_API}/text-to-speech/{vid}/with-timestamps", headers=_el_hdr(),
                                  params={"output_format": "mp3_44100_128"}, json=body, timeout=120)
            except Exception as e:
                terakhir = str(e)
                time.sleep(3)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                terakhir = f"HTTP {r.status_code}"
                time.sleep(4 * (coba + 1))
                continue
            break
        else:
            continue
        teks_err = r.text[:300].lower() if r.status_code != 200 else ""
        if r.status_code == 401:
            _el_mati, _el_alasan = True, "Kunci ElevenLabs salah/tidak punya izin suara (Text to Speech)"
            raise ElevenGagal(_el_alasan)
        if r.status_code == 402 or "quota_exceeded" in teks_err:
            _el_mati, _el_alasan = True, "Kredit ElevenLabs habis"
            raise ElevenGagal(_el_alasan)
        if r.status_code == 404 and "voice" in teks_err:     # suara dihapus dari akun -> pilih ulang
            with _el_kunci:
                d = _el_muat()
                d.pop(_kunci_el(k), None)
                d.pop(k.get("nama", "Narator"), None)
                _el_simpan(d)
            vid = suara_el_tokoh(k)
            terakhir = "suara tidak ditemukan, dipilih ulang"
            continue
        if r.status_code != 200:
            terakhir = f"HTTP {r.status_code}: {r.text[:150]}"
            print(f"ElevenLabs TTS ({mdl}) ditolak:", terakhir, flush=True)
            continue
        js = r.json()
        mentah = path.with_name(path.stem + "_el.mp3")
        mentah.write_bytes(_b64.b64decode(js.get("audio_base64") or ""))
        # hening panjang di AKHIR dibuang (awal dibiarkan supaya waktu per kata tetap tepat)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mentah), "-af",
                        "areverse,silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.25,areverse,"
                        "highpass=f=70,lowpass=f=14000,loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "44100", "-b:a", "192k", str(path)], check=True, timeout=120)
        mentah.unlink(missing_ok=True)
        d = durasi(path)
        if d > n_kata / 1.3 + 3.5 or d < n_kata / 7.0:   # terlalu panjang (AI ngelantur) / terlalu pendek (terpotong)
            terakhir = f"durasi tidak wajar {d:.1f}s untuk {n_kata} kata"
            print("ElevenLabs:", terakhir, "-> ulang", flush=True)
            continue
        return _kata_dari_alignment(js.get("alignment") or js.get("normalized_alignment"))
    raise RuntimeError(f"ElevenLabs TTS gagal: {terakhir}")
