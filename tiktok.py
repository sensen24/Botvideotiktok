"""Upload video ke TikTok lewat Content Posting API (Direct Post)."""
import json
import math
import secrets
import time
import urllib.parse

import requests

import config

API = "https://open.tiktokapis.com/v2"
TOKEN_FILE = config.DATA_DIR / "tiktok_token.json"


# ---------------- LOGIN / TOKEN ----------------
def link_login():
    q = {
        "client_key": config.TIKTOK_CLIENT_KEY,
        "scope": "user.info.basic,video.publish",
        "response_type": "code",
        "redirect_uri": config.TIKTOK_REDIRECT_URI,
        "state": secrets.token_hex(8),
    }
    return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(q)


def _simpan(data):
    data["expires_at"] = time.time() + int(data.get("expires_in", 86400)) - 300
    TOKEN_FILE.write_text(json.dumps(data, indent=1))
    return data


def tukar_kode(teks):
    """teks = URL lengkap setelah login (yang ada ?code=...) atau kodenya saja."""
    teks = teks.strip()
    if "code=" in teks:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(teks).query)
        kode = q["code"][0]
    else:
        kode = urllib.parse.unquote(teks)
    r = requests.post(f"{API}/oauth/token/", timeout=30, data={
        "client_key": config.TIKTOK_CLIENT_KEY,
        "client_secret": config.TIKTOK_CLIENT_SECRET,
        "code": kode,
        "grant_type": "authorization_code",
        "redirect_uri": config.TIKTOK_REDIRECT_URI,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"})
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"Gagal login TikTok: {data}")
    return _simpan(data)


def sudah_login():
    return TOKEN_FILE.exists()


def _token():
    data = json.loads(TOKEN_FILE.read_text())
    if time.time() < data.get("expires_at", 0):
        return data["access_token"]
    r = requests.post(f"{API}/oauth/token/", timeout=30, data={
        "client_key": config.TIKTOK_CLIENT_KEY,
        "client_secret": config.TIKTOK_CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": data["refresh_token"],
    }, headers={"Content-Type": "application/x-www-form-urlencoded"})
    baru = r.json()
    if "access_token" not in baru:
        raise RuntimeError(f"Token TikTok kedaluwarsa, login ulang dengan /login_tiktok. {baru}")
    return _simpan(baru)["access_token"]


def _post(path, token, body):
    r = requests.post(f"{API}{path}", json=body, timeout=60, headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8"})
    data = r.json()
    err = data.get("error", {})
    if err.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok {path}: {err.get('code')} - {err.get('message')}")
    return data.get("data", {})


# ---------------- UPLOAD ----------------
def info_akun():
    """Nama akun & pilihan privasi yang diizinkan TikTok."""
    return _post("/post/publish/creator_info/query/", _token(), {})


def upload(path_video, caption, privasi_mau=None):
    token = _token()
    info = _post("/post/publish/creator_info/query/", token, {})
    pilihan = info.get("privacy_level_options", [])
    mau = privasi_mau or config.TIKTOK_PRIVACY
    privasi = mau if mau in pilihan else ("SELF_ONLY" if "SELF_ONLY" in pilihan else pilihan[0])

    ukuran = path_video.stat().st_size
    if ukuran <= 64 * 1024 * 1024:
        chunk, jumlah = ukuran, 1
    else:
        chunk = 10 * 1024 * 1024
        jumlah = math.floor(ukuran / chunk)

    data = _post("/post/publish/video/init/", token, {
        "post_info": {
            "title": caption[:2200],
            "privacy_level": privasi,
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
            "is_aigc": True,  # label "konten AI" (wajib jujur untuk video AI)
        },
        "source_info": {"source": "FILE_UPLOAD", "video_size": ukuran,
                        "chunk_size": chunk, "total_chunk_count": jumlah},
    })
    publish_id, upload_url = data["publish_id"], data["upload_url"]

    with open(path_video, "rb") as f:
        for i in range(jumlah):
            awal = i * chunk
            akhir = ukuran - 1 if i == jumlah - 1 else awal + chunk - 1
            f.seek(awal)
            isi = f.read(akhir - awal + 1)
            r = requests.put(upload_url, data=isi, timeout=300, headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(len(isi)),
                "Content-Range": f"bytes {awal}-{akhir}/{ukuran}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"Upload potongan {i} gagal: {r.status_code} {r.text[:200]}")

    # tunggu TikTok selesai memproses
    for _ in range(60):
        time.sleep(10)
        st = _post("/post/publish/status/fetch/", token, {"publish_id": publish_id})
        status = st.get("status")
        if status == "PUBLISH_COMPLETE":
            return f"✅ Terposting di TikTok ({privasi})"
        if status == "FAILED":
            raise RuntimeError(f"TikTok gagal memproses: {st.get('fail_reason')}")
    return f"⏳ Masih diproses TikTok (publish_id {publish_id})"
