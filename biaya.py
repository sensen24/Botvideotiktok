"""Catatan biaya layanan berbayar (perkiraan) + peringatan saldo.

Gemini API memakai sistem PREPAY: kamu isi saldo dulu (minimal $10) di AI Studio. Kalau saldo $0,
semua permintaan ditolak (HTTP 402). Bot tidak bisa membaca saldo asli dari Google, jadi bot
MENGHITUNG sendiri dari jumlah token yang dipakai (Google mengirim jumlah token di tiap jawaban).
Cocokkan sesekali dengan angka di AI Studio lewat perintah /saldo <angka>.

Cloudflare Workers Paid: $5 per bulan (ditagih tiap tanggal yang sama), + $0,011 per 1.000 neuron
di atas jatah gratis 10.000 neuron per hari.
"""
import json
import threading
import time
from datetime import datetime, timedelta, timezone

import config

WIB = timezone(timedelta(hours=7))
_FILE = config.DATA_DIR / "biaya.json"
_kunci = threading.Lock()

# Harga per 1 juta token (USD). Bisa diubah lewat Railway Variables kalau harga Google berubah.
def _f(nama, bawaan):
    try:
        return float(config.env(nama, str(bawaan)))
    except Exception:
        return bawaan


HARGA = {
    "tts_pro": (_f("HARGA_TTS_PRO_IN", 1.0), _f("HARGA_TTS_PRO_OUT", 20.0)),
    "tts_lite": (_f("HARGA_TTS_LITE_IN", 0.5), _f("HARGA_TTS_LITE_OUT", 10.0)),
    "tts": (_f("HARGA_TTS_IN", 0.5), _f("HARGA_TTS_OUT", 10.0)),
    "teks": (_f("HARGA_TEKS_IN", 0.30), _f("HARGA_TEKS_OUT", 2.50)),
}
HARGA_NEURON = 0.011 / 1000          # USD per neuron di atas jatah gratis
GRATIS_NEURON_HARIAN = 10_000
CF_BULANAN = 5.0


def _baca():
    try:
        return json.loads(_FILE.read_text())
    except Exception:
        return {}


_d = _baca()


def _simpan():
    try:
        _FILE.write_text(json.dumps(_d))
    except Exception as e:
        print("Gagal simpan biaya:", e, flush=True)


def _hari():
    return datetime.now(WIB).strftime("%Y-%m-%d")


def _bulan():
    return datetime.now(WIB).strftime("%Y-%m")


def _jenis_model(model):
    m = str(model).lower()
    if "tts" in m:
        return "tts_pro" if "pro" in m else "tts_lite" if "lite" in m else "tts"
    return "teks"


def catat_gemini(model, usage):
    """Catat biaya 1 jawaban Gemini dari usageMetadata. Hasil: biaya USD."""
    if not isinstance(usage, dict):
        return 0.0
    masuk = usage.get("promptTokenCount", 0) or 0
    keluar = (usage.get("candidatesTokenCount", 0) or 0) + (usage.get("thoughtsTokenCount", 0) or 0)
    hi, ho = HARGA[_jenis_model(model)]
    usd = masuk / 1e6 * hi + keluar / 1e6 * ho
    with _kunci:
        h = _d.setdefault("harian", {}).setdefault(_hari(), {})
        h["gemini"] = h.get("gemini", 0) + usd
        b = _d.setdefault("bulanan", {}).setdefault(_bulan(), {})
        b["gemini"] = b.get("gemini", 0) + usd
        if _d.get("saldo_gemini") is not None:
            _d["saldo_gemini"] = _d["saldo_gemini"] - usd
        # simpan riwayat harian 40 hari saja
        for k in sorted(_d["harian"])[:-40]:
            _d["harian"].pop(k, None)
        _simpan()
    return usd


def catat_cf(neuron):
    """Catat pemakaian neuron Cloudflare (gambar latar)."""
    with _kunci:
        h = _d.setdefault("harian", {}).setdefault(_hari(), {})
        sebelum = h.get("neuron", 0)
        h["neuron"] = sebelum + neuron
        lebih = max(0, h["neuron"] - GRATIS_NEURON_HARIAN) - max(0, sebelum - GRATIS_NEURON_HARIAN)
        usd = lebih * HARGA_NEURON if config.CF_BERBAYAR else 0.0
        h["cf"] = h.get("cf", 0) + usd
        b = _d.setdefault("bulanan", {}).setdefault(_bulan(), {})
        b["cf"] = b.get("cf", 0) + usd
        _simpan()
    return usd


HARGA_MUSIK_MENIT = _f("HARGA_MUSIK_MENIT", 0.15)   # ElevenLabs Music via API (USD per menit)


def catat_musik(detik, kredit_terpakai=None):
    """Catat 1 lagu ElevenLabs (perkiraan USD dari durasi + kredit asli yang terpakai kalau terbaca)."""
    usd = detik / 60 * HARGA_MUSIK_MENIT
    with _kunci:
        h = _d.setdefault("harian", {}).setdefault(_hari(), {})
        h["musik"] = h.get("musik", 0) + usd
        b = _d.setdefault("bulanan", {}).setdefault(_bulan(), {})
        b["musik"] = b.get("musik", 0) + usd
        if kredit_terpakai and kredit_terpakai > 0:
            riwayat = _d.setdefault("kredit_per_lagu", [])
            riwayat.append(int(kredit_terpakai))
            del riwayat[:-10]
        _simpan()
    return usd


def laporan_musik():
    """Sisa kredit ElevenLabs (dibaca langsung dari akun) + perkiraan cukup untuk berapa lagu."""
    try:
        import lagu
        k = lagu.kredit()
    except Exception:
        k = None
    hari_ini = _d.get("harian", {}).get(_hari(), {})
    bln = _d.get("bulanan", {}).get(_bulan(), {})
    if not k:
        return ("🎤 <b>ElevenLabs Music</b>: belum bisa membaca kredit (cek ELEVENLABS_API_KEY).\n"
                f"   Perkiraan biaya bulan ini: {_rp(bln.get('musik', 0))}")
    pakai, batas, reset, tier = k
    sisa = max(0, batas - pakai)
    riwayat = _d.get("kredit_per_lagu") or []
    per_lagu = sum(riwayat) / len(riwayat) if riwayat else None
    baris = [f"🎤 <b>ElevenLabs Music</b> (paket {tier or '?'}): sisa <b>{sisa:,}</b> dari {batas:,} kredit".replace(",", ".")]
    if per_lagu:
        baris.append(f"   ≈ cukup untuk <b>{int(sisa // per_lagu)} lagu</b> lagi (±{per_lagu:,.0f} kredit/lagu)".replace(",", "."))
    if reset:
        baris.append("   Kredit terisi lagi: <b>" + datetime.fromtimestamp(reset, WIB).strftime("%d %b %Y") + "</b>")
    baris.append(f"   Lagu hari ini: {_rp(hari_ini.get('musik', 0))} · bulan ini: {_rp(bln.get('musik', 0))}")
    return "\n".join(baris)


def catat_video():
    with _kunci:
        h = _d.setdefault("harian", {}).setdefault(_hari(), {})
        h["video"] = h.get("video", 0) + 1
        _simpan()


def atur_saldo(usd):
    """Pemilik mengisi/mencocokkan saldo Gemini (angka dari AI Studio)."""
    with _kunci:
        _d["saldo_gemini"] = float(usd)
        _d["saldo_awal"] = float(usd)
        _d["diisi"] = time.time()
        _d.pop("peringatan", None)
        _d.pop("habis_402", None)
        _simpan()


def atur_tagihan_cf(tanggal):
    with _kunci:
        _d["tgl_tagihan_cf"] = max(1, min(28, int(tanggal)))
        _simpan()


def tandai_habis():
    """Gemini menjawab 402: saldo benar-benar habis."""
    with _kunci:
        baru = not _d.get("habis_402")
        _d["habis_402"] = time.time()
        if _d.get("saldo_gemini") is not None:
            _d["saldo_gemini"] = min(_d["saldo_gemini"], 0.0)
        _simpan()
    return baru


def saldo_habis():
    return bool(_d.get("habis_402"))


def _rata_harian(kunci, hari=7):
    data = _d.get("harian", {})
    hari_list = [(datetime.now(WIB) - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, hari + 1)]
    nilai = [data.get(h, {}).get(kunci, 0) for h in hari_list if h in data]
    if not nilai:   # belum ada riwayat: pakai hari ini
        return data.get(_hari(), {}).get(kunci, 0)
    return sum(nilai) / len(nilai)


def _tagihan_cf_berikut():
    tgl = _d.get("tgl_tagihan_cf")
    if not tgl:
        return None
    sekarang = datetime.now(WIB)
    t = sekarang.replace(day=tgl, hour=0, minute=0, second=0, microsecond=0)
    if t.date() <= sekarang.date():
        bulan = t.month % 12 + 1
        t = t.replace(year=t.year + (t.month == 12), month=bulan)
    return t


def _rp(usd):
    return f"${usd:,.2f} (±Rp {usd * float(config.env('KURS_USD', '16500')):,.0f})".replace(",", ".")


def laporan():
    """Teks laporan biaya & perkiraan kapan saldo habis."""
    hari_ini = _d.get("harian", {}).get(_hari(), {})
    bln = _d.get("bulanan", {}).get(_bulan(), {})
    baris = []
    if config.GEMINI_BERBAYAR:
        saldo = _d.get("saldo_gemini")
        rata = _rata_harian("gemini")
        video_rata = _rata_harian("video") or 0
        if saldo_habis():
            baris.append("🎙️ <b>Saldo Gemini: HABIS</b> ❌ (Google menolak permintaan). Isi ulang di AI Studio, "
                         "lalu ketik <code>/saldo 10</code> (sesuai jumlah isi ulang).")
        elif saldo is None:
            baris.append("🎙️ Saldo Gemini: <b>belum diatur</b>. Ketik <code>/saldo 10</code> sesuai saldo di AI Studio "
                         "supaya bot bisa menghitung kapan habis.")
        else:
            per_video = (_d.get("bulanan", {}).get(_bulan(), {}).get("gemini", 0) /
                         max(1, sum(v.get("video", 0) for k, v in _d.get("harian", {}).items() if k.startswith(_bulan()))))
            sisa_video = int(saldo / per_video) if per_video > 0 else None
            sisa_hari = saldo / rata if rata > 0 else None
            kapan = (datetime.now(WIB) + timedelta(days=sisa_hari)).strftime("%d %b %Y") if sisa_hari else "-"
            baris.append(f"🎙️ <b>Saldo Gemini</b> (perkiraan): <b>{_rp(max(0, saldo))}</b>")
            if sisa_video is not None:
                baris.append(f"   ≈ cukup untuk <b>{sisa_video} video</b> lagi (±{_rp(per_video)}/video)")
            if sisa_hari:
                baris.append(f"   ≈ habis sekitar <b>{kapan}</b> ({sisa_hari:.0f} hari lagi, "
                             f"rata-rata {video_rata:.1f} video/hari)")
        baris.append(f"   Hari ini: {_rp(hari_ini.get('gemini', 0))} · bulan ini: {_rp(bln.get('gemini', 0))}")
    if config.CF_BERBAYAR:
        tag = _tagihan_cf_berikut()
        if tag:
            n = (tag.date() - datetime.now(WIB).date()).days
            baris.append(f"🖼️ <b>Cloudflare Workers Paid</b>: tagihan berikut <b>{tag.strftime('%d %b %Y')}</b> "
                         f"({n} hari lagi) · ${CF_BULANAN:.0f}/bulan + kelebihan neuron")
        else:
            baris.append("🖼️ Cloudflare: ketik <code>/tagihancf 7</code> (tanggal kamu berlangganan) supaya "
                         "bot mengingatkan sebelum tagihan.")
        baris.append(f"   Neuron hari ini: {hari_ini.get('neuron', 0):,.0f} / {GRATIS_NEURON_HARIAN:,} gratis"
                     f" · kelebihan bulan ini: {_rp(bln.get('cf', 0))}".replace(",", "."))
    try:
        import lagu
        if lagu.siap():   # hanya tampil kalau proyek lagu anak sudah diisi kuncinya
            baris.insert(0, laporan_musik())
    except Exception as e:
        print("Laporan musik gagal:", e, flush=True)
    if not baris:
        return "Mode berbayar belum aktif (isi GEMINI_BERBAYAR=1 / CF_BERBAYAR=1 di Railway)."
    baris.append("<i>Angka bot adalah perkiraan dari jumlah token. Saldo asli ada di AI Studio › Billing.</i>")
    return "\n".join(baris)


_cek_el = 0.0


def peringatan():
    """Daftar pesan peringatan yang perlu dikirim sekarang (masing-masing hanya sekali)."""
    pesan = []
    with _kunci:
        sudah = _d.setdefault("peringatan", {})
        saldo, awal = _d.get("saldo_gemini"), _d.get("saldo_awal") or 0
        if config.GEMINI_BERBAYAR and saldo is not None and not saldo_habis():
            for batas, teks in ((0.25, "tinggal 25%"), (0.10, "tinggal 10%")):
                if awal and saldo <= awal * batas and not sudah.get(str(batas)):
                    sudah[str(batas)] = time.time()
                    pesan.append(f"⚠️ <b>Saldo Gemini {teks}</b> (±{_rp(max(0, saldo))}). Isi ulang di AI Studio "
                                 "supaya suara tidak berhenti.")
        if saldo_habis() and not sudah.get("402"):
            sudah["402"] = time.time()
            pesan.append("❌ <b>Saldo Gemini HABIS</b> — Google menolak permintaan (402). Video baru ditunda.\n"
                         "Isi ulang di aistudio.google.com › Billing, lalu ketik <code>/saldo 10</code> "
                         "(sesuai jumlah isi ulang).")
        tag = _tagihan_cf_berikut() if config.CF_BERBAYAR else None
        if tag:
            n = (tag.date() - datetime.now(WIB).date()).days
            kunci_cf = "cf_" + tag.strftime("%Y-%m")
            if n <= 2 and not sudah.get(kunci_cf):
                sudah[kunci_cf] = time.time()
                pesan.append(f"🔔 Tagihan <b>Cloudflare Workers Paid</b> ${CF_BULANAN:.0f} jatuh tempo "
                             f"<b>{tag.strftime('%d %b')}</b> ({n} hari lagi). Pastikan kartu/PayPal ada saldonya.")
        global _cek_el
        try:   # kredit ElevenLabs tinggal sedikit (dicek tiap 30 menit)
            import lagu
            k = None
            if lagu.siap() and time.time() - _cek_el > 1800:
                _cek_el = time.time()
                k = lagu.kredit()
            riwayat = _d.get("kredit_per_lagu") or []
            per = sum(riwayat) / len(riwayat) if riwayat else None
            if k and per:
                sisa_lagu = int(max(0, k[1] - k[0]) // per)
                kunci_k = f"el_{k[2]}"
                if sisa_lagu <= 3 and not sudah.get(kunci_k):
                    sudah[kunci_k] = time.time()
                    pesan.append(f"⚠️ <b>Kredit ElevenLabs tinggal ±{sisa_lagu} lagu</b>. Naikkan paket / beli kredit "
                                 "di elevenlabs.io › Subscription supaya video terjadwal tidak gagal.")
        except Exception as e:
            print("Cek kredit ElevenLabs gagal:", e, flush=True)
        if pesan:
            _simpan()
    return pesan
