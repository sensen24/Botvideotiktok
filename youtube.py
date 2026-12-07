"""Upload video ke YouTube (YouTube Data API v3) dengan login sekali lewat kode (device flow).

Yang dibutuhkan di Railway > Variables:
  YT_CLIENT_ID, YT_CLIENT_SECRET = OAuth client jenis "TVs and Limited Input devices" dari
  console.cloud.google.com (aktifkan "YouTube Data API v3" di project yang sama).

Catatan penting dari Google: project API yang BELUM lolos audit hanya bisa mengunggah video sebagai
PRIVATE. Setelah lolos audit (formulir "YouTube API Services - Audit and Quota Extension"), video bisa
langsung publik. Sambil menunggu, bot tetap upload (private) dan kamu tinggal ubah ke Publik di YouTube Studio.

Semua video ditandai "Dibuat untuk anak-anak" (selfDeclaredMadeForKids) sesuai aturan COPPA YouTube.
"""
import json
import threading
import time

import requests

import config

TOKEN = config.DATA_DIR / "youtube_token.json"
SCOPE = "https://www.googleapis.com/auth/youtube"
_login = {}


def siap():
    return bool(config.YT_CLIENT_ID and config.YT_CLIENT_SECRET)


def sudah_login():
    try:
        return bool(json.loads(TOKEN.read_text()).get("refresh_token"))
    except Exception:
        return False


def mulai_login(kabari):
    """Minta kode login. kabari(teks) dipanggil saat kode siap & saat login selesai/gagal."""
    if not siap():
        raise RuntimeError("Isi YT_CLIENT_ID dan YT_CLIENT_SECRET di Railway › Variables dulu.")
    r = requests.post("https://oauth2.googleapis.com/device/code", timeout=30,
                      data={"client_id": config.YT_CLIENT_ID, "scope": SCOPE})
    d = r.json()
    if r.status_code != 200:
        raise RuntimeError(f"Google menolak: {d.get('error_description') or d.get('error') or r.text[:200]}")
    kabari(f"🔑 <b>Login YouTube</b>\n\n1. Buka <b>{d.get('verification_url', 'https://www.google.com/device')}</b>\n"
           f"2. Masukkan kode: <code>{d['user_code']}</code>\n3. Pilih akun & channel YouTube-mu, lalu izinkan.\n\n"
           f"Kode berlaku {int(d.get('expires_in', 1800)) // 60} menit. Bot menunggu otomatis…")
    threading.Thread(target=_tunggu, args=(d, kabari), daemon=True).start()


def _tunggu(d, kabari):
    jeda = int(d.get("interval", 5))
    batas = time.time() + int(d.get("expires_in", 1800))
    while time.time() < batas:
        time.sleep(jeda)
        r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "client_id": config.YT_CLIENT_ID, "client_secret": config.YT_CLIENT_SECRET,
            "device_code": d["device_code"], "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        j = r.json()
        if r.status_code == 200 and j.get("access_token"):
            j["kedaluwarsa"] = time.time() + int(j.get("expires_in", 3600)) - 60
            TOKEN.write_text(json.dumps(j))
            try:
                kabari(f"✅ <b>YouTube terhubung</b> ke channel: <b>{nama_channel()}</b>")
            except Exception:
                kabari("✅ <b>YouTube terhubung!</b>")
            return
        err = j.get("error")
        if err == "slow_down":
            jeda += 5
        elif err not in ("authorization_pending",):
            kabari(f"❌ Login YouTube gagal: {j.get('error_description') or err}")
            return
    kabari("⌛ Kode login YouTube kedaluwarsa. Coba login lagi.")


def _akses():
    t = json.loads(TOKEN.read_text())
    if time.time() < t.get("kedaluwarsa", 0) and t.get("access_token"):
        return t["access_token"]
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": config.YT_CLIENT_ID, "client_secret": config.YT_CLIENT_SECRET,
        "refresh_token": t["refresh_token"], "grant_type": "refresh_token"})
    j = r.json()
    if r.status_code != 200:
        raise RuntimeError(f"Login YouTube kedaluwarsa ({j.get('error')}). Login ulang lewat menu ▶️ YouTube.")
    t["access_token"] = j["access_token"]
    t["kedaluwarsa"] = time.time() + int(j.get("expires_in", 3600)) - 60
    TOKEN.write_text(json.dumps(t))
    return t["access_token"]


def nama_channel():
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=30,
                     params={"part": "snippet", "mine": "true"}, headers={"Authorization": f"Bearer {_akses()}"})
    items = r.json().get("items") or []
    return items[0]["snippet"]["title"] if items else "?"


def keluar():
    TOKEN.unlink(missing_ok=True)


def upload(path, judul, deskripsi, tag, privasi="private", sampul=None):
    """Upload (resumable) + pasang thumbnail. Hasil: teks laporan."""
    if not sudah_login():
        return "⚠️ YouTube belum login. Buka menu ▶️ YouTube → 🔑 Login."
    body = {"snippet": {"title": judul[:100], "description": deskripsi[:4900], "tags": tag[:30],
                        "categoryId": "1", "defaultLanguage": "id", "defaultAudioLanguage": "id"},
            "status": {"privacyStatus": privasi, "selfDeclaredMadeForKids": True, "embeddable": True,
                       "license": "youtube"}}
    ukuran = path.stat().st_size
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos", timeout=60,
                      params={"uploadType": "resumable", "part": "snippet,status"}, json=body,
                      headers={"Authorization": f"Bearer {_akses()}", "X-Upload-Content-Type": "video/mp4",
                               "X-Upload-Content-Length": str(ukuran)})
    if r.status_code != 200:
        raise RuntimeError(f"YouTube (mulai upload) {r.status_code}: {_pesan(r)}")
    url = r.headers["Location"]
    with open(path, "rb") as f:
        r = requests.put(url, data=f, timeout=1800, headers={"Content-Type": "video/mp4", "Content-Length": str(ukuran)})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"YouTube (kirim video) {r.status_code}: {_pesan(r)}")
    vid = r.json()["id"]
    catatan = ""
    status = r.json().get("status", {})
    if sampul and sampul.exists():
        with open(sampul, "rb") as f:
            rs = requests.post("https://www.googleapis.com/upload/youtube/v3/thumbnails/set", timeout=120,
                               params={"videoId": vid}, data=f.read(),
                               headers={"Authorization": f"Bearer {_akses()}", "Content-Type": "image/jpeg"})
        if rs.status_code != 200:
            catatan += ("\n⚠️ Thumbnail belum terpasang: " + _pesan(rs)[:150] +
                        "\n(Thumbnail khusus butuh channel terverifikasi nomor HP di youtube.com/verify)")
    if privasi != "private" and status.get("privacyStatus") == "private":
        catatan += ("\nℹ️ Google mengunci video jadi <b>Private</b> karena project API belum diaudit. "
                    "Ubah ke Publik di YouTube Studio, atau ajukan audit (lihat /youtube).")
    return f"✅ <b>Terkirim ke YouTube</b> ({status.get('privacyStatus', privasi)})\n🔗 https://youtu.be/{vid}{catatan}"


def _pesan(r):
    try:
        e = r.json().get("error", {})
        return e.get("message") or str(e)[:200]
    except Exception:
        return r.text[:200]
