"""Merakit gambar + suara + subtitle + musik jadi video TikTok 1080x1920."""
import random
import subprocess
from pathlib import Path

import config

FPS = 30
JEDA = 0.35  # jeda kecil antar adegan (detik)


def _jalankan(cmd):
    hasil = subprocess.run(cmd, capture_output=True, text=True)
    if hasil.returncode != 0:
        raise RuntimeError("ffmpeg error:\n" + hasil.stderr[-1500:])


def _waktu_ass(t):
    j = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{j}:{m:02d}:{s:05.2f}"


def buat_subtitle(adegan_list, path):
    """adegan_list: [(narasi, mulai, lama_bicara)] -> file .ass (teks muncul per 4-5 kata)."""
    kepala = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,70,70,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    baris = []
    for narasi, mulai, lama in adegan_list:
        kata = narasi.split()
        potongan = [" ".join(kata[i:i + 4]) for i in range(0, len(kata), 4)]
        total_huruf = sum(len(p) for p in potongan) or 1
        t = mulai
        for p in potongan:
            d = lama * len(p) / total_huruf
            teks = p.replace("{", "(").replace("}", ")")
            baris.append(f"Dialogue: 0,{_waktu_ass(t)},{_waktu_ass(t + d)},Default,,0,0,0,,{teks}")
            t += d
    Path(path).write_text(kepala + "\n".join(baris) + "\n", encoding="utf-8")


def klip_adegan(gambar, suara, lama, out, no):
    """Satu adegan: gambar bergerak pelan (zoom in / out) + suara narator."""
    frame = int(round(lama * FPS))
    if no % 2 == 0:
        zoom = f"zoom='min(1+0.15*on/{frame},1.15)'"
    else:
        zoom = f"zoom='max(1.15-0.15*on/{frame},1.0)'"
    vf = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
          "scale=1620:2880,"
          f"zoompan={zoom}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frame}:s=1080x1920:fps={FPS},"
          "format=yuv420p")
    _jalankan([
        "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(gambar),
        "-i", str(suara),
        "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100,apad[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{lama:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
        str(out)])


def _pilih_musik(tema):
    for folder in (config.MUSIK_DIR / tema, config.MUSIK_DIR):
        if folder.is_dir():
            lagu = [p for p in folder.iterdir() if p.suffix.lower() in (".mp3", ".m4a", ".wav")]
            if lagu:
                return random.choice(lagu)
    return None


def rakit(klip_list, subtitle, tema, out, kerja):
    daftar = Path(kerja) / "daftar.txt"
    daftar.write_text("".join(f"file '{Path(k).resolve()}'\n" for k in klip_list))
    gabung = Path(kerja) / "gabung.mp4"
    _jalankan(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(daftar),
               "-c", "copy", str(gabung)])

    sub = str(Path(subtitle).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    vf = f"subtitles='{sub}':fontsdir='{config.FONT_DIR}'"
    musik = _pilih_musik(tema)
    cmd = ["ffmpeg", "-y", "-i", str(gabung)]
    if musik:
        cmd += ["-stream_loop", "-1", "-i", str(musik),
                "-filter_complex",
                f"[0:v]{vf}[v];[1:a]volume=0.12[m];"
                "[0:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-vf", vf, "-map", "0:v", "-map", "0:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-maxrate", "3M", "-bufsize", "6M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    _jalankan(cmd)
    return out
