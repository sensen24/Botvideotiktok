"""Bot Telegram + jadwal otomatis: bikin video kartun AI lalu posting ke TikTok."""
import json
import threading
import time
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

import config
import karakter
import pipeline
import tiktok

TG = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}"
STATE = config.DATA_DIR / "state.json"
kunci = threading.Lock()


# ---------------- Telegram ----------------
def kirim(teks):
    try:
        requests.post(f"{TG}/sendMessage", timeout=30, data={
            "chat_id": config.ADMIN_CHAT_ID, "text": teks[:4000],
            "disable_web_page_preview": True})
    except Exception:
        traceback.print_exc()


def kirim_video(path, caption):
    if path.stat().st_size > 49 * 1024 * 1024:
        kirim("Video lebih dari 50MB, tidak bisa dikirim lewat Telegram (tetap diproses ke TikTok).")
        return
    with open(path, "rb") as f:
        requests.post(f"{TG}/sendVideo", timeout=300,
                      data={"chat_id": config.ADMIN_CHAT_ID, "caption": caption[:1000],
                            "supports_streaming": "true"},
                      files={"video": (path.name, f, "video/mp4")})


# ---------------- Proses utama ----------------
def proses(tema=None, tokoh=None):
    if not kunci.acquire(blocking=False):
        kirim("⏳ Masih ada video yang sedang dibuat, tunggu selesai dulu ya.")
        return
    try:
        kirim(f"🎬 Mulai bikin video {tema or '(tema acak)'}... (3-10 menit)")
        path, cerita = pipeline.buat_video(tema, lapor=kirim, nama_tokoh=tokoh)
        kirim_video(path, f"{cerita['judul']}\n\n{cerita['caption']}")
        if config.TIKTOK_AUTO_POST and tiktok.sudah_login():
            kirim("📤 Upload ke TikTok...")
            kirim(tiktok.upload(path, cerita["caption"]))
        elif config.TIKTOK_AUTO_POST:
            kirim("⚠️ TikTok belum login. Ketik /login_tiktok")
    except Exception as e:
        traceback.print_exc()
        kirim(f"❌ Gagal: {e}")
    finally:
        kunci.release()


def jalankan(tema=None, tokoh=None):
    threading.Thread(target=proses, args=(tema, tokoh), daemon=True).start()


# ---------------- Jadwal ----------------
def _baca_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def cek_jadwal():
    sekarang = datetime.now(ZoneInfo(config.ZONA_WAKTU))
    jam = sekarang.strftime("%H:%M")
    kunci_jadwal = sekarang.strftime("%Y-%m-%d ") + jam
    st = _baca_state()
    if jam in config.JADWAL and st.get("terakhir") != kunci_jadwal:
        st["terakhir"] = kunci_jadwal
        STATE.write_text(json.dumps(st))
        jalankan()


# ---------------- Perintah ----------------
BANTUAN = """🤖 Bot Video Kartun AI
/buat - bikin video sekarang (tema acak)
/buat horor | /buat lucu | /buat horor-lucu
/buat horor Sari - pilih tema + tokoh utama
/karakter - lihat 10 karakter
/login_tiktok - hubungkan akun TikTok
/kode <link> - kirim link setelah login TikTok
/status - lihat pengaturan"""


def tangani(teks):
    bagian = teks.strip().split(maxsplit=1)
    cmd = bagian[0].split("@")[0].lower()
    arg = bagian[1].strip() if len(bagian) > 1 else ""

    if cmd in ("/start", "/help"):
        kirim(BANTUAN)
    elif cmd == "/buat":
        tema, tokoh = None, []
        for kata in arg.split():
            if kata.lower() in ("horor", "lucu", "horor-lucu"):
                tema = kata.lower()
            else:
                tokoh.append(kata)
        jalankan(tema, " ".join(tokoh) or None)
    elif cmd == "/karakter":
        kirim("🎭 10 Karakter:\n" + karakter.daftar_teks())
    elif cmd == "/login_tiktok":
        if not (config.TIKTOK_CLIENT_KEY and config.TIKTOK_CLIENT_SECRET and config.TIKTOK_REDIRECT_URI):
            kirim("⚠️ Isi dulu di Railway > Variables:\nTIKTOK_CLIENT_KEY\nTIKTOK_CLIENT_SECRET\n"
                  "TIKTOK_REDIRECT_URI\n\nDidapat dari developers.tiktok.com (lihat README).")
            return
        kirim("1) Buka link ini, login & izinkan:\n" + tiktok.link_login() +
              "\n\n2) Setelah diarahkan ke halaman lain, salin SELURUH link di address bar, "
              "lalu kirim ke sini: /kode <link>")
    elif cmd == "/kode":
        try:
            tiktok.tukar_kode(arg)
            kirim("✅ Akun TikTok terhubung!")
        except Exception as e:
            kirim(f"❌ {e}")
    elif cmd == "/status":
        kirim(f"Jadwal: {', '.join(config.JADWAL)} ({config.ZONA_WAKTU})\n"
              f"Tema: {', '.join(config.TEMA)}\nMin durasi: {config.MIN_DETIK} detik\n"
              f"Gambar: {config.IMAGE_PROVIDER}\nSuara: {config.SUARA}\n"
              f"Auto post TikTok: {'ON' if config.TIKTOK_AUTO_POST else 'OFF'} "
              f"({config.TIKTOK_PRIVACY})\nTikTok login: {'ya' if tiktok.sudah_login() else 'belum'}")


def main():
    print("Bot jalan...")
    kirim("✅ Bot video kartun aktif. Ketik /help")
    offset = None
    while True:
        try:
            cek_jadwal()
            r = requests.get(f"{TG}/getUpdates", timeout=40,
                             params={"timeout": 25, "offset": offset}).json()
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                if str(msg.get("chat", {}).get("id")) != str(config.ADMIN_CHAT_ID):
                    continue  # abaikan orang lain
                if msg.get("text", "").startswith("/"):
                    tangani(msg["text"])
        except Exception:
            traceback.print_exc()
            time.sleep(5)


if __name__ == "__main__":
    main()
