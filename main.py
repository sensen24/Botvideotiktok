"""Bot Telegram: menu profesional + jadwal otomatis bikin video animasi + upload TikTok."""
import html
import json
import threading
import time
import traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

import config
import karakter
import tiktok
import facebook
import pemeriksa
try:
    import youtube
except Exception as _e:  # noqa
    youtube = None
try:
    import lagu as lagu_mod
except Exception as _e:  # noqa
    lagu_mod = None
try:
    import kreasi
except Exception as _e:  # noqa
    kreasi = None
    print('kreasi gagal dimuat:', _e)

# Modul berat dimuat dengan aman: kalau ada file hilang/rusak, menu tetap jalan & error dilaporkan
try:
    import pipeline
    import story
    GAGAL_MUAT = None
except Exception as _e:  # noqa
    import traceback as _tb
    pipeline = story = None
    GAGAL_MUAT = "".join(_tb.format_exception_only(type(_e), _e)).strip()

import sys
from collections import deque

LOG = deque(maxlen=120)  # catatan terakhir (bisa dilihat lewat /log di Telegram)


class _Catat:
    """Semua print & error juga disimpan ke memori supaya bisa dikirim lewat /log."""

    def __init__(self, asli):
        self.asli = asli

    def write(self, teks):
        self.asli.write(teks)
        for baris in teks.splitlines():
            if baris.strip():
                LOG.append(f"{time.strftime('%H:%M:%S')} {baris[:300]}")

    def flush(self):
        self.asli.flush()


sys.stdout = _Catat(sys.stdout)
sys.stderr = _Catat(sys.stderr)
threading.excepthook = lambda a: traceback.print_exception(a.exc_type, a.exc_value, a.exc_traceback)

TG = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}"
SETELAN = config.DATA_DIR / "pengaturan.json"
kunci_buat = threading.Lock()
kunci_upload = threading.Lock()

TEMA_CERITA = {"horor": "👻 Horor", "lucu": "😂 Lucu", "horor-lucu": "🤡 Horor Lucu",
               "legenda": "📜 Legenda", "wonogiri": "🏚️ Horor Wonogiri", "fakta": "🌍 Fakta Unik",
               "kisah-kartun": "🎞️ Kisah Kartun"}
TEMA_KISAH = {"kisah": "🎞️ Kisah 3D"}
TEMA_LAGU = dict(lagu_mod.NAMA_KATEGORI) if lagu_mod else {}   # kategori lagu anak
TEMA_NAMA = {**TEMA_CERITA, **TEMA_KISAH, **TEMA_LAGU, **({"anak": "🎲 Lagu acak"} if lagu_mod else {})}
PROYEK_NAMA = {"cerita": "🎬 Cerita Kartun", "lagu": "🎵 Lagu Anak", "kisah": "🎞️ Kisah 3D"}


def proyek_aktif():
    p = setelan().get("proyek") or getattr(config, "PROYEK", "cerita")
    if p == "lagu" and not lagu_mod:
        return "cerita"
    return p if p in PROYEK_NAMA else "cerita"


def mode_kisah():
    """Proyek ke-3: Kisah 3D (kisah desa animasi 3D, TikTok, 2-3 menit)."""
    return proyek_aktif() == "kisah"


def mode_lagu():
    """Proyek aktif: 'lagu' (animasi lagu anak) atau 'cerita' (kartun horor/lucu untuk TikTok)."""
    if not lagu_mod:
        return False
    return (setelan().get("proyek") or getattr(config, "PROYEK", "cerita")) == "lagu"
def nama_tema(kode, bawaan="🎲 Tema acak"):
    if kode in TEMA_NAMA:
        return TEMA_NAMA[kode]
    if kreasi and str(kode).startswith("c_"):
        t = kreasi.ambil_tema(kode)
        if t:
            return f"{t['emoji']} {t['nama']}"
    return bawaan


def tema_valid(kode):
    return kode in TEMA_NAMA or bool(kreasi and str(kode).startswith("c_") and kreasi.ambil_tema(kode))


PRIVASI_NAMA = {"SELF_ONLY": "🔒 Privat (hanya saya)", "PUBLIC_TO_EVERYONE": "🌍 Publik",
                "MUTUAL_FOLLOW_FRIENDS": "👥 Teman", "FOLLOWER_OF_CREATOR": "👤 Follower"}


# ================================================================ PENGATURAN
def setelan():
    dasar = {"auto_post": config.TIKTOK_AUTO_POST, "auto_fb": config.FB_AUTO_POST, "auto_stok": True,
             "target_stok": config.STOK_SUARA, "jadwal": config.JADWAL, "jadwal_aktif": True,
             "privasi": config.TIKTOK_PRIVACY, "terakhir_jadwal": "", "video_terakhir": ""}
    try:
        dasar.update(json.loads(SETELAN.read_text()))
    except Exception:
        pass
    return dasar


def simpan(**ubah):
    s = setelan()
    s.update(ubah)
    SETELAN.write_text(json.dumps(s, ensure_ascii=False, indent=1))
    return s


MESIN_NAMA = {"elevenlabs": "ElevenLabs (ekspresif)", "gemini": "Gemini AI Studio (ekspresif, utama)", "edge": "Suara biasa (gratis)"}


def terapkan_mesin_suara():
    """Mesin suara cerita yang dipilih lewat /mesinsuara menang atas variable Railway."""
    s = setelan()
    m = str(s.get("mesin_suara") or "").lower()
    if m in MESIN_NAMA and s.get("mesin_suara_v") == 2:   # pilihan lama (sebelum pindah ke Gemini) diabaikan
        config.MESIN_SUARA = m
    return config.MESIN_SUARA


try:
    terapkan_mesin_suara()
except Exception as _e:
    print("Mesin suara:", _e, flush=True)


# ================================================================ TELEGRAM
def api(metode, **data):
    try:
        r = requests.post(f"{TG}/{metode}", json=data, timeout=60)
        return r.json()
    except Exception:
        traceback.print_exc()
        return {}


def kirim(teks, tombol=None, keyboard_bawah=False):
    data = {"chat_id": config.ADMIN_CHAT_ID, "text": teks[:4000], "parse_mode": "HTML",
            "disable_web_page_preview": True}
    if tombol:
        data["reply_markup"] = {"inline_keyboard": tombol}
    elif keyboard_bawah:
        data["reply_markup"] = menu_bawah()
    return api("sendMessage", **data)


def edit(pesan_id, teks, tombol=None):
    data = {"chat_id": config.ADMIN_CHAT_ID, "message_id": pesan_id, "text": teks[:4000],
            "parse_mode": "HTML", "disable_web_page_preview": True}
    if tombol:
        data["reply_markup"] = {"inline_keyboard": tombol}
    r = api("editMessageText", **data)
    if not r.get("ok"):
        kirim(teks, tombol)


class Panel:
    """Satu pesan progres yang di-update terus (bukan spam banyak pesan): bar %, tahap, waktu berjalan."""
    TAHAP = [("🎭 Menulis obrolan", 2, "Menulis obrolan fakta"), ("🎭 Juri", 3, "Juri menilai & menulis ulang obrolan"),
             ("🎭 Obrolan", 4, "Obrolan fakta siap"), ("🎭 Membuat suara", 26, "Membuat suara tokoh dari suara Gemini"),
             ("✍️", 5, "Menulis naskah"), ("♻️", 8, "Menulis ulang naskah"), ("🧐", 14, "Editor AI merapikan naskah"),
             ("✅ Naskah", 20, "Naskah siap"), ("📝", 24, "Membuat suara tokoh"), ("🎙️", 45, "Suara selesai"),
             ("🏞️", 50, "Melukis latar tempat"), ("🎬 Menganimasikan", 58, "Menganimasikan adegan")]

    TAHAP_LAGU = [("✍️", 5, "Menulis lirik lagu"), ("🎼", 15, "Lirik lagu siap"),
                  ("🎤 Merekam", 20, "Merekam nyanyian (ElevenLabs) & melukis latar"), ("🖼️ Latar", 40, "Latar siap"),
                  ("🎤 Nyanyian siap", 50, "Nyanyian siap"), ("🖼️ Thumbnail", 53, "Thumbnail dibuat"),
                  ("🎚️", 56, "Menganalisis ketukan lagu"), ("🎬 Menganimasikan", 58, "Menganimasikan")]

    def __init__(self, label, lagu=False):
        self.lagu = lagu
        self.label, self.mulai, self.persen, self.tahap = label, time.time(), 0, "Menyiapkan…"
        self.judul, self.catatan, self.terakhir_edit = "", [], 0
        r = kirim(self._teks())
        self.id = (r.get("result") or {}).get("message_id")
        self.aktif = True
        threading.Thread(target=self._detak, daemon=True).start()

    def _detak(self):
        """Perbarui jam di pesan progres tiap 20 detik, supaya tidak terlihat macet saat AI sedang berpikir."""
        while self.aktif and self.id:
            time.sleep(20)
            if not self.aktif:
                break
            if time.time() - self.terakhir_edit >= 18:
                self.terakhir_edit = time.time()
                try:
                    api("editMessageText", chat_id=config.ADMIN_CHAT_ID, message_id=self.id, text=self._teks(),
                        parse_mode="HTML")
                except Exception:
                    pass
            if time.time() - self.mulai > 3 * 3600:
                break

    def _teks(self, selesai=False):
        n = int(self.persen / 10)
        bar = "▰" * n + "▱" * (10 - n)
        detik = int(time.time() - self.mulai)
        t = f"🎬 <b>{html.escape(self.label)}</b>\n"
        if self.judul:
            t += f"📖 <i>{html.escape(self.judul)}</i>\n"
        t += f"\n{bar} <b>{self.persen}%</b>\n{'✅' if selesai else '⏳'} {html.escape(self.tahap)}\n"
        t += f"⏱️ {detik // 60}m {detik % 60:02d}d"
        if not selesai:
            t += " · estimasi total " + ("10–25 menit" if self.lagu else "3–10 menit")
        if self.catatan:
            t += "\n\n" + "\n".join(html.escape(c) for c in self.catatan[-4:])
        return t

    def update(self, teks):
        print("LAPOR:", teks, flush=True)
        ganti = False
        if teks.startswith("⚠️") or teks.startswith("♻️"):
            self.catatan.append(teks[:120]); ganti = True
        if teks.startswith("📝 Naskah:"):
            self.judul = teks.split(":", 1)[1].split("(")[0].strip()
        if teks.startswith("🎼 Lagu:"):
            import re as _re
            self.judul = _re.sub(r"<[^>]+>", "", teks.split(":", 1)[1].split("·")[0]).strip()
        if teks.startswith("🎬 Animasi") and teks.rstrip().endswith("%"):
            try:
                n = int(teks.split()[-1].rstrip("%"))
                self.persen, self.tahap = 58 + int(38 * n / 100), f"Menganimasikan {n}%"
            except Exception:
                pass
        elif teks.startswith("🎬 Adegan"):
            try:
                a, b = teks.split()[2].split("/")
                self.persen, self.tahap = 58 + int(38 * int(a) / int(b)), f"Menganimasikan adegan {a}/{b}"
            except Exception:
                pass
        else:
            for awal, persen, nama in (self.TAHAP_LAGU if self.lagu else self.TAHAP):
                if teks.startswith(awal):
                    self.persen, self.tahap, ganti = max(self.persen, persen), nama, True
                    break
        if self.id and (ganti or time.time() - self.terakhir_edit > 4):
            self.terakhir_edit = time.time()
            api("editMessageText", chat_id=config.ADMIN_CHAT_ID, message_id=self.id, text=self._teks(),
                parse_mode="HTML")

    def selesai(self, teks="Video selesai!"):
        self.aktif = False
        self.persen, self.tahap = 100, teks
        if self.id:
            api("editMessageText", chat_id=config.ADMIN_CHAT_ID, message_id=self.id,
                text=self._teks(selesai=True), parse_mode="HTML")


def lapor(teks):
    print("LAPOR:", teks, flush=True)
    kirim(html.escape(teks))


CARA_BAYAR = (
    "💳 <b>CARA BAYAR</b>\n"
    "━━━━━━━━━━━━━━\n"
    "<b>🎤 ElevenLabs Music (nyanyian lagu) — langganan bulanan</b>\n"
    "1. Daftar di <b>elevenlabs.io</b> › Subscription › pilih <b>Starter</b> atau <b>Creator</b> "
    "(paket gratis TIDAK boleh untuk YouTube/Facebook yang dimonetisasi)\n"
    "2. Bayar pakai Visa/Mastercard yang bisa transaksi luar negeri\n"
    "3. Profile › <b>API Keys</b> › buat kunci (beri izin Music) → isi <code>ELEVENLABS_API_KEY</code> di Railway\n"
    "4. Sisa kredit dibaca langsung dari akunmu: ketik <code>/biaya</code>. Bot memberi tahu kalau kredit habis\n"
    "Lagu 3–4 menit kira-kira memakai kredit setara 3–4 menit musik; bot menghitung rata-rata kredit per lagu "
    "setelah beberapa video.\n\n"
    "<b>🎙️ Gemini (penulis lirik) — isi saldo dulu (prepay)</b>\n"
    "1. Buka <b>aistudio.google.com</b> › menu <b>Billing</b> (atau API Keys › <b>Set up billing</b>)\n"
    "2. Tambah kartu Visa/Mastercard (kartu debit/kredit yang bisa transaksi luar negeri)\n"
    "3. Isi saldo minimal <b>$10</b>. Bisa nyalakan <b>auto-reload</b> supaya terisi otomatis saat menipis\n"
    "4. Di Telegram ketik <code>/saldo 10</code> (sesuai jumlah isi) supaya bot bisa menghitung sisa\n"
    "5. Atur <b>Monthly spend cap</b> di AI Studio › Spend supaya tagihan tidak kebablasan\n"
    "Kalau saldo $0, Google menolak semua permintaan → bot langsung memberi tahu.\n\n"
    "<b>🖼️ Cloudflare (gambar latar) — langganan bulanan</b>\n"
    "1. Buka <b>dash.cloudflare.com</b> › Manage Account › <b>Billing</b> › tambah metode bayar "
    "(Visa/Mastercard/PayPal)\n"
    "2. Workers &amp; Pages › <b>Plans</b> › pilih <b>Workers Paid ($5/bulan)</b>\n"
    "3. Tagihan otomatis tiap tanggal kamu berlangganan. Ketik <code>/tagihancf 7</code> (ganti 7 dengan "
    "tanggalnya) supaya bot mengingatkan 2 hari sebelumnya\n\n"
    "<b>⚙️ Railway › Variables</b>: <code>GEMINI_BERBAYAR=1</code> dan <code>CF_BERBAYAR=1</code>\n"
    "Cek pemakaian kapan saja: <code>/biaya</code>"
)


def jelaskan_error(e):
    """Ubah error teknis jadi penjelasan yang mudah dimengerti."""
    t = str(e).lower()
    if "elevenlabs" in t and ("kredit" in t or "credits" in t or "quota" in t):
        return "Kredit ElevenLabs habis. Isi ulang / naikkan paket di elevenlabs.io › Subscription."
    if "elevenlabs" in t and ("401" in t or "403" in t or "kunci" in t):
        return "Kunci ElevenLabs salah/belum diisi. Cek ELEVENLABS_API_KEY di Railway › Variables."
    if "elevenlabs" in t:
        return "Perekaman lagu di ElevenLabs gagal (biasanya sementara)."
    if isinstance(e, (AttributeError, ImportError, NameError)) or "has no attribute" in t:
        return ("File bot di GitHub belum lengkap / beda versi (ada file baru yang belum di-upload). "
                "Upload ulang SEMUA file dari daftar terakhir, lalu tunggu Railway deploy.")
    if "api key not valid" in t or "api_key_invalid" in t or ("gemini" in t and ("401" in t or "403" in t)) \
            or "permission_denied" in t:
        return ("Kunci Gemini ditolak Google. Cek GEMINI_API_KEY di Railway › Variables (harus dari project "
                "yang sudah dibayar di AI Studio).")
    if "402" in t or "saldo gemini habis" in t or "payment required" in t:
        return "Saldo Gemini habis. Isi ulang di aistudio.google.com › Billing, lalu ketik /saldo <jumlah>."
    if "429" in t or "quota" in t or "resource_exhausted" in t:
        return "Kuota AI Gemini sedang habis/terbatas. Reset ±15.00 WIB, atau aktifkan billing."
    if "503" in t or "overload" in t or "unavailable" in t or "sibuk" in t:
        return "Server AI Google sedang sibuk. Biasanya pulih dalam beberapa menit."
    if "naskah rusak" in t or "expecting" in t or "delimiter" in t or "json" in t:
        return "AI mengirim naskah yang tidak lengkap."
    if "timeout" in t or "timed out" in t or "connection" in t:
        return "Koneksi ke layanan AI lambat/terputus."
    if "cloudflare" in t or "gambar" in t or "nsfw" in t:
        return "Pembuatan gambar latar gagal."
    if "ffmpeg" in t or "ffprobe" in t:
        return "Proses penggabungan video/suara gagal."
    if "no space" in t or "memory" in t:
        return "Server kehabisan memori/penyimpanan."
    return "Terjadi kesalahan tak terduga."


def _kecilkan_untuk_telegram(path, target_mb=45):
    """Buat salinan video < 50MB (bitrate diatur dari durasi). Hasil: path salinan atau None."""
    import subprocess
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "default=nw=1:nk=1", str(path)], capture_output=True,
                                   text=True).stdout.strip() or 0)
        if dur <= 0:
            return None
        kecil = path.with_name(path.stem + "_tg.mp4")
        for faktor in (1.0, 0.8):
            vb = int((target_mb * 8 * 1024 * 1024 * faktor) / dur - 128_000)
            if vb < 600_000:
                return None
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-c:v", "libx264", "-preset", "veryfast",
                            "-b:v", str(vb), "-maxrate", str(int(vb * 1.3)), "-bufsize", str(vb * 2),
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                            str(kecil)], check=True, timeout=1800)
            if kecil.stat().st_size < 49 * 1024 * 1024:
                return kecil
        return None
    except Exception as e:
        print("Kecilkan video gagal:", e, flush=True)
        return None


def kirim_sampul(path, cerita):
    """Kirim sampul + judul + caption siap salin (untuk upload manual di TikTok/Facebook)."""
    sampul = path.with_name(path.name + ".sampul.jpg")
    if not sampul.exists():
        return
    if cerita.get("jenis_video") == "lagu":
        teks = (f"🖼️ <b>Thumbnail & judul siap upload</b>\n\n<b>Judul YouTube:</b>\n"
                f"<code>{html.escape(cerita.get('judul_video', ''))}</code>\n\n"
                f"<b>Tag:</b> <code>{html.escape(', '.join(cerita.get('tag', [])))[:300]}</code>\n\n"
                "Deskripsi + lirik lengkap dikirim di pesan berikutnya. Upload lewat tombol bot → thumbnail "
                "& tanda <b>Dibuat untuk anak-anak</b> dipasang otomatis.")
    else:
        teks = (f"🖼️ <b>Sampul & judul siap upload</b>\n\n<b>Judul:</b>\n<code>{html.escape(cerita.get('judul', ''))}</code>\n\n"
                f"<b>Caption:</b>\n<code>{html.escape(cerita.get('caption', ''))[:800]}</code>\n\n"
                "Upload lewat tombol bot → sampul dipasang otomatis.\n"
                "Upload manual di TikTok → pilih cover = frame paling akhir video.")
    try:
        with open(sampul, "rb") as f:
            requests.post(f"{TG}/sendPhoto", timeout=120, files={"photo": (sampul.name, f, "image/jpeg")},
                          data={"chat_id": config.ADMIN_CHAT_ID, "caption": teks[:1000], "parse_mode": "HTML"})
    except Exception as e:
        print("Kirim sampul gagal:", e, flush=True)
    if cerita.get("deskripsi_youtube"):
        kirim("📝 <b>Deskripsi YouTube</b> (salin):\n<code>" + html.escape(cerita["deskripsi_youtube"])[:3800] + "</code>")


def kirim_video(path, caption, tombol):
    """Kirim video tegak 9:16 penuh (ukuran & thumbnail dikirim supaya Telegram tidak salah tampil)."""
    import subprocess
    asli = path
    if path.stat().st_size > 48 * 1024 * 1024:
        # Telegram bot maks 50MB: kirim salinan yang dikecilkan, file asli (kualitas penuh) tetap
        # dipakai untuk upload TikTok/Facebook
        path = _kecilkan_untuk_telegram(path)
        if path is None:
            kirim("⚠️ Video lebih dari 50MB dan gagal dikecilkan, tidak bisa dikirim lewat Telegram. "
                  "Tombol upload TikTok/Facebook tetap bisa dipakai.", tombol)
            return
    thumb = path.with_suffix(".thumb.jpg")
    sampul = asli.with_name(asli.name + ".sampul.jpg")
    try:
        w, h, _ = facebook._ukuran(path)
    except Exception:
        w, h = 1080, 1920
    ts = "320:180" if w > h else "320:568"
    if sampul.exists():   # thumbnail Telegram = sampul video
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(sampul), "-vf", f"scale={ts}", str(thumb)])
    else:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.5", "-i", str(path), "-frames:v", "1",
                        "-vf", f"scale={ts}", str(thumb)])
    try:
        lama = int(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "default=nw=1:nk=1", str(path)],
                                        capture_output=True, text=True).stdout.strip() or 0))
    except ValueError:
        lama = 0
    files = {"video": (path.name, open(path, "rb"), "video/mp4")}
    if thumb.exists():
        files["thumbnail"] = (thumb.name, open(thumb, "rb"), "image/jpeg")
    try:
        r = requests.post(f"{TG}/sendVideo", timeout=300, files=files,
                          data={"chat_id": config.ADMIN_CHAT_ID, "caption": caption[:1000],
                                "width": w, "height": h, "duration": lama,
                                "supports_streaming": "true",
                                "reply_markup": json.dumps({"inline_keyboard": tombol})})
        if not r.json().get("ok"):
            kirim(f"⚠️ Gagal kirim video: {html.escape(r.text[:300])}", tombol)
    finally:
        for f in files.values():
            f[1].close()
        thumb.unlink(missing_ok=True)
        if path != asli:
            path.unlink(missing_ok=True)   # salinan kecil khusus Telegram dibuang


# ================================================================ MENU
MENU_CERITA = {
    "keyboard": [
        [{"text": "🎬 Buat Video"}],
        [{"text": "👻 Horor"}, {"text": "😂 Lucu"}, {"text": "🤡 Horor Lucu"}],
        [{"text": "📜 Legenda Indonesia"}, {"text": "🎞️ Kisah Kartun"}],
        [{"text": "🌍 Fakta Unik"}],
        [{"text": "🎭 Karakter"}, {"text": "⏰ Jadwal"}],
        [{"text": "📤 TikTok"}, {"text": "📘 Facebook"}, {"text": "📊 Status"}, {"text": "❓ Bantuan"}],
        [{"text": "🔁 Ganti ke Lagu Anak"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Pilih menu di bawah 👇",
}

MENU_LAGU = {
    "keyboard": [
        [{"text": "🎬 Buat Lagu Anak"}],
        [{"text": "📚 Belajar Seru"}, {"text": "🪥 Kebiasaan Baik"}, {"text": "🐘 Hewan Lucu"}],
        [{"text": "🇮🇩 Nusantara"}, {"text": "🌈 Alam & Cuaca"}, {"text": "🚌 Kendaraan"}],
        [{"text": "🌙 Lagu Tidur"}, {"text": "🎭 Karakter"}, {"text": "⏰ Jadwal"}],
        [{"text": "▶️ YouTube"}, {"text": "📘 Facebook"}, {"text": "📊 Status"}, {"text": "❓ Bantuan"}],
        [{"text": "🔁 Ganti ke Cerita Kartun"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Pilih menu di bawah 👇",
}

MENU_KISAH = {
    "keyboard": [
        [{"text": "🎬 Buat Kisah 3D"}],
        [{"text": "🎞️ Pilih Ide Kisah"}, {"text": "🎲 Kisah Acak"}],
        [{"text": "🎭 Tokoh 3D"}, {"text": "⏰ Jadwal"}],
        [{"text": "📤 TikTok"}, {"text": "📘 Facebook"}, {"text": "📊 Status"}, {"text": "❓ Bantuan"}],
        [{"text": "🔁 Ganti Proyek"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Pilih menu di bawah 👇",
}
MENU_BAWAH = MENU_CERITA

def tombol_video(path, cerita):
    if cerita.get("jenis_video") == "lagu":
        return [[{"text": "▶️ Upload ke YouTube", "callback_data": f"y:{path.name}"[:64]},
                 {"text": "📘 Upload ke Facebook", "callback_data": f"f:{path.name}"[:64]}],
                [{"text": "🔁 Lagu baru (kategori sama)", "callback_data": f"t:{cerita.get('kategori') or 'acak'}"[:64]}]]
    tombol = [[{"text": "📤 Upload ke TikTok", "callback_data": f"u:{path.name}"[:64]},
               {"text": "📘 Upload ke Facebook", "callback_data": f"f:{path.name}"[:64]}]]
    if cerita.get("part", 1) < 3 and cerita.get("tema") not in ("legenda", "fakta"):  # cerita utuh, tanpa part
        tombol.append([{"text": f"📺 Lanjut Part {cerita.get('part', 1) + 1}",
                        "callback_data": f"seri:{path.name}"[:64]}])
    tombol.append([{"text": "🔁 Buat cerita baru (tema sama)", "callback_data": f"t:{cerita.get('tema_custom') or cerita.get('tema') or 'acak'}"[:64]}])
    return tombol


def video_terbaru(n=5):
    """Daftar video terakhir untuk ditampilkan di aplikasi."""
    folder = config.DATA_DIR / "hasil"
    hasil = []
    try:
        for f in sorted(folder.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True)[:n]:
            try:
                c = json.loads((folder / (f.name + ".json")).read_text())
            except Exception:
                c = {}
            waktu = datetime.fromtimestamp(f.stat().st_mtime, ZoneInfo(config.ZONA_WAKTU)).strftime("%d/%m %H:%M")
            hasil.append({"j": str(c.get("judul") or f.stem)[:46], "f": f.name, "p": c.get("part", 1),
                          "t": c.get("tema") or "", "w": waktu})
    except Exception:
        traceback.print_exc()
    return hasil


def _file_hasil(nama):
    """Ambil file video dari folder hasil dengan aman (tanpa bisa keluar folder)."""
    nama = str(nama or "")
    if not nama or "/" in nama or "\\" in nama or ".." in nama:
        return None
    path = config.DATA_DIR / "hasil" / nama
    return path if path.exists() else None


def url_app():
    """Alamat aplikasi mini + data terbaru (jadwal, statistik) supaya layar app selalu update."""
    from urllib.parse import urlencode
    s = setelan()
    total, hari = statistik()
    try:
        import media
        suara = "cadangan" if (media._gemini_tts_mati or media.habis("suara")) else "gemini"
    except Exception:
        suara = "gemini"
    q = {"jadwal": ",".join(s["jadwal"]), "aktif": int(bool(s["jadwal_aktif"])),
         "auto": int(bool(s.get("auto_yt") if mode_lagu() else s["auto_post"])),
         "pr": proyek_aktif(), "yt": int(bool(youtube and youtube.sudah_login())),
         "el": int(bool(lagu_mod and lagu_mod.siap())),
         "seri": int(bool(s.get("mode_seri"))), "total": total, "hari": hari, "sibuk": int(kunci_buat.locked()),
         "tiktok": int(tiktok.sudah_login()),
         "berikut": jadwal_berikut(s), "suara": suara,
         "privasi": s.get("privasi", ""), "antri": len(antrian), "t": int(time.time())}
    try:
        k = media.status_kuota()
        q["ks"] = f"{int(k['suara']['siap'])}{k['suara']['jam']}"   # contoh 015.00 = habis, siap 15.00
        q["kl"] = f"{int(k['latar']['siap'])}{k['latar']['jam']}"
    except Exception:
        pass
    import base64
    if kreasi:   # karakter buatan, nama baru, dan tema sendiri untuk layar app
        x = {"ck": [{"n": k["nama"], "s": k["sifat"][:60], "w": k["rupa"].get("kulit", "#D9A066"),
                     "b": k["rupa"].get("baju", "#3F6FB5"), "r": k["rupa"].get("warna_rambut", "#222")}
                    for k in karakter.KARAKTER if k.get("buatan")],
             "ct": [{"k": kode, "n": t["nama"], "e": t["emoji"], "d": t["deskripsi"][:80], "b": t["dasar"]}
                    for kode, t in kreasi.daftar_tema().items()],
             "rn": kreasi._baca()["nama"]}
        q["x"] = base64.urlsafe_b64encode(json.dumps(x, ensure_ascii=False, separators=(",", ":"))
                                          .encode()).decode().rstrip("=")
    vid = video_terbaru()
    if vid:
        q["v"] = base64.urlsafe_b64encode(json.dumps(vid, ensure_ascii=False, separators=(",", ":"))
                                          .encode()).decode().rstrip("=")
    return getattr(config, "MINIAPP_URL", "") + "?" + urlencode(q)


def menu_bawah():
    m = json.loads(json.dumps(MENU_LAGU if mode_lagu() else MENU_KISAH if mode_kisah() else MENU_CERITA))
    if getattr(config, "MINIAPP_URL", ""):
        m["keyboard"].insert(0, [{"text": "📱 Buka App Dragon Studio", "web_app": {"url": url_app()}}])
    return m


def tangani_app(teks):
    """Perintah yang dikirim dari aplikasi mini (tombol Buat Video / Simpan jadwal)."""
    try:
        d = json.loads(teks)
    except Exception:
        kirim("⚠️ Data dari aplikasi tidak terbaca, coba lagi.")
        return
    if d.get("a") == "buat":
        tema = d.get("tema") if tema_valid(d.get("tema")) else None
        tokoh = None
        if lagu_mod and tema in lagu_mod.KATEGORI:
            daftar = lagu_mod.KATEGORI[tema][2]
            judul = str(d.get("judul") or "")
            if judul:
                tokoh = judul[:120]
            elif isinstance(d.get("idx"), int):
                tokoh = daftar[d["idx"] % len(daftar)]
        elif tema in ("legenda", "wonogiri", "fakta", "kisah") and story:
            daftar = story.IDE[tema]
            judul = str(d.get("judul") or "")
            cocok = [i for i in daftar if judul and i.lower().startswith(judul.lower()[:18])]
            if cocok:
                tokoh = cocok[0].split(" | ")[0]
            elif isinstance(d.get("idx"), int):
                tokoh = daftar[d["idx"] % len(daftar)].split(" | ")[0]
        elif d.get("tokoh"):
            tokoh = str(d["tokoh"])[:40]
        kirim(f"📱 Dari aplikasi: {nama_tema(tema)} · "
              f"<b>{html.escape(tokoh or 'giliran')}</b>")
        jalankan(tema, tokoh)
    elif d.get("a") == "proyek" and d.get("p") in PROYEK_NAMA:
        ganti_proyek(d["p"])
    elif d.get("a") == "minta_foto":
        minta_foto()
    elif d.get("a") == "nama" and kreasi:
        ok, pesan = kreasi.ganti_nama(str(d.get("lama") or ""), str(d.get("baru") or ""))
        kirim(("✅ " if ok else "⚠️ ") + html.escape(pesan), keyboard_bawah=True)
    elif d.get("a") == "tema_baru" and kreasi:
        kode, pesan = kreasi.tambah_tema(d.get("nama"), d.get("deskripsi"), d.get("dasar"),
                                         d.get("emoji") or _emoji_tema(str(d.get("nama") or "")))
        if kode:
            kirim(f"✅ {html.escape(pesan)}", [[{"text": "🎬 Buat video tema ini", "callback_data": f"t:{kode}"[:64]}]])
            kirim("📱 Tema baru sudah muncul di app.", keyboard_bawah=True)
            if d.get("langsung"):
                jalankan(kode, None)
        else:
            kirim(f"⚠️ {html.escape(pesan)}")
    elif d.get("a") == "hapus_tema" and kreasi:
        kirim("🗑️ Tema dihapus." if kreasi.hapus_tema(str(d.get("k"))) else "⚠️ Tema tidak ditemukan.", keyboard_bawah=True)
    elif d.get("a") == "hapus_karakter" and kreasi:
        kirim("🗑️ Karakter dihapus." if kreasi.hapus_karakter(str(d.get("n"))) else "⚠️ Karakter tidak ditemukan.",
              keyboard_bawah=True)
    elif d.get("a") in ("kirim", "upload", "upload_fb", "seri"):
        path = _file_hasil(d.get("f"))
        if not path:
            kirim("⚠️ Video itu sudah terhapus (bot menyimpan 10 video terakhir).")
            return
        try:
            cerita = json.loads((path.parent / (path.name + ".json")).read_text())
        except Exception:
            cerita = {"judul": path.stem, "tema": None}
        if d["a"] == "kirim":
            cap_file = path.parent / (path.name + ".caption")
            caption = cap_file.read_text() if cap_file.exists() else cerita.get("caption", "")
            kirim_video(path, f"🎬 {cerita.get('judul', '')}\n\n{caption}", tombol_video(path, cerita))
        elif d["a"] == "upload":
            (upload_yt_bg if cerita.get("jenis_video") == "lagu" else upload_bg)(path)
        elif d["a"] == "upload_fb":
            upload_fb_bg(path)
        else:
            seri = meta_seri(cerita, path)
            if int(seri.get("part") or 1) >= 3 or seri.get("tema") in ("legenda", "fakta"):
                kirim("ℹ️ Cerita ini sudah tamat (Part 3) atau legenda utuh. Buat cerita baru ya.")
                return
            kirim(f"📺 Oke, lanjut <b>{html.escape(seri['judul_seri'] or '')} - Part {int(seri['part']) + 1}</b>")
            jalankan(lanjutan=seri)
    elif d.get("a") == "jadwal":
        jam = []
        for j in d.get("jam") or []:
            try:
                jam.append(datetime.strptime(str(j), "%H:%M").strftime("%H:%M"))
            except ValueError:
                pass
        simpan(jadwal=sorted(set(jam))[:12] or setelan()["jadwal"], jadwal_aktif=bool(d.get("aktif")),
               mode_seri=bool(d.get("seri")))
        simpan(**({"auto_yt": bool(d.get("auto"))} if mode_lagu() else {"auto_post": bool(d.get("auto"))}))
        s = setelan()
        kirim("💾 <b>Pengaturan disimpan dari aplikasi</b>\n"
              f"⏰ Jadwal: <b>{', '.join(s['jadwal'])}</b> ({'aktif' if s['jadwal_aktif'] else 'mati'})\n"
              f"📤 Auto upload: <b>{'ON' if (s.get('auto_yt') if mode_lagu() else s['auto_post']) else 'OFF'}</b> · 📺 Seri: "
              f"<b>{'ON' if s.get('mode_seri') else 'OFF'}</b>", keyboard_bawah=True)


PERINTAH = [
    ("start", "🏠 Menu utama"),
    ("proyek", "🔁 Pilih proyek: Cerita Kartun / Lagu Anak / Kisah 3D"),
    ("buat", "🎬 Buat video baru (proyek aktif)"),
    ("horor", "👻 Video horor"),
    ("lucu", "😂 Video lucu"),
    ("hororlucu", "🤡 Video horor lucu"),
    ("legenda", "📜 Legenda Indonesia"),
    ("kisahkartun", "🎞️ Kisah Kartun: kisah kampung seru, haru & lucu"),
    ("fakta", "🌍 Fakta unik dunia"),
    ("kisah3d", "🎞️ Kisah 3D: kisah desa animasi 3D (2-3 menit)"),
    ("lagu", "🎵 Lagu dengan ide sendiri, contoh: /lagu naik sepeda"),
    ("belajar", "📚 Lagu belajar (angka, warna, huruf)"),
    ("kebiasaan", "🪥 Lagu kebiasaan baik"),
    ("hewan", "🐘 Lagu hewan"),
    ("nusantara", "🇮🇩 Lagu nusantara"),
    ("tidur", "🌙 Lagu tidur"),
    ("karakter", "🎭 Daftar karakter"),
    ("fototokoh", "📸 Buat karakter dari foto"),
    ("gantinama", "✏️ Ganti nama tokoh"),
    ("tema", "🎨 Buat tema sendiri"),
    ("kreasi", "🗂️ Kelola kreasi saya"),
    ("jadwal", "⏰ Atur jadwal otomatis"),
    ("tiktok", "📤 Akun & upload TikTok"),
    ("youtube", "▶️ Akun & upload YouTube"),
    ("facebook", "📘 Upload Facebook"),
    ("biaya", "💳 Sisa kredit ElevenLabs & biaya"),
    ("status", "📊 Status bot"),
    ("bantuan", "❓ Cara pakai"),
    ("log", "🧾 Lihat catatan error"),
]


def pasang_menu():
    api("setMyCommands", commands=[{"command": c, "description": d} for c, d in PERINTAH])
    api("setChatMenuButton", chat_id=int(config.ADMIN_CHAT_ID), menu_button={"type": "commands"})
    api("setMyDescription", description="Bot pembuat video otomatis dengan 2 proyek: cerita kartun horor & lucu "
                                        "(TikTok) dan animasi lagu anak (YouTube & Facebook).")
    api("setMyShortDescription", short_description="🎬 Kartun TikTok & 🎵 lagu anak YouTube, otomatis")


GARIS = "━━━━━━━━━━━━━━━━━━"


def jadwal_berikut(s):
    """Jam jadwal berikutnya (teks) atau '-'."""
    if not s["jadwal_aktif"] or not s["jadwal"]:
        return "mati"
    now = datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime("%H:%M")
    nanti = [j for j in sorted(s["jadwal"]) if j > now]
    return f"hari ini {nanti[0]}" if nanti else f"besok {sorted(s['jadwal'])[0]}"


def statistik():
    s = setelan()
    hari = datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime("%Y-%m-%d")
    st = s.get("statistik") or {}
    return st.get("total", 0), (st.get("hari", {}) or {}).get(hari, 0)


def catat_video_jadi():
    s = setelan()
    hari = datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime("%Y-%m-%d")
    st = s.get("statistik") or {}
    harian = {k: v for k, v in (st.get("hari") or {}).items() if k >= hari[:8] + "01"}  # simpan bulan ini saja
    harian[hari] = harian.get(hari, 0) + 1
    simpan(statistik={"total": st.get("total", 0) + 1, "hari": harian})


def menu_utama():
    (menu_utama_lagu if mode_lagu() else menu_utama_kisah if mode_kisah() else menu_utama_cerita)()


def menu_utama_kisah():
    s = setelan()
    total, hari_ini = statistik()
    status = "⏳ Sedang membuat video" if kunci_buat.locked() else "🟢 Siap"
    kirim("🐉 <b>DRAGON STUDIO</b> · Kisah 3D\n"
          f"{GARIS}\n"
          "Kisah desa yang seru & menyentuh, animasi gaya 3D, 2–3 menit (TikTok).\n"
          f"Status: <b>{status}</b>\n"
          f"Video dibuat: <b>{hari_ini}</b> hari ini · <b>{total}</b> total\n"
          f"Jadwal: <b>{jadwal_berikut(s)}</b>\n"
          f"TikTok: <b>{'🟢 terhubung' if tiktok.sudah_login() else '⚪ belum login'}</b> · "
          f"auto {'ON' if s['auto_post'] else 'OFF'}\n"
          f"{GARIS}\n"
          "Pilih menu di bawah 👇", keyboard_bawah=True)
    kirim("⚡ <b>Aksi cepat</b>", [
        [{"text": "🎬 Buat kisah sekarang (acak)", "callback_data": "k:kisah:acak"}],
        [{"text": "🎞️ Pilih ide kisah", "callback_data": "t:kisah"}],
        [{"text": "⏰ Jadwal", "callback_data": "j:buka"}, {"text": "📊 Status", "callback_data": "st:buka"}],
        [{"text": "🔁 Ganti proyek", "callback_data": "pr:pilih"}]])


def ganti_proyek(p):
    simpan(proyek=p)
    untuk = {"lagu": "<b>lagu anak</b> (YouTube & Facebook)", "kisah": "<b>Kisah 3D</b> (TikTok & Facebook)"}.get(
        p, "<b>cerita kartun</b> (TikTok & Facebook)")
    kirim(f"🔁 Proyek aktif: <b>{PROYEK_NAMA[p]}</b>\nMenu, jadwal acak, dan auto upload sekarang untuk {untuk}.",
          keyboard_bawah=True)
    menu_utama()


def menu_utama_lagu():
    s = setelan()
    total, hari_ini = statistik()
    status = "⏳ Sedang membuat video" if kunci_buat.locked() else "🟢 Siap"
    yt = bool(youtube and youtube.sudah_login())
    kirim("🐉 <b>DRAGON STUDIO</b> · Animasi Lagu Anak\n"
          f"{GARIS}\n"
          f"Status: <b>{status}</b>\n"
          f"Video dibuat: <b>{hari_ini}</b> hari ini · <b>{total}</b> total\n"
          f"Jadwal: <b>{jadwal_berikut(s)}</b>\n"
          f"YouTube: <b>{'🟢 terhubung' if yt else '⚪ belum login'}</b> · auto {'ON' if s.get('auto_yt') else 'OFF'}\n"
          f"Facebook: <b>{'🟢 siap' if facebook.siap() else '⚪ belum diatur'}</b> · auto {'ON' if s.get('auto_fb') else 'OFF'}\n"
          f"{GARIS}\n"
          "Pilih menu di bawah 👇", keyboard_bawah=True)
    kirim("⚡ <b>Aksi cepat</b>", [
        [{"text": "🎲 Buat lagu acak sekarang", "callback_data": "k:anak:acak"}],
        [{"text": "📚 Belajar", "callback_data": "t:belajar"}, {"text": "🪥 Kebiasaan", "callback_data": "t:kebiasaan"},
         {"text": "🐘 Hewan", "callback_data": "t:hewan"}],
        [{"text": "🇮🇩 Nusantara", "callback_data": "t:nusantara"}, {"text": "🌙 Lagu Tidur", "callback_data": "t:tidur"}],
        [{"text": "⏰ Jadwal", "callback_data": "j:buka"}, {"text": "📊 Status", "callback_data": "st:buka"}],
        [{"text": "🔁 Ganti ke proyek Cerita Kartun", "callback_data": "pr:cerita"}]])


def menu_utama_cerita():
    s = setelan()
    total, hari_ini = statistik()
    status = "⏳ Sedang membuat video" if kunci_buat.locked() else "🟢 Siap"
    kirim("🐉 <b>DRAGON STUDIO</b> · Video Kartun AI\n"
          f"{GARIS}\n"
          f"Status: <b>{status}</b>\n"
          f"Video dibuat: <b>{hari_ini}</b> hari ini · <b>{total}</b> total\n"
          f"Jadwal: <b>{jadwal_berikut(s)}</b>\n"
          f"Mode seri: <b>{'ON' if s.get('mode_seri') else 'OFF'}</b>\n"
          f"TikTok: <b>{'🟢 terhubung' if tiktok.sudah_login() else '⚪ belum login'}</b> · "
          f"auto {'ON' if s['auto_post'] else 'OFF'}\n"
          f"{GARIS}\n"
          "Pilih menu di bawah 👇", keyboard_bawah=True)
    kirim("⚡ <b>Aksi cepat</b>", [
        [{"text": "🎬 Buat video sekarang", "callback_data": "menu:buat"}],
        [{"text": "👻 Horor", "callback_data": "t:horor"}, {"text": "😂 Lucu", "callback_data": "t:lucu"},
         {"text": "🤡 Horor Lucu", "callback_data": "t:horor-lucu"}],
        [{"text": "🌍 Fakta Unik", "callback_data": "t:fakta"}],
        [{"text": "⏰ Jadwal", "callback_data": "j:buka"}, {"text": "📊 Status", "callback_data": "st:buka"}],
        [{"text": "🔁 Ganti ke proyek Lagu Anak", "callback_data": "pr:lagu"}]])


def tombol_proyek():
    baris = [[{"text": PROYEK_NAMA["cerita"] + " (TikTok)", "callback_data": "pr:cerita"}]]
    if lagu_mod:
        baris.append([{"text": PROYEK_NAMA["lagu"] + " (YouTube)", "callback_data": "pr:lagu"}])
    baris.append([{"text": PROYEK_NAMA["kisah"] + " (TikTok)", "callback_data": "pr:kisah"}])
    return baris


def tombol_tema(lagu=None):
    if lagu is None:
        lagu = mode_lagu()
    if lagu and lagu_mod:
        baris, isi = [], []
        for k, n in TEMA_NAMA.items():
            isi.append({"text": n, "callback_data": f"t:{k}"})
            if len(isi) == 2:
                baris.append(isi)
                isi = []
        if isi:
            baris.append(isi)
        return baris + [[{"text": "🎲 Lagu acak", "callback_data": "k:anak:acak"}],
                        [{"text": "✍️ Ide lagu sendiri", "callback_data": "lagu:ide"}]]
    baris = [[{"text": n, "callback_data": f"t:{k}"}] for k, n in TEMA_CERITA.items()]
    if kreasi:
        for kode, t in kreasi.daftar_tema().items():
            baris.append([{"text": f"{t['emoji']} {t['nama']} ✨", "callback_data": f"t:{kode}"[:64]}])
    return baris + [[{"text": "🎲 Tema acak", "callback_data": "t:acak"}],
                    [{"text": "🎨 Buat tema sendiri", "callback_data": "kr:tema"}]]


def tombol_legenda(tema="legenda"):
    baris = []
    ikon = {"legenda": "📜", "fakta": "🌍", "kisah": "🎞️"}.get(tema, "🏚️")
    isi = []
    for i, ide in enumerate(story.IDE[tema] if story else []):
        nama = ide.split(" | ")[0].split(" - ")[0].split(" (")[0]
        if tema == "fakta":   # banyak fakta: 2 tombol per baris
            isi.append({"text": f"{ikon} {nama}"[:34], "callback_data": f"k:{tema}:{i}"})
            if len(isi) == 2:
                baris.append(isi)
                isi = []
            continue
        baris.append([{"text": f"{ikon} {nama}"[:60], "callback_data": f"k:{tema}:{i}"}])
    if isi:
        baris.append(isi)
    baris.append([{"text": "🎲 Acak", "callback_data": f"k:{tema}:acak"}])
    baris.append([{"text": "⬅️ Kembali", "callback_data": "menu:buat"}])
    return baris


def tombol_ide_lagu(tema):
    baris = []
    for i, ide in enumerate(lagu_mod.KATEGORI[tema][2]):
        baris.append([{"text": f"🎵 {ide}"[:60], "callback_data": f"k:{tema}:{i}"}])
    baris.append([{"text": "🎲 Acak (kategori ini)", "callback_data": f"k:{tema}:acak"}])
    baris.append([{"text": "⬅️ Kembali", "callback_data": "menu:buat"}])
    return baris


def tombol_karakter(tema):
    if lagu_mod and tema in lagu_mod.KATEGORI:
        return tombol_ide_lagu(tema)
    if tema in ("legenda", "wonogiri", "fakta", "kisah"):
        return tombol_legenda(tema)
    baris, isi = [], []
    for k in karakter.KARAKTER:
        if k in getattr(karakter, "ANAK", []):
            continue
        if tema == "kisah-kartun" and karakter.adalah_setan(k):    # Kisah Kartun realistis: tanpa hantu
            continue
        isi.append({"text": k["nama"], "callback_data": f"k:{tema}:{k['nama']}"[:64]})
        if len(isi) == 2:
            baris.append(isi)
            isi = []
    if isi:
        baris.append(isi)
    baris.append([{"text": "🎲 Karakter acak (giliran)", "callback_data": f"k:{tema}:acak"}])
    baris.append([{"text": "⬅️ Kembali", "callback_data": "menu:buat"}])
    return baris


def menu_karakter():
    if mode_lagu():
        teks = "🎭 <b>Tokoh Penyanyi</b>\n\n" + "\n".join(
            f"• <b>{html.escape(k['nama'])}</b> — {html.escape(k['sifat'])}" for k in karakter.ANAK)
        teks += ("\n\nAI memilih 2–4 tokoh yang paling cocok untuk tiap lagu. Tiap tokoh punya warna suara "
                 "nyanyi sendiri (anak perempuan, anak laki-laki, balita, kakak pemandu).")
        kirim(teks)
        return
    buatan = [k for k in karakter.KARAKTER if k.get("buatan")]
    teks = f"🎭 <b>{len(karakter.KARAKTER)} Karakter</b>\n\n" + "\n".join(
        f"• <b>{html.escape(k['nama'])}</b>{' ✨' if k.get('buatan') else ''} — {html.escape(k['sifat'])}"
        for k in karakter.KARAKTER)
    teks += "\n\nPilih karakter untuk jadi <b>tokoh utama</b> video berikutnya, atau buat karakter sendiri:"
    kirim(teks[:4000], tombol_karakter("acak")[:-1] + tombol_kreasi())


def tombol_kreasi():
    return [[{"text": "📸 Buat karakter dari foto", "callback_data": "kr:foto"}],
            [{"text": "✏️ Ganti nama tokoh", "callback_data": "kr:nama"},
             {"text": "🎨 Tema sendiri", "callback_data": "kr:tema"}],
            [{"text": "🗂️ Kelola kreasi saya", "callback_data": "kr:kelola"}]]


MENUNGGU = {}   # langkah percakapan yang sedang ditunggu (foto / nama baru / tema)


def minta_foto():
    MENUNGGU.clear()
    MENUNGGU["aksi"] = "foto"
    kirim("📸 <b>Buat karakter dari foto</b>\n\n"
          "Kirim <b>1 foto wajah</b> yang jelas (menghadap depan, terang). "
          "Kalau mau, tulis nama tokohnya di keterangan foto.\n\n"
          "AI akan meniru warna kulit, rambut, bentuk wajah, kacamata, kumis, dll. "
          "Foto hanya dipakai untuk dianalisis dan tidak disimpan.\n"
          "<i>Pakai foto sendiri atau orang yang sudah setuju ya.</i>",
          [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])


def kartu_tokoh(k):
    """Gambar perkenalan tokoh (untuk dikirim setelah karakter dibuat)."""
    import io
    from PIL import Image, ImageDraw
    import boneka
    img, _, _ = boneka.tokoh(k["nama"], "senang", 1, False, 620)
    img = img.crop(img.getbbox())
    kanvas = Image.new("RGB", (720, 900), (16, 14, 36))
    d = ImageDraw.Draw(kanvas)
    for y in range(900):  # latar gradasi ungu
        t = y / 900
        d.line([(0, y), (720, y)], fill=(int(40 - 22 * t), int(26 - 12 * t), int(90 - 50 * t)))
    d.ellipse([110, 140, 610, 640], fill=(255, 201, 60))
    img.thumbnail((560, 700))
    kanvas.paste(img, ((720 - img.width) // 2, 860 - img.height), img)
    b = io.BytesIO()
    kanvas.save(b, "JPEG", quality=90)
    return b.getvalue()


def proses_foto(file_id, caption):
    if not kreasi:
        kirim("⚠️ Fitur kreasi belum aktif. Upload file kreasi.py terbaru ke GitHub.")
        return
    try:
        info = api("getFile", file_id=file_id).get("result") or {}
        url = f"https://api.telegram.org/file/bot{config.TELEGRAM_TOKEN}/{info.get('file_path')}"
        foto = requests.get(url, timeout=60).content
        if len(foto) < 1000:
            raise ValueError("foto tidak terbaca")
        mime = "image/png" if info.get("file_path", "").lower().endswith(".png") else "image/jpeg"
        k = kreasi.buat_dari_foto(foto, mime, caption, lapor=lambda t: kirim(html.escape(t)))
        nama = k["nama"]
        tombol = [[{"text": f"🎬 Buat video dengan {nama}"[:40], "callback_data": f"k:acak:{nama}"[:64]}],
                  [{"text": "✏️ Ganti nama", "callback_data": f"kn:{nama}"[:64]},
                   {"text": "🔄 Foto lain", "callback_data": "kr:foto"}],
                  [{"text": "🗑️ Hapus karakter ini", "callback_data": f"kh:{nama}"[:64]}]]
        files = {"photo": ("tokoh.jpg", kartu_tokoh(k), "image/jpeg")}
        requests.post(f"{TG}/sendPhoto", timeout=120, files=files,
                      data={"chat_id": config.ADMIN_CHAT_ID, "parse_mode": "HTML",
                            "caption": f"✨ <b>Karakter baru: {html.escape(nama)}</b>\n{html.escape(k['sifat'])}\n\n"
                                       f"Sekarang {html.escape(nama)} bisa jadi tokoh utama di semua tema.",
                            "reply_markup": json.dumps({"inline_keyboard": tombol})})
        kirim("📱 Karakter baru juga sudah muncul di app.", keyboard_bawah=True)
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Karakter gagal dibuat: {html.escape(jelaskan_error(e))}\n<code>{html.escape(str(e)[:200])}</code>",
              [[{"text": "🔄 Coba foto lain", "callback_data": "kr:foto"}]])


def _emoji_tema(nama):
    n = nama.lower()
    for kata, e in (("ojol", "🛵"), ("sekolah", "🏫"), ("kos", "🏠"), ("hutan", "🌲"), ("laut", "🌊"),
                    ("pantai", "🏖️"), ("rumah sakit", "🏥"), ("kantor", "🏢"), ("pasar", "🛒"), ("kuburan", "🪦"),
                    ("makam", "🪦"), ("cinta", "💘"), ("masak", "🍳"), ("kucing", "🐱"), ("desa", "🌾"),
                    ("kereta", "🚆"), ("lucu", "😆"), ("hantu", "👻"), ("misteri", "🕵️")):
        if kata in n:
            return e
    return "✨"


def tombol_ganti_nama():
    baris, isi = [], []
    for k in karakter.KARAKTER:
        isi.append({"text": k["nama"], "callback_data": f"kn:{k['nama']}"[:64]})
        if len(isi) == 3:
            baris.append(isi)
            isi = []
    if isi:
        baris.append(isi)
    return baris + [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]]


def menu_kelola():
    buatan = [k for k in karakter.KARAKTER if k.get("buatan")]
    tema = kreasi.daftar_tema() if kreasi else {}
    teks = "🗂️ <b>Kreasi saya</b>\n\n<b>Karakter buatan</b>\n" + (
        "\n".join(f"• {html.escape(k['nama'])} — {html.escape(k['sifat'][:60])}" for k in buatan) or "• belum ada") + \
        "\n\n<b>Tema sendiri</b>\n" + ("\n".join(
            f"• {t['emoji']} {html.escape(t['nama'])} ({kreasi.DASAR_TEMA.get(t['dasar'], t['dasar'])}) — "
            f"{html.escape(t['deskripsi'][:70])}" for t in tema.values()) or "• belum ada")
    tombol = [[{"text": f"🗑️ {k['nama']}", "callback_data": f"kh:{k['nama']}"[:64]}] for k in buatan]
    for kode, t in tema.items():
        tombol.append([{"text": f"▶️ {t['emoji']} {t['nama']}"[:40], "callback_data": f"t:{kode}"[:64]},
                       {"text": "🗑️ Hapus", "callback_data": f"th:{kode}"[:64]}])
    tombol.append([{"text": "📸 Karakter dari foto", "callback_data": "kr:foto"},
                   {"text": "🎨 Tema baru", "callback_data": "kr:tema"}])
    kirim(teks[:4000], tombol)


def tangani_menunggu(t):
    """Jawaban teks untuk langkah percakapan (nama baru, nama/cerita tema). True kalau sudah ditangani."""
    aksi = MENUNGGU.get("aksi")
    if not aksi or t.startswith("/"):
        return False
    if aksi == "foto":
        kirim("📸 Kirim <b>foto</b>-nya ya (bukan teks). Atau tekan Batal.",
              [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
        return True
    if aksi == "nama":
        ok, pesan = kreasi.ganti_nama(MENUNGGU.get("tokoh"), t)
        if ok:
            MENUNGGU.clear()
            kirim(f"✅ {html.escape(pesan)}\nNama baru langsung dipakai di cerita berikutnya.", keyboard_bawah=True)
        else:
            kirim(f"⚠️ {html.escape(pesan)}\nKirim nama lain, atau tekan Batal.",
                  [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
        return True
    if aksi == "tema_nama":
        if len(t.strip()) < 2:
            kirim("⚠️ Nama tema minimal 2 huruf. Coba lagi.")
            return True
        MENUNGGU.update(aksi="tema_isi", nama=t.strip()[:24])
        kirim(f"📝 Tema <b>{html.escape(MENUNGGU['nama'])}</b>\n\nSekarang ceritakan temanya dalam 1–3 kalimat.\n"
              "Contoh: <i>kisah driver ojol yang dapat orderan tengah malam dari alamat kuburan, "
              "penumpangnya selalu minta lewat jalan sepi</i>",
              [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
        return True
    if aksi == "tema_isi":
        if len(t.strip()) < 10:
            kirim("⚠️ Ceritakan sedikit lebih panjang (minimal 10 huruf).")
            return True
        MENUNGGU.update(aksi="tema_dasar", deskripsi=t.strip()[:300])
        kirim("🎚️ Pilih <b>nuansa</b> tema ini (menentukan musik, warna, dan gaya cerita):",
              [[{"text": n, "callback_data": f"tb:{k}"}] for k, n in kreasi.DASAR_TEMA.items()] +
              [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
        return True
    return False


def menu_jadwal(pesan_id=None):
    s = setelan()
    tema_j = s.get("jadwal_tema") or {}
    khusus = s.get("jadwal_khusus") or {}
    lagu_on = mode_lagu()
    auto = s.get("auto_yt") if lagu_on else s["auto_post"]
    teks = ("⏰ <b>Jadwal Otomatis</b> (WIB)\n\n"
            f"Jam: <b>{', '.join(f'{j} ({nama_tema(tema_j[j], tema_j[j])})' if j in tema_j else j for j in s['jadwal']) or '-'}</b>\n"
            + (f"Khusus: <b>{', '.join(f'{k} ({nama_tema(v, v)})' for k, v in khusus.items())}</b>\n" if khusus else "")
            + f"Status: <b>{'✅ Aktif' if s['jadwal_aktif'] else '⛔ Mati'}</b>\n"
            f"Auto upload {'YouTube' if lagu_on else 'TikTok'}: <b>{'✅ ON' if auto else '⛔ OFF'}</b>\n"
            + ("" if lagu_on else f"Mode seri: <b>{'✅ ON' if s.get('mode_seri') else '⛔ OFF'}</b> "
               "(jadwal melanjutkan cerita jadi Part 1, 2, 3)\n")
            + "\nUbah jam: kirim <code>/jadwal 06:00,16:00</code>")
    tombol = [
        [{"text": "⛔ Matikan jadwal" if s["jadwal_aktif"] else "✅ Aktifkan jadwal",
          "callback_data": "j:toggle"}],
        [{"text": "📤 Auto upload: OFF" if auto else "📤 Auto upload: ON", "callback_data": "j:auto"}],
        [{"text": "⭐ Pakai jadwal rekomendasi (+kategori)", "callback_data": "j:rek"}],
    ]
    if lagu_on:
        tombol += [[{"text": "🕗 1x sehari (16)", "callback_data": "j:set:15:30"},
                    {"text": "🕗 2x sehari (6, 16)", "callback_data": "j:set:05:30,15:30"}],
                   [{"text": "🕗 3x sehari (6, 16, 18.30)", "callback_data": "j:set:05:30,15:30,18:00"}]]
    else:
        tombol += [[{"text": "🕗 2x sehari (12, 19)", "callback_data": "j:set:12:00,19:00"},
                    {"text": "🕗 3x sehari", "callback_data": "j:set:08:00,12:00,19:00"}],
                   [{"text": "🕗 5x sehari", "callback_data": "j:set:07:00,10:00,13:00,17:00,20:00"}],
                   [{"text": "📺 Mode seri: ON (Part 1-3)" if s.get("mode_seri") else "📺 Mode seri: OFF",
                     "callback_data": "j:seri"}]]
    (edit(pesan_id, teks, tombol) if pesan_id else kirim(teks, tombol))


def menu_tiktok(pesan_id=None):
    s = setelan()
    siap = bool(config.TIKTOK_CLIENT_KEY and config.TIKTOK_CLIENT_SECRET and config.TIKTOK_REDIRECT_URI)
    akun = "belum login"
    if tiktok.sudah_login():
        try:
            info = tiktok.info_akun()
            akun = f"@{info.get('creator_username', '?')} ({info.get('creator_nickname', '')})"
        except Exception as e:
            akun = f"⚠️ {html.escape(str(e)[:120])}"
    teks = ("📤 <b>TikTok</b>\n\n"
            f"Akun: <b>{akun}</b>\n"
            f"Privasi posting: <b>{PRIVASI_NAMA.get(s['privasi'], s['privasi'])}</b>\n"
            f"Auto upload setelah video jadi: <b>{'✅ ON' if s['auto_post'] else '⛔ OFF'}</b>\n")
    if not siap:
        teks += ("\n⚠️ Kunci TikTok belum diisi di Railway → Variables:\n"
                 "<code>TIKTOK_CLIENT_KEY</code>, <code>TIKTOK_CLIENT_SECRET</code>, "
                 "<code>TIKTOK_REDIRECT_URI</code>")
    teks += ("\n\nℹ️ Sebelum app lolos audit TikTok, video hanya bisa <b>privat</b> "
             "dan akun TikTok harus diset privat.")
    tombol = [
        [{"text": "🔑 Login / ganti akun TikTok", "callback_data": "tt:login"}],
        [{"text": "📤 Upload video terakhir", "callback_data": "tt:up"}],
        [{"text": "🔒 Privat" if s["privasi"] != "SELF_ONLY" else "🌍 Publik (setelah audit)",
          "callback_data": "tt:privasi"},
         {"text": "📤 Auto: OFF" if s["auto_post"] else "📤 Auto: ON", "callback_data": "j:auto_tt"}],
    ]
    (edit(pesan_id, teks, tombol) if pesan_id else kirim(teks, tombol))


def teks_status_kuota():
    """Kapan suara Gemini & latar Cloudflare siap, supaya tahu kapan waktu terbaik bikin video."""
    import media
    k = media.status_kuota()
    def baris(ikon, nama, x, jam_reset):
        if x["siap"]:
            return f"{ikon} {nama}: 🟢 <b>siap</b> · dipakai hari ini {x['dipakai']}× (reset {jam_reset} WIB)"
        j, m = divmod(x["menit"], 60)
        return f"{ikon} {nama}: 🔴 <b>habis</b> · siap lagi <b>{x['jam']} WIB</b> ({j} jam {m} mnt lagi)"
    su, la = k["suara"], k["latar"]
    if config.MESIN_SUARA != "gemini":
        su = dict(su, siap=True)
        t = (f"🎙️ Suara cerita: <b>{MESIN_NAMA.get(config.MESIN_SUARA, config.MESIN_SUARA)}</b> · Gemini OFF"
             + "\n" + ("🖼️ Latar Cloudflare: 💳 <b>berbayar</b> · dipakai hari ini " + str(la["dipakai"]) + "×"
                       if getattr(config, "CF_BERBAYAR", False) else baris("🖼️", "Latar Cloudflare", la, la["jam"])))
        if getattr(config, "CF_BERBAYAR", False) or la["siap"]:
            return t + "\n✅ <b>Sekarang waktu yang bagus untuk bikin video.</b>"
        return t + f"\n⏳ Latar terbaik mulai <b>{la['jam']} WIB</b>."
    t = (("🎙️ Suara Gemini: 💳 <b>berbayar</b> · dipakai hari ini " + str(su["dipakai"]) + "×"
          if getattr(config, "GEMINI_BERBAYAR", False) else baris("🎙️", "Suara Gemini", su, su["jam"]))
         + "\n" + ("🖼️ Latar Cloudflare: 💳 <b>berbayar</b> · dipakai hari ini " + str(la["dipakai"]) + "×"
                   if getattr(config, "CF_BERBAYAR", False) else baris("🖼️", "Latar Cloudflare", la, la["jam"])))
    try:
        import stok_suara
        n, per = stok_suara.jumlah(), stok_suara.ringkasan()
        t += (f"\n📦 Stok suara: <b>{n}</b> naskah siap pakai"
              + (" (" + ", ".join(f"{k_} {v}" for k_, v in per.items()) + ")" if per else "")
              + (" → video tetap pakai suara Gemini walau kuota habis" if n else ""))
    except Exception:
        pass
    if getattr(config, "GEMINI_BERBAYAR", False):
        su = dict(su, siap=True)
    if getattr(config, "CF_BERBAYAR", False):
        la = dict(la, siap=True)
    if su["siap"] and la["siap"]:
        t += "\n✅ <b>Sekarang waktu yang bagus untuk bikin video.</b>"
    else:
        tunggu = max(su["menit"] if not su["siap"] else 0, la["menit"] if not la["siap"] else 0)
        jam = (su if not su["siap"] and su["menit"] >= (la["menit"] if not la["siap"] else 0) else la)["jam"]
        t += f"\n⏳ Video terbaik dibuat mulai <b>{jam} WIB</b> (saat suara & latar sama-sama siap)."
    return t


def isi_stok_otomatis(paksa=False):
    """Rekam stok suara sampai target, selagi kuota suara Gemini ada (jalan di belakang)."""
    if mode_lagu():
        return   # proyek lagu anak tidak memakai stok suara cerita
    import media
    import stok_suara
    import pipeline as _pl
    s = setelan()
    if getattr(config, "GEMINI_BERBAYAR", False) and not paksa:
        return            # berbayar: kuota tidak terbatas harian, stok otomatis tidak perlu
    if config.MESIN_SUARA != "gemini":
        return            # suara Gemini sedang OFF -> jangan rekam stok Gemini
    if not (s.get("auto_stok") or paksa) or media.habis("suara") or _pl._kunci_stok.locked():
        return
    kurang = int(s.get("target_stok") or config.STOK_SUARA) - stok_suara.jumlah()
    if kurang <= 0 and not stok_suara.belum_lengkap():
        return

    def kerja():
        while kunci_buat.locked():          # jangan rebutan dengan video yang sedang dibuat
            time.sleep(30)
        sebelum = stok_suara.jumlah()
        _pl.isi_stok(max(0, kurang), None, lambda *_: None)
        baru = stok_suara.jumlah() - sebelum
        if baru > 0:
            kirim(f"🎙️ Stok suara bertambah <b>{baru}</b> naskah (total {stok_suara.jumlah()}).\n"
                  "Video berikutnya tetap pakai suara Gemini walau kuota sedang habis.")
    threading.Thread(target=kerja, daemon=True).start()


def pantau_kuota():
    """Kirim notifikasi Telegram saat kuota suara/latar sudah siap lagi + isi stok suara otomatis."""
    import media
    lalu = {j: media.habis(j) for j in ("suara", "latar")}
    menit = 0
    while True:
        time.sleep(60)
        menit += 1
        try:
            import biaya
            for p_ in biaya.peringatan():   # saldo menipis / habis / tagihan Cloudflare
                kirim(p_, [[{"text": "💳 Lihat biaya", "callback_data": "biaya"}]])
        except Exception as e:
            print("Peringatan biaya:", e, flush=True)
        try:
            if menit % 30 == 5:           # tiap 30 menit: rekam stok suara kalau kuota masih ada
                isi_stok_otomatis()
        except Exception as e:
            print("isi_stok_otomatis:", e, flush=True)
        try:
            for j, nama in (("suara", "🎙️ Suara Gemini"), ("latar", "🖼️ Latar Cloudflare")):
                kini = media.habis(j)
                if lalu[j] and not kini:
                    kirim(f"✅ {nama} sudah <b>siap lagi</b>!\n\n" + teks_status_kuota())
                lalu[j] = kini
        except Exception as e:
            print("pantau_kuota:", e, flush=True)


def menu_status():
    s = setelan()
    total, hari_ini = statistik()
    sibuk = (f"⏳ membuat video (mulai {s.get('sedang_proses') or '?'})" if kunci_buat.locked() else "🟢 siap")
    if mode_lagu():
        try:
            import biaya
            musik = biaya.laporan_musik()
        except Exception as e:
            musik = f"🎤 ElevenLabs: {html.escape(str(e)[:100])}"
        yt = bool(youtube and youtube.sudah_login())
        kirim("📊 <b>STATUS BOT</b>\n"
              f"{GARIS}\n"
              f"🤖 Bot: <b>{sibuk}</b>\n"
              f"📥 Antrian: <b>{len(antrian)}</b>\n"
              f"🎞️ Video: <b>{hari_ini}</b> hari ini · <b>{total}</b> total\n"
              f"{musik}\n"
              f"{GARIS}\n"
              f"⏰ Jadwal: {', '.join(s['jadwal']) or '-'} ({'aktif' if s['jadwal_aktif'] else 'mati'})\n"
              f"⏭️ Berikutnya: {jadwal_berikut(s)}\n"
              f"{GARIS}\n"
              f"▶️ YouTube: {'🟢 terhubung' if yt else '⚪ belum login'} · auto {'ON' if s.get('auto_yt') else 'OFF'} · "
              f"{s.get('privasi_yt', 'private')}\n"
              f"📘 Facebook: {'🟢 siap' if facebook.siap() else '⚪ belum diatur'} · auto {'ON' if s.get('auto_fb') else 'OFF'}",
              [[{"text": "🔄 Refresh", "callback_data": "st:buka"}, {"text": "🧾 Log", "callback_data": "lihat_log"}]])
        return
    teks_kuota = teks_status_kuota()
    seri = s.get("seri_terakhir") or {}
    kirim("📊 <b>STATUS BOT</b>\n"
          f"{GARIS}\n"
          f"🤖 Bot: <b>{sibuk}</b>\n"
          f"📥 Antrian: <b>{len(antrian)}</b>\n"
          f"🎞️ Video: <b>{hari_ini}</b> hari ini · <b>{total}</b> total\n"
          f"{teks_kuota}\n"
          f"{GARIS}\n"
          f"⏰ Jadwal: {', '.join(s['jadwal']) or '-'} ({'aktif' if s['jadwal_aktif'] else 'mati'})\n"
          f"⏭️ Berikutnya: {jadwal_berikut(s)}\n"
          f"📺 Mode seri: {'ON' if s.get('mode_seri') else 'OFF'}"
          + (f" · terakhir: {html.escape(str(seri.get('judul_seri'))[:40])} Part {seri.get('part')}" if seri else "") + "\n"
          f"⏱️ Durasi min: {config.MIN_DETIK} detik\n"
          f"{GARIS}\n"
          f"📤 TikTok: {'🟢 terhubung' if tiktok.sudah_login() else '⚪ belum login'} · "
          f"auto {'ON' if s['auto_post'] else 'OFF'} · {s['privasi']}",
          [[{"text": "🔄 Refresh", "callback_data": "st:buka"}, {"text": "🧾 Log", "callback_data": "lihat_log"}]])


BANTUAN_CERITA = ("❓ <b>PANDUAN DRAGON STUDIO</b>\n" + GARIS + "\n\n"
           "1️⃣ Tekan <b>🎬 Buat Video</b> → pilih tema → pilih karakter.\n"
           "2️⃣ Tunggu 3–10 menit, video dikirim ke sini.\n"
           "3️⃣ Tekan <b>📤 Upload ke TikTok</b> di bawah video, atau nyalakan auto upload.\n\n"
           "⏰ <b>Jadwal</b>: bot bikin & upload video sendiri di jam yang kamu atur.\n"
           "📤 <b>TikTok</b>: login sekali, lalu bot bisa upload otomatis.\n\n"
           "Perintah cepat:\n<code>/buat horor Sari</code> — tema + tokoh utama\n"
           "<code>/jadwal 08:00,19:00</code> — ubah jam jadwal\n"
           "<code>/status</code> — cek kondisi bot · <code>/log</code> — catatan error\n"
           "<code>/facebook</code> — atur & upload ke Facebook Reels\n"
           "<code>/kuota</code> — kapan suara & latar siap (waktu terbaik bikin video)\n"
           "<code>/isibank 30</code> — buat 30 latar AI cadangan (pakai saat kuota AI gambar masih ada)\n"
           "<code>/stoksuara 5</code> — rekam 5 naskah + suara Gemini untuk stok · <code>/stok</code> — lihat stok\n"
           "<code>/mesinsuara</code> — pilih suara cerita: ElevenLabs / Gemini / biasa\n"
           "<code>/suaratokoh</code> — lihat / ganti suara ElevenLabs tiap tokoh\n"
           "<code>/klonsuara</code> — samakan suara tiap tokoh dengan suara Gemini-nya\n"
           "<code>/suaracadangan</code> — boleh/tidak pakai suara biasa saat kuota Gemini habis\n"
           "<code>/biaya</code> — saldo & perkiraan kapan habis · <code>/carabayar</code> — cara isi saldo\n\n"
           "📺 <b>Seri</b>: tekan <b>Lanjut Part 2</b> di bawah video untuk cerita bersambung.\n\n"
           "✨ <b>Kreasi</b>\n"
           "📸 Kirim foto wajah ke bot → otomatis jadi karakter kartun\n"
           "<code>/gantinama Raka ke Joko</code> — ganti nama tokoh\n"
           "<code>/tema</code> — buat tema cerita sendiri · <code>/kreasi</code> — kelola")

BANTUAN_LAGU = ("❓ <b>PANDUAN DRAGON STUDIO · LAGU ANAK</b>\n" + GARIS + "\n\n"
           "1️⃣ Tekan <b>🎬 Buat Lagu Anak</b> → pilih kategori → pilih ide (atau 🎲 acak).\n"
           "2️⃣ AI menulis lagu baru, ElevenLabs menyanyikannya, lalu tokoh kartun bernyanyi & menari.\n"
           "3️⃣ Tunggu ±10–25 menit. Video 3–4 menit (1920×1080) + thumbnail + judul + deskripsi + lirik dikirim ke sini.\n"
           "4️⃣ Tekan <b>▶️ Upload ke YouTube</b> / <b>📘 Upload ke Facebook</b>, atau nyalakan auto upload.\n\n"
           "Perintah cepat:\n<code>/lagu naik sepeda</code> — lagu dengan ide sendiri\n"
           "<code>/belajar</code> <code>/kebiasaan</code> <code>/hewan</code> <code>/nusantara</code> <code>/tidur</code> — pilih kategori\n"
           "<code>/jadwal 06:00,16:00</code> — ubah jam jadwal · <code>/jadwalrek</code> — jadwal rekomendasi\n"
           "<code>/youtube</code> — login & upload YouTube · <code>/facebook</code> — upload Facebook\n"
           "<code>/biaya</code> — sisa kredit ElevenLabs & biaya · <code>/status</code> · <code>/log</code>\n\n"
           "🔑 <b>Railway › Variables yang dibutuhkan</b>\n"
           "<code>ELEVENLABS_API_KEY</code> — nyanyian (paket Starter ke atas, boleh komersial)\n"
           "<code>GEMINI_API_KEY</code> — penulis lirik · <code>CF_ACCOUNT_ID</code>/<code>CF_API_TOKEN</code> — latar\n"
           "<code>YT_CLIENT_ID</code>/<code>YT_CLIENT_SECRET</code> — upload YouTube\n"
           "<code>NAMA_CHANNEL_ANAK</code> — nama channel di video & thumbnail")


# ================================================================ PROSES
def meta_seri(cerita, path):
    return {"judul_seri": cerita.get("judul_seri") or cerita.get("judul"), "ringkasan": cerita.get("ringkasan", ""),
            "part": cerita.get("part", 1), "tema": cerita.get("tema_custom") or cerita.get("tema"),
            "utama": cerita.get("utama"),
            "file": path.name}


antrian = []          # permintaan yang menunggu giliran
permintaan_terakhir = None


cadangan_sekali = False   # izinkan suara cadangan untuk 1 video berikutnya (dari tombol)


def proses(tema=None, tokoh=None, dari_jadwal=False, lanjutan=None, ulang=0):
    global permintaan_terakhir
    if tema == "wonogiri":          # menu Horor Wonogiri sudah dihapus: jadwal lama otomatis jadi Horor
        tema = "horor"
    if GAGAL_MUAT:
        kirim("❌ Bot belum bisa bikin video karena ada file yang hilang/rusak di GitHub:\n"
              f"<code>{html.escape(GAGAL_MUAT[:500])}</code>\n\nUpload ulang semua file terbaru.")
        return
    if not kunci_buat.acquire(blocking=False):
        if len(antrian) >= 3:
            kirim("⏳ Antrian penuh (3 video). Tunggu sebagian selesai dulu ya.")
        else:
            antrian.append((tema, tokoh, dari_jadwal, lanjutan))
            kirim(f"📥 Masuk antrian <b>#{len(antrian)}</b>. Akan dibuat otomatis setelah video sekarang selesai.")
        return
    permintaan_terakhir = (tema, tokoh, False, lanjutan)
    lanjut_ulang, panel = False, None
    try:
        simpan(sedang_proses=datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime("%H:%M"))
        label = nama_tema(tema, "🎲 tema acak")
        if lanjutan:
            label = f"📺 {lanjutan.get('judul_seri')} - Part {int(lanjutan.get('part', 1)) + 1}"
            tokoh = None
        label += (f" · {tokoh}" if tokoh else "") + (" (jadwal)" if dari_jadwal else "") + \
                 (" · percobaan ke-2" if ulang else "")
        if dari_jadwal and not (lagu_mod and (tema == "anak" or tema in lagu_mod.KATEGORI)):   # (proyek lagu tidak diubah) beri tahu jelas: video ini dibuat OTOMATIS oleh jadwal, bukan perintah manual
            kirim("⏰ <b>Video otomatis dari JADWAL</b> sedang dibuat (jam "
                  f"{datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime('%H:%M')}).\n"
                  "Kalau tidak mau bot membuat video sendiri, tekan tombol di bawah.",
                  [[{"text": "⛔ Matikan jadwal otomatis", "callback_data": "j:toggle"}]])
        panel = Panel(label, lagu=bool(lagu_mod and (tema == "anak" or tema in lagu_mod.KATEGORI)))
        global cadangan_sekali
        pipeline.izinkan_cadangan = bool(setelan().get("suara_cadangan")) or cadangan_sekali
        cadangan_sekali = False
        pipeline.sedang_video = True
        try:
            path, cerita = pipeline.buat_video(tema, lapor=panel.update, nama_tokoh=tokoh, lanjutan=lanjutan)
        finally:
            pipeline.sedang_video = False
            panel.aktif = False      # hentikan jam berjalan (berhasil maupun gagal)
        menit = int(time.time() - panel.mulai)
        panel.selesai(f"Video selesai dalam {menit // 60}m {menit % 60:02d}d")
        simpan(video_terakhir=str(path), seri_terakhir=meta_seri(cerita, path))
        catat_video_jadi()
        caption_tt = cerita["caption"]
        if cerita.get("jenis_video") == "lagu":
            pass
        elif cerita.get("judul") and cerita["judul"].split(" - Part")[0][:20] not in caption_tt:
            caption_tt = f"{cerita['judul']}\n{caption_tt}"     # judul menarik di baris pertama caption
        (path.parent / (path.name + ".caption")).write_text(caption_tt)
        tombol = tombol_video(path, cerita)
        kirim_sampul(path, cerita)
        kirim_video(path, f"🎬 {cerita['judul']}\n\n{caption_tt}", tombol)
        try:   # pekerja pemeriksa: cek bug video sebelum diunggah
            lolos, laporan = pemeriksa.cek_video(path)
        except Exception as e:
            lolos, laporan = True, f"🧪 Pemeriksa dilewati ({str(e)[:80]})"
        kirim(laporan)
        if lolos and cerita.get("jenis_video") == "lagu" and setelan().get("auto_yt"):
            upload_yt(path)
        elif lolos and setelan()["auto_post"] and cerita.get("jenis_video") != "lagu":
            upload(path)
        if lolos and setelan().get("auto_fb"):
            upload_fb_bg(path)
    except pipeline.SuaraGeminiHabis as e:
        if panel and panel.id:
            api("editMessageText", chat_id=config.ADMIN_CHAT_ID, message_id=panel.id,
                text=panel._teks().replace("⏳", "⏸️", 1) + "\n\n⏸️ Ditunda: menunggu suara Gemini", parse_mode="HTML")
        import biaya
        if biaya.saldo_habis():
            e = "Saldo Gemini HABIS. Isi ulang di aistudio.google.com › Billing, lalu ketik /saldo <jumlah isi ulang>."
        kirim("🎙️ <b>Video ditunda supaya suaranya tetap khas (Gemini)</b>\n" + html.escape(str(e)) + "\n\n"
              + teks_status_kuota() + "\n\nBikin video lagi setelah suara Gemini 🟢 siap, atau pakai suara cadangan "
              "(suara biasa, kurang ekspresif).",
              [[{"text": "🔄 Cek ulang suara Gemini", "callback_data": "cekgemini"}],
               [{"text": "🎙️ Pakai suara cadangan sekali ini", "callback_data": "cadangan1"}]])
    except Exception as e:
        traceback.print_exc()
        sebab = jelaskan_error(e)
        if panel and panel.id:
            api("editMessageText", chat_id=config.ADMIN_CHAT_ID, message_id=panel.id,
                text=panel._teks().replace("⏳", "❌", 1) + f"\n\n❌ Berhenti di {panel.persen}%\n"
                     f"<b>Penyebab:</b> {html.escape(sebab[:300])}\n<code>{html.escape(str(e)[:300])}</code>",
                parse_mode="HTML")
        if ulang == 0 and not any(x in sebab for x in ("Kuota AI", "Kunci", "Kredit", "Saldo")):
            kirim(f"⚠️ {sebab}\n🔁 Mencoba ulang otomatis sekali…")
            lanjut_ulang = True
        else:
            kirim(f"❌ <b>Video gagal dibuat</b>\n{sebab}\n\n<code>{html.escape(str(e)[:300])}</code>",
                  [[{"text": "🔄 Coba lagi", "callback_data": "ulang"},
                    {"text": "🧾 Lihat log", "callback_data": "lihat_log"}]])
    finally:
        simpan(sedang_proses="")
        kunci_buat.release()
    if lanjut_ulang:
        time.sleep(20)
        return proses(tema, tokoh, dari_jadwal, lanjutan, ulang=1)
    if antrian:
        jalankan(*antrian.pop(0))


def jalankan(tema=None, tokoh=None, dari_jadwal=False, lanjutan=None):
    threading.Thread(target=proses, args=(tema, tokoh, dari_jadwal, lanjutan), daemon=True).start()


def upload(path):
    if not tiktok.sudah_login():
        kirim("⚠️ TikTok belum login. Buka menu 📤 TikTok → 🔑 Login.")
        return
    if not kunci_upload.acquire(blocking=False):
        kirim("⏳ Masih ada upload yang berjalan.")
        return
    try:
        cap_file = path.parent / (path.name + ".caption")
        caption = cap_file.read_text() if cap_file.exists() else ""
        kirim("📤 Upload ke TikTok…")
        kirim(tiktok.upload(path, caption, setelan()["privasi"]))
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Upload TikTok gagal: {html.escape(str(e)[:600])}")
    finally:
        kunci_upload.release()


def upload_yt(path):
    if not (youtube and youtube.sudah_login()):
        kirim("⚠️ YouTube belum login. Buka menu ▶️ YouTube → 🔑 Login.")
        return
    if not kunci_upload.acquire(blocking=False):
        kirim("⏳ Masih ada upload yang berjalan.")
        return
    try:
        try:
            c = json.loads((path.parent / (path.name + ".json")).read_text())
        except Exception:
            c = {}
        kirim("▶️ Upload ke YouTube… (video 3–4 menit, bisa beberapa menit)")
        kirim(youtube.upload(path, c.get("judul_video") or c.get("judul") or path.stem,
                             c.get("deskripsi_youtube") or c.get("caption", ""), c.get("tag") or [],
                             setelan().get("privasi_yt", "private"), path.with_name(path.name + ".sampul.jpg")))
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Upload YouTube gagal: {html.escape(str(e)[:600])}")
    finally:
        kunci_upload.release()


def upload_yt_bg(path):
    threading.Thread(target=upload_yt, args=(path,), daemon=True).start()


def menu_youtube():
    s = setelan()
    if not youtube:
        kirim("⚠️ File youtube.py belum di-upload ke GitHub.")
        return
    if youtube.sudah_login():
        try:
            status = f"🟢 terhubung ke channel <b>{html.escape(youtube.nama_channel())}</b>"
        except Exception as e:
            status = f"🔴 login bermasalah: <code>{html.escape(str(e)[:150])}</code>"
    elif youtube.siap():
        status = "⚪ belum login"
    else:
        status = "⚪ belum diatur (isi YT_CLIENT_ID & YT_CLIENT_SECRET)"
    priv = {"private": "🔒 Private", "unlisted": "🔗 Unlisted", "public": "🌍 Publik"}.get(s.get("privasi_yt", "private"))
    kirim("▶️ <b>YOUTUBE</b>\n" + GARIS + f"\nStatus: {status}\nPrivasi upload: <b>{priv}</b>\n"
          f"Auto upload setelah video jadi: <b>{'✅ ON' if s.get('auto_yt') else '⛔ OFF'}</b>\n"
          "Semua video otomatis ditandai <b>Dibuat untuk anak-anak</b>.\n\n"
          "<b>Cara mengatur (sekali saja):</b>\n"
          "1. Buka console.cloud.google.com → buat project → aktifkan <b>YouTube Data API v3</b>.\n"
          "2. OAuth consent screen → External → isi nama app & email → tambahkan emailmu sebagai Test user.\n"
          "3. Credentials → Create OAuth client ID → jenis <b>TVs and Limited Input devices</b>.\n"
          "4. Isi di Railway › Variables: <code>YT_CLIENT_ID</code> dan <code>YT_CLIENT_SECRET</code>.\n"
          "5. Tekan 🔑 Login di bawah, masukkan kode di google.com/device.\n\n"
          "ℹ️ Aturan Google: project yang belum diaudit hanya bisa upload sebagai <b>Private</b>. Ubah ke Publik "
          "di YouTube Studio, atau ajukan audit gratis lewat formulir <i>YouTube API Services Audit</i> supaya "
          "bisa langsung publik.",
          [[{"text": "🔑 Login YouTube" if not youtube.sudah_login() else "🚪 Keluar akun",
             "callback_data": "yt:login" if not youtube.sudah_login() else "yt:keluar"}],
           [{"text": f"Privasi: {priv}", "callback_data": "yt:privasi"},
            {"text": "▶️ Auto YT: OFF" if s.get("auto_yt") else "▶️ Auto YT: ON", "callback_data": "yt:auto"}],
           [{"text": "📤 Upload video terakhir", "callback_data": "yt:up"}]])


def upload_fb(path):
    if not facebook.siap():
        kirim("⚠️ Facebook belum diatur. Isi <b>FB_PAGE_ID</b> dan <b>FB_PAGE_TOKEN</b> di Railway › Variables, "
              "lalu buka menu 📘 Facebook.")
        return
    try:
        cap_file = path.parent / (path.name + ".caption")
        caption = cap_file.read_text() if cap_file.exists() else ""
        try:
            judul = json.loads((path.parent / (path.name + ".json")).read_text()).get("judul_video", "")
        except Exception:
            judul = ""
        kirim("📘 Upload ke Facebook…")
        kirim(facebook.upload(path, caption, judul))
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Upload Facebook gagal: <code>{html.escape(str(e)[:300])}</code>")


def upload_fb_bg(path):
    threading.Thread(target=upload_fb, args=(path,), daemon=True).start()


def menu_facebook():
    s = setelan()
    if facebook.siap():
        try:
            nama = facebook.info_halaman()
            status = f"🟢 terhubung ke halaman <b>{html.escape(nama)}</b>"
        except Exception as e:
            status = f"🔴 token bermasalah: <code>{html.escape(str(e)[:150])}</code>"
    else:
        status = "⚪ belum diatur"
    kirim("📘 <b>FACEBOOK</b> (video lagu 3–4 menit diunggah sebagai Video biasa, bukan Reels)\n" + GARIS + f"\nStatus: {status}\n"
          f"Auto upload setelah video jadi: <b>{'✅ ON' if s.get('auto_fb') else '⛔ OFF'}</b>\n\n"
          "Cara mengatur (sekali saja):\n"
          "1. Buat <b>Halaman/Page</b> Facebook (Reels lewat API hanya bisa ke Page).\n"
          "2. Buka developers.facebook.com → buat App → tambahkan izin <i>pages_manage_posts</i>, "
          "<i>pages_read_engagement</i>, <i>pages_show_list</i>.\n"
          "3. Ambil <b>Page Access Token</b> (long-lived) dan <b>Page ID</b>.\n"
          "4. Isi di Railway › Variables: <code>FB_PAGE_ID</code> dan <code>FB_PAGE_TOKEN</code>.\n\n"
          "Batas Facebook: maksimal 30 Reels per 24 jam.",
          [[{"text": "📘 Auto FB: OFF" if s.get("auto_fb") else "📘 Auto FB: ON", "callback_data": "fb:auto"},
            {"text": "📤 Upload video terakhir", "callback_data": "fb:up"}]])


def upload_bg(path):
    threading.Thread(target=upload, args=(path,), daemon=True).start()


# ================================================================ JADWAL
# Jadwal rekomendasi: jam MULAI bikin video (±15 menit sebelum jam tayang ramai penonton Indonesia).
# Jam ramai TikTok/Reels Indonesia: istirahat siang, pulang kerja, dan malam sebelum tidur.
# Lagu anak: anak menonton saat sarapan, pulang sekolah/sore, dan menjelang tidur; akhir pekan pagi paling ramai.
JADWAL_REK_CERITA = {
    "harian": {"06:45": "fakta", "11:45": "lucu", "18:15": "horor-lucu", "20:45": "horor"},
    "khusus": {"kamis 20:45": "horor",           # malam Jumat: horor kisah nyata paling dicari
               "sabtu 08:45": "legenda", "minggu 08:45": "legenda"},   # akhir pekan pagi: tontonan keluarga
}
JADWAL_REK_LAGU = {
    "harian": {"05:45": "kebiasaan", "15:45": "belajar", "18:15": "tidur"},
    "khusus": {"sabtu 07:45": "nusantara", "minggu 07:45": "hewan",
               "rabu 11:45": "kendaraan", "jumat 11:45": "alam"},
}


def jadwal_rek():
    return JADWAL_REK_LAGU if mode_lagu() else JADWAL_REK_CERITA
HARI = ["senin", "selasa", "rabu", "kamis", "jumat", "sabtu", "minggu"]


def teks_jadwal_rekomendasi():
    nama = dict(TEMA_NAMA)
    def tayang(j):
        t = datetime.strptime(j, "%H:%M") + timedelta(minutes=30 if mode_lagu() else 15)
        return t.strftime("%H:%M")
    baris = [f"⭐ <b>JADWAL REKOMENDASI {'LAGU ANAK' if mode_lagu() else 'CERITA KARTUN'}</b> (jam tayang WIB)", "",
             "<b>Setiap hari:</b>"]
    baris += [f"• {tayang(j)} — {nama[t]}" for j, t in sorted(jadwal_rek()["harian"].items())]
    baris += ["", "<b>Khusus:</b>"]
    baris += [f"• {k.split()[0].capitalize()} {tayang(k.split()[1])} — {nama[t]}"
              + ((" (malam Jumat, kisah nyata)" if k.startswith("kamis") else " (tambahan, tontonan keluarga)")
                 if not mode_lagu() else " (tambahan)")
              for k, t in jadwal_rek()["khusus"].items()]
    baris += ["", "<i>Video lagu ±15–25 menit dibuat, jadi bot mulai lebih awal; upload otomatis kalau Auto YT/FB ON. "
              "Konsisten 1–3 video sehari lebih baik daripada banyak sekaligus.</i>" if mode_lagu() else
              "<i>Bot mulai membuat video ±15 menit sebelumnya, lalu upload otomatis (kalau Auto upload ON).</i>"]
    return "\n".join(baris)


def cek_jadwal():
    s = setelan()
    if not s["jadwal_aktif"]:
        return
    now = datetime.now(ZoneInfo(config.ZONA_WAKTU))
    jam = now.strftime("%H:%M")
    kunci = now.strftime("%Y-%m-%d ") + jam
    hari_jam = f"{HARI[now.weekday()]} {jam}"
    khusus = s.get("jadwal_khusus") or {}
    if (jam in s["jadwal"] or hari_jam in khusus) and s["terakhir_jadwal"] != kunci:
        simpan(terakhir_jadwal=kunci)
        tema = khusus.get(hari_jam) or (s.get("jadwal_tema") or {}).get(jam)
        if tema and not tema_valid(tema):
            tema = None
        if tema is None and mode_lagu():
            tema = "anak"   # jam tanpa kategori -> lagu acak
        if tema is None and mode_kisah():
            tema = "kisah"  # proyek Kisah 3D
        seri = s.get("seri_terakhir") or {}
        if s.get("mode_seri") and seri and tema not in ("anak", "kisah") and not (lagu_mod and tema in lagu_mod.KATEGORI) and int(seri.get("part", 1)) < 3 and seri.get("tema") not in ("legenda", "fakta") \
                and (not tema or seri.get("tema") == tema):
            jalankan(dari_jadwal=True, lanjutan=seri)   # lanjutkan cerita bersambung
        else:
            jalankan(tema=tema, dari_jadwal=True)


# ================================================================ HANDLER
def login_tiktok():
    if not (config.TIKTOK_CLIENT_KEY and config.TIKTOK_CLIENT_SECRET and config.TIKTOK_REDIRECT_URI):
        kirim("⚠️ Isi dulu di Railway → Variables:\n<code>TIKTOK_CLIENT_KEY</code>\n"
              "<code>TIKTOK_CLIENT_SECRET</code>\n<code>TIKTOK_REDIRECT_URI</code>\n\n"
              "Didapat dari developers.tiktok.com (lihat README).")
        return
    kirim("🔑 <b>Login TikTok</b>\n\n1. Tekan tombol di bawah, login & izinkan.\n"
          "2. Setelah pindah halaman, <b>salin seluruh link</b> di address bar.\n"
          "3. Tempel/kirim link itu ke chat ini.",
          [[{"text": "🔑 Buka halaman login TikTok", "url": tiktok.link_login()}]])


def tangani_teks(teks):
    t = (teks or "").strip()
    if not t:
        return
    low = t.lower()
    if "code=" in t and "http" in t:  # link balikan login TikTok
        try:
            tiktok.tukar_kode(t)
            kirim("✅ Akun TikTok terhubung!")
            menu_tiktok()
        except Exception as e:
            kirim(f"❌ {html.escape(str(e)[:500])}")
        return

    if kreasi and MENUNGGU and t not in [b["text"] for m_ in (MENU_CERITA, MENU_LAGU, MENU_KISAH) for row in m_["keyboard"] for b in row] \
            and tangani_menunggu(t):
        return
    bagian = t.split(maxsplit=1)
    cmd = bagian[0].split("@")[0].lower()
    arg = bagian[1].strip() if len(bagian) > 1 else ""

    if cmd in ("/start", "/menu") or low == "🏠 menu":
        menu_utama()
    elif cmd == "/buat" and arg:
        tema, tokoh = None, []
        for kata in arg.split():
            if tema_valid(kata.lower()):
                tema = kata.lower()
            else:
                tokoh.append(kata)
        jalankan(tema, " ".join(tokoh) or None)
    elif cmd == "/proyek" or low in ("🔁 ganti ke lagu anak", "🔁 ganti ke cerita kartun", "🔁 ganti proyek"):
        kirim(f"Proyek aktif sekarang: <b>{PROYEK_NAMA[proyek_aktif()]}</b>\nPilih proyek:", tombol_proyek())
    elif cmd == "/kisah3d" or low in ("🎬 buat kisah 3d", "🎲 kisah acak") or (cmd == "/buat" and mode_kisah()):
        if low == "🎬 buat kisah 3d" or cmd in ("/buat", "/kisah3d"):
            kirim("🎬 <b>Buat Kisah 3D</b>\nPilih ide cerita, atau tekan 🎲 Acak:", tombol_legenda("kisah"))
        else:
            kirim("🎲 Oke, bikin kisah 3D dengan ide acak...")
            jalankan("kisah", None)
    elif low == "🎞️ pilih ide kisah":
        kirim("🎞️ <b>Ide Kisah 3D</b>\nPilih cerita:", tombol_legenda("kisah"))
    elif low == "🎭 tokoh 3d":
        kirim("🎭 <b>TOKOH KISAH 3D</b>\n" + GARIS + "\n" + "\n".join(
            f"• <b>{html.escape(w['nama'])}</b> — {html.escape(w['sifat'])}" for w in karakter.WARGA_3D)
              + "\n\nSuara tiap tokoh: /suaratokoh")
    elif cmd == "/lagu" and arg:
        jalankan("anak", arg[:150])
    elif cmd == "/lagu":
        MENUNGGU.clear()
        MENUNGGU["aksi"] = "ide_lagu"
        kirim("✍️ Kirim <b>ide lagu</b>-mu. Contoh: <i>naik sepeda keliling kampung</i>, <i>makan sayur bayam</i>",
              [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
    elif MENUNGGU.get("aksi") == "ide_lagu" and not t.startswith("/"):
        MENUNGGU.clear()
        kirim(f"🎵 Oke, bikin lagu: <b>{html.escape(t[:150])}</b>")
        jalankan("anak", t[:150])
    elif lagu_mod and (cmd.lstrip("/") in lagu_mod.KATEGORI or low in [n.lower() for n in TEMA_LAGU.values()]):
        kode = cmd.lstrip("/") if cmd.lstrip("/") in lagu_mod.KATEGORI else \
            next(k for k, n in TEMA_LAGU.items() if n.lower() == low)
        kirim(f"{TEMA_NAMA[kode]}\nPilih ide lagu (lirik & melodi dibuat baru oleh AI):", tombol_ide_lagu(kode))
    elif cmd in ("/youtube", "/yt") or low == "▶️ youtube":
        menu_youtube()
    elif low == "🎬 buat lagu anak" or (cmd == "/buat" and mode_lagu()):
        kirim("🎬 <b>Buat lagu anak baru</b>\nPilih kategori:", tombol_tema(True))
    elif cmd == "/buat" or low == "🎬 buat video":
        kirim("🎬 <b>Buat video baru</b>\nPilih tema:", tombol_tema(False))
    elif cmd == "/horor" or low == "👻 horor":
        kirim("👻 Pilih tokoh utama:", tombol_karakter("horor"))
    elif cmd == "/kisahkartun" or low == "🎞️ kisah kartun":
        kirim("🎞️ <b>Kisah Kartun</b>\nKisah kampung yang seru, mengharukan & lucu (alur seperti Kisah 3D). "
              "Pilih tokoh utama:", tombol_karakter("kisah-kartun"))
    elif cmd == "/lucu" or low == "😂 lucu":
        kirim("😂 Pilih tokoh utama:", tombol_karakter("lucu"))
    elif cmd == "/legenda" or low == "📜 legenda indonesia":
        kirim("📜 <b>Legenda Indonesia</b>\nPilih cerita (tokohnya dibuat khusus sesuai legenda):",
              tombol_legenda())
    elif cmd == "/wonogiri" or low == "🏚️ horor wonogiri":    # menu lama: sekarang jadi Horor kisah nyata
        kirim("👻 Horor Wonogiri sudah digabung ke <b>Horor</b> (kisah nyata, urban legend & legenda hantu). "
              "Pilih tokoh utama:", tombol_karakter("horor"))
    elif cmd == "/kisah" or low == "🎞️ kisah 3d":
        kirim("🎞️ <b>Kisah 3D</b>\nKisah desa yang seru & menyentuh, animasi gaya 3D, 2–3 menit. Pilih ide cerita:",
              tombol_legenda("kisah"))
    elif cmd == "/fakta" or low == "🌍 fakta unik":
        kirim("🌍 <b>Fakta Unik</b>\nFakta dunia yang bikin melongo, dibawakan lewat obrolan tokoh. Pilih fakta:",
              tombol_legenda("fakta"))
    elif cmd == "/hororlucu" or low == "🤡 horor lucu":
        kirim("🤡 Pilih tokoh utama:", tombol_karakter("horor-lucu"))
    elif cmd == "/karakter" or low == "🎭 karakter":
        menu_karakter()
    elif cmd == "/fototokoh":
        minta_foto()
    elif cmd == "/gantinama" and kreasi:
        if " ke " in arg:
            lama, baru = arg.split(" ke ", 1)
            ok, pesan = kreasi.ganti_nama(lama.strip(), baru.strip())
            kirim(("✅ " if ok else "⚠️ ") + html.escape(pesan))
        else:
            kirim("✏️ Pilih tokoh yang mau diganti namanya:", tombol_ganti_nama())
    elif cmd == "/tema" and kreasi:
        MENUNGGU.clear()
        MENUNGGU["aksi"] = "tema_nama"
        kirim("🎨 <b>Buat tema sendiri</b>\n\nKirim <b>nama tema</b>-nya. Contoh: <i>Ojol Horor</i>, "
              "<i>Kos-kosan Kocak</i>, <i>Sekolah Angker</i>", [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
    elif cmd == "/kreasi":
        menu_kelola()
    elif cmd == "/jadwal" and arg:
        jam = [j.strip() for j in arg.replace(" ", ",").split(",") if j.strip()]
        try:
            jam = sorted({datetime.strptime(j, "%H:%M").strftime("%H:%M") for j in jam})
            simpan(jadwal=jam)
            kirim(f"✅ Jadwal diubah: <b>{', '.join(jam)}</b> WIB")
        except ValueError:
            kirim("⚠️ Format salah. Contoh: <code>/jadwal 08:00,12:00,19:00</code>")
    elif cmd == "/jadwal" or low == "⏰ jadwal":
        menu_jadwal()
    elif cmd == "/tiktok" or low == "📤 tiktok":
        menu_tiktok()
    elif cmd == "/login_tiktok":
        login_tiktok()
    elif cmd == "/kode":
        if arg:
            tangani_teks(arg)
        else:
            kirim("Kirim seperti ini: <code>/kode https://sensen24.github.io/?code=...</code>")
    elif cmd == "/status" or low == "📊 status":
        menu_status()
    elif cmd in ("/facebook", "/fb") or low == "📘 facebook":
        menu_facebook()
    elif cmd in ("/kuota", "/siap"):
        kirim("🔋 <b>KESIAPAN SUARA & LATAR</b>\n" + GARIS + "\n" + teks_status_kuota(),
              [[{"text": "🔄 Cek suara Gemini langsung", "callback_data": "cekgemini"}],
               [{"text": "💳 Biaya & saldo", "callback_data": "biaya"}]])
    elif cmd == "/isibank":   # isi bank latar AI sebanyak N (default 20) selagi kuota AI gambar ada
        import latar_bank
        import pipeline as _pl
        n = int(arg) if str(arg).strip().isdigit() else 20
        kirim(f"🖼️ Mulai membuat {n} latar AI untuk bank (sekarang {latar_bank.jumlah()} latar)...")
        threading.Thread(target=_pl.isi_bank, args=(n, kirim), daemon=True).start()
    elif cmd in ("/stoksuara", "/rekamsuara"):   # rekam naskah + suara Gemini ke stok
        import stok_suara
        import pipeline as _pl
        bagian = str(arg).split()
        n = next((int(x) for x in bagian if x.isdigit()), 5)
        tema_s = next((x.lower() for x in bagian if not x.isdigit()), None)
        kirim(f"🎙️ Mulai merekam {n} naskah + suara Gemini{(' tema ' + tema_s) if tema_s else ''} "
              f"(stok sekarang {stok_suara.jumlah()}). Berhenti sendiri kalau kuota suara habis.")
        threading.Thread(target=_pl.isi_stok, args=(n, tema_s, kirim), daemon=True).start()
    elif cmd in ("/saldo", "/biaya", "/tagihancf"):
        import biaya
        import media
        angka = str(arg).replace("$", "").replace(",", ".").strip()
        if cmd == "/saldo" and angka:
            try:
                biaya.atur_saldo(float(angka))
                media._kuota.pop("suara_habis_sampai", None)   # saldo sudah diisi -> suara boleh dicoba lagi
                media._simpan_kuota()
                media._gemini_tts_mati = False
                kirim(f"✅ Saldo Gemini dicatat <b>${float(angka):.2f}</b>.")
            except ValueError:
                kirim("Contoh: <code>/saldo 10</code> (dalam dolar, sesuai saldo di AI Studio).")
        elif cmd == "/tagihancf" and angka:
            try:
                biaya.atur_tagihan_cf(int(float(angka)))
                kirim(f"✅ Tagihan Cloudflare dicatat tiap tanggal <b>{int(float(angka))}</b>. "
                      "Bot mengingatkan 2 hari sebelumnya.")
            except ValueError:
                kirim("Contoh: <code>/tagihancf 7</code> (tanggal kamu mulai berlangganan Workers Paid).")
        kirim("💳 <b>BIAYA & SALDO</b>\n" + GARIS + "\n" + biaya.laporan() + "\n\n"
              "• <code>/saldo 10</code> — catat saldo Gemini setelah isi ulang\n"
              "• <code>/tagihancf 7</code> — tanggal tagihan Cloudflare\n"
              "• <code>/carabayar</code> — cara isi saldo / bayar")
    elif cmd in ("/jadwalrek", "/rekomendasi"):
        kirim(teks_jadwal_rekomendasi(), [[{"text": "⭐ Pasang jadwal ini", "callback_data": "j:rek"}]])
    elif cmd == "/carabayar":
        kirim(CARA_BAYAR)
    elif cmd == "/cekgemini":
        tangani_tombol({"id": "0", "data": "cekgemini", "message": {"message_id": 0}})
    elif cmd == "/mesinsuara":
        pilih = str(arg).strip().lower()
        pilih = {"eleven": "elevenlabs", "el": "elevenlabs", "11labs": "elevenlabs", "biasa": "edge"}.get(pilih, pilih)
        if pilih in MESIN_NAMA:
            if pilih == "elevenlabs" and not config.ELEVENLABS_API_KEY:
                kirim("⚠️ Isi dulu <code>ELEVENLABS_API_KEY</code> di Railway › Variables.")
            else:
                simpan(mesin_suara=pilih, mesin_suara_v=2)
                terapkan_mesin_suara()
                kirim(f"🎙️ Suara proyek cerita sekarang: <b>{MESIN_NAMA[pilih]}</b>."
                      + ("\nSuara Gemini OFF. Tiap tokoh memakai 1 suara ElevenLabs yang tetap + emosi sesuai adegan."
                         if pilih == "elevenlabs" else ""))
        else:
            kirim("🎙️ <b>MESIN SUARA CERITA</b>\n" + GARIS + f"\nSekarang: <b>{MESIN_NAMA.get(config.MESIN_SUARA, config.MESIN_SUARA)}</b>\n\n"
                  "• <code>/mesinsuara elevenlabs</code> — suara ElevenLabs ekspresif\n"
                  "• <code>/mesinsuara gemini</code> — suara Gemini ekspresif\n"
                  "• <code>/mesinsuara edge</code> — suara biasa (gratis)\n"
                  "• <code>/suaratokoh</code> — lihat / ganti suara tiap tokoh\n"
                  "• <code>/klonsuara</code> — buat suara ElevenLabs semua tokoh dari suara Gemini-nya",
                  [[{"text": "🟣 ElevenLabs", "callback_data": "ms:elevenlabs"},
                    {"text": "🔵 Gemini", "callback_data": "ms:gemini"},
                    {"text": "⚪ Biasa", "callback_data": "ms:edge"}]])
    elif cmd == "/klonsuara":
        import media
        if not config.ELEVENLABS_API_KEY:
            kirim("⚠️ Isi dulu <code>ELEVENLABS_API_KEY</code> di Railway › Variables.")
        else:
            kirim("🎭 Mulai mengkloning suara Gemini semua tokoh ke ElevenLabs (sekali saja). "
                  "Kalau kuota Gemini hari ini habis, sisanya dilanjutkan otomatis nanti.")

            def _jalan():
                ok, lewat = media.klon_semua(kirim)
                kirim(f"🎭 Selesai: <b>{ok}</b> suara baru dikloning, {lewat} sudah ada. Cek: /suaratokoh")
            threading.Thread(target=_jalan, daemon=True).start()
    elif cmd == "/suaratokoh":
        import media
        bagian = str(arg).strip()
        if bagian:
            # format: /suaratokoh Nama Tokoh voice_id   (voice_id "auto" = pilih otomatis lagi)
            nama_t, _, vid = bagian.rpartition(" ")
            k_ = karakter.cari(nama_t) if nama_t else None
            if not k_:
                kirim("Contoh: <code>/suaratokoh Raka 21m00Tcm4TlvDq8ikWAM</code>\n"
                      "voice_id ada di ElevenLabs › Voices › klik suara › ID. Tulis <code>auto</code> untuk "
                      "dipilih otomatis lagi.")
            else:
                media.atur_suara_tokoh(k_["nama"], "" if vid.lower() == "auto" else vid)
                kirim(f"✅ Suara <b>{html.escape(k_['nama'])}</b>: "
                      + ("dipilih otomatis lagi di video berikut." if vid.lower() == "auto" else f"<code>{html.escape(vid)}</code>"))
        else:
            d = media.daftar_suara_tokoh()
            sumber = {"library": "sementara: Voice Library", "bawaan": "sementara: bawaan ElevenLabs",
                      "pilihan": "pilihan sendiri", "klon_gemini": "✅ klon suara Gemini"}
            isi = "\n".join(f"• <b>{html.escape(n.split('|')[0])}</b> — {html.escape(str(v.get('nama_suara', '')))} "
                            f"({sumber.get(v.get('sumber'), v.get('sumber'))})" for n, v in d.items()) or \
                "(belum ada — suara tiap tokoh dipilih otomatis saat video pertama dibuat)"
            kirim("🎭 <b>SUARA ELEVENLABS TIAP TOKOH</b>\n" + GARIS + f"\n{isi}\n\n"
                  "Suara tiap tokoh tetap sama di semua video.\n"
                  "Ganti: <code>/suaratokoh Raka voice_id</code> · otomatis lagi: <code>/suaratokoh Raka auto</code>")
    elif cmd == "/suaracadangan":
        nyala = not setelan().get("suara_cadangan")
        simpan(suara_cadangan=nyala)
        kirim("🎙️ Suara cadangan: <b>" + ("ON</b> — kalau kuota Gemini habis, video tetap dibuat pakai suara biasa."
              if nyala else "OFF</b> — kalau kuota Gemini habis & stok kosong, video ditunda supaya suaranya tetap khas."))
    elif cmd == "/stok":
        import stok_suara
        s_ = setelan()
        isi = "\n".join(f"• {html.escape(str(m.get('judul')))[:45]} — {m.get('tema')}, {m.get('utama')}"
                        + (f" ({len(m['kurang'])} baris menunggu kuota)" if m.get("kurang") else "")
                        for _, m in stok_suara._semua()[:15]) or "(kosong)"
        kirim("📦 <b>STOK SUARA GEMINI</b>\n" + GARIS + f"\nJumlah: <b>{stok_suara.jumlah()}</b> · target otomatis "
              f"<b>{s_.get('target_stok')}</b> · rekam otomatis <b>{'ON' if s_.get('auto_stok') else 'OFF'}</b>\n\n{isi}\n\n"
              "Bot merekam stok sendiri tiap kuota suara siap. Video baru mengambil dari stok dulu.",
              [[{"text": "🎙️ Rekam sekarang", "callback_data": "stok:rekam"},
                {"text": "⛔ Otomatis OFF" if s_.get("auto_stok") else "✅ Otomatis ON", "callback_data": "stok:auto"}],
               [{"text": "➖ Target", "callback_data": "stok:min"}, {"text": "➕ Target", "callback_data": "stok:plus"}]])
    elif cmd == "/log":
        isi = "\n".join(list(LOG)[-40:]) or "(belum ada catatan)"
        kirim("🧾 <b>Log terakhir</b> (jam server UTC):\n<pre>" + html.escape(isi[-3600:]) + "</pre>")
    elif cmd in ("/bantuan", "/help") or low == "❓ bantuan":
        kirim((BANTUAN_LAGU if mode_lagu() else BANTUAN_CERITA) + "\n\n🔁 Ganti proyek: <code>/proyek</code>")
    else:
        kirim("Pilih menu di bawah 👇", keyboard_bawah=True)


def tangani_tombol(cq):
    data = cq.get("data", "")
    pid = cq["message"]["message_id"]
    api("answerCallbackQuery", callback_query_id=cq["id"])

    if data == "menu:buat" and mode_kisah():
        edit(pid, "🎬 <b>Buat Kisah 3D</b>\nPilih ide cerita:", tombol_legenda("kisah"))
    elif data == "menu:buat":
        edit(pid, "🎬 <b>Buat lagu anak baru</b>\nPilih kategori:" if mode_lagu() else
             "🎬 <b>Buat video baru</b>\nPilih tema:", tombol_tema())
    elif data.startswith("pr:") and data[3:] in PROYEK_NAMA:
        ganti_proyek(data[3:])
    elif data == "pr:pilih":
        edit(pid, f"Proyek aktif sekarang: <b>{PROYEK_NAMA[proyek_aktif()]}</b>\nPilih proyek:", tombol_proyek())
    elif data == "lagu:ide":
        tangani_teks("/lagu")
    elif data.startswith("y:"):
        path = config.DATA_DIR / "hasil" / data[2:]
        if path.exists():
            upload_yt_bg(path)
        else:
            kirim("⚠️ File video sudah terhapus (bot menyimpan 8 video terakhir).")
    elif data == "yt:login":
        try:
            youtube.mulai_login(kirim)
        except Exception as e:
            kirim(f"⚠️ {html.escape(str(e))}")
    elif data == "yt:keluar":
        youtube.keluar()
        menu_youtube()
    elif data == "yt:auto":
        simpan(auto_yt=not setelan().get("auto_yt"))
        menu_youtube()
    elif data == "yt:privasi":
        urut = ["private", "unlisted", "public"]
        p_ = setelan().get("privasi_yt", "private")
        simpan(privasi_yt=urut[(urut.index(p_) + 1) % 3 if p_ in urut else 0])
        menu_youtube()
    elif data == "yt:up":
        p = setelan()["video_terakhir"]
        if p and (path := config.DATA_DIR / "hasil" / p.split("/")[-1]).exists():
            upload_yt_bg(path)
        else:
            kirim("⚠️ Belum ada video. Buat dulu lewat 🎬 Buat Lagu Anak.")
    elif data.startswith("t:"):
        tema = data[2:]
        if lagu_mod and tema in lagu_mod.KATEGORI:
            edit(pid, f"{nama_tema(tema)}\nPilih ide lagu (lirik & melodi dibuat baru oleh AI):", tombol_ide_lagu(tema))
        else:
            edit(pid, f"{nama_tema(tema)}\n"
                      f"{'Pilih cerita:' if tema in ('legenda', 'wonogiri', 'fakta', 'kisah') else 'Pilih tokoh utama:'}", tombol_karakter(tema))
    elif data.startswith("k:") and data.count(":") >= 2:
        _, tema, tokoh = data.split(":", 2)
        tema = None if tema == "acak" else tema
        tokoh = None if tokoh == "acak" else tokoh
        if lagu_mod and tema in lagu_mod.KATEGORI and tokoh and tokoh.isdigit():
            daftar = lagu_mod.KATEGORI[tema][2]
            tokoh = daftar[int(tokoh) % len(daftar)]
            edit(pid, f"✅ Siap! {nama_tema(tema)} · lagu: <b>{html.escape(tokoh)}</b>")
            jalankan(tema, tokoh)
            return
        if lagu_mod and tema in ("anak",) + tuple(lagu_mod.KATEGORI):
            edit(pid, f"✅ Siap! {nama_tema(tema, '🎲 Lagu acak')} · ide lagu dipilih acak")
            jalankan(tema, None)
            return
        if tema in ("legenda", "wonogiri", "fakta", "kisah") and tokoh and tokoh.isdigit() and story:
            pilih = story.IDE[tema][int(tokoh) % len(story.IDE[tema])]
            tokoh = pilih.split(" | ")[0]
        edit(pid, f"✅ Siap! {nama_tema(tema)} · "
                  f"tokoh: <b>{html.escape(tokoh or 'giliran')}</b>")
        jalankan(tema, tokoh)
    elif data == "j:toggle":
        simpan(jadwal_aktif=not setelan()["jadwal_aktif"])
        menu_jadwal(pid)
    elif data == "j:auto" and mode_lagu():
        simpan(auto_yt=not setelan().get("auto_yt"))
        menu_jadwal(pid)
    elif data in ("j:auto", "j:auto_tt"):
        simpan(auto_post=not setelan()["auto_post"])
        (menu_jadwal if data == "j:auto" else menu_tiktok)(pid)
    elif data.startswith("kr:") and not kreasi:
        kirim("⚠️ Fitur kreasi belum aktif. Upload file kreasi.py terbaru ke GitHub.")
    elif data == "kr:foto":
        minta_foto()
    elif data == "kr:nama":
        kirim("✏️ Pilih tokoh yang mau diganti namanya:", tombol_ganti_nama())
    elif data == "kr:tema":
        tangani_teks("/tema")
    elif data == "kr:kelola":
        menu_kelola()
    elif data == "kr:batal":
        MENUNGGU.clear()
        edit(pid, "✖️ Dibatalkan.")
    elif data.startswith("kn:") and kreasi:
        k = karakter.cari(data[3:], tanpa_sementara=True)
        if not k:
            kirim("⚠️ Tokoh itu tidak ditemukan.")
        else:
            MENUNGGU.clear()
            MENUNGGU.update(aksi="nama", tokoh=k["nama"])
            kirim(f"✏️ Kirim <b>nama baru</b> untuk <b>{html.escape(k['nama'])}</b> (2–20 huruf):",
                  [[{"text": "✖️ Batal", "callback_data": "kr:batal"}]])
    elif data.startswith("kh:") and kreasi:
        nama = data[3:]
        kirim(f"🗑️ Karakter <b>{html.escape(nama)}</b> dihapus." if kreasi.hapus_karakter(nama)
              else "⚠️ Hanya karakter buatan sendiri yang bisa dihapus.")
    elif data.startswith("th:") and kreasi:
        kirim("🗑️ Tema dihapus." if kreasi.hapus_tema(data[3:]) else "⚠️ Tema tidak ditemukan.")
    elif data.startswith("tb:") and kreasi:
        if MENUNGGU.get("aksi") != "tema_dasar":
            kirim("⚠️ Langkah ini sudah kedaluwarsa. Mulai lagi dengan /tema")
        else:
            kode, pesan = kreasi.tambah_tema(MENUNGGU.get("nama"), MENUNGGU.get("deskripsi"), data[3:],
                                             _emoji_tema(MENUNGGU.get("nama", "")))
            MENUNGGU.clear()
            if kode:
                edit(pid, f"✅ {html.escape(pesan)}\nTema ini sekarang muncul di menu Buat Video dan di app.",
                     [[{"text": "🎬 Buat video tema ini", "callback_data": f"t:{kode}"[:64]}],
                      [{"text": "🗂️ Kelola kreasi", "callback_data": "kr:kelola"}]])
            else:
                edit(pid, f"⚠️ {html.escape(pesan)}")
    elif data == "j:buka":
        menu_jadwal()
    elif data == "st:buka":
        menu_status()
    elif data == "biaya":
        tangani_teks("/biaya")
    elif data.startswith("ms:"):
        tangani_teks("/mesinsuara " + data[3:])
    elif data == "cekgemini":
        import media
        kirim("🔄 Mengecek suara Gemini langsung ke Google...")
        if media.cek_suara_nyata():
            kirim("🟢 Suara Gemini <b>bisa dipakai</b>. Silakan bikin video lagi.",
                  [[{"text": "🔄 Buat lagi", "callback_data": "ulang"}]])
        else:
            kirim("🔴 Suara Gemini memang belum bisa dipakai.\n" + teks_status_kuota())
    elif data == "cadangan1":
        global cadangan_sekali
        cadangan_sekali = True
        if permintaan_terakhir:
            jalankan(*permintaan_terakhir)
        else:
            jalankan()
    elif data == "ulang":
        if permintaan_terakhir:
            jalankan(*permintaan_terakhir)
        else:
            jalankan()
    elif data == "lihat_log":
        isi = "\n".join(list(LOG)[-40:]) or "(belum ada catatan)"
        kirim("🧾 <b>Log terakhir</b> (jam server UTC):\n<pre>" + html.escape(isi[-3600:]) + "</pre>")
    elif data == "j:seri":
        simpan(mode_seri=not setelan().get("mode_seri"))
        menu_jadwal(pid)
    elif data.startswith("seri:"):
        f = config.DATA_DIR / "hasil" / (data[5:] + ".json")
        try:
            cerita = json.loads(f.read_text())
            seri = meta_seri(cerita, config.DATA_DIR / "hasil" / data[5:])
            kirim(f"📺 Oke, lanjut <b>{html.escape(seri['judul_seri'] or '')} - Part {seri['part'] + 1}</b>")
            jalankan(lanjutan=seri)
        except Exception:
            kirim("⚠️ Data cerita sebelumnya sudah terhapus (bot menyimpan 10 video terakhir).")
    elif data == "j:rek":
        simpan(jadwal=sorted(jadwal_rek()["harian"]), jadwal_tema=dict(jadwal_rek()["harian"]),
               jadwal_khusus=dict(jadwal_rek()["khusus"]), jadwal_aktif=True)
        kirim(teks_jadwal_rekomendasi() + "\n\n✅ Jadwal ini sudah dipasang.")
        menu_jadwal(pid)
    elif data.startswith("j:set:"):
        jam = []
        for j in data[6:].split(","):
            try:
                jam.append(datetime.strptime(j, "%H:%M").strftime("%H:%M"))
            except ValueError:
                pass
        if jam:
            simpan(jadwal=sorted(set(jam)), jadwal_tema={}, jadwal_khusus={})   # jam manual: tema acak
        menu_jadwal(pid)
    elif data == "tt:login":
        login_tiktok()
    elif data == "tt:privasi":
        s = setelan()
        simpan(privasi="PUBLIC_TO_EVERYONE" if s["privasi"] == "SELF_ONLY" else "SELF_ONLY")
        menu_tiktok(pid)
    elif data == "tt:up":
        p = setelan()["video_terakhir"]
        if p and (path := config.DATA_DIR / "hasil" / p.split("/")[-1]).exists():
            upload_bg(path)
        else:
            kirim("⚠️ Belum ada video. Buat dulu lewat 🎬 Buat Video.")
    elif data.startswith("stok:"):
        s_ = setelan()
        if data == "stok:auto":
            simpan(auto_stok=not s_.get("auto_stok"))
        elif data in ("stok:min", "stok:plus"):
            simpan(target_stok=max(0, min(40, int(s_.get("target_stok") or 6) + (1 if data == "stok:plus" else -1))))
        elif data == "stok:rekam":
            isi_stok_otomatis(paksa=True)
            kirim("🎙️ Merekam stok suara di belakang. Nanti ada kabar kalau sudah bertambah.")
        tangani_teks("/stok")
    elif data == "fb:auto":
        simpan(auto_fb=not setelan().get("auto_fb"))
        menu_facebook()
    elif data == "fb:up":
        p = setelan()["video_terakhir"]
        if p and (path := config.DATA_DIR / "hasil" / p.split("/")[-1]).exists():
            upload_fb_bg(path)
        else:
            kirim("⚠️ Belum ada video. Buat dulu lewat 🎬 Buat Video.")
    elif data.startswith("f:"):
        path = config.DATA_DIR / "hasil" / data[2:]
        if path.exists():
            upload_fb_bg(path)
        else:
            kirim("⚠️ File video sudah tidak ada di server.")
    elif data.startswith("u:"):
        path = config.DATA_DIR / "hasil" / data[2:]
        if path.exists():
            upload_bg(path)
        else:
            kirim("⚠️ File video sudah terhapus (bot hanya menyimpan 10 video terakhir).")


# ================================================================ UTAMA
def main():
    print("Bot jalan...")
    api("deleteWebhook")
    pasang_menu()
    kirim(f"✅ <b>Bot aktif.</b> Proyek: <b>{PROYEK_NAMA[proyek_aktif()]}</b> "
          "(ganti lewat /proyek)\nTekan tombol di bawah 👇", keyboard_bawah=True)
    terhenti = setelan().get("sedang_proses")
    if terhenti:
        simpan(sedang_proses="")
        kirim(f"⚠️ Video yang mulai dibuat jam {terhenti} <b>terhenti</b> karena bot di-restart "
              "(biasanya karena ada file baru di-upload ke GitHub). Silakan buat ulang 👇")
    if GAGAL_MUAT:
        kirim("⚠️ Ada file yang hilang/rusak, bot belum bisa bikin video:\n"
              f"<code>{html.escape(GAGAL_MUAT[:500])}</code>")
    threading.Thread(target=pantau_kuota, daemon=True).start()   # kabari saat suara/latar siap lagi
    offset = None
    konflik_dilapor = [False]
    konflik_mulai = [0]
    while True:
        try:
            cek_jadwal()
            r = requests.get(f"{TG}/getUpdates", timeout=40, params={
                "timeout": 25, "offset": offset,
                "allowed_updates": json.dumps(["message", "callback_query"])}).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                try:
                    if "callback_query" in u:
                        cq = u["callback_query"]
                        if str(cq["from"]["id"]) == str(config.ADMIN_CHAT_ID):
                            tangani_tombol(cq)
                        continue
                    msg = u.get("message") or {}
                    if str(msg.get("chat", {}).get("id")) != str(config.ADMIN_CHAT_ID):
                        continue  # abaikan orang lain
                    foto_id = None
                    if msg.get("photo"):
                        foto_id = msg["photo"][-1]["file_id"]       # ukuran terbesar
                    elif str((msg.get("document") or {}).get("mime_type", "")).startswith("image/"):
                        foto_id = msg["document"]["file_id"]
                    if foto_id:
                        MENUNGGU.clear()
                        kirim("📸 Foto diterima! Membuat karakter… (±30 detik)")
                        threading.Thread(target=proses_foto, args=(foto_id, msg.get("caption")), daemon=True).start()
                    elif msg.get("web_app_data"):
                        tangani_app(msg["web_app_data"].get("data", ""))
                    elif msg.get("text"):
                        tangani_teks(msg["text"])
                except Exception as e:
                    traceback.print_exc()
                    kirim(f"❌ Error: {html.escape(repr(e)[:600])}")
            if not r.get("ok", True):
                print("getUpdates:", r, flush=True)
                if r.get("error_code") == 409:
                    if not konflik_mulai[0]:
                        konflik_mulai[0] = time.time()
                    elif time.time() - konflik_mulai[0] > 180 and not konflik_dilapor[0]:
                        konflik_dilapor[0] = True
                        kirim("🚨 <b>Ada bot lain yang TERUS berjalan dengan token ini</b> (sudah >3 menit).\n"
                              "Pesanmu bisa diambil bot yang lain, jadi video tidak jadi.\n\n"
                              "Cek di Railway: apakah ada <b>2 service/project</b> yang memakai "
                              "TELEGRAM_TOKEN yang sama? Hapus/stop salah satunya. "
                              "Atau buat token baru di @BotFather (/revoke) lalu pasang di Railway.")
                time.sleep(3)
            else:
                konflik_mulai[0] = 0
        except Exception:
            traceback.print_exc()
            time.sleep(5)


if __name__ == "__main__":
    main()
