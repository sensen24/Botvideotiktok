"""Bot Telegram: menu profesional + jadwal otomatis bikin video animasi + upload TikTok."""
import html
import json
import threading
import time
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

import config
import karakter
import tiktok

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

TEMA_NAMA = {"horor": "👻 Horor", "lucu": "😂 Lucu", "horor-lucu": "🤡 Horor Lucu",
             "legenda": "📜 Legenda", "wonogiri": "🏚️ Horor Wonogiri"}
PRIVASI_NAMA = {"SELF_ONLY": "🔒 Privat (hanya saya)", "PUBLIC_TO_EVERYONE": "🌍 Publik",
                "MUTUAL_FOLLOW_FRIENDS": "👥 Teman", "FOLLOWER_OF_CREATOR": "👤 Follower"}


# ================================================================ PENGATURAN
def setelan():
    dasar = {"auto_post": config.TIKTOK_AUTO_POST, "jadwal": config.JADWAL, "jadwal_aktif": True,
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
        data["reply_markup"] = MENU_BAWAH
    return api("sendMessage", **data)


def edit(pesan_id, teks, tombol=None):
    data = {"chat_id": config.ADMIN_CHAT_ID, "message_id": pesan_id, "text": teks[:4000],
            "parse_mode": "HTML", "disable_web_page_preview": True}
    if tombol:
        data["reply_markup"] = {"inline_keyboard": tombol}
    r = api("editMessageText", **data)
    if not r.get("ok"):
        kirim(teks, tombol)


def lapor(teks):
    print("LAPOR:", teks, flush=True)
    kirim(html.escape(teks))


def kirim_video(path, caption, tombol):
    """Kirim video tegak 9:16 penuh (ukuran & thumbnail dikirim supaya Telegram tidak salah tampil)."""
    if path.stat().st_size > 49 * 1024 * 1024:
        kirim("⚠️ Video lebih dari 50MB, tidak bisa dikirim lewat Telegram.", tombol)
        return
    import subprocess
    thumb = path.with_suffix(".jpg")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.5", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=320:568", str(thumb)])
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
                                "width": 1080, "height": 1920, "duration": lama,
                                "supports_streaming": "true",
                                "reply_markup": json.dumps({"inline_keyboard": tombol})})
        if not r.json().get("ok"):
            kirim(f"⚠️ Gagal kirim video: {html.escape(r.text[:300])}", tombol)
    finally:
        for f in files.values():
            f[1].close()
        thumb.unlink(missing_ok=True)


# ================================================================ MENU
MENU_BAWAH = {
    "keyboard": [
        [{"text": "🎬 Buat Video"}],
        [{"text": "👻 Horor"}, {"text": "😂 Lucu"}, {"text": "🤡 Horor Lucu"}],
        [{"text": "📜 Legenda Indonesia"}, {"text": "🏚️ Horor Wonogiri"}],
        [{"text": "🎭 Karakter"}, {"text": "⏰ Jadwal"}],
        [{"text": "📤 TikTok"}, {"text": "📊 Status"}, {"text": "❓ Bantuan"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Pilih menu di bawah 👇",
}

PERINTAH = [
    ("start", "🏠 Menu utama"),
    ("buat", "🎬 Buat video baru"),
    ("horor", "👻 Video horor"),
    ("lucu", "😂 Video lucu"),
    ("hororlucu", "🤡 Video horor lucu"),
    ("legenda", "📜 Legenda Indonesia"),
    ("wonogiri", "🏚️ Horor Wonogiri (mitos asli)"),
    ("karakter", "🎭 Daftar karakter"),
    ("jadwal", "⏰ Atur jadwal otomatis"),
    ("tiktok", "📤 Akun & upload TikTok"),
    ("status", "📊 Status bot"),
    ("bantuan", "❓ Cara pakai"),
    ("log", "🧾 Lihat catatan error"),
]


def pasang_menu():
    api("setMyCommands", commands=[{"command": c, "description": d} for c, d in PERINTAH])
    api("setChatMenuButton", chat_id=int(config.ADMIN_CHAT_ID), menu_button={"type": "commands"})
    api("setMyDescription", description="Bot pembuat video animasi kartun horor & lucu otomatis, "
                                        "lengkap dengan upload ke TikTok.")
    api("setMyShortDescription", short_description="🎬 Video animasi kartun otomatis → TikTok")


def menu_utama():
    s = setelan()
    kirim("🎬 <b>Studio Video Kartun AI</b>\n\n"
          "Bikin video animasi kartun <b>horor</b> & <b>lucu</b> (±1,5–2 menit) otomatis, "
          "lalu upload ke TikTok.\n\n"
          f"⏰ Jadwal: <b>{', '.join(s['jadwal']) or '-'}</b> "
          f"({'aktif' if s['jadwal_aktif'] else 'mati'})\n"
          f"📤 Auto upload TikTok: <b>{'ON' if s['auto_post'] else 'OFF'}</b>\n\n"
          "Pakai tombol di bawah 👇 atau tombol <b>Menu</b> di kiri.", keyboard_bawah=True)


def tombol_tema():
    return [[{"text": n, "callback_data": f"t:{k}"}] for k, n in TEMA_NAMA.items()] + \
           [[{"text": "🎲 Tema acak", "callback_data": "t:acak"}]]


def tombol_legenda(tema="legenda"):
    baris = []
    ikon = "📜" if tema == "legenda" else "🏚️"
    for i, ide in enumerate(story.IDE[tema] if story else []):
        nama = ide.split(" | ")[0].split(" - ")[0].split(" (")[0]
        baris.append([{"text": f"{ikon} {nama}"[:60], "callback_data": f"k:{tema}:{i}"}])
    baris.append([{"text": "🎲 Acak", "callback_data": f"k:{tema}:acak"}])
    baris.append([{"text": "⬅️ Kembali", "callback_data": "menu:buat"}])
    return baris


def tombol_karakter(tema):
    if tema in ("legenda", "wonogiri"):
        return tombol_legenda(tema)
    baris, isi = [], []
    for k in karakter.KARAKTER:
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
    teks = "🎭 <b>10 Karakter</b>\n\n" + "\n".join(
        f"• <b>{k['nama']}</b> — {html.escape(k['sifat'])}" for k in karakter.KARAKTER)
    teks += "\n\nPilih karakter untuk jadi <b>tokoh utama</b> video berikutnya:"
    kirim(teks, tombol_karakter("acak")[:-1])


def menu_jadwal(pesan_id=None):
    s = setelan()
    teks = ("⏰ <b>Jadwal Otomatis</b> (WIB)\n\n"
            f"Jam: <b>{', '.join(s['jadwal']) or '-'}</b>\n"
            f"Status: <b>{'✅ Aktif' if s['jadwal_aktif'] else '⛔ Mati'}</b>\n"
            f"Auto upload TikTok: <b>{'✅ ON' if s['auto_post'] else '⛔ OFF'}</b>\n"
            f"Mode seri: <b>{'✅ ON' if s.get('mode_seri') else '⛔ OFF'}</b> "
            "(jadwal melanjutkan cerita jadi Part 1, 2, 3)\n\n"
            "Ubah jam: kirim <code>/jadwal 08:00,12:00,19:00</code>")
    tombol = [
        [{"text": "⛔ Matikan jadwal" if s["jadwal_aktif"] else "✅ Aktifkan jadwal",
          "callback_data": "j:toggle"}],
        [{"text": "📤 Auto upload: OFF" if s["auto_post"] else "📤 Auto upload: ON",
          "callback_data": "j:auto"}],
        [{"text": "🕗 2x sehari (12, 19)", "callback_data": "j:set:12:00,19:00"},
         {"text": "🕗 3x sehari", "callback_data": "j:set:08:00,12:00,19:00"}],
        [{"text": "🕗 5x sehari", "callback_data": "j:set:07:00,10:00,13:00,17:00,20:00"}],
        [{"text": "📺 Mode seri: ON (Part 1-3)" if s.get("mode_seri") else "📺 Mode seri: OFF",
          "callback_data": "j:seri"}],
    ]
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


def menu_status():
    s = setelan()
    sibuk = (f"⏳ sedang membuat video (mulai {s.get('sedang_proses') or '?'})"
             if kunci_buat.locked() else "✅ siap")
    kirim("📊 <b>Status</b>\n\n"
          f"Bot: <b>{sibuk}</b>\n"
          f"Jadwal: {', '.join(s['jadwal'])} ({'aktif' if s['jadwal_aktif'] else 'mati'})\n"
          f"Tema acak dari: {', '.join(config.TEMA)}\n"
          f"Durasi minimal: {config.MIN_DETIK} detik\n"
          f"TikTok: {'login ✅' if tiktok.sudah_login() else 'belum login'} · "
          f"auto upload {'ON' if s['auto_post'] else 'OFF'} · {s['privasi']}")


BANTUAN = ("❓ <b>Cara pakai</b>\n\n"
           "1️⃣ Tekan <b>🎬 Buat Video</b> → pilih tema → pilih karakter.\n"
           "2️⃣ Tunggu 3–10 menit, video dikirim ke sini.\n"
           "3️⃣ Tekan <b>📤 Upload ke TikTok</b> di bawah video, atau nyalakan auto upload.\n\n"
           "⏰ <b>Jadwal</b>: bot bikin & upload video sendiri di jam yang kamu atur.\n"
           "📤 <b>TikTok</b>: login sekali, lalu bot bisa upload otomatis.\n\n"
           "Perintah cepat:\n<code>/buat horor Sari</code> — tema + tokoh utama\n"
           "<code>/jadwal 08:00,19:00</code> — ubah jam jadwal")


# ================================================================ PROSES
def meta_seri(cerita, path):
    return {"judul_seri": cerita.get("judul_seri") or cerita.get("judul"), "ringkasan": cerita.get("ringkasan", ""),
            "part": cerita.get("part", 1), "tema": cerita.get("tema"), "utama": cerita.get("utama"),
            "file": path.name}


def proses(tema=None, tokoh=None, dari_jadwal=False, lanjutan=None):
    if GAGAL_MUAT:
        kirim("❌ Bot belum bisa bikin video karena ada file yang hilang/rusak di GitHub:\n"
              f"<code>{html.escape(GAGAL_MUAT[:500])}</code>\n\nUpload ulang semua file terbaru.")
        return
    if not kunci_buat.acquire(blocking=False):
        kirim("⏳ Masih ada video yang sedang dibuat, tunggu selesai dulu ya.")
        return
    try:
        simpan(sedang_proses=datetime.now(ZoneInfo(config.ZONA_WAKTU)).strftime("%H:%M"))
        label = TEMA_NAMA.get(tema, "🎲 tema acak")
        if lanjutan:
            label = f"📺 {lanjutan.get('judul_seri')} - Part {int(lanjutan.get('part', 1)) + 1}"
            tokoh = None
        kirim(f"🎬 Mulai bikin video <b>{html.escape(label)}</b>"
              f"{' · ' + html.escape(tokoh) if tokoh else ''}"
              f"{' (jadwal otomatis)' if dari_jadwal else ''}\nEstimasi 3–10 menit…")
        path, cerita = pipeline.buat_video(tema, lapor=lapor, nama_tokoh=tokoh, lanjutan=lanjutan)
        simpan(video_terakhir=str(path), seri_terakhir=meta_seri(cerita, path))
        caption_tt = cerita["caption"]
        (path.parent / (path.name + ".caption")).write_text(caption_tt)
        tombol = [[{"text": "📤 Upload ke TikTok", "callback_data": f"u:{path.name}"[:64]}]]
        if cerita.get("part", 1) < 3:
            tombol.append([{"text": f"📺 Lanjut Part {cerita.get('part', 1) + 1}",
                            "callback_data": f"seri:{path.name}"[:64]}])
        tombol.append([{"text": "🔁 Buat cerita baru (tema sama)", "callback_data": f"t:{cerita['tema']}"}])
        kirim_video(path, f"🎬 {cerita['judul']}\n\n{caption_tt}", tombol)
        if setelan()["auto_post"]:
            upload(path)
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Gagal: {html.escape(str(e)[:800])}")
    finally:
        simpan(sedang_proses="")
        kunci_buat.release()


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


def upload_bg(path):
    threading.Thread(target=upload, args=(path,), daemon=True).start()


# ================================================================ JADWAL
def cek_jadwal():
    s = setelan()
    if not s["jadwal_aktif"]:
        return
    now = datetime.now(ZoneInfo(config.ZONA_WAKTU))
    jam = now.strftime("%H:%M")
    kunci = now.strftime("%Y-%m-%d ") + jam
    if jam in s["jadwal"] and s["terakhir_jadwal"] != kunci:
        simpan(terakhir_jadwal=kunci)
        seri = s.get("seri_terakhir") or {}
        if s.get("mode_seri") and seri and int(seri.get("part", 1)) < 3:
            jalankan(dari_jadwal=True, lanjutan=seri)   # lanjutkan cerita bersambung
        else:
            jalankan(dari_jadwal=True)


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
    t = teks.strip()
    low = t.lower()
    if "code=" in t and "http" in t:  # link balikan login TikTok
        try:
            tiktok.tukar_kode(t)
            kirim("✅ Akun TikTok terhubung!")
            menu_tiktok()
        except Exception as e:
            kirim(f"❌ {html.escape(str(e)[:500])}")
        return

    bagian = t.split(maxsplit=1)
    cmd = bagian[0].split("@")[0].lower()
    arg = bagian[1].strip() if len(bagian) > 1 else ""

    if cmd in ("/start", "/menu") or low == "🏠 menu":
        menu_utama()
    elif cmd == "/buat" and arg:
        tema, tokoh = None, []
        for kata in arg.split():
            if kata.lower() in TEMA_NAMA:
                tema = kata.lower()
            else:
                tokoh.append(kata)
        jalankan(tema, " ".join(tokoh) or None)
    elif cmd == "/buat" or low == "🎬 buat video":
        kirim("🎬 <b>Buat video baru</b>\nPilih tema:", tombol_tema())
    elif cmd == "/horor" or low == "👻 horor":
        kirim("👻 Pilih tokoh utama:", tombol_karakter("horor"))
    elif cmd == "/lucu" or low == "😂 lucu":
        kirim("😂 Pilih tokoh utama:", tombol_karakter("lucu"))
    elif cmd == "/legenda" or low == "📜 legenda indonesia":
        kirim("📜 <b>Legenda Indonesia</b>\nPilih cerita (tokohnya dibuat khusus sesuai legenda):",
              tombol_legenda())
    elif cmd == "/wonogiri" or low == "🏚️ horor wonogiri":
        kirim("🏚️ <b>Horor Wonogiri</b>\nCerita seram berdasarkan mitos & tempat angker asli Wonogiri. "
              "Pilih tempat:", tombol_legenda("wonogiri"))
    elif cmd == "/hororlucu" or low == "🤡 horor lucu":
        kirim("🤡 Pilih tokoh utama:", tombol_karakter("horor-lucu"))
    elif cmd == "/karakter" or low == "🎭 karakter":
        menu_karakter()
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
        tangani_teks(arg)
    elif cmd == "/status" or low == "📊 status":
        menu_status()
    elif cmd == "/log":
        isi = "\n".join(list(LOG)[-40:]) or "(belum ada catatan)"
        kirim("🧾 <b>Log terakhir</b> (jam server UTC):\n<pre>" + html.escape(isi[-3600:]) + "</pre>")
    elif cmd in ("/bantuan", "/help") or low == "❓ bantuan":
        kirim(BANTUAN)
    else:
        kirim("Pilih menu di bawah 👇", keyboard_bawah=True)


def tangani_tombol(cq):
    data = cq.get("data", "")
    pid = cq["message"]["message_id"]
    api("answerCallbackQuery", callback_query_id=cq["id"])

    if data == "menu:buat":
        edit(pid, "🎬 <b>Buat video baru</b>\nPilih tema:", tombol_tema())
    elif data.startswith("t:"):
        tema = data[2:]
        edit(pid, f"{TEMA_NAMA.get(tema, '🎲 Tema acak')}\n"
                  f"{'Pilih cerita:' if tema in ('legenda', 'wonogiri') else 'Pilih tokoh utama:'}", tombol_karakter(tema))
    elif data.startswith("k:"):
        _, tema, tokoh = data.split(":", 2)
        tema = None if tema == "acak" else tema
        tokoh = None if tokoh == "acak" else tokoh
        if tema in ("legenda", "wonogiri") and tokoh and tokoh.isdigit() and story:
            pilih = story.IDE[tema][int(tokoh) % len(story.IDE[tema])]
            tokoh = pilih.split(" | ")[0]
        edit(pid, f"✅ Siap! {TEMA_NAMA.get(tema, '🎲 Tema acak')} · "
                  f"tokoh: <b>{html.escape(tokoh or 'giliran')}</b>")
        jalankan(tema, tokoh)
    elif data == "j:toggle":
        simpan(jadwal_aktif=not setelan()["jadwal_aktif"])
        menu_jadwal(pid)
    elif data in ("j:auto", "j:auto_tt"):
        simpan(auto_post=not setelan()["auto_post"])
        (menu_jadwal if data == "j:auto" else menu_tiktok)(pid)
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
    elif data.startswith("j:set:"):
        simpan(jadwal=data[6:].split(","))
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
    kirim("✅ <b>Bot video kartun aktif (v3 legenda).</b>\nTekan tombol di bawah 👇", keyboard_bawah=True)
    terhenti = setelan().get("sedang_proses")
    if terhenti:
        simpan(sedang_proses="")
        kirim(f"⚠️ Video yang mulai dibuat jam {terhenti} <b>terhenti</b> karena bot di-restart "
              "(biasanya karena ada file baru di-upload ke GitHub). Silakan buat ulang 👇")
    if GAGAL_MUAT:
        kirim("⚠️ Ada file yang hilang/rusak, bot belum bisa bikin video:\n"
              f"<code>{html.escape(GAGAL_MUAT[:500])}</code>")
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
                    if msg.get("text"):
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
