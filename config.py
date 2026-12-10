"""Semua pengaturan dibaca dari Environment Variables (Railway > Variables)."""
import os
from pathlib import Path


def env(name, default=""):
    return os.getenv(name, default).strip()


# --- Telegram ---
TELEGRAM_TOKEN = env("TELEGRAM_TOKEN")
ADMIN_CHAT_ID = env("ADMIN_CHAT_ID")  # chat id kamu, hanya kamu yang bisa perintah bot

# --- AI naskah (Google Gemini, ada kuota gratis di aistudio.google.com) ---
GEMINI_API_KEY = env("GEMINI_API_KEY")
ELEVENLABS_API_KEY = env("ELEVENLABS_API_KEY")   # nyanyian lagu anak (ElevenLabs Music)
NAMA_CHANNEL_ANAK = env("NAMA_CHANNEL_ANAK", "")   # nama channel lagu anak (watermark & sampul)
PROYEK = env("PROYEK", "cerita").lower()   # proyek awal: "cerita" (kartun TikTok) / "lagu" (lagu anak); bisa diganti lewat /proyek
YT_CLIENT_ID = env("YT_CLIENT_ID")          # Google OAuth client (jenis: TV & perangkat input terbatas)
YT_CLIENT_SECRET = env("YT_CLIENT_SECRET")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-3.5-flash")  # kalau tidak ada, bot cari otomatis

# --- AI gambar ---
# "auto" = pakai yang kuncinya ada: cloudflare (gratis ~130 gambar/hari) -> replicate -> pollinations
IMAGE_PROVIDER = env("IMAGE_PROVIDER", "auto")
CF_ACCOUNT_ID = env("CF_ACCOUNT_ID")
CF_API_TOKEN = env("CF_API_TOKEN")
CF_BERBAYAR = env("CF_BERBAYAR", "0").lower() in ("1", "true", "ya", "on")   # Cloudflare Workers Paid
CF_STEPS = int(env("CF_STEPS", "8" if CF_BERBAYAR else "6"))  # 4-8, makin tinggi makin bagus
POLLINATIONS_TOKEN = env("POLLINATIONS_TOKEN")
REPLICATE_API_TOKEN = env("REPLICATE_API_TOKEN")
FB_PAGE_ID = env("FB_PAGE_ID")          # Facebook Page untuk upload Reels
FB_PAGE_TOKEN = env("FB_PAGE_TOKEN")    # Page Access Token (long-lived)
FB_AUTO_POST = env("FB_AUTO_POST", "0") == "1"
HF_TOKEN = env("HF_TOKEN")          # Hugging Face (gratis) - cadangan AI gambar
HF_MODEL = env("HF_MODEL", "black-forest-labs/FLUX.1-schnell")

# --- Suara narator (edge-tts, gratis) ---
SUARA = env("SUARA", "id-ID-ArdiNeural")  # atau id-ID-GadisNeural (perempuan)
KECEPATAN_SUARA = env("KECEPATAN_SUARA", "+0%")
# Mesin suara proyek CERITA:
#   "elevenlabs" = suara ekspresif tiap karakter dari ElevenLabs v3 (pakai ELEVENLABS_API_KEY)
#   "gemini"     = suara ekspresif Gemini (pakai GEMINI_API_KEY)
#   "edge"       = suara biasa (gratis)
# Bawaan: Gemini. Bisa diganti di bot: /mesinsuara
MESIN_SUARA = env("MESIN_SUARA", "gemini").lower()   # bawaan: suara Gemini (AI Studio berbayar)
ELEVENLABS_TTS_MODEL = env("ELEVENLABS_TTS_MODEL", "eleven_v3")   # v3 = paling ekspresif (audio tag emosi)
# (opsional) suara pilihan sendiri per tokoh, JSON: {"Raka": "voice_id", "Narator": "voice_id"}
ELEVENLABS_SUARA = env("ELEVENLABS_SUARA")
# 1 = suara tiap tokoh dikloning dari suara Gemini-nya (sekali saja) supaya sama seperti Gemini
KLON_GEMINI = env("KLON_GEMINI", "1") != "0"
GEMINI_TTS_MODEL = env("GEMINI_TTS_MODEL")  # kosong = dipilih otomatis
# Gemini berbayar (billing aktif): tiap kalimat direkam sendiri (lebih ekspresif & akurat), 3 sekaligus,
# pakai model TTS Pro dulu kalau ada
GEMINI_BERBAYAR = env("GEMINI_BERBAYAR", "1")
# Berbayar: naskah cerita ditulis model Gemini PRO (lebih pintar bercerita, alur lebih nyambung). 0 = flash saja
GEMINI_PRO_CERITA = env("GEMINI_PRO_CERITA", "1") != "0".lower() in ("1", "true", "ya", "on")

# --- Video ---
MIN_DETIK = int(env("MIN_DETIK", "90"))
RESOLUSI_ASLI = env("RESOLUSI_ASLI", "1") != "0"   # 1 = render langsung 1080p (tajam); 0 = render 720p lalu diperbesar (lebih cepat)
RENDER_PROSES = int(env("RENDER_PROSES", "4"))   # maksimal proses render sekaligus (dibatasi jumlah CPU)
STOK_SUARA = int(env("STOK_SUARA", "6"))   # target stok naskah bersuara Gemini (direkam otomatis saat kuota ada)  # minimal 1 menit 30 detik
TEMA = [t.strip() for t in env("TEMA", "horor,lucu").split(",") if t.strip()]

# --- Jadwal otomatis (WIB) ---
JADWAL = [j.strip() for j in env("JADWAL", "12:00,19:00").split(",") if j.strip()]
ZONA_WAKTU = env("ZONA_WAKTU", "Asia/Jakarta")

# --- TikTok ---
TIKTOK_CLIENT_KEY = env("TIKTOK_CLIENT_KEY")
TIKTOK_CLIENT_SECRET = env("TIKTOK_CLIENT_SECRET")
TIKTOK_REDIRECT_URI = env("TIKTOK_REDIRECT_URI")
# Sebelum app lolos audit TikTok WAJIB SELF_ONLY (privat).
# Setelah lolos audit ganti ke PUBLIC_TO_EVERYONE.
TIKTOK_PRIVACY = env("TIKTOK_PRIVACY", "SELF_ONLY")
TIKTOK_AUTO_POST = env("TIKTOK_AUTO_POST", "0") == "1"

# --- Folder data (pasang Railway Volume di /data supaya token tidak hilang) ---
DATA_DIR = Path(env("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
MUSIK_DIR = Path(env("MUSIK_DIR", "./musik"))
# Cuplikan klimaks 2 detik di awal video. MATI secara bawaan: penonton merasakannya sebagai "awal video
# kepotong" (kalimat dipotong lalu layar gelap). Video langsung mulai dari adegan 1 + judul besar.
HOOK_PEMBUKA = env("HOOK_PEMBUKA", "0") == "1"
EDITOR_AI = env("EDITOR_AI", "1") == "1"   # naskah diperiksa & dirapikan AI kedua sebelum dianimasikan
MUSIK_OTOMATIS = env("MUSIK_OTOMATIS", "1") == "1"   # musik latar buatan bot kalau folder musik kosong
NAMA_CHANNEL = env("NAMA_CHANNEL")                   # contoh: @dragonkartun (watermark di video)
FONT_DIR = env("FONT_DIR", "/usr/share/fonts/truetype/dejavu")

# Alamat aplikasi mini (layar app di Telegram). Kosongkan untuk menyembunyikan tombol "📱 Buka App".
MINIAPP_URL = os.getenv("MINIAPP_URL", "https://sheanbot.com/Botvideotiktok/app.html")
