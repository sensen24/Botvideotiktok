"""Sutradara: menata ulang naskah dari AI supaya terasa seperti film profesional.
Tidak memakai kuota AI (aturan sinematografi tetap), jadi selalu jalan.

Yang diatur:
- hook pembuka close-up, establishing shot (lebar) tiap pindah tempat
- variasi ukuran kamera (tidak monoton), close-up untuk reaksi kaget & punchline
- tokoh yang bicara selalu terlihat, posisi tidak bertumpuk
- ekspresi & gerak tubuh sesuai cara bicara ("teriak panik" -> kaget, "ngomel" -> marah, ...)
- tokoh masuk layar saat pindah tempat, minimal separuh adegan ada gerakan
- efek dramatis di klimaks, efek cuaca hanya di luar ruangan"""
import random

import karakter

REAKSI = ("kaget", "teriak", "astaga", "hah", "waduh", "tiba-tiba", "ternyata", "aaa", "tolong", "lari",
          "anjir", "loh", "eh", "hiii", "mampus", "gawat", "jangan")
GAYA_KE_EKSPRESI = [
    (("teriak", "panik", "jerit", "histeris"), "kaget"),
    (("bisik", "takut", "gemetar", "merinding", "lirih"), "takut"),
    (("ketawa", "ngakak", "senang", "girang", "bangga", "joget"), "senang"),
    (("ngomel", "marah", "kesal", "bentak", "galak"), "marah"),
    (("sedih", "nangis", "menangis", "pasrah"), "sedih"),
    (("bingung", "pusing", "heran"), "pusing"),
]
GERAK = {"kaget": "kaget", "takut": "gemetar", "senang": "lambai", "marah": "tunjuk", "pusing": "diam", "sedih": "diam"}
POSISI = ("kiri", "tengah", "kanan")


def _ekspresi_dari_gaya(gaya):
    g = str(gaya or "").lower()
    for kata, ek in GAYA_KE_EKSPRESI:
        if any(k in g for k in kata):
            return ek
    return None


def arahkan(cerita, lapor=print):
    """Tata ulang adegan. Mengubah cerita langsung & mengembalikan daftar catatan sutradara."""
    adegan = cerita.get("adegan") or []
    if not adegan:
        return []
    acak = random.Random(cerita.get("judul", ""))
    latar = cerita.get("latar") or {}
    horor = cerita.get("tema") in ("horor", "horor-lucu", "wonogiri", "legenda")
    puncak = int(cerita.get("puncak") or len(adegan) * 0.75)
    catatan = {"close-up reaksi": 0, "establishing shot": 0, "tokoh masuk layar": 0, "ekspresi disesuaikan": 0,
               "gerak ditambah": 0, "variasi kamera": 0, "efek dipindah": 0}

    for i, a in enumerate(adegan):
        tokoh = [t for t in (a.get("tokoh") or []) if isinstance(t, dict) and t.get("nama")][:3]
        bicara = karakter.cari(a.get("bicara"))
        # tokoh yang bicara harus terlihat
        if bicara and not bicara.get("narator") and not any(karakter.cari(t["nama"]) is bicara for t in tokoh):
            tokoh.append({"nama": bicara["nama"], "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"})
            tokoh = tokoh[-3:]
        # posisi tidak bertumpuk
        urut = (["tengah"] if len(tokoh) == 1 else ["kiri", "kanan"] if len(tokoh) == 2 else list(POSISI))
        if sorted(t.get("posisi", "") for t in tokoh) != sorted(urut):   # tata ulang komposisi yang rapi
            tokoh.sort(key=lambda t: POSISI.index(t["posisi"]) if t.get("posisi") in POSISI else 1)
            for t, pos in zip(tokoh, urut):
                t["posisi"] = pos
        # ekspresi sesuai cara bicara
        ek = _ekspresi_dari_gaya(a.get("gaya"))
        narasi = str(a.get("narasi", "")).lower()
        reaksi = any(k in narasi for k in REAKSI) or narasi.count("!") >= 2
        if reaksi and not ek:
            ek = "kaget" if horor else "senang"
        for t in tokoh:
            pembicara = bicara and karakter.cari(t["nama"]) is bicara
            if ek in ("takut", "sedih") and bicara and bicara.get("rupa", {}).get("hantu"):
                ek = "senang"   # hantu yang bicara lirih = seringai menyeramkan, bukan ketakutan
            if ek and pembicara and t.get("ekspresi", "normal") == "normal":
                t["ekspresi"] = ek
                catatan["ekspresi disesuaikan"] += 1
        a["tokoh"] = tokoh

        # kamera
        pindah = i == 0 or a.get("latar") != adegan[i - 1].get("latar")
        if i == 0:
            a["shot"] = "dekat"                       # hook: langsung wajah tokoh
        elif pindah:
            if a.get("shot") != "lebar":
                catatan["establishing shot"] += 1
            a["shot"] = "lebar"                       # establishing shot tempat baru
            utama = next((t for t in tokoh if t.get("aksi", "diam") == "diam"), None)
            if utama and not any(t.get("aksi") in ("jalan", "lari", "masuk", "keluar") for t in tokoh):
                utama.update(aksi="jalan", dari="luar-kiri", ke=utama.get("posisi", "kiri"))
                catatan["tokoh masuk layar"] += 1
        elif i == puncak or (reaksi and adegan[i - 1].get("shot") != "dekat"
                             and sum(x.get("shot") == "dekat" for x in adegan[:i]) < 0.2 * (i + 1)):
            if a.get("shot") != "dekat":
                catatan["close-up reaksi"] += 1
            a["shot"] = "dekat"          # close-up hemat: hanya reaksi penting & klimaks (maks ±20%)
        elif a.get("shot") == "dekat" and adegan[i - 1].get("shot") == "dekat":
            a["shot"] = "sedang"
        elif a.get("shot") not in ("lebar", "sedang", "dekat"):
            a["shot"] = "sedang"
        # jangan 3x ukuran sama berturut-turut (atau 2x lebar)
        if i >= 2 and a["shot"] == adegan[i - 1].get("shot") == adegan[i - 2].get("shot"):
            a["shot"] = "sedang" if a["shot"] != "sedang" else ("dekat" if len(tokoh) == 1 else "lebar")
            catatan["variasi kamera"] += 1
        elif i >= 1 and a["shot"] == "lebar" == adegan[i - 1].get("shot") and not pindah:
            a["shot"] = "sedang"
            catatan["variasi kamera"] += 1
        if a["shot"] == "dekat" and tokoh:     # close-up fokus ke yang bicara, di tengah layar
            fokus = next((t for t in tokoh if bicara and karakter.cari(t["nama"]) is bicara), tokoh[0])
            fokus["posisi"] = "tengah"
            fokus.pop("dari", None)
            fokus.pop("ke", None)
            if fokus.get("aksi") in ("jalan", "lari", "masuk", "keluar"):
                fokus["aksi"] = "diam"
            a["tokoh"] = [fokus]

        # efek: cuaca hanya di luar, klimaks dramatis
        info = latar.get(a.get("latar"), {}) if isinstance(latar, dict) else {}
        efek = [e for e in (a.get("efek") or []) if isinstance(e, str)]
        if not info.get("luar"):
            buang = [e for e in efek if e in ("hujan", "petir")]
            if buang:
                efek = [e for e in efek if e not in buang]
                catatan["efek dipindah"] += 1
        if i == puncak and horor:
            efek += ["petir"] if info.get("luar") and info.get("langit") in ("malam", "mendung", "") else ["kedip"]
            efek.append("goyang")
        elif horor and info.get("luar") and info.get("langit") in ("malam", "subuh") and not efek and acak.random() < 0.35:
            efek.append("kabut")
        a["efek"] = list(dict.fromkeys(efek))[:3]

    # minimal separuh adegan ada gerakan
    diam = [a for a in adegan if all(t.get("aksi", "diam") == "diam" for t in a.get("tokoh", []))]
    perlu = len(diam) - len(adegan) // 2
    for a in diam[:max(0, perlu)]:
        t = a["tokoh"][0] if a.get("tokoh") else None
        if t:
            t["aksi"] = GERAK.get(t.get("ekspresi", "normal"), acak.choice(("tunjuk", "lambai")))
            if t["aksi"] == "diam":
                t["aksi"] = "tunjuk"
            catatan["gerak ditambah"] += 1
    # penutup: kembali sedang supaya penonton lihat suasana sebelum outro
    if len(adegan) > 3 and adegan[-1].get("shot") == "lebar":
        adegan[-1]["shot"] = "sedang"

    ringkas = ", ".join(f"{k} {v}×" for k, v in catatan.items() if v)
    lapor(f"🎬 Sutradara menata kamera & akting" + (f" ({ringkas})" if ringkas else ""))
    return [f"{k}: {v}" for k, v in catatan.items() if v]
