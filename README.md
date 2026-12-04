# Bot Video Kartun AI (Horor & Lucu) → TikTok

Bot ini otomatis:
1. Menulis cerita kartun horor / lucu (Gemini AI)
2. Membuat suara narator Bahasa Indonesia (edge-tts, gratis)
3. Membuat 15+ gambar kartun (Pollinations gratis / Replicate berbayar)
4. Merakit video 1080x1920, minimal 1 menit 30 detik, dengan subtitle + musik
5. Mengirim video ke Telegram kamu, lalu upload ke TikTok sesuai jadwal

## Langkah 1 — Siapkan kunci (semua bisa dari HP)
| Variable | Cara dapat |
|---|---|
| `TELEGRAM_TOKEN` | Chat @BotFather → /newbot |
| `ADMIN_CHAT_ID` | Chat @userinfobot → salin angka "Id" |
| `GEMINI_API_KEY` | aistudio.google.com → Get API key (ada kuota gratis) |

## Langkah 2 — Deploy ke Railway
1. Upload folder ini ke repo GitHub baru (misalnya `bot-kartun`)
2. Railway → New Project → Deploy from GitHub → pilih repo itu (otomatis pakai Dockerfile)
3. Tab **Variables** → isi kunci dari Langkah 1
4. Klik kanan service → **Attach Volume** → mount path `/data`, lalu tambah variable `DATA_DIR=/data`
   (supaya login TikTok tidak hilang tiap redeploy)
5. Di Telegram ketik `/buat horor` untuk tes pertama

## Langkah 3 — Hubungkan TikTok
1. Daftar di developers.tiktok.com → Manage apps → Connect an app
2. Tambahkan produk **Login Kit** dan **Content Posting API** (aktifkan **Direct Post**)
3. Redirect URI: pakai halaman web milikmu, misalnya `https://sensen24.github.io/`
4. Isi variable: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REDIRECT_URI`, `TIKTOK_AUTO_POST=1`
5. Di Telegram: `/login_tiktok` → buka link → izinkan → salin link di address bar → kirim `/kode <link>`

⚠️ **Penting:** sebelum app kamu lolos audit TikTok, video hanya bisa diposting **privat**
(akun TikTok juga harus diset privat saat posting). Ajukan audit di dashboard developer TikTok.
Setelah lolos, ganti `TIKTOK_PRIVACY=PUBLIC_TO_EVERYONE`.
Sambil menunggu audit, video tetap masuk ke Telegram dan bisa kamu posting manual.

## Pengaturan lain (opsional)
| Variable | Default | Keterangan |
|---|---|---|
| `JADWAL` | `12:00,19:00` | Jam posting (WIB), pisahkan dengan koma |
| `TEMA` | `horor,lucu` | Bisa juga `horor-lucu` |
| `MIN_DETIK` | `90` | Durasi minimal video |
| `SUARA` | `id-ID-ArdiNeural` | Suara perempuan: `id-ID-GadisNeural` |
| `IMAGE_PROVIDER` | `pollinations` | Ganti `replicate` + isi `REPLICATE_API_TOKEN` kalau ingin lebih stabil (±Rp50/gambar) |

## Musik latar (opsional)
Buat folder `musik/horor/` dan `musik/lucu/`, isi dengan mp3 **bebas hak cipta**
(misalnya dari YouTube Audio Library / Pixabay Music). Kalau kosong, video tanpa musik.

## Perintah Telegram
- `/buat` — bikin video sekarang (tema acak)
- `/buat horor`, `/buat lucu`, `/buat horor-lucu`
- `/login_tiktok`, `/kode <link>`
- `/status`
