"""SET 3D TETAP untuk Proyek 3 "Kisah 3D": ruangan & tempat desa yang selalu sama di setiap video (seperti
lokasi syuting serial animasi). Latar dibuat AI Cloudflare dengan gaya film animasi 3D yang SAMA dengan tokoh
warga3d (cahaya utama dari kiri atas, kamera setinggi mata, lantai kosong di tengah-bawah untuk tokoh berdiri).
Begitu satu set berhasil dibuat, gambarnya disimpan di bank latar dan dipakai lagi di video berikutnya
(waktu yang sama: pagi/siang/sore/malam), jadi rumah Pak Karto, warung Mbok Darmi, dll. selalu konsisten."""
import re

# nama set: (kata kunci, deskripsi DALAM ruangan, deskripsi LUAR)
SET = {
    "rumah_karto": (
        ("rumah karto", "rumah pak karto", "rumah bu ningsih", "rumah lastri", "rumah tole", "rumah keluarga",
         "rumah petani", "rumah sederhana", "rumah kayu", "dapur"),
        "inside Pak Karto's humble Javanese farmer house: teak wood plank walls, woven bamboo ceiling, clay roof tiles "
        "visible at the edges, a simple wooden dining bench and table with a tin kettle and glass cups, a kerosene "
        "lamp hanging from a beam, an old radio on a shelf, a framed family photo, a woven pandan mat on a smooth "
        "cement floor, a doorway to a small kitchen with a clay stove, a window with wooden shutters",
        "front yard of Pak Karto's humble Javanese teak wood house with a clay tile roof and a small front porch "
        "(teras) with a bamboo bench, potted plants, a hoe and conical caping hat leaning on the wall, a packed "
        "dirt yard with a banana tree and a chicken coop, rice fields visible in the distance"),
    "warung_darmi": (
        ("warung", "warung kopi", "warung mbok darmi", "kedai", "angkringan"),
        "inside Mbok Darmi's cozy village coffee stall (warung kopi): a long wooden counter with glass jars of "
        "snacks, hanging coffee sachets and crackers, a big aluminium kettle on a charcoal stove, a long bench "
        "for customers, a small TV on a shelf, a calendar on the bamboo wall, warm hanging bulb light",
        "outside Mbok Darmi's roadside warung kopi: a small wooden stall with a tin roof and a hand painted sign "
        "board without readable text, hanging snack sachets, a long bamboo bench in front, a big kettle steaming, "
        "a dirt village road in front, a mango tree giving shade"),
    "rumah_juragan": (
        ("rumah juragan", "rumah wiryo", "rumah besar", "rumah mewah", "pendopo"),
        "inside Juragan Wiryo's large old Javanese house: a grand joglo living room with carved teak pillars, "
        "polished marble floor, heavy carved wooden sofa set, a glass cabinet with antiques, a big wall clock, "
        "framed batik on the wall, rice sacks stacked at the side, warm chandelier light",
        "front of Juragan Wiryo's big old Javanese joglo house with carved teak pillars, a wide tiled terrace, "
        "an iron fence and gate, a parked old pickup truck loaded with rice sacks, potted bonsai trees"),
    "gudang_juragan": (
        ("gudang", "gudang beras", "lumbung", "penggilingan"),
        "inside Juragan Wiryo's old rice warehouse: high wooden roof beams with sun rays through gaps, towering "
        "stacks of rice sacks, an old weighing scale, wooden pallets, dust in the light beams, a big sliding door",
        "outside an old rice warehouse with a big wooden sliding door, rice sacks on a cart, a dirt yard"),
    "balai_desa": (
        ("balai desa", "kantor desa", "kelurahan", "kantor lurah", "balai"),
        "inside the village hall (balai desa): rows of plastic chairs, a wooden desk with a microphone, an "
        "Indonesian flag and a framed garuda emblem on the wall, a whiteboard, ceiling fans, tiled floor",
        "front of the village hall (balai desa): a white building with a red tile roof and a front veranda, "
        "a flagpole with the Indonesian flag, a notice board, motorbikes parked, a paved yard"),
    "rumah_kromo": (
        ("mbah kromo", "rumah mbah", "rumah tua", "rumah sesepuh"),
        "inside Mbah Kromo's very old Javanese house: dark aged teak walls, an antique wooden bale bed, old "
        "wayang puppets and a keris on the wall, a clay water jar, dim oil lamp light, incense smoke",
        "front of Mbah Kromo's very old Javanese limasan house surrounded by a big banyan tree, moss on the clay "
        "roof, a bamboo fence, a stone bench, frangipani flowers on the ground"),
    "sawah": (
        ("sawah", "pematang", "ladang", "kebun", "gubuk sawah"),
        "inside a small bamboo hut (gubuk) in the middle of rice fields, open sides looking out to green paddies",
        "wide green terraced rice fields with narrow dirt paths (pematang), a small bamboo hut, coconut trees, "
        "a scarecrow, irrigation channel with clear water, mountains in the distance"),
    "jalan_desa": (
        ("jalan desa", "jalan kampung", "gang", "jalan", "pertigaan", "pos ronda"),
        "inside a small village guard post (pos ronda) with a wooden bench, a kentongan drum and a dim bulb",
        "a quiet Javanese village road with wooden houses on both sides, a pos ronda guard post with a kentongan, "
        "power poles with tangled cables, banana trees, a parked bicycle"),
    "sungai": (
        ("sungai", "kali", "jembatan", "bendungan"),
        "under a bamboo shelter by the river bank",
        "a clear village river with big smooth rocks, a bamboo bridge, bamboo groves on the banks"),
    "pasar": (
        ("pasar",),
        "inside a traditional village market: rows of wooden stalls with vegetables, fruits, spices and fish, "
        "tarpaulin roofs, hanging bulbs",
        "outside a traditional village market with wooden stalls, tarpaulin roofs, motorbikes and becak"),
}

WAKTU = {"malam": "night", "senja": "late afternoon golden hour", "siang": "daytime", "mendung": "overcast day",
         "subuh": "early dawn", "": "daytime"}


def cocok(teks):
    """Cari set yang paling cocok untuk kode/deskripsi tempat dari naskah. Hasil: nama set atau None."""
    t = " " + re.sub(r"[^a-z ]+", " ", str(teks).lower().replace("_", " ")) + " "
    for nama in SET:                          # kode set dari naskah Kisah 3D (mis. "warung_darmi_dalam_pagi")
        if f" {nama.replace('_', ' ')} " in t:
            return nama
    terbaik, panjang = None, 0
    for nama, (kunci, _, _) in SET.items():
        for k in kunci:
            if f" {k} " in t and len(k) > panjang:
                terbaik, panjang = nama, len(k)
    return terbaik


def deskripsi(nama, luar):
    kunci, dalam, di_luar = SET[nama]
    return di_luar if luar else dalam


def kode_bank(nama, luar):
    return f"set3d {nama} {'luar' if luar else 'dalam'}"


def prompt(desk, cahaya, langit_teks, luar):
    """Prompt latar Kisah 3D: ruangan/tempat 3D yang 'siap diisi' tokoh 3D (gaya, cahaya & kamera sama)."""
    return (
        "3D animated feature film set in the style of a Pixar or Blender open movie, stylized but detailed, "
        "soft rounded shapes, subsurface warm materials, physically based soft global illumination, "
        f"{desk}{', ' + langit_teks if luar and langit_teks else ''}, {cahaya}. "
        "Main key light from the upper left casting soft shadows to the lower right, gentle ambient occlusion in "
        "corners, cinematic depth of field with a slightly soft far background. Camera at eye level of a person "
        "about 1.2 meters high, 35mm lens, straight-on front view like a stage set: a clear EMPTY floor area in the "
        "lower middle of the frame where characters will stand, props placed at the sides and back, floor visible "
        "at the bottom of the frame, readable depth with foreground, midground and background. Empty set: no "
        "people, no characters, no animals, no text, no watermark, vertical 9:16 composition."
    )
