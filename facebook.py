"""Upload video ke Facebook Page sebagai Reels (Reels Publishing API).

Yang dibutuhkan (isi di Railway > Variables):
  FB_PAGE_ID     = ID halaman Facebook (Page) kamu
  FB_PAGE_TOKEN  = Page Access Token (long-lived) dengan izin pages_manage_posts,
                   pages_read_engagement, pages_show_list

Catatan: Facebook hanya mengizinkan Reels lewat API ke HALAMAN (Page), bukan profil pribadi,
dan maksimal 30 Reels per 24 jam per halaman."""
import time

import requests

import config

API = "https://graph.facebook.com/v25.0"


def siap():
    return bool(getattr(config, "FB_PAGE_ID", "") and getattr(config, "FB_PAGE_TOKEN", ""))


def _cek(r, langkah):
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code != 200 or "error" in data:
        pesan = (data.get("error") or {}).get("message") or r.text[:200]
        raise RuntimeError(f"Facebook ({langkah}) gagal: {pesan}")
    return data


def info_halaman():
    r = requests.get(f"{API}/{config.FB_PAGE_ID}", params={"fields": "name", "access_token": config.FB_PAGE_TOKEN},
                     timeout=30)
    return _cek(r, "cek halaman").get("name", "?")


def _ukuran(path_video):
    import json as _j
    import subprocess
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height:format=duration", "-of", "json", str(path_video)],
                             capture_output=True, text=True, timeout=60).stdout
        d = _j.loads(out)
        st = d["streams"][0]
        return int(st["width"]), int(st["height"]), float(d["format"]["duration"])
    except Exception:
        return 1080, 1920, 60.0


def upload_video(path_video, caption, judul=""):
    """Video biasa (horizontal / lebih dari 90 detik) ke Page: muncul di tab Video & bisa dapat iklan in-stream."""
    page, token = config.FB_PAGE_ID, config.FB_PAGE_TOKEN
    data = {"access_token": token, "description": caption[:5000]}
    if judul:
        data["title"] = judul[:250]
    sampul = path_video.with_name(path_video.name + ".sampul.jpg")
    files = {"source": (path_video.name, open(path_video, "rb"), "video/mp4")}
    if sampul.exists():
        files["thumb"] = (sampul.name, open(sampul, "rb"), "image/jpeg")
    try:
        r = requests.post(f"https://graph-video.facebook.com/v25.0/{page}/videos", data=data, files=files, timeout=1800)
    finally:
        for f in files.values():
            f[1].close()
    vid = _cek(r, "upload video").get("id")
    return (f"✅ <b>Terkirim ke Facebook</b> (video panjang, sedang diproses).\n"
            f"🔗 https://www.facebook.com/{page}/videos/{vid}")


def upload(path_video, caption, judul=""):
    """Upload ke Facebook: video vertikal pendek -> Reels, video horizontal/panjang -> Video biasa."""
    if not siap():
        return ("⚠️ Facebook belum diatur. Isi <b>FB_PAGE_ID</b> dan <b>FB_PAGE_TOKEN</b> "
                "di Railway › Variables.")
    w, h, dur = _ukuran(path_video)
    if w > h:   # video lagu anak (horizontal) -> video biasa; video cerita (tegak) tetap Reels seperti dulu
        return upload_video(path_video, caption, judul)
    page, token = config.FB_PAGE_ID, config.FB_PAGE_TOKEN
    # 1) mulai sesi upload
    data = _cek(requests.post(f"{API}/{page}/video_reels", timeout=60,
                              json={"upload_phase": "start", "access_token": token}), "mulai")
    video_id, url = data["video_id"], data["upload_url"]
    # 2) kirim file video ke rupload.facebook.com
    isi = path_video.read_bytes()
    r = requests.post(url, data=isi, timeout=600, headers={
        "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(isi))})
    if r.status_code != 200 or not r.json().get("success", True):
        raise RuntimeError(f"Facebook (kirim file) gagal: {r.text[:200]}")
    # 3) terbitkan
    _cek(requests.post(f"{API}/{page}/video_reels", timeout=60, data={
        "access_token": token, "video_id": video_id, "upload_phase": "finish",
        "video_state": "PUBLISHED", "description": caption[:2000]}), "terbitkan")
    # 3b) pasang sampul (thumbnail) kalau ada
    sampul = path_video.with_name(path_video.name + ".sampul.jpg")
    if sampul.exists():
        try:
            with open(sampul, "rb") as f:
                requests.post(f"{API}/{video_id}/thumbnails", timeout=60,
                              data={"access_token": token, "is_preferred": "true"},
                              files={"source": (sampul.name, f, "image/jpeg")})
        except Exception as e:
            print("Sampul Facebook gagal:", e, flush=True)
    # 4) tunggu diproses (maks ±3 menit)
    status = "diproses"
    for _ in range(18):
        time.sleep(10)
        try:
            s = requests.get(f"{API}/{video_id}", timeout=30,
                             params={"fields": "status", "access_token": token}).json().get("status", {})
            vs = s.get("video_status")
            if vs == "ready":
                status = "tayang"
                break
            if vs == "error":
                raise RuntimeError(f"Facebook menolak video: {s}")
        except RuntimeError:
            raise
        except Exception:
            pass
    return (f"✅ <b>Terkirim ke Facebook Reels</b> ({status}).\n"
            f"🔗 https://www.facebook.com/reel/{video_id}")
