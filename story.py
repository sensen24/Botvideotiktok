import re
"""Membuat naskah cerita kartun (horor / lucu) memakai Google Gemini."""
import json
import random
import time

import requests

import config
import karakter

RIWAYAT = config.DATA_DIR / "riwayat_judul.json"

GAYA_TEMA = {
    "kisah": (
        "KISAH DESA yang SERU dan MENYENTUH bergaya animasi 3D (seperti kanal kisah inspiratif di TikTok), "
        "dibawakan NARATOR yang bercerita dengan penghayatan, diselingi dialog pendek para tokoh. Berlatar desa "
        "Jawa sederhana: sawah, sungai, warung kopi, gudang beras, rumah kayu, pasar. Ceritanya tentang kejujuran, "
        "perjuangan, pengorbanan, atau rahasia keluarga, dengan MISTERI kecil sejak kalimat pertama (hook: "
        "'20 tahun Pak Karto menyimpan satu rahasia...'), konflik yang makin menegangkan, dan TWIST di akhir "
        "yang bikin merinding/terharu (orang yang dikira jahat ternyata baik, barang sepele ternyata berharga, "
        "janji lama yang ternyata ditepati). Tutup dengan 1 kalimat pesan yang menyentuh + ajakan komentar. "
        "Realistis (tanpa hantu/sihir), bahasa ngobrol santai yang hangat, kalimat pendek, emosi jelas. "
        "PEMERAN: pakai HANYA warga di daftar pemeran, sesuai sifat & HUBUNGAN keluarganya (jangan diubah: "
        "Pak Karto suami Bu Ningsih, anaknya Lastri & Tole; Ayu cucu Mbok Darmi; dst). Pakai 2-4 tokoh saja. "
        "Tokoh diperkenalkan Narator dulu sebelum bicara, dan tokoh yang bicara HARUS sedang berada di tempat itu. "
        "Orang di luar daftar (dukun, polisi, tamu kota, dll) boleh disebut Narator tapi TIDAK boleh bicara. "
        "Jangan menulis 'terima kasih sudah menonton' (sudah otomatis)."
    ),
    "fakta": (
        "video FAKTA UNIK dunia yang dibawakan lewat obrolan seru para tokoh kartun. Dodi (atau tokoh "
        "yang kepo) bertanya, Sari (atau tokoh pintar) menjelaskan, tokoh lain bereaksi heboh, nggak "
        "percaya, atau salah paham lucu. Faktanya HARUS AKURAT sesuai FAKTA yang diberikan: jangan menambah "
        "angka atau klaim lain yang tidak ada. Buka dengan pertanyaan hook ('Kalian tahu nggak...?'), bongkar "
        "faktanya sedikit demi sedikit biar penasaran, tambah 1-2 fakta pendukung dari bahan yang sama, dan "
        "tutup dengan punchline lucu + pertanyaan ke penonton. Seru, santai, cocok untuk semua umur. "
        "DILARANG memakai tokoh hantu/setan (Kunti, Pocong, Tuyul, Genderuwo, dll): pakai tokoh manusia saja. "
        "Biar MENARIK: 3 detik pertama wajib bikin kaget (hook), bandingkan angka dengan benda sehari-hari "
        "(seukuran motor, segede bola, selama nunggu angkot), ada momen 'HAH?! SERIUS?!' di tengah, dan "
        "tutup dengan ajakan 'Kirim ke temanmu yang belum tahu!' atau 'Kamu baru tahu juga? Komen!'"
    ),
    "wonogiri": (
        "cerita HOROR berlatar WONOGIRI, Jawa Tengah, berdasarkan mitos dan tempat angker yang BENAR-BENAR "
        "dipercaya warga setempat. Tokoh dan kejadiannya fiksi, tapi nama tempat, mitos, pantangan, dan "
        "kepercayaan warganya harus sesuai fakta yang diberikan (jangan mengarang mitos lain). Suasana desa "
        "Jawa: hutan jati, perbukitan kapur, waduk, pantai karang selatan, logat Jawa sedikit (monggo, "
        "kulo nuwun, nggih). Seram, merinding, tanpa darah/kekerasan sadis."
    ),
    "legenda": (
        "cerita LEGENDA / CERITA RAKYAT INDONESIA yang diceritakan ulang dengan seru dan dramatis untuk "
        "anak muda. Setia pada inti legenda aslinya (tokoh, kejadian penting, akhir cerita, dan pesan "
        "moralnya), tapi dibawakan hidup: banyak dialog, ketegangan, emosi, dan momen ajaib. "
        "Sisipkan 1-3 momen LUCU ringan dari tokoh pendukung (celetukan, reaksi konyol) yang TIDAK mengubah "
        "pakem cerita. Tanpa darah atau kekerasan sadis. Tutup dengan pesan moral singkat."
    ),
    "horor": (
        "cerita HOROR kartun yang diangkat dari KISAH NYATA yang viral / dipercaya warga, URBAN LEGEND, atau "
        "LEGENDA HANTU Indonesia (sesuai bahan yang diberikan). Inti kisahnya (nama tempat, asal-usul, mitos, "
        "pantangan, kejadian yang diceritakan orang) WAJIB setia pada bahan; jangan mengarang fakta baru. "
        "Sampaikan sebagai kisah yang dipercaya ('konon', 'kata warga', 'kisah ini viral'), tokoh kartunnya fiksi. "
        "Hantunya BENAR-BENAR SERAM: muncul tiba-tiba, berbisik, tertawa melengking, mendekat pelan, menghilang "
        "lalu muncul di belakang tokoh. Ketegangan naik pelan-pelan, ada jumpscare, ending bikin merinding. "
        "Tetap SERU & sedikit LUCU: 1-2 momen kocak kecil (tokoh penakut salah paham, celetukan polos, kaget "
        "konyol) untuk napas sebelum seram lagi; JANGAN di puncak seram. Tanpa darah/kekerasan sadis."
    ),
    "kisah-kartun": (
        "KISAH KAMPUNG yang seru, menyentuh, dan LUCU dengan tokoh kartun (gaya kisah inspiratif seperti 'Kisah 3D'): "
        "kehidupan sehari-hari di gang/kampung Indonesia (kos Mak Ijah, pangkalan ojol, pos ronda, warung, sekolah, "
        "rumah Nek Warsih). Buka dengan HOOK misteri/emosi ('Tiap malam Bang Jali selalu menyisihkan satu bungkus nasi...'), "
        "konflik yang makin seru, dan TWIST yang bikin terharu (orang yang dikira galak/jahat ternyata baik, barang "
        "sepele ternyata berharga, rahasia kebaikan yang terbongkar). Banyak momen LUCU dari sifat tokohnya (Mak Ijah "
        "galak dengan sapunya, Pak RT sok berani, Bang Jali suka ngeles, Dodi polos kepo, Ustad Gopur & Mbah Suro sok "
        "sakti), tapi ending tetap hangat. Realistis: TANPA hantu/sihir. Tutup dengan 1 kalimat pesan yang menyentuh + "
        "ajakan komentar. Tokoh diperkenalkan Narator dulu sebelum bicara. "
        "SUPAYA NYAMBUNG & ASIK: satu tokoh utama dengan SATU tujuan jelas dan taruhan nyata (kalau gagal, apa yang "
        "hilang?); maksimal 4 tokoh, dan setiap tokoh yang muncul PUNYA PERAN untuk masalah utama (memberi petunjuk, "
        "menghalangi, atau menolong) - tidak ada tokoh/obrolan tempelan; setiap adegan adalah AKIBAT adegan sebelumnya "
        "(pakai 'karena itu...', 'tapi...', bukan 'lalu...'); tokoh punya alasan jelas pindah tempat; satu benda/kalimat "
        "kecil ditanam di awal lalu jadi kunci twist; satu running gag lucu muncul 3 kali dan terakhir kali jadi "
        "penutup yang manis. Dialog seperti obrolan warga sungguhan (gaul, singkat, saling menimpali), bukan ceramah; "
        "Narator paling banyak sepertiga baris."
    ),
    "lucu": (
        "cerita KOMEDI kartun sehari-hari Indonesia yang relate (anak kos, emak-emak, ojol, sekolah, "
        "tetangga julid, kerja, nongkrong) dengan ALUR UTUH yang nyambung seperti film pendek: satu tujuan, "
        "satu masalah, salah paham yang makin bertumpuk (pola tiga kali), running gag yang muncul lagi di "
        "akhir (callback), twist lucu yang petunjuknya sudah ditanam di awal, dan PUNCHLINE yang bikin ngakak. "
        "Lucunya lahir dari kejadian & sifat tokoh, bukan lelucon acak. Boleh ada sedikit momen hangat."
    ),
    "horor-lucu": (
        "cerita HOROR KOMEDI kartun: awalnya benar-benar seram dan tegang (hantu lokal Indonesia), "
        "lalu berbalik jadi konyol — hantunya ternyata punya masalah receh, salah paham, atau "
        "malah takut sama manusia. Alurnya utuh & nyambung (petunjuk twist ditanam sejak awal), komedi "
        "makin pecah menjelang akhir, ending punchline yang lucu. Tanpa darah/kekerasan."
    ),
}

IDE = {
    "kisah": [
        "Petani miskin menemukan dompet tebal milik juragan paling pelit di desa, dan memilih mengembalikannya",
        "Anak kecil tiap hari membeli satu bungkus nasi di warung tapi tidak pernah memakannya sendiri",
        "Juragan galak menagih utang lama ke keluarga petani, ternyata dia sedang menepati janji pada almarhum ayahnya",
        "Seember air yang selalu diantar diam-diam ke depan rumah nenek tua setiap subuh",
        "Gadis desa yang diejek karena belajar di bawah lampu jalan, ternyata menyelamatkan desa dari banjir",
        "Pemilik warung yang selalu menolak dibayar oleh satu pelanggan tua, ternyata ada utang budi 30 tahun",
        "Karung beras yang hilang dari gudang juragan setiap malam, pelakunya bikin satu desa terdiam",
        "Ayah yang tiap hari pulang paling malam dan berbohong soal pekerjaannya demi sekolah anaknya",
        "Surat lama di dalam caping tua yang mengubah cara satu desa memandang seorang petani",
        "Anak yang menjual sepeda kesayangannya diam-diam, alasannya baru ketahuan di hari pernikahan kakaknya",
        "Juragan kaya yang tiap tahun membeli sawah warga lalu menelantarkannya, ternyata menyimpan rencana besar",
        "Sumur desa yang kering dan seorang bapak tua yang menggali sendirian setiap malam",
        "Uang receh di toples pemilik warung yang terus bertambah padahal dia tidak pernah menabung",
        "Petani jujur yang ditawari uang besar untuk menjual sawah warisan, pilihannya mengejutkan",
        "Anak yang membawa payung bolong ke sekolah setiap hari meski tidak hujan",
    ],
    "fakta": [
        "Gurita punya 3 jantung & darah biru | FAKTA: Gurita punya 3 jantung: 2 memompa darah ke insang, 1 ke seluruh tubuh. Jantung yang ke tubuh malah berhenti berdetak saat gurita berenang, makanya gurita lebih suka merayap. Darahnya biru karena mengandung tembaga, bukan besi. Sekitar dua pertiga sel sarafnya ada di lengan, jadi tiap lengan bisa 'berpikir' sendiri. KAIT: Ada hewan yang jantungnya tiga dan darahnya biru. Bukan alien! GAMBAR: a big glass aquarium with a friendly orange octopus inside",
        "Ubur-ubur yang nggak bisa mati tua | FAKTA: Ubur-ubur Turritopsis dohrnii bisa mengubah dirinya kembali menjadi bentuk muda (polip) saat terluka atau tua, lalu tumbuh lagi dari awal. Karena itu ilmuwan menjulukinya 'ubur-ubur abadi'. Ia tetap bisa mati karena dimakan atau sakit. KAIT: Ada hewan yang kalau sudah tua, bisa balik jadi bayi lagi! GAMBAR: a deep blue ocean with tiny glowing jellyfish",
        "Beruang air tahan di luar angkasa | FAKTA: Tardigrada atau 'beruang air' adalah hewan sangat kecil (kurang dari 1 mm) yang bisa bertahan di kondisi ekstrem: dibekukan, dikeringkan, bahkan pernah selamat setelah dibawa ke luar angkasa tanpa pelindung pada tahun 2007. KAIT: Hewan ini pernah dilempar ke luar angkasa tanpa baju astronot... dan selamat! GAMBAR: a giant microscope in a science lab with a magnified cute water bear on the screen",
        'Pohon di Bumi lebih banyak dari bintang | FAKTA: Ilmuwan memperkirakan ada sekitar 3 triliun pohon di Bumi, sedangkan jumlah bintang di galaksi Bima Sakti diperkirakan sekitar 100 sampai 400 miliar. Jadi pohon di Bumi lebih banyak daripada bintang di galaksi kita. KAIT: Mana yang lebih banyak: bintang di galaksi kita atau pohon di Bumi? GAMBAR: a huge green forest under a starry night sky',
        'Cleopatra lebih dekat ke zaman HP | FAKTA: Piramida Agung Giza dibangun sekitar 2560 SM, sedangkan Cleopatra hidup sekitar tahun 69-30 SM. Artinya Cleopatra hidup lebih dekat dengan zaman kita sekarang (zaman HP dan internet) daripada zaman pembangunan piramida. KAIT: Cleopatra itu lebih dekat ke zaman TikTok daripada ke zaman piramida. Serius! GAMBAR: the great pyramids of Egypt in the desert at sunset',
        'Hiu lebih tua dari pohon | FAKTA: Hiu sudah ada di Bumi lebih dari 400 juta tahun lalu, sedangkan pohon pertama baru muncul sekitar 385 juta tahun lalu. Jadi hiu sudah berenang di laut sebelum ada satu pun pohon di daratan. KAIT: Hiu itu sudah ada sebelum pohon ada. Kok bisa? GAMBAR: an underwater ocean scene with sharks and coral',
        'Hiu umurnya bisa ratusan tahun | FAKTA: Hiu Greenland adalah hewan bertulang belakang yang paling panjang umurnya. Penelitian memperkirakan umurnya bisa lebih dari 250 tahun, bahkan mungkin hampir 400 tahun. Ia tumbuh sangat lambat, kira-kira 1 cm per tahun. KAIT: Ada hiu yang mungkin lahir sebelum Indonesia merdeka... dan masih hidup sampai sekarang! GAMBAR: a dark icy arctic ocean with a big slow grey shark',
        'Madu ribuan tahun masih bisa dimakan | FAKTA: Madu asli hampir tidak bisa basi karena kadar airnya sangat rendah dan bersifat asam, jadi kuman sulit hidup. Arkeolog pernah menemukan madu di makam Mesir kuno berusia ribuan tahun yang dilaporkan masih layak dimakan. KAIT: Makanan apa yang umurnya bisa ribuan tahun dan masih bisa dimakan? GAMBAR: an ancient Egyptian tomb room with clay honey jars',
        'Kecoa hidup tanpa kepala | FAKTA: Kecoa bisa tetap hidup sekitar seminggu tanpa kepala, karena ia bernapas lewat lubang-lubang kecil di tubuhnya, bukan lewat mulut atau hidung. Akhirnya ia mati karena tidak bisa minum. KAIT: Ada hewan yang kepalanya hilang... tapi masih jalan-jalan seminggu! GAMBAR: a messy kitchen at night with a cartoon cockroach',
        'Kotoran wombat berbentuk kotak | FAKTA: Wombat, hewan asal Australia, mengeluarkan kotoran berbentuk kubus (kotak). Bentuk ini membantu kotorannya tidak menggelinding saat dipakai untuk menandai wilayah. KAIT: Ada hewan yang pupnya berbentuk kotak kayak dadu! GAMBAR: an Australian bush landscape with a cute wombat',
        'Lumba-lumba tidur setengah otak | FAKTA: Lumba-lumba tidur dengan mengistirahatkan setengah otaknya secara bergantian, sementara setengah lainnya tetap bangun supaya bisa naik ke permukaan untuk bernapas dan waspada. Satu matanya bahkan tetap terbuka. KAIT: Bayangin kamu tidur, tapi separuh otakmu tetap melek! GAMBAR: a bright blue sea with playful dolphins',
        'Lumba-lumba saling panggil nama | FAKTA: Setiap lumba-lumba punya siulan khas yang berfungsi seperti nama. Lumba-lumba lain bisa memanggilnya dengan menirukan siulan itu, dan penelitian menunjukkan mereka bisa mengingat siulan teman lama sampai puluhan tahun. KAIT: Lumba-lumba ternyata punya nama, dan mereka saling panggil! GAMBAR: a bright blue sea with playful dolphins',
        "Gagak bisa dendam sama manusia | FAKTA: Burung gagak bisa mengingat wajah manusia selama bertahun-tahun. Dalam penelitian di Amerika, gagak yang pernah 'diganggu' orang bertopeng terus memarahi topeng itu dan bahkan 'mengajari' gagak lain untuk ikut memarahinya. KAIT: Hati-hati sama burung ini. Dia ingat wajahmu... dan bisa dendam! GAMBAR: a park with trees and black crows on branches",
        'Berang-berang tidur gandengan tangan | FAKTA: Berang-berang laut sering tidur sambil bergandengan tangan atau melilitkan diri ke rumput laut supaya tidak hanyut terbawa arus dan terpisah dari kelompoknya. KAIT: Ada hewan yang tidurnya gandengan tangan biar nggak hanyut. So sweet! GAMBAR: a calm sea with kelp forest and floating sea otters',
        'Tikus ketawa kalau dikelitik | FAKTA: Penelitian menunjukkan tikus mengeluarkan suara seperti tertawa saat dikelitik, dengan nada sangat tinggi yang tidak bisa didengar telinga manusia. Tikus yang dikelitik bahkan mengejar tangan peneliti minta dikelitik lagi. KAIT: Tikus ternyata bisa ketawa! Tapi kita nggak bisa dengar. GAMBAR: a clean bright science lab with a cute white rat',
        'Pukulan udang mantis secepat peluru | FAKTA: Udang mantis bisa memukul dengan sangat cepat, seperti kecepatan peluru kecil. Pukulannya cukup kuat untuk memecahkan cangkang kerang, bahkan kaca akuarium. KAIT: Ada udang yang bisa mecahin kaca akuarium cuma pakai satu pukulan! GAMBAR: a colorful coral reef with a rainbow mantis shrimp',
        'Kuda laut jantan yang hamil | FAKTA: Pada kuda laut, yang hamil dan melahirkan adalah si jantan. Betina menitipkan telurnya di kantong perut jantan, lalu jantan mengandung dan melahirkan ratusan sampai ribuan bayi kuda laut. KAIT: Di dunia hewan ini, yang hamil dan melahirkan itu bapaknya! GAMBAR: a colorful coral reef with seahorses',
        'Komodo bisa hamil tanpa jantan | FAKTA: Komodo betina bisa bertelur dan menetaskan anak tanpa kawin dengan jantan. Kemampuan ini disebut partenogenesis dan pernah terjadi di kebun binatang di Inggris. Komodo adalah kadal terbesar di dunia dan hanya hidup liar di Indonesia. KAIT: Kadal raksasa dari Indonesia ini bisa punya anak tanpa pasangan! GAMBAR: a dry savanna island in Komodo with a big komodo dragon',
        'Burung hantu putar kepala 270° | FAKTA: Mata burung hantu tidak bisa bergerak di rongganya, jadi ia memutar kepalanya sampai sekitar 270 derajat untuk melihat ke sekeliling. Pembuluh darah di lehernya khusus supaya aliran darah tidak terputus. KAIT: Ada burung yang bisa nengok ke belakang tanpa balik badan! GAMBAR: a moonlit forest with a big owl on a branch',
        'Kalajengking nyala di sinar UV | FAKTA: Kalajengking akan menyala biru kehijauan kalau terkena sinar ultraviolet, karena ada zat khusus di lapisan kulit luarnya. Ilmuwan masih meneliti apa gunanya. KAIT: Ada hewan yang bisa nyala dalam gelap kayak lampu neon! GAMBAR: a desert at night with glowing blue scorpion under ultraviolet light',
        'Ikan mas ingatannya bukan 3 detik | FAKTA: Anggapan ikan mas koki cuma ingat 3 detik itu mitos. Penelitian menunjukkan ikan mas bisa mengingat sesuatu selama berbulan-bulan dan bisa dilatih mengenali warna, suara, dan waktu makan. KAIT: Katanya ikan mas cuma ingat 3 detik. Ternyata itu bohong besar! GAMBAR: a cozy room with a round goldfish bowl',
        'Banteng nggak marah karena merah | FAKTA: Banteng tidak marah karena warna merah. Banteng buta warna merah. Yang membuatnya menyeruduk adalah gerakan kain yang dikibas-kibaskan matador, apa pun warnanya. KAIT: Banteng ngamuk lihat kain merah? Salah! Dia bahkan nggak bisa lihat merah. GAMBAR: a sunny countryside field with a big bull',
        'Bunglon ganti warna bukan buat ngumpet | FAKTA: Bunglon mengubah warna kulitnya terutama untuk menunjukkan suasana hati, menarik pasangan, atau menyesuaikan suhu tubuh, bukan hanya untuk bersembunyi. Matanya juga bisa bergerak ke dua arah berbeda sekaligus. KAIT: Bunglon ganti warna buat ngumpet? Ternyata bukan itu alasan utamanya! GAMBAR: a lush tropical jungle with a colorful chameleon on a branch',
        'Nyamuk hewan paling mematikan | FAKTA: Hewan yang paling banyak menyebabkan kematian manusia setiap tahun bukan hiu, ular, atau harimau, tapi nyamuk, karena menyebarkan penyakit seperti malaria dan demam berdarah. KAIT: Hewan paling mematikan di dunia bukan hiu, bukan harimau... tapi yang sering kamu tepuk! GAMBAR: a bedroom at night with a cartoon mosquito near a lamp',
        'Siput punya ribuan gigi | FAKTA: Siput punya lidah khusus bernama radula yang dipenuhi ribuan gigi sangat kecil, dipakai untuk mengikis makanan. Gigi yang aus terus diganti dengan yang baru. KAIT: Hewan lemot ini ternyata punya gigi ribuan! GAMBAR: a lush garden with big snails on leaves after rain',
        "Siput bisa tidur 3 tahun | FAKTA: Saat cuaca sangat kering, beberapa jenis siput bisa 'tidur' panjang dengan menyegel cangkangnya sampai sekitar 3 tahun untuk bertahan hidup, lalu bangun lagi saat lembap. KAIT: Ada hewan yang sekali tidur bisa sampai 3 tahun! GAMBAR: a lush garden with big snails on leaves after rain",
        'Kolibri bisa terbang mundur | FAKTA: Kolibri adalah burung yang bisa terbang mundur dan diam melayang di udara. Sayapnya bisa mengepak puluhan kali per detik sampai berbunyi mendengung, dan jantungnya berdetak lebih dari 1.000 kali per menit saat terbang. KAIT: Ada burung yang bisa terbang mundur kayak helikopter! GAMBAR: a colorful flower garden with tiny hummingbirds',
        'Mata burung unta lebih besar dari otaknya | FAKTA: Mata burung unta sekitar 5 cm, lebih besar dari otaknya sendiri. Burung unta juga burung terbesar di dunia dan bisa berlari sekitar 70 km per jam. KAIT: Ada burung yang matanya lebih besar daripada otaknya! GAMBAR: an African savanna with ostriches running',
        "Kupu-kupu ngerasain pakai kaki | FAKTA: Kupu-kupu punya sensor rasa di kakinya. Saat hinggap di daun, ia 'mencicipi' dengan kaki untuk tahu apakah daun itu cocok untuk tempat bertelur. KAIT: Kupu-kupu itu nyicipin makanan pakai kaki! GAMBAR: a colorful flower garden with many butterflies",
        'Flamingo pink karena makanan | FAKTA: Flamingo lahir berwarna abu-abu keputihan. Warna pinknya berasal dari pigmen di udang kecil dan ganggang yang ia makan. Kalau makanannya berubah, warnanya bisa memudar. KAIT: Flamingo itu aslinya nggak pink! Terus kok jadi pink? GAMBAR: a shallow pink lake with many flamingos',
        'Koala sidik jarinya mirip manusia | FAKTA: Sidik jari koala sangat mirip dengan sidik jari manusia, sampai-sampai sulit dibedakan walau dilihat dengan mikroskop. KAIT: Ada hewan yang sidik jarinya hampir sama persis dengan manusia! GAMBAR: a eucalyptus forest with a sleepy koala on a tree',
        "Hidung anjing kayak sidik jari | FAKTA: Pola garis di hidung setiap anjing berbeda-beda, unik seperti sidik jari manusia. Pola ini bisa dipakai untuk mengenali anjing. KAIT: Anjing nggak punya sidik jari... tapi punya 'sidik hidung'! GAMBAR: a sunny park with happy dogs",
        'Penguin jantan mengerami telur | FAKTA: Penguin kaisar jantan mengerami telur di atas kakinya sekitar 2 bulan di tengah musim dingin Antartika, hampir tanpa makan, sementara betina pergi mencari makan ke laut. KAIT: Ada ayah yang rela nggak makan 2 bulan demi jagain telurnya! GAMBAR: a snowy Antarctic landscape with emperor penguins',
        'Gajah nggak bisa lompat | FAKTA: Gajah termasuk mamalia yang tidak bisa melompat karena tubuhnya sangat berat dan susunan tulang kakinya tidak memungkinkan. Tapi gajah bisa berjalan cepat dan berenang. KAIT: Hewan sebesar ini ternyata nggak bisa lompat sama sekali! GAMBAR: a savanna with elephants near a river',
        'Kuda nil keringat merah | FAKTA: Kuda nil mengeluarkan cairan kemerahan dari kulitnya yang berfungsi seperti tabir surya alami dan pelindung dari kuman. Karena warnanya, orang dulu mengira kuda nil berkeringat darah. KAIT: Ada hewan yang keringatnya merah kayak darah! GAMBAR: an African river with hippos',
        'Jantung paus biru sebesar mobil kecil | FAKTA: Paus biru adalah hewan terbesar yang pernah hidup di Bumi, lebih besar dari dinosaurus mana pun. Jantungnya bisa seberat sekitar 180 kg, kira-kira seukuran mobil bom-bom car, dan detaknya bisa terdengar dari jarak jauh. KAIT: Jantung hewan ini besarnya kayak mobil-mobilan bom-bom car! GAMBAR: a vast deep blue ocean with a giant blue whale',
        'Bintang laut nggak punya otak | FAKTA: Bintang laut tidak punya otak dan tidak punya darah. Sebagai ganti darah, ia memakai air laut. Kalau lengannya putus, banyak jenis bintang laut bisa menumbuhkannya lagi. KAIT: Ada hewan yang hidup tanpa otak dan tanpa darah! GAMBAR: a sunny beach tide pool with starfish',
        'Kukang primata berbisa | FAKTA: Kukang, hewan pemalu yang juga hidup di Indonesia, adalah satu-satunya primata berbisa. Bisanya keluar dari kelenjar di siku lalu dicampur dengan air liur. KAIT: Hewan imut berwajah boneka ini ternyata berbisa! GAMBAR: a tropical rainforest at night with a cute slow loris on a branch',
        'Mata tarsius sebesar otaknya | FAKTA: Tarsius dari Sulawesi punya mata yang sangat besar: satu bola matanya kira-kira sebesar otaknya sendiri. Matanya tidak bisa bergerak, jadi ia memutar kepala hampir 180 derajat. KAIT: Hewan mungil dari Sulawesi ini satu matanya segede otaknya! GAMBAR: a Sulawesi rainforest at night with a tiny tarsier',
        'Rafflesia bunga bau bangkai | FAKTA: Rafflesia arnoldii dari Sumatera adalah bunga tunggal terbesar di dunia, bisa selebar sekitar 1 meter. Bunga ini berbau seperti daging busuk untuk menarik lalat, dan tidak punya daun, batang, atau akar sendiri. KAIT: Bunga terbesar di dunia ada di Indonesia... tapi baunya kayak bangkai! GAMBAR: a Sumatra rainforest floor with a giant red rafflesia flower',
        "Cendrawasih si burung penari | FAKTA: Burung cendrawasih jantan dari Papua menari dan memamerkan bulunya yang indah untuk menarik betina. Beberapa jenis bahkan membersihkan 'panggung' tarinya dulu sebelum menari. KAIT: Burung dari Papua ini bersihin panggung dulu sebelum joget! GAMBAR: a Papua rainforest with a colorful bird of paradise",
        '17 ribu pulau = 46 tahun liburan | FAKTA: Indonesia adalah negara kepulauan terbesar di dunia dengan lebih dari 17 ribu pulau. Kalau kamu mengunjungi satu pulau setiap hari, kamu butuh lebih dari 46 tahun untuk mendatangi semuanya. KAIT: Kalau tiap hari liburan ke satu pulau di Indonesia, kapan selesainya? GAMBAR: a tropical archipelago with many small green islands in turquoise sea',
        'Krakatau suara paling keras | FAKTA: Letusan Gunung Krakatau tahun 1883 menghasilkan salah satu suara paling keras dalam sejarah yang tercatat. Suaranya terdengar sampai pulau Rodrigues dekat Afrika, sekitar 4.800 km jauhnya. KAIT: Suara paling keras dalam sejarah tercatat berasal dari Indonesia! GAMBAR: a volcano island in the sea with a big smoke cloud, cartoon style',
        "Tambora bikin Eropa tanpa musim panas | FAKTA: Letusan Gunung Tambora di Sumbawa tahun 1815 adalah letusan gunung berapi terbesar dalam sejarah tercatat. Abunya menutupi langit sehingga tahun 1816 dijuluki 'tahun tanpa musim panas' di Eropa dan Amerika. KAIT: Gunung di Indonesia pernah bikin Eropa nggak punya musim panas! GAMBAR: a giant volcano with ash clouds covering the sky",
        'Danau Toba bekas gunung super | FAKTA: Danau Toba di Sumatera Utara adalah danau vulkanik terbesar di dunia. Danau ini terbentuk dari letusan gunung api super sekitar 74.000 tahun lalu. Pulau Samosir di tengahnya hampir seluas negara Singapura. KAIT: Danau cantik di Sumatera ini dulunya gunung api super! GAMBAR: a huge blue lake surrounded by green hills with an island in the middle',
        'Bayi punya 300 tulang | FAKTA: Bayi lahir dengan sekitar 300 tulang. Saat tumbuh dewasa, banyak tulang menyatu sehingga orang dewasa hanya punya 206 tulang. KAIT: Bayi punya tulang lebih banyak dari orang dewasa. Ke mana sisanya? GAMBAR: a bright hospital nursery room with baby cribs',
        'Kamu lebih tinggi di pagi hari | FAKTA: Tinggi badan manusia sedikit lebih tinggi di pagi hari, sekitar 1 cm. Seharian berdiri dan duduk membuat bantalan tulang belakang tertekan, lalu kembali mengembang saat kita tidur. KAIT: Coba ukur tinggi badanmu pagi dan malam. Hasilnya beda! GAMBAR: a cozy bedroom in the morning with a height chart on the wall',
        'Otak nggak bisa merasakan sakit | FAKTA: Jaringan otak sendiri tidak punya reseptor rasa sakit. Karena itu, pada beberapa operasi otak, pasien bisa tetap sadar dan diajak bicara. Sakit kepala berasal dari jaringan dan pembuluh di sekitar otak. KAIT: Otak yang bikin kamu ngerasain sakit... ternyata nggak bisa sakit! GAMBAR: a bright science classroom with a big brain model',
        "DNA-mu sepanjang ratusan kali ke Matahari | FAKTA: Jika seluruh DNA dari semua sel di tubuh satu orang disambung dan direntangkan, panjangnya bisa mencapai puluhan miliar kilometer, cukup untuk bolak-balik Bumi ke Matahari ratusan kali. KAIT: Di dalam tubuhmu ada 'benang' yang bisa bolak-balik ke Matahari ratusan kali! GAMBAR: a science lab with a giant glowing DNA helix model",
        'Manusia bersinar dalam gelap | FAKTA: Tubuh manusia sebenarnya memancarkan cahaya yang sangat lemah, sekitar 1.000 kali lebih lemah dari yang bisa dilihat mata. Ilmuwan Jepang berhasil memotretnya dengan kamera super sensitif. KAIT: Kamu sebenarnya bersinar dalam gelap! Cuma mata kita nggak bisa lihat. GAMBAR: a dark science lab with a special camera',
        'Pisang sedikit radioaktif | FAKTA: Pisang mengandung kalium, dan sebagian kecil kalium bersifat radioaktif alami. Tapi jumlahnya sangat kecil dan sama sekali tidak berbahaya. Kamu perlu makan jutaan pisang sekaligus baru berbahaya. KAIT: Buah yang kamu makan tiap hari ini ternyata radioaktif. Tenang, aman kok! GAMBAR: a colorful fruit market stall full of bananas',
        'Pisang itu berry, stroberi bukan | FAKTA: Secara ilmu botani, pisang termasuk buah beri (berry), sedangkan stroberi justru bukan beri. Biji stroberi ada di luar buahnya. KAIT: Stroberi itu bukan berry. Yang berry malah... pisang! GAMBAR: a colorful fruit market stall with bananas and strawberries',
        'Petir 5x lebih panas dari Matahari | FAKTA: Petir bisa mencapai sekitar 30.000 derajat Celsius, kira-kira 5 kali lebih panas dari permukaan Matahari. Panas ini membuat udara memuai sangat cepat dan menghasilkan suara guntur. KAIT: Ada yang lebih panas dari permukaan Matahari... dan sering muncul pas hujan! GAMBAR: a dramatic stormy sky with lightning over a village',
        "Menara Eiffel tumbuh di musim panas | FAKTA: Menara Eiffel di Paris bisa bertambah tinggi sekitar 15 cm saat musim panas karena besinya memuai kena panas, lalu menyusut lagi saat cuaca dingin. KAIT: Menara Eiffel bisa 'tumbuh' tiap musim panas! GAMBAR: the Eiffel Tower in Paris on a sunny summer day",
        'Sehari di Venus > setahunnya | FAKTA: Venus berputar sangat lambat: satu hari di Venus (sekitar 243 hari Bumi) lebih lama daripada satu tahunnya (sekitar 225 hari Bumi). Venus juga berputar terbalik, jadi matahari terbit dari barat. KAIT: Ada planet yang satu harinya lebih lama dari satu tahunnya! GAMBAR: outer space with a glowing yellow planet Venus and stars',
        "Cahaya Matahari umurnya 8 menit | FAKTA: Cahaya Matahari butuh sekitar 8 menit untuk sampai ke Bumi. Jadi Matahari yang kamu lihat sebenarnya adalah Matahari 8 menit yang lalu. KAIT: Matahari yang kamu lihat sekarang itu sebenarnya 'masa lalu'! GAMBAR: a sunrise over rice fields with a big glowing sun",
        'Satu sendok bintang neutron | FAKTA: Bintang neutron sangat padat. Satu sendok teh materinya diperkirakan beratnya bisa mencapai miliaran ton, lebih berat dari sebuah gunung. KAIT: Satu sendok teh benda ini lebih berat dari satu gunung! GAMBAR: outer space with a small glowing neutron star and swirling light',
        'Jejak kaki di Bulan masih ada | FAKTA: Bulan tidak punya angin dan hujan, jadi jejak kaki astronaut yang mendarat sejak tahun 1969 kemungkinan masih ada sampai sekarang dan bisa bertahan sangat lama. KAIT: Jejak kaki dari tahun 1969 ini masih utuh sampai sekarang! GAMBAR: the gray moon surface with astronaut footprints and Earth in the sky',
        'Bulan makin menjauh | FAKTA: Bulan menjauh dari Bumi sekitar 3,8 cm setiap tahun, kira-kira secepat kuku kita tumbuh. Dulu Bulan terlihat jauh lebih besar dari langit Bumi. KAIT: Bulan pelan-pelan kabur dari Bumi. Tiap tahun! GAMBAR: a night sky over a village with a big bright full moon',
        'Tembok China nggak kelihatan dari angkasa | FAKTA: Anggapan Tembok Besar China bisa dilihat dengan mata telanjang dari luar angkasa adalah mitos. Temboknya memang sangat panjang, tapi terlalu sempit dan warnanya mirip tanah di sekitarnya. Astronaut pun mengakui sulit melihatnya. KAIT: Katanya Tembok China kelihatan dari luar angkasa. Astronaut bilang: nggak! GAMBAR: the Great Wall of China on green mountains',
        'Kartu remi lebih banyak dari atom Bumi | FAKTA: Ada sangat banyak cara untuk mengocok 52 kartu remi: jumlahnya angka 8 dengan 67 nol di belakangnya, lebih banyak dari jumlah atom di seluruh planet Bumi. Jadi kocokan kartumu kemungkinan besar belum pernah terjadi dalam sejarah. KAIT: Setiap kali kamu ngocok kartu, susunannya mungkin belum pernah ada sepanjang sejarah! GAMBAR: a cozy pos ronda guard post at night with playing cards on a table',
    ],
    "wonogiri": [
        "Bumi Angker Desa Pengkol, Jatiroto | FAKTA: Warga Desa Pengkol, Kecamatan Jatiroto, mengeramatkan "
        "Bumi Angker, petilasan Mbah Kajoran (keturunan bangsawan Surakarta yang menolak bekerja sama dengan "
        "penjajah lalu menetap di Pengkol). Kayu di sana pantang diambil, bahkan ranting. Konon gergaji tak "
        "mempan memotong kayu laban di sana, dan pohon ketos di samping makam dianggap paling keramat. Warga "
        "percaya ada macan gaib penjaga (bekas peliharaan Mbah Kajoran) yang menampakkan diri pada orang yang "
        "meremehkan atau berkata kasar di malam hari.",
        "Jalan horor Gunung Tunggangan | FAKTA: Gunung Tunggangan, punggung bukit antara Kecamatan Jatiroto dan "
        "Tirtomoyo, dijuluki jalan paling ekstrem dan horor di Wonogiri: menanjak, berliku, gelap, di tengah "
        "hutan jati. Ada batu keramat Watu Dukun; pengendara yang lewat melempar koin sambil berkata "
        "'kulo nuwun' agar selamat. Warga percaya ada penunggu yang membuat pengendara tersesat, merasa melaju "
        "di aspal mulus padahal keluar jalur. Bus dan truk pernah tersesat ke hutan jati.",
        "Desa mati di dasar Waduk Gajah Mungkur | FAKTA: Waduk Gajah Mungkur dibangun mulai 1976 dan "
        "menenggelamkan puluhan desa. Saat kemarau panjang air surut, bekas desa seperti Betal Lawas muncul "
        "lagi, lengkap dengan bekas jalan, jembatan, dan makam-makam kuno (kijing) yang menyembul dari dasar "
        "waduk. Warga yang dulu pindah atau transmigrasi meninggalkan kampung, rumah, dan makam leluhurnya.",
        "Alas Donoloyo, hutan jati keramat | FAKTA: Alas Donoloyo di Wonogiri adalah cagar alam berisi "
        "ratusan pohon jati raksasa berusia ratusan tahun. Namanya dari Ki Ageng Donoloyo, sesepuh/pendiri desa "
        "yang menurut cerita adalah prajurit Majapahit yang melarikan diri ke sana. Kayu jatinya terkenal kuat "
        "dan konon pernah dipakai untuk bangunan kerajaan, tapi warga pantang mengambil kayu di kawasan punden "
        "karena dipercaya membawa celaka.",
        "Mitos Bajul Putih Giriwoyo | FAKTA: Desa Gedongrejo, Kecamatan Giriwoyo, punya mitos bajul (buaya) "
        "putih dan ringin (beringin) putih. Warga percaya para pejabat pantang melintasi kawasan itu karena "
        "bisa tertimpa celaka atau kehilangan jabatan.",
        "Mitos Gunung Pegat | FAKTA: Gunung Pegat dilewati jalur utama Gunungkidul-Wonogiri-Pacitan yang "
        "penuh tikungan tajam, tanjakan, turunan, dan minim lampu jalan. Mitosnya, pengantin baru tidak boleh "
        "lewat sini karena bisa 'pegat' (bercerai). Orang tua masih menasihati anaknya agar mencari jalan lain.",
        "Pohon ketapang keramat Pantai Sembukan | FAKTA: Pantai Sembukan di Kecamatan Paranggupito, pantai "
        "karang di selatan Wonogiri, dikenal sebagai tempat wisata ritual. Ada pohon ketapang yang dikeramatkan "
        "dan kerap dijadikan tempat ritual oleh peziarah, terutama di malam-malam tertentu.",
        "Macan jadi-jadian dan makam 40 hari | FAKTA: Ada tradisi di sebagian warga Wonogiri menunggui makam "
        "orang yang baru meninggal selama 40 hari karena mitos macan jadi-jadian yang konon datang mengganggu "
        "makam baru.",
    ],
    "legenda": [
        "Malin Kundang (Sumatera Barat) - anak durhaka dikutuk jadi batu | PAKEM: Malin anak janda miskin "
        "Mande Rubayah di Pantai Air Manis, Padang. Malin pamit merantau naik kapal saudagar. Bertahun-tahun "
        "kemudian Malin jadi saudagar kaya dan beristri. Kapalnya berlabuh di kampung halaman. Mande Rubayah "
        "datang memeluknya, tapi Malin malu, menyangkal bahwa itu ibunya dan mengusirnya. Sang ibu sakit hati "
        "dan berdoa memohon keadilan. Badai datang, kapal hancur, Malin berubah menjadi batu (Batu Malin "
        "Kundang di Pantai Air Manis). Pesan: berbakti kepada ibu.",
        "Sangkuriang dan Dayang Sumbi (Jawa Barat) - asal-usul Gunung Tangkuban Perahu | PAKEM: Dayang Sumbi "
        "punya anak Sangkuriang dan anjing setia Si Tumang (sebenarnya ayah Sangkuriang, titisan dewa). "
        "Sangkuriang berburu, gagal dapat buruan, lalu Si Tumang tewas olehnya. Dayang Sumbi marah dan memukul "
        "kepala Sangkuriang dengan centong nasi hingga berbekas luka, lalu Sangkuriang pergi mengembara. "
        "Bertahun kemudian mereka bertemu tanpa saling mengenali (Dayang Sumbi tetap awet muda) dan Sangkuriang "
        "ingin menikahinya. Dayang Sumbi melihat bekas luka di kepala dan sadar itu anaknya. Ia memberi syarat: "
        "membuat danau dan perahu besar dalam satu malam. Sangkuriang dibantu makhluk halus. Hampir selesai, "
        "Dayang Sumbi membentangkan kain merah di timur dan menumbuk lesung sehingga ayam berkokok seperti "
        "fajar. Makhluk halus lari. Sangkuriang marah dan menendang perahunya hingga tertelungkup menjadi "
        "Gunung Tangkuban Perahu. Pesan: jangan memaksakan kehendak.",
        "Timun Mas dan Buto Ijo (Jawa Tengah) - gadis kecil kabur dari raksasa | PAKEM: Mbok Srini, janda "
        "tua, ingin punya anak. Raksasa Buto Ijo memberi biji timun dengan syarat anaknya diserahkan saat "
        "berumur 17 tahun. Dari timun emas lahirlah Timun Mas. Saat Buto Ijo datang menagih, Mbok Srini memberi "
        "Timun Mas bungkusan dari seorang pertapa. Timun Mas lari; saat dikejar ia melempar biji timun (jadi "
        "ladang timun), jarum (jadi hutan bambu), garam (jadi lautan), dan terasi (jadi lautan lumpur "
        "mendidih) yang menenggelamkan Buto Ijo. Timun Mas selamat dan kembali hidup bahagia bersama Mbok "
        "Srini. Pesan: keberanian dan kecerdikan.",
        "Roro Jonggrang dan Bandung Bondowoso (Jawa Tengah) - seribu candi dalam semalam | PAKEM: Bandung "
        "Bondowoso mengalahkan Prabu Boko dan ingin menikahi putrinya, Roro Jonggrang. Roro Jonggrang tidak mau, "
        "lalu memberi syarat: seribu candi dalam satu malam. Bandung Bondowoso dibantu bala jin. Saat candi "
        "sudah 999, Roro Jonggrang membangunkan para gadis untuk menumbuk padi dan membakar jerami di timur "
        "sehingga ayam berkokok. Para jin pergi. Bandung Bondowoso tahu dicurangi dan mengutuk Roro Jonggrang "
        "menjadi arca, pelengkap candi ke-1000 (kisah Candi Prambanan). Pesan: kejujuran.",
        "Asal-usul Danau Toba (Sumatera Utara) - nelayan dan ikan ajaib | PAKEM: Toba, petani/nelayan, "
        "memancing ikan emas besar yang berubah menjadi putri cantik. Mereka menikah dengan janji Toba tidak "
        "akan pernah menyebut asal-usul istrinya sebagai ikan. Mereka punya anak, Samosir, yang suka makan. "
        "Suatu hari Samosir memakan bekal ayahnya. Toba marah dan berteriak 'dasar anak ikan!'. Janji "
        "dilanggar, istri dan anaknya menghilang, hujan deras turun, air menggenang menjadi Danau Toba dan "
        "Pulau Samosir di tengahnya. Pesan: tepati janji.",
        "Bawang Merah Bawang Putih - saudara tiri yang jahat dan labu ajaib | PAKEM: Bawang Putih yang rajin "
        "tinggal dengan ibu tiri dan saudara tiri Bawang Merah yang malas. Saat mencuci di sungai, kain ibu "
        "tirinya hanyut. Bawang Putih menyusuri sungai, bertemu nenek di gubuk, dan membantu pekerjaan nenek. "
        "Nenek memberi pilihan labu; Bawang Putih memilih labu kecil yang ternyata berisi emas permata. Bawang "
        "Merah iri, sengaja menghanyutkan kain, malas dan kasar pada nenek, memilih labu besar yang ternyata "
        "berisi binatang berbisa. Bawang Merah dan ibunya menyesal. Pesan: kebaikan berbuah kebaikan.",
        "Keong Mas (Jawa Timur) - putri yang dikutuk jadi keong | PAKEM: Putri Candra Kirana dari Kerajaan "
        "Daha bertunangan dengan Raden Inu Kertapati. Galuh Ajeng yang iri meminta penyihir mengutuk Candra "
        "Kirana menjadi keong emas dan membuangnya ke sungai. Keong ditemukan Mbok Rondo, nenek miskin pencari "
        "ikan. Setiap Mbok Rondo pulang, makanan sudah tersedia. Ia mengintip dan melihat keong berubah menjadi "
        "putri; kutukan pun hilang. Raden Inu yang terus mencari akhirnya bertemu Candra Kirana dan mereka "
        "menikah. Pesan: kesabaran dan ketulusan.",
        "Lutung Kasarung (Jawa Barat) - pangeran berwujud kera | PAKEM: Prabu Tapa Agung memilih putri "
        "bungsunya Purbasari menjadi ratu. Kakaknya, Purbararang, iri lalu membuat kulit Purbasari penuh bercak "
        "dan mengasingkannya ke hutan. Purbasari ditemani seekor lutung (kera hitam), Lutung Kasarung, yang "
        "sebenarnya dewa Guruminda. Lutung menunjukkan telaga ajaib; Purbasari mandi dan kulitnya sembuh. "
        "Purbararang menantang adu panjang rambut (Purbasari menang) lalu adu ketampanan tunangan. Purbasari "
        "memilih Lutung, yang lalu berubah menjadi pemuda tampan. Purbasari menjadi ratu dan memaafkan kakaknya. "
        "Pesan: kebaikan hati.",
        "Jaka Tarub dan Tujuh Bidadari (Jawa Tengah) - selendang bidadari yang dicuri | PAKEM: Jaka Tarub "
        "melihat tujuh bidadari mandi di telaga dan menyembunyikan selendang Nawangwulan. Nawangwulan tidak bisa "
        "kembali ke kahyangan, lalu menikah dengan Jaka Tarub dan punya anak, Nawangsih. Nawangwulan memasak "
        "nasi dari sebutir padi dan melarang suaminya membuka tutup periuk. Jaka Tarub melanggar; kesaktian "
        "hilang dan padi di lumbung cepat habis. Di dasar lumbung Nawangwulan menemukan selendangnya, lalu "
        "kembali ke kahyangan sambil berjanji menengok Nawangsih. Pesan: jujur dan menepati janji.",
        "Asal-usul Banyuwangi (Jawa Timur) - air sungai yang menjadi harum | PAKEM: Raden Banterang, raja "
        "Blambangan, menikah dengan Surati. Surati menolak ajakan kakaknya untuk membalas dendam pada Banterang. "
        "Kakaknya lalu memfitnah Surati seolah ingin mencelakai Banterang. Banterang percaya dan membawa Surati "
        "ke tepi sungai. Surati bersumpah: jika ia tak bersalah, air sungai akan berbau harum. Surati terjun ke "
        "sungai dan airnya menjadi harum. Banterang sangat menyesal; tempat itu dinamai Banyuwangi (air wangi). "
        "Pesan: jangan mudah percaya fitnah.",
        "Batu Menangis (Kalimantan Barat) - gadis cantik yang durhaka | PAKEM: Darmi, gadis cantik tapi "
        "manja dan malas, tinggal bersama ibunya yang miskin. Saat ke pasar, Darmi berjalan di depan dan ibunya "
        "di belakang. Setiap orang bertanya, Darmi berkata ibunya adalah pembantunya. Sang ibu sedih dan berdoa. "
        "Perlahan tubuh Darmi berubah menjadi batu dari kaki ke atas; ia menangis minta ampun, tapi terlambat. "
        "Batu itu terus mengeluarkan air seperti menangis. Pesan: hormati orang tua.",
        "Ande-Ande Lumut dan Klenting Kuning (Jawa Timur) - sayembara mencari istri | PAKEM: Ande-Ande Lumut "
        "(Panji Asmarabangun yang menyamar) mencari istri. Klenting Merah, Biru, dan Hijau menyeberang sungai "
        "dibantu Yuyu Kangkang dengan imbalan dicium. Klenting Kuning, yang selalu disuruh-suruh, menolak dan "
        "memukul Yuyu Kangkang dengan sapu lidi saktinya hingga sungai surut. Ande-Ande Lumut menolak ketiga "
        "kakak itu dan memilih Klenting Kuning, yang ternyata Dewi Sekartaji, istrinya yang hilang. Pesan: "
        "kesetiaan dan harga diri.",
        "Si Kancil dan Buaya - kancil cerdik menyeberangi sungai | PAKEM: Kancil ingin menyeberang sungai ke "
        "kebun buah, tapi sungainya penuh buaya lapar. Kancil berkata raja menyuruhnya menghitung jumlah buaya "
        "untuk dibagi hadiah. Buaya-buaya berbaris; Kancil melompat di punggung mereka sambil menghitung. "
        "Sampai di seberang, Kancil mengaku menipu dan lari ke hutan. Pesan: kecerdikan mengalahkan kekuatan.",
        "Asal-usul Rawa Pening (Jawa Tengah) - Baru Klinthing dan lidi ajaib | PAKEM: Baru Klinthing, anak "
        "berwujud naga, bertapa melingkari bukit. Warga desa tanpa sadar memotong tubuhnya untuk pesta. Baru "
        "Klinthing menjelma anak kecil penuh luka dan meminta makan, tapi warga yang sombong mengusirnya; hanya "
        "Nyai Latung, nenek miskin, yang memberinya makan. Baru Klinthing menancapkan lidi dan menantang warga "
        "mencabutnya; tak ada yang bisa. Saat ia mencabutnya, air memancar deras menjadi banjir besar dan "
        "membentuk Rawa Pening. Nyai Latung selamat naik lesung. Pesan: jangan sombong, suka menolong.",
        "Asal-usul Selat Bali - Manik Angkeran dan naga Basuki | PAKEM: Begawan Sidi Mantra punya anak Manik "
        "Angkeran yang gemar berjudi hingga terlilit utang. Sidi Mantra meminta harta kepada naga Basuki di "
        "Gunung Agung dengan membunyikan genta. Manik Angkeran mencuri genta itu, meminta harta, lalu memotong "
        "ekor naga yang berpermata; naga murka dan Manik Angkeran terbakar jadi abu. Sidi Mantra memohon ampun; "
        "naga menghidupkan Manik Angkeran kembali setelah ekornya utuh. Manik Angkeran tinggal di Bali, Sidi "
        "Mantra menggoreskan tongkatnya ke tanah dan terbentuklah Selat Bali. Pesan: jauhi keserakahan.",
        "Situ Bagendit (Jawa Barat) - janda kaya yang kikir | PAKEM: Nyai Bagendit, janda kaya raya yang "
        "sangat kikir dan kejam pada warga miskin. Seorang kakek pengemis meminta sedikit makanan, tapi diusir. "
        "Kakek itu menancapkan tongkatnya ke tanah dan menantang Nyai Bagendit mencabutnya; tak ada yang bisa. "
        "Saat kakek mencabutnya, air memancar deras membanjiri rumah Nyai Bagendit beserta hartanya, membentuk "
        "danau Situ Bagendit. Pesan: jangan kikir, berbagi dengan sesama.",
    ],
    "horor": [
        "KKN di Desa Penari (Jawa Timur) | FAKTA: Kisah horor yang viral di Twitter tahun 2019 lewat akun "
        "SimpleMan, lalu difilmkan tahun 2022. Konon sekelompok mahasiswa KKN di desa terpencil di hutan Jawa "
        "Timur melanggar pantangan desa. Muncul sosok penari cantik bernama Badarawuhi, suara gamelan di tengah "
        "hutan, dan tempat terlarang yang tidak boleh didatangi. Pesan warga: hormati aturan tempat yang kamu datangi.",
        "Lawang Sewu, Semarang | FAKTA: Gedung tua peninggalan Belanda, dulu kantor perusahaan kereta api "
        "Hindia Belanda (NIS), dibangun awal 1900-an. Dijuluki Lawang Sewu (seribu pintu) karena pintu dan "
        "jendelanya sangat banyak. Saat pendudukan Jepang, ruang bawah tanahnya konon dipakai sebagai penjara. "
        "Banyak pengunjung mengaku melihat sosok noni Belanda dan mendengar suara dari ruang bawah tanah.",
        "Si Manis Jembatan Ancol, Jakarta | FAKTA: Legenda urban Jakarta tentang arwah perempuan cantik bernama "
        "Mariam yang konon meninggal tragis di sekitar Jembatan Ancol pada zaman dulu. Konon ia menampakkan diri "
        "sebagai gadis manis yang menumpang kendaraan di malam hari lalu menghilang. Kisahnya pernah dibuat film "
        "dan sinetron.",
        "Asal-usul nama Pontianak | FAKTA: Legenda Kalimantan Barat: saat Sultan Syarif Abdurrahman Alkadrie "
        "membuka wilayah di pertemuan Sungai Kapuas dan Sungai Landak (1771), rombongannya konon diganggu "
        "kuntilanak. Sultan mengusirnya dengan tembakan meriam, lalu tempat itu dinamai Pontianak (dari kata "
        "kuntilanak). Tradisi meriam karbit di sana dikaitkan dengan kisah ini.",
        "Wewe Gombel, Semarang | FAKTA: Legenda Jawa Tengah dari daerah Bukit Gombel, Semarang. Wewe gombel "
        "konon sosok perempuan tua yang menyembunyikan anak-anak yang ditelantarkan orang tuanya atau main "
        "sampai magrib, dan baru mengembalikannya bila orang tuanya menyesal. Pesan: anak pulang sebelum magrib, "
        "orang tua sayangi anaknya.",
        "Pantangan baju hijau di Pantai Selatan | FAKTA: Mitos pesisir selatan Jawa (seperti Parangtritis dan "
        "Pelabuhan Ratu): pengunjung dilarang memakai baju hijau karena konon warna kesukaan Nyi Roro Kidul, "
        "dan yang melanggar bisa 'diambil' ombak. Ombak pantai selatan memang besar dan berbahaya (arus balik), "
        "jadi warga selalu mengingatkan untuk berhati-hati.",
        "Pasar Setan Gunung Lawu | FAKTA: Cerita yang sering dibagikan pendaki Gunung Lawu (perbatasan Jawa "
        "Tengah & Jawa Timur): di jalur pendakian konon terdengar suara pasar ramai orang tawar-menawar padahal "
        "tidak ada siapa pun. Pendaki dianjurkan tetap sopan, tidak sombong, dan tidak berkata kasar di gunung.",
        "Kuyang dari Kalimantan | FAKTA: Legenda Kalimantan tentang manusia (biasanya perempuan) penganut ilmu "
        "hitam yang kepalanya bisa lepas dan terbang di malam hari dengan organ tubuh menjuntai, konon mengincar "
        "bayi dan ibu yang baru melahirkan. Warga memasang benda tajam seperti duri atau daun berduri di sekitar "
        "rumah untuk menangkalnya.",
        "Heboh babi ngepet di Depok 2021 | FAKTA: April 2021 warga Depok heboh menangkap 'babi ngepet' yang "
        "dikira pesugihan pencuri uang. Belakangan polisi mengungkap kejadian itu rekayasa: babinya dibeli "
        "online dan pembuat hoaksnya ditangkap. Mitos babi ngepet sendiri dipercaya turun-temurun: orang yang "
        "berubah jadi babi untuk mencuri uang, dijaga temannya yang menunggui lilin.",
        "Pocong dan tali yang lupa dilepas | FAKTA: Kepercayaan warga di Jawa: pocong konon arwah yang kain "
        "kafannya masih terikat karena tali pocongnya lupa dilepas saat dimakamkan, sehingga ia meloncat-loncat "
        "dan menampakkan diri untuk minta talinya dibuka.",
        "Tuyul pencuri uang | FAKTA: Kepercayaan di Jawa: tuyul makhluk kecil seperti anak botak yang konon "
        "dipelihara orang untuk pesugihan dan disuruh mencuri uang tetangga. Warga percaya tuyul bisa dikecoh "
        "dengan menaruh kepiting, kacang hijau, atau mainan karena tuyul suka bermain dan lupa tugasnya.",
        "Genderuwo di pohon besar | FAKTA: Mitos Jawa tentang genderuwo, makhluk besar berbulu lebat berbau "
        "menyengat yang konon tinggal di pohon besar, batu besar, atau bangunan tua. Konon suka menggoda manusia "
        "dan bisa menyamar jadi orang yang dikenal.",
        "Leak di Bali | FAKTA: Dalam kepercayaan Bali, leak adalah orang yang mempelajari ilmu hitam dan konon bisa "
        "berubah wujud (misalnya kepala melayang atau bola api) di malam hari. Kisahnya terkait mitologi Calon "
        "Arang dan Rangda dalam pertunjukan Barong.",
        "Alas Roban, Batang | FAKTA: Hutan di jalur Pantura Jawa Tengah (Kabupaten Batang) yang terkenal "
        "dengan tanjakan dan tikungan tajamnya. Sejak lama warga dan sopir truk bercerita tentang kejadian "
        "mistis di sana, sehingga banyak yang membunyikan klakson sebagai tanda permisi saat melintas.",
    ],
    "kisah-kartun": [
        "Mak Ijah si ibu kos galak diam-diam selalu membayar uang kuliah anak kosnya yang menunggak",
        "Bang Jali selalu menyisihkan satu bungkus nasi tiap malam, ternyata untuk kakek penjaga palang kereta",
        "Dodi menabung receh berbulan-bulan untuk membelikan kacamata baru Nek Warsih",
        "Pak RT Darto yang penakut berani masuk rumah terbakar demi menyelamatkan kucing Dodi",
        "Mas Gendeng yang dianggap gila ternyata dulu guru yang menyelamatkan murid-muridnya dari banjir",
        "Raka pura-pura sakit tiap Jumat, ternyata diam-diam bekerja demi biaya berobat ibunya",
        "Sari kalah lomba cerdas cermat karena menolong peserta lain yang pingsan",
        "Ustad Gopur yang sok sakti akhirnya mengaku tidak bisa apa-apa, tapi justru warga makin sayang padanya",
        "Mbah Suro diam-diam merawat makam tua yang ternyata makam sahabat masa kecilnya",
        "dompet berisi foto lama ditemukan Bang Jali, pemiliknya ternyata pelanggan pertamanya 10 tahun lalu",
        "warga kampung patungan membuat kejutan ulang tahun untuk Mak Ijah yang selalu galak",
        "Nek Warsih menunggu surat dari cucunya setiap sore di depan gang, Dodi diam-diam menulisinya surat",
    ],
    "lucu": [
        "salah kirim pesan curhat ke grup keluarga",
        "pura-pura sakit biar nggak sekolah, tapi emak terlalu peka",
        "ikut lomba 17-an dan semuanya kacau",
        "ngutang di warung yang bukunya dipegang emak-emak paling teliti sekampung",
        "pertama kali naik ojol dan salah naik motor orang",
        "kerja kelompok yang cuma satu orang yang kerja",
        "kondangan tapi salah gedung",
        "rebutan remote TV dengan nenek yang ternyata jago main game",
        "ngirit akhir bulan dengan cara paling absurd",
        "salah paham dengan tetangga baru yang ternyata artis",
    ],
    "horor-lucu": [
        "hantu kos yang ternyata takut sama ibu kos",
        "pocong yang tidak bisa pulang karena lupa jalan",
        "kuntilanak yang ikut audisi nyanyi",
        "tuyul yang bangkrut karena semua orang pakai e-wallet",
        "uji nyali tapi hantunya malah curhat soal kerjaan",
        "rumah angker yang hantunya minta dibayarin listrik",
        "hantu yang ketakutan lihat video TikTok manusia",
        "ronda malam yang semua pesertanya ternyata penakut",
        "pocong yang ikut lomba balap karung 17-an",
        "kuntilanak yang salah alamat dan nyasar ke kos cowok",
    ],
}

SUASANA = [
    "Variasikan waktu antar tempat (senja ungu, tengah malam biru, subuh berkabut, sore oranye).",
    "Gunakan palet warna berbeda tiap tempat (hijau toska, ungu, oranye hangat, biru dingin, kuning lampu).",
    "Campur tempat dalam ruangan dan luar ruangan.",
    "Tambahkan suasana cuaca berbeda (hujan, gerimis, kabut, langit cerah berbintang).",
]

RESEP_SERU = """Resep cerita yang SERU (wajib diikuti):
1. HOOK 3 detik pertama: kalimat pembuka yang bikin penasaran/kaget
   (contoh: "Jam dua belas malam, ada yang ngetok pintu kos Raka... padahal kamarnya di lantai tiga.").
2. Perkenalan singkat situasi (maks 2 adegan), langsung masuk masalah.
3. Konflik naik bertahap: tiap 2-3 adegan ada kejutan/kejadian baru yang lebih parah.
4. DIALOG ADALAH BINTANGNYA: minimal 65% adegan berisi omongan langsung tokoh (bukan narasi),
   saling sahut cepat, reaksi lebay, teriakan, bisikan, celetukan lucu. Narator hanya penghubung
   singkat (maks 1 kalimat pendek per adegan, jangan 2 adegan narasi berturut-turut).
4b. Setiap tokoh WAJIB bicara sesuai "CIRI BICARA"-nya (logat & kalimat andalan); kalimat andalan
   tiap tokoh muncul minimal 1x, dan sebaiknya jadi bagian lucu/twist.
5. Detail yang relate dan spesifik (nama makanan, merek umum, kebiasaan orang Indonesia).
6. Klimaks: momen paling tegang / paling kacau.
7. Ending TWIST atau PUNCHLINE yang tak terduga, lalu 1 kalimat penutup yang bikin orang
   pengen komen (contoh: "Kalian pernah ngalamin juga nggak?").
8. Bikin MENARIK: tokoh utama punya tujuan & taruhan yang jelas (apa yang dia kejar / takut kehilangan),
   ada 1 lelucon/kebiasaan yang diulang lalu terbayar di ending (running gag), minimal 2 kejutan yang
   tidak tertebak, dan gambaran yang hidup (suara, bau, benda khas) supaya penonton seolah ada di sana.
9. Jangan klise: hindari ending "ternyata cuma mimpi" atau "ternyata cuma kucing".
Kalimat pendek-pendek dan bertenaga. Hindari kalimat datar dan penjelasan bertele-tele.

GAYA BAHASA (JANGAN KAKU, ini tontonan hiburan TikTok):
- Tulis seperti orang Indonesia NGOBROL sehari-hari, bukan bahasa buku/berita. Pakai kata santai:
  "nggak, udah, banget, kok, sih, dong, deh, kan, lho, emang, gimana, kenapa sih, buset, astaga, waduh".
- DILARANG kata baku kaku: "tersebut, kemudian, namun, akan tetapi, oleh karena itu, merupakan,
  sangat, sedang (untuk 'lagi'), tidak (pakai 'nggak'), sudah (pakai 'udah'), apakah, bagaimana".
- Dialog saling potong & nyeletuk: "Eh tunggu—", "Lah kok gitu?!", "Hah?! Serius?", "Ya ampun...".
- Narator gaya storyteller TikTok yang asyik, bukan pembaca berita: "Nah, di sinilah masalahnya dimulai...",
  "Dan ternyata... bukan itu yang paling serem.", "Spoiler: rencana ini gagal total."
- Tiap 3-4 adegan harus ada momen yang bikin penonton bereaksi (kaget, ngakak, atau "loh kok?!").
- Lucunya dari situasi & reaksi lebay tokoh, bukan dijelaskan. Jangan pernah menjelaskan leluconnya.
CONTOH KAKU (jangan): "Raka merasa sangat takut kemudian ia berlari ke rumah Pak RT."
CONTOH ASYIK (begini): "Raka langsung ngacir ke rumah Pak RT. Sandalnya? Ketinggalan satu."

ALUR HARUS NYAMBUNG (sangat penting):
- Tiap adegan adalah lanjutan langsung dari adegan sebelumnya (sebab-akibat jelas), jangan loncat.
- Kalau pindah tempat, narasi menjelaskan perpindahannya (contoh: "Raka langsung lari ke rumah Pak RT.").
- Dialog menjawab/menanggapi kalimat sebelumnya. Tokoh yang bicara harus ada di adegan itu.
- Tiap "narasi" berisi kalimat UTUH (jangan memotong satu kalimat jadi dua adegan).
- NARATOR bercerita dengan sudut pandang orang ketiga (sebut nama tokoh, jangan "aku").
  Tokoh hanya bicara lewat dialog langsung (boleh pakai "aku"). Nama tokoh tidak berubah-ubah.
- Sebelum menjawab, baca ulang seluruh cerita dan perbaiki bagian yang tidak nyambung."""

GAYA_GAMBAR = {  # gaya gambar LATAR saja; suasana/warna/waktu diambil dari deskripsi tiap tempat
    "kisah": "stylized 3D animated film render like a Pixar or Blender short film, soft rounded shapes, "
             "soft warm lighting, gentle ambient occlusion, natural colors, rural Javanese Indonesian "
             "village, wooden houses, rice fields, no people, no text",
    "fakta": "bright colorful 2D cartoon illustration background, educational kids show style, clean bold shapes, "
             "soft gradients, cheerful daylight, highly detailed, the subject of the fact clearly visible",
    "wonogiri": "flat 2D vector cartoon background illustration, rural Central Java Indonesia, teak forest "
                "hills, clean bold shapes, soft gradients, detailed props, eerie mystical atmosphere",
    "legenda": "flat 2D vector cartoon background illustration, ancient Indonesian kingdom era, traditional "
               "architecture, clean bold shapes, soft gradients, detailed props, magical folklore atmosphere",
    "horor": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
             "detailed props, Indonesian horror, eerie haunted atmosphere, deep shadows, thin fog",
    "lucu": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
            "detailed props, cheerful atmosphere",
    "kisah-kartun": "flat 2D vector cartoon background illustration, Indonesian kampung neighborhood, clean bold "
                    "shapes, soft gradients, detailed props, warm heartfelt cinematic lighting",
    "horor-lucu": "flat 2D vector cartoon background illustration, clean bold shapes, soft gradients, "
                  "detailed props, mysterious but playful atmosphere, light fog",
}


ALUR_FAKTA = """ALUR WAJIB VIDEO FAKTA (obrolan yang NYAMBUNG dari awal sampai akhir, isi "alur" dengan 5 tahap ini):
1. pembuka: 1 situasi nyata sehari-hari yang MEMICU topik (contoh fakta petir: lagi neduh di pos ronda waktu
   hujan petir). Situasi & tempat ini dipakai sepanjang video.
2. masalah: tokoh A melontarkan pertanyaan/hook yang LAHIR dari situasi itu.
3. makin parah: tokoh B menebak SALAH (lucu tapi masih tentang topik yang sama), tokoh A atau C membantah dan
   mulai membongkar fakta SEDIKIT DEMI SEDIKIT: 1 fakta per adegan, setiap angka langsung dibandingkan dengan
   benda sehari-hari yang SEJENIS & masuk akal (panas dengan benda panas, besar dengan benda besar), lalu
   tokoh lain bereaksi terhadap fakta ITU.
4. klimaks: fakta paling mengejutkan + reaksi "HAH?! SERIUS?!" tepat setelahnya.
5. ending: punchline yang KEMBALI ke situasi pembuka (callback, contoh: tokoh B jadi nggak berani keluar pos
   ronda), lalu ajakan ke penonton.
ATURAN DIALOG FAKTA:
- Setiap kalimat WAJIB menanggapi kalimat TEPAT sebelumnya (tanya -> jawab, klaim -> reaksi, tebakan -> bantahan).
  Kalau kalimat diambil satu per satu dari tengah, penonton tetap paham siapa menjawab apa.
- 1 kalimat utuh di 1 adegan, jangan terbelah ke adegan berikutnya. Tiap adegan 1-2 kalimat (masing-masing
  maks 14 kata), total naskah TETAP 270-320 kata (16-20 adegan).
- Pakai 2-3 tokoh saja, konsisten sampai akhir. Tokoh yang menjelaskan fakta selalu tokoh yang SAMA.
- Narator hanya untuk pembuka & perpindahan tempat (maks 2-3 adegan), fakta disampaikan lewat DIALOG.
  Narator DILARANG melaporkan omongan/gerakan tokoh ("Bang Jali nyaut", "Sari menggelengkan kepala"):
  biarkan tokohnya langsung bicara, gerakannya cukup ditulis di "aksi"/"ekspresi".
- Lelucon harus dari topik & situasi yang sama. DILARANG lelucon acak yang lepas dari topik.
"""


_KATA_LAPOR = ("nyaut", "menyahut", "menjawab", "berkata", "bilang", "menggelengkan", "mengangguk", "menepuk",
               "menguraikan", "menjelaskan", "bertanya", "berseru", "berteriak", "melotot", "meloncat")


def _cek_fakta(cerita):
    """Cek otomatis naskah fakta: terlalu banyak narator, narator yang cuma melaporkan omongan tokoh,
    kalimat terlalu panjang, total kata terlalu sedikit. Hasil: daftar perintah perbaikan untuk editor AI."""
    adegan = cerita.get("adegan") or []
    masalah = []
    narasi = [i for i, a in enumerate(adegan) if str(a.get("bicara", "")).lower() == "narator"]
    if len(narasi) > 3:
        masalah.append(f"terlalu banyak narator ({len(narasi)} adegan). Maksimal 2-3 adegan narator (pembuka/"
                       "perpindahan). Ubah adegan narator lainnya jadi DIALOG langsung tokoh yang saling sahut.")
    for i in narasi:
        t = str(adegan[i].get("narasi", "")).lower()
        if any(k in t for k in _KATA_LAPOR):
            masalah.append(f"adegan {i + 1}: narator cuma melaporkan aksi/omongan tokoh (\"{t[:60]}\"). Ganti "
                           "jadi tokoh itu sendiri yang bicara langsung; gerakannya cukup di \"aksi\"/\"ekspresi\".")
    for i, a in enumerate(adegan):
        n = len(str(a.get("narasi", "")).split())
        if n > 30:
            masalah.append(f"adegan {i + 1}: terlalu panjang ({n} kata), pecah jadi 2 adegan dialog yang saling sahut")
    total = sum(len(str(a.get("narasi", "")).split()) for a in adegan)
    if total < 230:
        masalah.append(f"total naskah baru {total} kata, padahal butuh 270-320 kata: tambah 4-6 adegan dialog "
                       "(reaksi lucu, tebakan salah, fakta tambahan yang akurat) TANPA mengubah alur")
    return masalah[:12]


# ================================================================ FAKTA v2: tulis OBROLAN dulu, baru visual
# Naskah fakta dibuat 2 tahap supaya isinya benar-benar nyambung & enak didengar:
#   1) penulis menulis obrolan murni (siapa bicara apa), dinilai juri, ditulis ulang kalau kurang seru
#   2) obrolan final itu dipasang ke adegan (kalimatnya dikunci, AI hanya menata gambar/kamera/aksi)
CONTOH_OBROLAN = """CONTOH OBROLAN YANG BAGUS (fakta: gurita punya 3 jantung & darah biru). JANGAN disalin, tiru caranya:
Narator: Sore itu Dodi dan Sari lagi nonton akuarium besar di kebun binatang.
Dodi: Kak Sari! Gurita itu kok kelihatan capek banget, kayak abis lari keliling lapangan?
Sari: Hihi, wajar. Dia kan punya TIGA jantung, Dod.
Dodi: Hah? Tiga?! Satu buat kaget, satu buat takut, satu buat cadangan?
Sari: Bukan, dong! Dua jantung kecil buat ngalirin darah ke insangnya, satu jantung besar buat seluruh badan.
Bang Jali: Wah, enak bener. Kalau patah hati, masih sisa dua!
Sari: Ada yang lebih aneh, Bang. Darah gurita itu warnanya biru!
Dodi: Biru?! Kayak tinta pulpen aku?
Sari: Mirip! Darahnya pakai tembaga, bukan besi kayak darah kita. Makanya biru.
Bang Jali: Pantes dia jalannya santai. Darahnya darah biru, keturunan bangsawan!
Sari: Terus, kalau gurita berenang, jantung yang besar malah berhenti berdetak.
Dodi: HAH?! SERIUS?! Berenang kok jantungnya libur?
Sari: Serius. Makanya gurita lebih suka merangkak di dasar laut daripada berenang. Hemat tenaga.
Dodi: Oh... jadi tadi dia capek bukan karena lari, tapi karena kebanyakan berenang ya, Kak?
Bang Jali: Sama kayak abang. Disuruh berenang, jantung abang juga ikut cuti!
Sari: Nah, kalian tim tiga jantung atau tim darah biru? Tulis di komentar!"""


def _tulis_obrolan_fakta(blok_ide, pemeran, utama, lapor=print):
    """Tahap 1: tulis obrolan fakta (teks murni), dinilai juri, ditulis ulang maks 2x. Hasil: list baris."""
    dasar = f"""Kamu penulis naskah video edukasi anak & keluarga yang SERU (gaya kartun TV Indonesia).
Tulis OBROLAN untuk video fakta unik berdurasi ±1 menit 45 detik.

{blok_ide}

Pemeran yang boleh dipakai (pakai 2-3 tokoh + boleh Narator, nama PERSIS):
{pemeran}
Tokoh utama: {utama['nama']}.

{CONTOH_OBROLAN}

ATURAN WAJIB:
- 16-20 baris, total 270-320 kata. Tiap baris 1-2 kalimat pendek (maks 14 kata per kalimat).
- Baris 1 (Narator, 1 kalimat) = situasi sehari-hari yang MEMICU topik. Baris 2 = hook pertanyaan/kaget.
- Setiap baris MENANGGAPI baris tepat sebelumnya (tanya->jawab, tebakan->bantahan, fakta->reaksi).
- Fakta dibongkar sedikit demi sedikit, tiap fakta langsung dibandingkan dengan benda/kejadian sehari-hari
  yang SEJENIS, lalu ada reaksi lucu dari tokoh lain tentang fakta ITU (bukan lelucon acak).
- Ada 1 momen "HAH?! SERIUS?!" tepat setelah fakta paling mengejutkan.
- Penutup kembali ke situasi baris 1 (callback) + 1 pertanyaan ke penonton.
- Narator maksimal 2 baris. Bahasa ngobrol santai (nggak, banget, kok, dong), mudah dimengerti anak SD.
- Fakta HARUS akurat sesuai bahan: jangan mengarang angka/klaim baru.
- "gaya" = arahan AKTING suara yang hidup: emosi + kekuatan + tempo (contoh: "kaget heboh sampai teriak",
  "polos penasaran, pelan", "ngeles kocak sambil ketawa", "takjub berbisik"). Tiap baris emosinya beda.
- "suasana" salah satu: lucu | heboh | tegang | lega | sedih | seram.
Balas HANYA JSON: {{"baris": [{{"bicara": "Narator", "kalimat": "...", "gaya": "...", "suasana": "lucu"}}]}}"""
    terbaik, nilai_terbaik, catatan = None, -1, ""
    lapor("🎭 Menulis obrolan fakta...")
    for putaran in range(2):
        prompt = dasar + (f"\n\nVERSI SEBELUMNYA DINILAI KURANG. PERBAIKI MASALAH INI:\n{catatan}" if catatan else "")
        global _pikir_dalam
        _pikir_dalam = True
        try:
            hasil = _baca_json(_tanya_gemini(prompt, lapor))
            baris = [b for b in (hasil.get("baris") or []) if isinstance(b, dict) and str(b.get("kalimat", "")).strip()]
        except Exception as e:
            print("Obrolan fakta gagal:", e, flush=True)
            continue
        finally:
            _pikir_dalam = False
        if len(baris) < 12:
            catatan = "Terlalu pendek: buat 16-20 baris, total 270-320 kata."
            continue
        nilai, catatan = _nilai_obrolan(baris, blok_ide, lapor)
        if nilai > nilai_terbaik:
            terbaik, nilai_terbaik = baris, nilai
        if nilai >= 8:
            break
        if putaran == 0:
            lapor(f"🎭 Juri menilai obrolan {nilai}/10, ditulis ulang supaya lebih seru & nyambung...")
    if terbaik:
        lapor(f"🎭 Obrolan fakta siap (nilai juri {nilai_terbaik}/10)")
    return terbaik


def _nilai_obrolan(baris, blok_ide, lapor=print):
    """Juri: nilai obrolan seperti penonton. Hasil (nilai terendah 1-10, catatan perbaikan)."""
    teks = "\n".join(f"{b.get('bicara')}: {b.get('kalimat')}" for b in baris)
    prompt = f"""Kamu juri konten edukasi anak yang tegas. Baca obrolan video fakta ini seperti PENONTON:
{teks}

Bahan fakta asli:
{blok_ide[:1500]}

Beri nilai 1-10 untuk: "nyambung" (tiap baris menanggapi baris sebelumnya, tidak loncat),
"seru" (bikin penasaran & lucu, bukan datar), "jelas" (anak SD paham faktanya),
"akurat" (sesuai bahan, tanpa klaim karangan), "ending" (kembali ke situasi awal + pertanyaan penonton).
Tulis catatan perbaikan yang SPESIFIK (sebut nomor baris).
Balas HANYA JSON: {{"nilai": {{"nyambung": 0, "seru": 0, "jelas": 0, "akurat": 0, "ending": 0}}, "catatan": ["baris 4: ..."]}}"""
    try:
        h = _baca_json(_tanya_gemini(prompt, lapor))
        n = h.get("nilai") or {}
        nilai = min(int(v) for v in n.values()) if n else 0
        return nilai, "\n".join(f"- {c}" for c in (h.get("catatan") or [])[:10])
    except Exception as e:
        print("Juri obrolan dilewati:", e, flush=True)
        return 8, ""


def _blok_obrolan(baris):
    teks = "\n".join(f"{i + 1}. {b.get('bicara')}: {b.get('kalimat')}  (gaya: {b.get('gaya', '')}; suasana: "
                     f"{b.get('suasana', '')})" for i, b in enumerate(baris))
    return ("NASKAH OBROLAN FINAL (sudah disetujui juri). Buat TEPAT 1 adegan untuk setiap baris, urutan SAMA. "
            "Isi \"narasi\" PERSIS kalimatnya (boleh tambah tanda *kuning*), \"bicara\" = nama yang bicara, "
            "\"gaya\" & \"suasana\" sesuai baris. Tugasmu HANYA menata latar, shot, tokoh, ekspresi, aksi, "
            "efek & kartu supaya cocok dengan kalimatnya:\n" + teks)


def _pakai_obrolan(cerita, baris):
    """Kunci kalimat adegan ke obrolan final (kalau jumlahnya cocok)."""
    adegan = cerita.get("adegan") or []
    if len(adegan) != len(baris):
        print(f"Obrolan {len(baris)} baris vs adegan {len(adegan)} -> tidak dikunci", flush=True)
        return cerita
    for a, b in zip(adegan, baris):
        kal = str(b.get("kalimat", "")).strip()
        if kal and kal.replace("*", "").strip() != str(a.get("narasi", "")).replace("*", "").strip():
            a["narasi"] = kal
        if b.get("bicara"):
            a["bicara"] = b["bicara"]
        for kunci in ("gaya", "suasana"):
            if b.get(kunci):
                a[kunci] = b[kunci]
    cerita["obrolan_dikunci"] = True
    return cerita



# ================================================================ CERITA DULU, BARU GAMBAR (semua tema)
# Masalah lama: AI menulis cerita SAMBIL mengatur gambar/kamera/aksi dalam 1 kali tulis, lalu diedit
# berkali-kali -> alurnya sering loncat & banyak celetukan yang tidak nyambung. Sekarang 3 tahap:
#   1) penulis merencanakan (tujuan, masalah, twist + petunjuknya, 5 langkah alur) lalu menulis cerita murni
#   2) juri membaca seperti penonton & menilai; kalau < 8 ditulis ulang dari versi itu (bukan dari nol)
#   3) cerita final dikunci, AI berikutnya HANYA menata gambar/kamera/aksi (kalimat tidak boleh diubah)
PANJANG_CERITA = {   # tema: (baris min, baris maks, kata)
    "kisah": (22, 28, "360-420"),
    "kisah-kartun": (20, 26, "330-400"),
    "legenda": (18, 24, "300-360"),
}


def _tulis_naskah_cerita(tema, gaya_tema, blok_ide, pemeran, utama, hindari, lanjutan_blok="", lapor=print):
    """Tahap 1+2: tulis cerita murni (rencana + baris), dinilai juri, ditulis ulang bila perlu.
    Hasil: (baris, judul, nama_tokoh_legenda) atau (None, None, None)."""
    global _pikir_dalam
    bmin, bmaks, kata = PANJANG_CERITA.get(tema, (16, 22, "270-320"))
    legenda = tema == "legenda"
    if legenda:
        blok_pemeran = ("Buat SENDIRI 2-5 tokoh asli legenda itu (nama asli dari cerita rakyatnya), tulis di \"tokoh\". "
                        "Narasi dibacakan \"Narator\".")
    else:
        blok_pemeran = (f"Pemeran (HANYA tokoh ini, tulis nama PERSIS; pakai 2-4 tokoh saja):\n{pemeran}\n"
                        f"Tokoh utama: {utama['nama']}. \"Narator\" = pendongeng yang tidak terlihat.")
    dasar = f"""Kamu penulis cerita & skenario animasi TikTok Indonesia yang paling jago bercerita.
Tulis CERITA UTUH dulu (belum perlu gambar/kamera). Jenis cerita:
{gaya_tema}

{blok_pemeran}

{blok_ide}
{lanjutan_blok}

LANGKAH 1 - RENCANAKAN dulu di "rencana" (jangan dilewati):
- "tujuan": apa yang diinginkan/dicari tokoh utama (1 kalimat)
- "masalah": apa yang menghalanginya
- "twist": jawaban/kejutan di akhir + PETUNJUK yang sudah ditanam di awal cerita (supaya masuk akal)
- "alur": 5 langkah (pembuka, masalah, makin parah, klimaks, ending), tiap langkah AKIBAT langkah sebelumnya
- "tempat": 2-3 tempat sesuai urutan kejadian

LANGKAH 2 - tulis "baris": naskah berurutan, 1 baris = 1 adegan = diucapkan 1 orang (Narator atau tokoh).
ATURAN NYAMBUNG (paling penting, cek SETIAP baris):
- Tiap baris lanjutan LANGSUNG dari baris sebelumnya. Penonton yang hanya mendengar dari awal sampai
  baris itu harus paham apa yang terjadi, siapa bicara ke siapa, dan di mana.
- Dialog WAJIB menanggapi baris tepat sebelumnya (tanya->jawab, kejadian->reaksi, ajakan->keputusan).
  DILARANG celetukan/lelucon acak yang tidak berhubungan dengan kejadian saat itu.
- Satu cerita = satu tujuan & satu masalah. Jangan ganti topik di tengah jalan.
- Tokoh diperkenalkan Narator dulu sebelum pertama kali bicara. Perpindahan tempat/waktu diceritakan.
- Tidak ada yang bertentangan (sifat tokoh, benda, waktu, tempat tetap konsisten).
- Twist masuk akal karena petunjuknya sudah ada sebelumnya. Ending MENJAWAB tujuan/pertanyaan di awal.
- Lucu/seram/haru lahir dari kejadian itu sendiri. Ciri bicara tokoh dipakai hanya kalau pas, jangan dipaksakan.
ATURAN ASYIK:
- Baris 1 = hook misteri/kaget yang langsung bikin penasaran (tanpa basa-basi).
- Tiap 3-4 baris ada hal baru: kejutan, tawa, atau ketegangan yang naik.
- Bahasa ngobrol santai yang hidup (nggak, udah, banget, kok...), kalimat pendek bertenaga.
- Narator = storyteller yang menghubungkan kejadian; Narator DILARANG melaporkan omongan ("dia bilang...")
  karena tokohnya bicara sendiri. Dialog sekitar separuh baris.
- Baris terakhir: 1 kalimat pesan/punchline + ajakan komentar yang BERHUBUNGAN dengan cerita.
PANJANG: {bmin}-{bmaks} baris, total {kata} kata. Tiap baris 1-2 kalimat utuh (maks ±20 kata).
"gaya" = arahan AKTING suara yang hidup: emosi + kekuatan + tempo (contoh: "berbisik gemetar ketakutan,
pelan", "teriak panik napas terengah, cepat", "ketawa ngakak sampai tersedak", "lirih terharu menahan tangis",
"ngomel kesal nada naik", "polos penasaran, polos sekali"). Tiap baris emosinya beda sesuai kejadian.
"suasana" salah satu: seram | tegang | lucu | sedih | lega | heboh.
Judul baru, jangan mirip: {hindari}
Balas HANYA JSON: {{"judul": "...", "tokoh": ["nama tokoh yang dipakai"], "rencana": {{"tujuan": "...",
"masalah": "...", "twist": "...", "alur": ["..."], "tempat": ["..."]}},
"baris": [{{"bicara": "Narator", "kalimat": "...", "gaya": "...", "suasana": "tegang"}}]}}"""
    global _TEMPAT_KARTUN
    _TEMPAT_KARTUN = {}
    if tema == "kisah":
        dasar += "\n\n" + _blok_kisah()
    elif tema in ALUR_KARTUN:
        dasar += "\n\n" + _blok_kartun(tema)
    terbaik, nilai_terbaik, catatan, sebelumnya = None, -1, "", None
    lapor("✍️ Menulis cerita (alur direncanakan dulu)...")
    for putaran in range(3):
        if sebelumnya:
            prompt = (dasar + "\n\nINI VERSI SEBELUMNYA:\n" + json.dumps(sebelumnya, ensure_ascii=False) +
                      f"\n\nJURI MENILAI MASIH KURANG. Tulis ulang dari versi itu: perbaiki SEMUA masalah ini, "
                      f"pertahankan bagian yang sudah bagus:\n{catatan}")
        else:
            prompt = dasar
        _pikir_dalam = True
        try:
            hasil = _baca_json(_tanya_gemini(prompt, lapor))
            baris = [b for b in (hasil.get("baris") or []) if isinstance(b, dict) and str(b.get("kalimat", "")).strip()]
        except Exception as e:
            print("Tulis cerita gagal:", e, flush=True)
            continue
        finally:
            _pikir_dalam = False
        total = sum(len(str(b["kalimat"]).split()) for b in baris)
        if len(baris) < bmin - 4 or total < int(kata.split("-")[0]) * 0.75:
            sebelumnya, catatan = hasil, f"- Terlalu pendek ({len(baris)} baris, {total} kata): buat {bmin}-{bmaks} baris, {kata} kata, tanpa mengubah alur."
            continue
        nilai, catatan = _nilai_naskah(baris, hasil.get("rencana"), blok_ide, lapor,
                                       tambahan=(f"\n- \"karakter\": tiap tokoh bertindak & bicara sesuai sifat dan "
                                                 f"hubungannya di daftar ini:\n{pemeran}\n  tokoh yang bicara sudah "
                                                 f"diperkenalkan & berada di tempat itu; tidak ada orang di luar daftar "
                                                 f"yang bicara; tempat & waktu tiap baris konsisten dan setiap "
                                                 f"perpindahan diceritakan Narator; 8 babak (hook, perkenalan, masalah, "
                                                 f"konflik naik, titik terendah, twist yang petunjuknya sudah ditanam, "
                                                 f"resolusi, pesan) lengkap & berurutan") if tema == "kisah" else
                                       (f"\n- \"karakter\": 8 babak ({ALUR_KARTUN[tema][0]}) lengkap & berurutan; "
                                        f"tempat & waktu tiap baris konsisten dan setiap perpindahan diceritakan "
                                        f"Narator; tokoh bertindak sesuai sifatnya; "
                                        f"{ALUR_KARTUN[tema][1]}") if tema in ALUR_KARTUN else "")
        if nilai > nilai_terbaik:
            terbaik, nilai_terbaik = hasil, nilai
        if nilai >= 8:
            break
        sebelumnya = hasil
        if putaran < 2:
            lapor(f"🧐 Juri menilai cerita {nilai}/10, ditulis ulang supaya lebih nyambung & seru...")
    if not terbaik:
        return None, None, None
    lapor(f"✅ Cerita siap (nilai juri {nilai_terbaik}/10)")
    if tema in ALUR_KARTUN:     # simpan daftar tempat rencana penulis untuk mengunci latar
        for t in ((terbaik.get("rencana") or {}).get("tempat") or []):
            if isinstance(t, dict) and t.get("kode") and t.get("gambar"):
                _TEMPAT_KARTUN[_kode(t["kode"])] = t
    baris = [b for b in terbaik["baris"] if isinstance(b, dict) and str(b.get("kalimat", "")).strip()]
    tokoh = [str(t) for t in (terbaik.get("tokoh") or []) if str(t).strip()]
    return baris, str(terbaik.get("judul") or "").strip(), tokoh


def _nilai_naskah(baris, rencana, blok_ide, lapor=print, tambahan=""):
    """Juri: baca cerita seperti penonton. Hasil (nilai terendah 1-10, catatan perbaikan spesifik)."""
    teks = "\n".join(f"{i + 1}. " + (f"[{b.get('tempat')}, {b.get('waktu')}] " if b.get("tempat") else "")
                     + f"{b.get('bicara')}: {b.get('kalimat')}" for i, b in enumerate(baris))
    prompt = f"""Kamu juri konten TikTok yang sangat tegas dan teliti. Baca cerita ini dari awal sampai akhir
seperti PENONTON yang baru pertama kali mendengar (tanpa melihat gambar):
{teks}

Rencana penulis: {json.dumps(rencana or {}, ensure_ascii=False)}
Bahan/aturan cerita: {blok_ide[:1500]}

Beri nilai 1-10 untuk:
- "nyambung": tiap baris lanjutan langsung baris sebelumnya, dialog menanggapi baris sebelumnya, tidak ada
  celetukan acak, tokoh diperkenalkan sebelum bicara, perpindahan tempat jelas
- "logis": tidak ada yang bertentangan, twist masuk akal (ada petunjuk sebelumnya), sesuai bahan/fakta
- "seru": hook kuat di baris 1, ada kejutan/tawa/ketegangan baru tiap beberapa baris, tidak datar
- "ending": menjawab tujuan/pertanyaan di awal, punchline/pesan terasa, ajakan komentar nyambung
- "bahasa": santai, natural, enak didengar, tidak kaku seperti buku{tambahan}
Tulis catatan perbaikan yang SPESIFIK (sebut nomor baris & cara memperbaikinya).
Balas HANYA JSON: {{"nilai": {{"nyambung": 0, "logis": 0, "seru": 0, "ending": 0, "bahasa": 0{', "karakter": 0' if tambahan else ''}}}, "catatan": ["baris 4: ..."]}}"""
    try:
        h = _baca_json(_tanya_gemini(prompt, lapor))
        n = h.get("nilai") or {}
        nilai = min(int(v) for v in n.values()) if n else 0
        return nilai, "\n".join(f"- {c}" for c in (h.get("catatan") or [])[:12])
    except Exception as e:
        print("Juri cerita dilewati:", e, flush=True)
        return 8, ""



# ================================================================ KISAH 3D: struktur cerita & tempat terkunci
WAKTU_LANGIT = {"pagi": "siang", "siang": "siang", "sore": "senja", "malam": "malam", "subuh": "subuh"}


def _tempat_kisah():
    """Daftar kode tempat Kisah 3D = set 3D tetap (dalam & luar)."""
    try:
        import set3d
    except Exception:
        return {}
    label = {"rumah_karto": "rumah Pak Karto", "warung_darmi": "warung kopi Mbok Darmi",
             "rumah_juragan": "rumah besar Juragan Wiryo", "gudang_juragan": "gudang beras Juragan Wiryo",
             "balai_desa": "balai desa", "rumah_kromo": "rumah tua Mbah Kromo", "sawah": "sawah",
             "jalan_desa": "jalan desa / pos ronda", "sungai": "sungai desa", "pasar": "pasar desa"}
    hasil = {}
    for nama in set3d.SET:
        hasil[f"{nama}_dalam"] = (nama, False, f"di dalam {label.get(nama, nama)}")
        hasil[f"{nama}_luar"] = (nama, True, f"di luar / halaman {label.get(nama, nama)}")
    return hasil


def _blok_kisah():
    daftar = "\n".join(f"- {k}: {v[2]}" for k, v in _tempat_kisah().items())
    return f"""KHUSUS KISAH 3D - STRUKTUR 8 BABAK (ikuti urutannya, tiap babak AKIBAT babak sebelumnya):
1. HOOK (1 baris): Narator membuka dengan misteri/janji emosi ("Dua puluh tahun Pak Karto menyimpan...").
2. PERKENALAN (2-3 baris): siapa tokoh utama, keadaannya, di mana & kapan. Tanam 1 PETUNJUK kecil untuk twist.
3. MASALAH (3-4 baris): kejadian pemicu yang membuat tokoh harus bertindak.
4. KONFLIK NAIK (4-6 baris): usaha tokoh, rintangan, tokoh kedua ikut terlibat; ketegangan makin naik.
5. TITIK TERENDAH (2-3 baris): tokoh hampir menyerah / salah paham memuncak.
6. TWIST (3-4 baris): rahasia terbongkar, dijelaskan dengan PETUNJUK dari babak 2 supaya masuk akal.
7. RESOLUSI (3-4 baris): perasaan para tokoh, keadaan berubah, hubungan membaik.
8. PESAN (1-2 baris): Narator menutup dengan 1 kalimat hikmah + 1 pertanyaan untuk penonton.

TEMPAT & WAKTU (WAJIB): tiap baris punya "tempat" (pilih kode dari daftar ini, pakai 2-3 tempat saja dalam satu
cerita) dan "waktu" (pagi | siang | sore | malam). Tempat/waktu hanya boleh berganti kalau Narator menceritakan
perpindahannya di baris itu ("Sore itu, di warung Mbok Darmi..."). Tokoh yang bicara harus memang ada di tempat itu.
{daftar}
Format tiap baris: {{"bicara": "...", "kalimat": "...", "gaya": "...", "suasana": "...", "tempat": "warung_darmi_dalam", "waktu": "pagi"}}"""


def _kunci_tempat_kisah(cerita, baris):
    """Kisah 3D: tempat & waktu tiap adegan dikunci sesuai naskah final (latar tidak loncat), memakai set 3D
    tetap, dan kartu tempat/waktu otomatis muncul setiap kali tempat atau waktu berganti."""
    peta = _tempat_kisah()
    adegan = cerita.get("adegan") or []
    if not peta or len(adegan) != len(baris) or not any(b.get("tempat") in peta for b in baris):
        return cerita
    try:
        import set3d
    except Exception:
        return cerita
    label_waktu = {"pagi": "Pagi", "siang": "Siang", "sore": "Sore", "malam": "Malam", "subuh": "Subuh"}
    latar = {}
    sebelum = None
    tempat_akhir, waktu_akhir = None, "pagi"
    for a, b in zip(adegan, baris):
        tempat = b.get("tempat") if b.get("tempat") in peta else tempat_akhir
        waktu = str(b.get("waktu") or waktu_akhir).lower()
        if waktu not in WAKTU_LANGIT:
            waktu = waktu_akhir
        if not tempat:
            continue
        tempat_akhir, waktu_akhir = tempat, waktu
        nama, luar, label = peta[tempat]
        kode = f"{tempat}_{waktu}"
        if kode not in latar:
            latar[kode] = {"gambar": set3d.deskripsi(nama, luar), "luar": luar, "langit": WAKTU_LANGIT[waktu]}
        a["latar"] = kode
        if (tempat, waktu) != sebelum:          # tempat/waktu berganti: kartu otomatis
            teks_label = label.replace("di dalam ", "").replace("di luar / halaman ", "")
            a["kartu"] = f"{label_waktu.get(waktu, waktu.title())} · {teks_label[0].upper() + teks_label[1:]}"
        elif a.get("kartu"):
            a["kartu"] = ""
        sebelum = (tempat, waktu)
    if latar:
        cerita["latar"] = latar
    return cerita

# ================================================================ CERITA KARTUN: alur seperti Kisah 3D + lucu
ALUR_KARTUN = {   # tema: (8 babak, syarat tambahan juri)
    "horor": ("HOOK seram dari kisah aslinya ('Kisah ini konon benar-benar terjadi di...'), PERKENALAN tokoh + "
              "tempat + tanam 1 petunjuk, KEJADIAN ANEH pertama, TEROR NAIK, PUNCAK/JUMPSCARE, TERBONGKAR sesuai "
              "kisah/mitos aslinya, AKHIR yang merinding, PESAN + pertanyaan 'Kamu percaya?'",
              "isi kisah setia pada bahan kisah nyata/legenda; ada 1-2 momen lucu kecil yang tidak merusak ketegangan"),
    "lucu": ("HOOK absurd, PERKENALAN + tanam petunjuk/running gag, MASALAH kecil, SALAH PAHAM BERTUMPUK (pola "
             "tiga kali), KACAU DI PUNCAK, TWIST LUCU (callback ke petunjuk), AKIBAT/kena batunya, PUNCHLINE + "
             "ajakan komentar",
             "benar-benar lucu: minimal 4 momen yang bikin ketawa, lucunya dari kejadian bukan celetukan acak"),
    "horor-lucu": ("HOOK seram, PERKENALAN + tanam petunjuk, KEJADIAN SERAM, TEROR NAIK, PUNCAK SERAM, TWIST berbalik "
                   "KONYOL (hantunya punya masalah receh/salah paham), KEKACAUAN LUCU, PUNCHLINE + ajakan komentar",
                   "seram dulu lalu berbalik lucu; twistnya masuk akal karena petunjuk sudah ditanam"),
    "kisah-kartun": ("HOOK misteri/janji emosi, PERKENALAN tokoh + tempat + tanam 1 petunjuk, MASALAH pemicu, KONFLIK "
                     "NAIK (dengan momen lucu dari sifat tokoh), TITIK TERENDAH/salah paham memuncak, TWIST mengharukan "
                     "(dijelaskan dengan petunjuk babak 2), RESOLUSI hangat, PESAN + pertanyaan untuk penonton",
                     "ada minimal 3 momen lucu dan twist yang bikin terharu; tanpa hantu/sihir; SETIAP tokoh & adegan "
                     "berhubungan dengan masalah utama (nilai rendah kalau ada tokoh/obrolan tempelan atau pindah tempat "
                     "tanpa alasan); petunjuk twist & running gag ditanam lalu dibayar di akhir"),
    "legenda": ("HOOK, PERKENALAN tokoh legenda, MASALAH, KONFLIK NAIK, PUNCAK, KEAJAIBAN/KUTUKAN sesuai pakem, "
                "AKHIR sesuai pakem, PESAN MORAL + pertanyaan",
                "setia pada pakem legenda; ada 1-3 momen lucu ringan dari tokoh pendukung"),
}
_TEMPAT_KARTUN = {}


def _kode(t):
    return re.sub(r"[^a-z0-9_]+", "_", str(t).strip().lower()).strip("_")[:40] or "tempat"


def _blok_kartun(tema):
    babak = ALUR_KARTUN[tema][0]
    return f"""KHUSUS CERITA KARTUN - STRUKTUR 8 BABAK (ikuti urutannya, tiap babak AKIBAT babak sebelumnya):
{babak}.
Bagi baris kira-kira: hook 1, perkenalan 2-3, lalu babak tengah 2-4 baris, penutup 1-2 baris.

TEMPAT & WAKTU (WAJIB): di "rencana" tulis "tempat" sebagai daftar 2-3 OBJEK:
{{"kode": "rumah_nek_warsih", "nama": "Rumah Nek Warsih", "gambar": "deskripsi visual tempat dalam bahasa Inggris
15-25 kata (benda khas, suasana)", "luar": false}}.
Tiap baris punya "tempat" (salah satu kode itu) dan "waktu" (pagi | siang | sore | malam). Tempat/waktu hanya
boleh berganti kalau Narator menceritakan perpindahannya di baris itu ("Malam itu, di pos ronda..."). Tokoh yang
bicara harus memang ada di tempat itu.
Format tiap baris: {{"bicara": "...", "kalimat": "...", "gaya": "...", "suasana": "...", "tempat": "rumah_nek_warsih", "waktu": "malam"}}""" + (
        """

KHUSUS KISAH KARTUN - BENANG MERAH (tulis dulu di "rencana" sebelum menulis baris):
"tujuan": apa yang dikejar tokoh utama & apa taruhannya; "rintangan": 2-3 halangan yang makin berat;
"petunjuk": benda/kalimat kecil di babak 2 yang menjelaskan twist; "running_gag": lelucon yang muncul 3 kali;
"peran": satu kalimat peran tiap tokoh untuk masalah utama. Lalu pastikan setiap baris melayani benang merah itu."""
        if tema == "kisah-kartun" else "")


def _kunci_tempat_kartun(cerita, baris):
    """Cerita Kartun: latar tiap adegan dikunci sesuai tempat & waktu di naskah final (tidak loncat),
    kartu tempat/waktu otomatis muncul saat berganti. Kalau penulis tidak memberi tempat, cerita dibiarkan."""
    adegan = cerita.get("adegan") or []
    peta = dict(_TEMPAT_KARTUN)
    if not peta or len(adegan) != len(baris) or not any(_kode(b.get("tempat", "")) in peta for b in baris):
        return cerita
    label_waktu = {"pagi": "Pagi", "siang": "Siang", "sore": "Sore", "malam": "Malam", "subuh": "Subuh"}
    latar, sebelum = {}, None
    tempat_akhir, waktu_akhir = None, "malam" if cerita.get("tema") in ("horor", "horor-lucu") else "siang"
    for a, b in zip(adegan, baris):
        tk = _kode(b.get("tempat", ""))
        tempat = tk if tk in peta else tempat_akhir
        waktu = str(b.get("waktu") or waktu_akhir).lower()
        if waktu not in WAKTU_LANGIT:
            waktu = waktu_akhir
        if not tempat:
            continue
        tempat_akhir, waktu_akhir = tempat, waktu
        info = peta[tempat]
        kode = f"{tempat}_{waktu}"
        if kode not in latar:
            latar[kode] = {"gambar": str(info.get("gambar", "")), "luar": bool(info.get("luar")),
                           "langit": WAKTU_LANGIT[waktu]}
        a["latar"] = kode
        if (tempat, waktu) != sebelum:
            nama = str(info.get("nama") or tempat.replace("_", " ")).strip()
            a["kartu"] = f"{label_waktu.get(waktu, waktu.title())} · {nama[:1].upper() + nama[1:]}"[:42]
        elif a.get("kartu"):
            a["kartu"] = ""
        sebelum = (tempat, waktu)
    if latar:
        cerita["latar"] = latar
    return cerita


_KATA_3D = None


def _tata_adegan_3d(a):
    """Kisah 3D: tokoh yang bicara selalu ada & terlihat sejak awal adegan; tokoh yang disebut Narator ikut
    tampil; kartu 'terima kasih/follow' dibuang (penutup sudah otomatis)."""
    global _KATA_3D
    if _KATA_3D is None:
        _KATA_3D = []
        for w in karakter.WARGA_3D:
            kata = [k for k in w["nama"].split() if k.lower() not in ("pak", "bu", "mbok", "mas", "mbah")]
            _KATA_3D.append((w["nama"], [k.lower() for k in kata]))
    nama_ada = [t["nama"] for t in a["tokoh"]]
    tambah = []
    if a.get("bicara") and a["bicara"] != "Narator":
        if a["bicara"] not in nama_ada:
            tambah.append(a["bicara"])
    else:
        teks = str(a.get("narasi", "")).lower()
        for nama, kata in _KATA_3D:
            if nama not in nama_ada and any(re.search(rf"\b{re.escape(k)}\b", teks) for k in kata):
                tambah.append(nama)
    if tambah:
        tokoh = [{"nama": n, "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"} for n in tambah] + a["tokoh"]
        # maksimal 3 tokoh; yang bicara tidak pernah dibuang
        tokoh = [t for t in tokoh if t["nama"] == a.get("bicara")] + [t for t in tokoh if t["nama"] != a.get("bicara")]
        tokoh = tokoh[:3]
        urut = {1: ["tengah"], 2: ["kiri", "kanan"], 3: ["kiri", "tengah", "kanan"]}[len(tokoh)]
        for t, pos in zip(sorted(tokoh, key=lambda t: {"kiri": 0, "tengah": 1, "kanan": 2}.get(t.get("posisi"), 1)), urut):
            t["posisi"] = pos
        a["tokoh"] = tokoh
    for t in a["tokoh"]:      # yang bicara tidak boleh baru masuk / sudah keluar layar saat bicara
        if t["nama"] == a.get("bicara") and t.get("aksi") in ("masuk", "keluar", "jalan", "lari"):
            t["aksi"] = "diam"
    if a.get("kartu") and re.search(r"terima kasih|menonton|follow|subscribe|sampai jumpa", str(a["kartu"]).lower()):
        a["kartu"] = ""

def _perbaiki_kutip(t):
    """Escape tanda kutip di dalam teks yang bikin JSON rusak, mis: "narasi": "Dia bilang "awas" lalu lari"."""
    hasil, dalam, i = [], False, 0
    while i < len(t):
        c = t[i]
        if c == "\\" and dalam:
            hasil.append(t[i:i + 2]); i += 2; continue
        if c == '"':
            if not dalam:
                dalam = True
            else:
                j = i + 1
                while j < len(t) and t[j] in " \t\r\n":
                    j += 1
                if j >= len(t) or t[j] in ",:}]":
                    dalam = False
                else:
                    hasil.append('\\"'); i += 1; continue
        elif c == "\n" and dalam:
            hasil.append("\\n"); i += 1; continue
        hasil.append(c); i += 1
    return "".join(hasil)


def _baca_json(teks):
    """Baca JSON dari AI; kalau ada salah ketik kecil (koma, kutip), coba diperbaiki otomatis."""
    t = teks.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    a, b = t.find("{"), t.rfind("}")
    if a >= 0 and b > a:
        t = t[a:b + 1]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    t2 = re.sub(r",\s*([}\]])", r"\1", t)            # koma berlebih
    t2 = re.sub(r'"\s*\n(\s*)"', '",\n\\1"', t2)       # koma hilang antar baris
    t2 = re.sub(r'}\s*{', '},{', t2)
    try:
        return json.loads(t2)
    except json.JSONDecodeError:
        pass
    return json.loads(_perbaiki_kutip(t2))


def _rapikan_struktur(cerita):
    """AI kadang kirim bentuk JSON yang aneh (adegan/latar/pemeran berupa teks, bukan objek).
    Ubah semuanya ke bentuk yang benar supaya tidak error "'str' object has no attribute 'get'"."""
    if isinstance(cerita, list):  # AI kirim [ {...} ] atau langsung daftar adegan
        if len(cerita) == 1 and isinstance(cerita[0], dict) and "adegan" in cerita[0]:
            cerita = cerita[0]
        else:
            cerita = {"adegan": cerita}
    if not isinstance(cerita, dict):
        raise ValueError("format naskah dari AI salah (bukan objek JSON)")

    adegan = cerita.get("adegan")
    if isinstance(adegan, dict):
        adegan = list(adegan.values())
    rapi = []
    for a in adegan if isinstance(adegan, list) else []:
        if isinstance(a, str):
            a = {"narasi": a}
        if not isinstance(a, dict):
            continue
        a["narasi"] = str(a.get("narasi") or "").strip()
        if a.get("bicara") is not None and not isinstance(a.get("bicara"), str):
            a["bicara"] = str(a["bicara"])
        tokoh = a.get("tokoh")
        if isinstance(tokoh, (str, dict)):
            tokoh = [tokoh]
        a["tokoh"] = [t for t in (tokoh if isinstance(tokoh, list) else [])
                      if isinstance(t, dict) or (isinstance(t, str) and t.strip())]
        efek = a.get("efek")
        a["efek"] = [efek] if isinstance(efek, str) and efek else \
            [e for e in (efek if isinstance(efek, list) else []) if isinstance(e, str)]
        if not isinstance(a.get("kartu"), str):
            a["kartu"] = ""
        rapi.append(a)
    cerita["adegan"] = rapi

    latar = cerita.get("latar")
    if isinstance(latar, dict):  # {"warung": "deskripsi..."} atau {"warung": {...}}
        latar = [dict(v, kode=k) if isinstance(v, dict) else {"kode": k, "gambar": str(v)}
                 for k, v in latar.items()]
    rapi = []
    for l in latar if isinstance(latar, list) else []:
        if isinstance(l, str) and l.strip():
            l = {"kode": l.strip(), "gambar": l.strip()}
        if isinstance(l, dict):
            rapi.append(l)
    cerita["latar"] = rapi

    pemeran = cerita.get("pemeran")
    if isinstance(pemeran, dict):
        pemeran = [pemeran]
    cerita["pemeran"] = [p if isinstance(p, dict) else {"nama": str(p)}
                         for p in (pemeran if isinstance(pemeran, list) else [])
                         if isinstance(p, dict) or (isinstance(p, str) and p.strip())]
    for kunci in ("judul", "caption", "teks_hook", "teks_sampul", "ringkasan"):
        if cerita.get(kunci) is not None and not isinstance(cerita[kunci], str):
            cerita[kunci] = str(cerita[kunci])
    return cerita


def _sunting(cerita, tema, blok_ide, lapor=print, perbaiki=None):
    """Editor AI: baca ulang naskah lalu perbaiki alur, hook, dialog, dan ending.
    Kalau hasilnya rusak/kepanjangan/kependekan, naskah asli yang dipakai."""
    lapor("🧐 Editor AI memeriksa & merapikan naskah...")
    khusus = ""
    if "PAKEM" in blok_ide:
        khusus = "JANGAN mengubah urutan kejadian, tokoh, dan akhir cerita legenda (ikuti pakem).\n" + blok_ide
    elif "FAKTA" in blok_ide:
        khusus = "JANGAN mengubah nama tempat, kecamatan, mitos, dan pantangan (harus sesuai fakta).\n" + blok_ide
    if perbaiki:
        khusus += "\nPERBAIKI KHUSUS MASALAH INI (wajib semua):\n- " + "\n- ".join(perbaiki) + "\n"
    prompt = f"""Kamu editor naskah animasi TikTok profesional Indonesia. Ini naskah dalam JSON:
{json.dumps(cerita, ensure_ascii=False)}

Baca naskah dari awal sampai akhir seperti PENONTON. Periksa lalu PERBAIKI langsung (tanpa komentar):
1. Alur harus nyambung sebab-akibat dari awal sampai akhir; satu tujuan & satu masalah utama.
   Ubah adegan yang loncat, janggal, mengulang, bertentangan dengan adegan lain, atau ganti topik.
   Ending harus menjawab tujuan di awal cerita.
2. Tokoh yang "bicara" harus ada di "tokoh" adegan itu; dialog WAJIB menanggapi kalimat TEPAT sebelumnya
   (tanya -> jawab, klaim -> reaksi). Satu kalimat jangan terbelah ke 2 adegan.
   Perbandingan/analogi harus masuk akal dan sejenis dengan yang dibandingkan.
   Tokoh baru harus diperkenalkan di narasi sebelum bicara.
1b. Ikuti "alur" (kalau ada): setiap adegan harus jelas termasuk bagian alur yang mana, berurutan.
2-. Kalimat narasi (menceritakan, orang ketiga) harus "bicara": "Narator", bukan nama tokoh.
2a. Tokoh yang muncul harus masuk akal ada di tempat itu (jangan ada tokoh tiba-tiba muncul tanpa diceritakan).
2b. Nama tempat di narasi harus sama dengan "latar" adegannya dan konsisten sepanjang cerita;
   perpindahan tempat harus diceritakan. "ekspresi" & "aksi" tokoh harus sesuai emosi kalimatnya.
2c. Bagian lucu harus lahir dari situasi cerita (bukan lelucon acak); bagian seram tetap terasa seram.
   "suasana" tiap adegan (seram/tegang/lucu/sedih/lega/heboh) dan "gaya" bicara harus cocok dengan kalimatnya.
2d. Adegan di tempat yang sama pakai kode "latar" yang sama; jangan ganti latar kalau tokoh tidak pindah.
2e. Ganti SEMUA kalimat kaku/baku jadi bahasa ngobrol santai (nggak, udah, banget, kok, sih...),
   tambah celetukan & reaksi supaya seru ditonton, tapi isi cerita tetap sama.
3. Kalimat pertama = hook kuat. Klimaks jelas. Ending = twist/punchline kuat, bukan datar.
4. Bahasa Indonesia sehari-hari yang natural, kalimat pendek bertenaga, buang kata bertele-tele.
5. "puncak" harus menunjuk adegan klimaks yang benar; "teks_hook" maks 6 kata dan memancing.
6. Pertahankan SEMUA field & format JSON, kode latar, nama tokoh persis sama, jumlah adegan sama (±2).
   Total narasi tetap {"340-430" if tema == "kisah" else "260-360"} kata. Tanda *kuning* dan _merah_ boleh dipertahankan.
{khusus}
Balas HANYA JSON lengkap hasil perbaikan."""
    try:
        baru = _rapikan_struktur(_baca_json(_tanya_gemini(prompt, lapor)))
        adegan = [a for a in baru.get("adegan", []) if a.get("narasi")]
        kata = sum(len(a["narasi"].split()) for a in adegan)
        kata_lama = sum(len(str(a.get("narasi", "")).split()) for a in cerita.get("adegan", []))
        if len(adegan) < 8 or kata < max(120, kata_lama * 0.7):
            raise ValueError(f"hasil editor kurang lengkap ({len(adegan)} adegan, {kata} kata)")
        for kunci in ("pemeran", "latar", "judul", "caption", "teks_sampul"):  # jaga field penting tetap ada
            if not baru.get(kunci) and cerita.get(kunci):
                baru[kunci] = cerita[kunci]
        lapor("✅ Naskah sudah dirapikan editor AI")
        return baru
    except Exception as e:
        print("Editor AI dilewati:", e, flush=True)
        return cerita


def _cek_logika(cerita, tema, blok_ide, lapor=print):
    """Pekerja pemeriksa logika: baca naskah sebagai penonton, cari bagian yang tidak nyambung.
    Kalau ada masalah, editor memperbaiki khusus masalah itu (1 putaran)."""
    prompt = f"""Kamu penonton yang sangat teliti. Ini naskah animasi dalam JSON:
{json.dumps(cerita, ensure_ascii=False)}

Cari SEMUA bagian yang membuat cerita TIDAK NYAMBUNG, contohnya:
- kalimat/adegan yang tidak ada hubungannya dengan adegan sebelumnya, atau loncat tanpa penjelasan
- tempat di narasi beda dengan "latar" adegannya, atau latar berganti padahal tokoh tidak pindah
- tokoh muncul/bicara tanpa diperkenalkan, atau tokoh yang bicara tidak ada di "tokoh" adegan itu
- kalimat narasi (menceritakan) yang "bicara"-nya diisi nama tokoh, padahal harus "Narator"
- kejadian yang bertentangan, lelucon yang lepas dari cerita, ending yang tidak menjawab awal cerita
- "suasana"/"gaya"/"ekspresi" yang tidak cocok dengan isi kalimat (momen seram dibaca riang, dll)
- kalimat KAKU / baku seperti buku pelajaran atau berita (tulis kalimatnya + versi santainya)
- bagian MEMBOSANKAN: 3 adegan berturut-turut tanpa kejutan, tawa, atau ketegangan baru
- dialog yang terdengar seperti robot (terlalu sopan/rapi, tidak ada reaksi, tidak saling sahut)
- kalimat yang TIDAK menanggapi kalimat tepat sebelumnya, atau 1 kalimat yang terbelah ke 2 adegan
- perbandingan/analogi yang tidak masuk akal atau tidak sejenis, atau lelucon yang tidak berhubungan dengan topik
- ending yang tidak kembali ke situasi/pertanyaan di awal video
Balas HANYA JSON: {{"nyambung": true/false, "masalah": ["adegan 5: ...", "..."]}}"""
    try:
        hasil = _baca_json(_tanya_gemini(prompt, lapor))
        masalah = [str(m) for m in (hasil.get("masalah") or []) if str(m).strip()][:12] if isinstance(hasil, dict) else []
        if isinstance(hasil, dict) and hasil.get("nyambung") is True and not masalah:
            lapor("🔍 Pemeriksa logika: cerita sudah nyambung")
            return cerita
        if not masalah:
            return cerita
        lapor(f"🔍 Pemeriksa logika menemukan {len(masalah)} bagian janggal, diperbaiki...")
        print("Masalah logika:", masalah, flush=True)
        return _sunting(cerita, tema, blok_ide, lambda *_: None, perbaiki=masalah)
    except Exception as e:
        print("Pemeriksa logika dilewati:", e, flush=True)
        return cerita


def _premis_terbaik(tema, ide, utama, pemeran, hindari, lapor=print):
    """Brainstorm 4 premis lalu pilih yang paling menarik (hook kuat, twist tak terduga, relate)."""
    prompt = f"""Kamu kepala penulis channel animasi TikTok Indonesia yang videonya selalu viral.
Tema: {tema}. Tokoh utama: {utama['nama']}. Pemeran yang tersedia:
{pemeran}
Ide awal: {ide}
Judul yang SUDAH pernah dipakai (jangan mirip): {hindari}

Buat 4 premis cerita BERBEDA (masing-masing 2-3 kalimat): situasi awal yang relate dengan kehidupan
orang Indonesia, tujuan tokoh utama, masalah yang makin kacau, dan TWIST ending yang tidak tertebak.
Manfaatkan CIRI BICARA tokoh untuk lelucon. Nilai tiap premis 1-10 untuk: hook 3 detik pertama,
kejutan, lucu/seram sesuai tema, dan bikin penonton komentar. Pilih yang total nilainya tertinggi.
Balas HANYA JSON: {{"premis": [{{"isi": "...", "nilai": 34}}], "terpilih": "isi premis terbaik"}}"""
    try:
        hasil = _baca_json(_tanya_gemini(prompt, lapor))
        pilih = str(hasil.get("terpilih") or "").strip() if isinstance(hasil, dict) else ""
        if pilih:
            lapor("💡 Premis cerita terbaik dipilih dari 4 ide")
            return pilih[:600]
    except Exception as e:
        print("Premis dilewati:", e, flush=True)
    return None


KATA_KAKU = ("tersebut", "kemudian", "namun", "akan tetapi", "oleh karena itu", "merupakan", "sangatlah",
             "apakah", "bagaimanakah", "dengan demikian", "selanjutnya", "adapun", "hendak", "ia pun", "seraya")


def _kalimat_kaku(cerita):
    """Cari kalimat yang terdengar kaku/baku (bahasa buku). Hasil: [(nomor adegan, kalimat)]."""
    import re as _re
    hasil = []
    for i, a in enumerate(cerita.get("adegan") or []):
        t = str(a.get("narasi", ""))
        rendah = " " + t.lower() + " "
        kaku = sum(1 for w in KATA_KAKU if f" {w} " in rendah or f" {w}," in rendah)
        baku = len(_re.findall(r"\b(tidak|sudah|sangat|sedang)\b", rendah))
        santai = len(_re.findall(r"\b(nggak|gak|udah|banget|kok|sih|dong|deh|lho|loh|kan|emang|buset|waduh)\b", rendah))
        if kaku >= 1 or (baku >= 2 and santai == 0):
            hasil.append((i, t[:120]))
    return hasil


def _jadikan_legenda(prompt, utama):
    """Ubah prompt biasa jadi prompt legenda (pemeran dibuat AI, dibawakan narator)."""
    awal = prompt.index("Daftar pemeran")
    akhir = prompt.index(RESEP_SERU)
    pem = PEMERAN_LEGENDA.format(suara=", ".join(sum(karakter.SUARA_GEMINI.values(), [])),
                                 rambut="|".join(karakter.RAMBUT))
    prompt = prompt[:awal] + pem + "\n\n" + prompt[akhir:]
    prompt = prompt.replace("Bahasa santai, gaul.", "Bahasa bercerita yang hidup, dramatis, mudah dipahami.")
    prompt = prompt.replace('(contoh: "Raka langsung lari ke rumah Pak RT.")', '(contoh: "Timun Mas pun berlari ke hutan.")')
    prompt = prompt.replace("Total narasi 270-320 kata", "Total narasi 300-360 kata")
    prompt = prompt.replace("Wajib nuansa INDONESIA asli: rumah genteng merah, tembok cat kusam, tiang listrik "
                            "dengan kabel\n  kusut,", "Wajib nuansa INDONESIA ZAMAN DULU (tanpa listrik/kendaraan "
                            "modern): rumah adat (joglo, rumah gadang, rumah panggung), keraton, candi, kampung "
                            "nelayan, perahu kayu, hutan tropis, gunung berapi, sawah, sungai, laut, gua,\n  ")
    prompt = prompt.replace('{"judul": "...", "caption": "... #hashtag (4-6)",',
                            '{"judul": "...", "caption": "... #hashtag (4-6)", "pemeran": [...],')
    return prompt


FAKTA_TERPAKAI = config.DATA_DIR / "fakta_terpakai.json"


def _pilih_fakta():
    """Fakta acak tanpa mengulang: semua fakta dipakai dulu baru boleh diulang dari awal."""
    semua = [x.split(" | ")[0] for x in IDE["fakta"]]
    try:
        dipakai = json.loads(FAKTA_TERPAKAI.read_text())
    except Exception:
        dipakai = []
    sisa = [i for i, j in enumerate(semua) if j not in dipakai] or list(range(len(semua)))
    if len(sisa) == len(semua):
        dipakai = []
    i = random.choice(sisa)
    try:
        FAKTA_TERPAKAI.write_text(json.dumps(dipakai + [semua[i]], ensure_ascii=False))
    except Exception:
        pass
    return IDE["fakta"][i]


def _baca_riwayat():
    try:
        return json.loads(RIWAYAT.read_text())
    except Exception:
        return []


def simpan_judul(judul):
    data = _baca_riwayat()
    data.append(judul)
    RIWAYAT.write_text(json.dumps(data[-100:], ensure_ascii=False, indent=1))


BASE = "https://generativelanguage.googleapis.com/v1beta"
_model_aktif = None


def _daftar_model():
    """Ambil daftar model teks 'flash' yang aktif dari Google, terbaru dulu (lite paling akhir)."""
    r = requests.get(f"{BASE}/models", params={"pageSize": 200}, timeout=30,
                     headers={"x-goog-api-key": config.GEMINI_API_KEY})
    r.raise_for_status()
    utama, lite = [], []
    for m in r.json().get("models", []):
        nama = m["name"].split("/")[-1]
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if "flash" not in nama or any(x in nama for x in
                                      ("tts", "live", "image", "audio", "exp", "omni", "transcribe")):
            continue
        (lite if "lite" in nama else utama).append(nama)
    utama.sort(reverse=True)
    lite.sort(reverse=True)
    return utama + lite


_pakai_pro = False      # True selama menulis cerita (mode berbayar): pakai model Gemini PRO dulu
_pikir_dalam = False    # True saat menulis naskah inti: AI "berpikir" lebih lama supaya alurnya matang
_model_pro = None


def _cari_pro():
    """Model Gemini PRO teks terbaru yang tersedia (untuk menulis cerita). '' kalau tidak ada."""
    global _model_pro
    if _model_pro is not None:
        return _model_pro
    _model_pro = ""
    try:
        r = requests.get(f"{BASE}/models", params={"pageSize": 200}, timeout=30,
                         headers={"x-goog-api-key": config.GEMINI_API_KEY})
        r.raise_for_status()
        nama = [m["name"].split("/")[-1] for m in r.json().get("models", [])
                if "generateContent" in m.get("supportedGenerationMethods", [])]
        nama = [n for n in nama if "-pro" in n and not any(
            x in n for x in ("tts", "image", "audio", "live", "embedding", "vision", "computer", "exp", "tools"))]
        nama.sort(key=lambda n: ([-int(x) for x in re.findall(r"\d+", n)[:2]], "preview" in n))
        _model_pro = nama[0] if nama else ""
        print("Model cerita PRO:", _model_pro or "(tidak ada)", flush=True)
    except Exception as e:
        print("Cari model pro gagal:", e, flush=True)
    return _model_pro


def _tanya_gemini(prompt, lapor=print, gambar=None):
    """Coba model pilihan dulu. Kalau sibuk (503/429/500), kelamaan (timeout) atau tidak ada (404),
    pindah ke model Gemini lain. Selalu melapor supaya tidak terlihat 'diam'."""
    global _model_aktif
    dasar = {"responseMimeType": "application/json", "temperature": 1.0, "maxOutputTokens": 16384}
    antrian = [m for m in (_model_aktif, config.GEMINI_MODEL) if m]
    pro = _cari_pro() if _pakai_pro else ""
    if pro:
        antrian = [pro] + [m for m in antrian if m != pro]
    sudah_cari, terakhir, mulai = False, "", time.time()
    while antrian:
        model = antrian.pop(0)
        hemat_pikir = True   # minta AI "berpikir sebentar" saja supaya cepat (kalau modelnya mendukung)
        for coba in range(3):
            cfg = dict(dasar)
            if hemat_pikir:
                cfg["thinkingConfig"] = {"thinkingLevel": "high" if (_pikir_dalam and model == pro) else "low"}
            bagian_isi = [{"text": prompt}]
            if gambar:   # (bytes, mime) -> foto ikut dikirim untuk dianalisis
                import base64
                bagian_isi.insert(0, {"inline_data": {"mime_type": gambar[1],
                                                      "data": base64.b64encode(gambar[0]).decode()}})
            body = {"contents": [{"parts": bagian_isi}], "generationConfig": cfg}
            try:
                r = requests.post(f"{BASE}/models/{model}:generateContent", json=body,
                                  timeout=360 if model == pro else 200,
                                  headers={"x-goog-api-key": config.GEMINI_API_KEY})
            except requests.exceptions.RequestException as e:
                terakhir = f"{model}: {type(e).__name__}"
                lapor(f"⏳ Gemini ({model}) terlalu lama menjawab, mencoba lagi... ({coba + 1}/3)")
                continue
            if r.status_code == 400 and hemat_pikir and "think" in r.text.lower():
                hemat_pikir = False      # model ini tidak kenal pengaturan itu -> ulang tanpa
                continue
            if r.status_code == 402:
                try:
                    import biaya
                    biaya.tandai_habis()
                except Exception:
                    pass
                raise RuntimeError("Saldo Gemini habis (402 Payment Required). Isi ulang di AI Studio.")
            if r.status_code == 200:
                if model != pro:
                    _model_aktif = model
                try:
                    import biaya
                    biaya.catat_gemini(model, r.json().get("usageMetadata"))
                except Exception as e:
                    print("Catat biaya gagal:", e, flush=True)
                bagian = r.json()["candidates"][0]["content"]["parts"]
                print(f"Naskah selesai dalam {time.time() - mulai:.0f} detik ({model})", flush=True)
                return "".join(p.get("text", "") for p in bagian if not p.get("thought"))
            terakhir = f"{model}: {r.status_code} {r.text[:200]}"
            print("Gemini gagal ->", terakhir, flush=True)
            if r.status_code in (429, 500, 503):
                lapor(f"⏳ Gemini ({model}) sibuk, mencoba lagi... ({coba + 1}/3)")
                if coba < 2:
                    time.sleep(10 * (coba + 1))
                    continue
            break
        if terakhir and any(f": {c} " in terakhir for c in ("401", "403")):
            raise RuntimeError(f"API key Gemini bermasalah: {terakhir}")
        if not sudah_cari:
            sudah_cari = True
            try:
                antrian += [m for m in _daftar_model() if m != model and m not in antrian][:5]
            except Exception:
                pass
    raise RuntimeError(f"Semua model Gemini sedang sibuk, coba lagi nanti. ({terakhir})")


PEMERAN_LEGENDA = """Buat SENDIRI daftar "pemeran" (2-5 tokoh asli legenda itu) dengan format:
{{"nama": "...", "jenis_kelamin": "pria|wanita", "sifat": "...",
  "watak_suara": "deskripsi cara bicara, contoh: raksasa bersuara berat menggelegar dan rakus",
  "suara": salah satu dari {suara},
  "rupa": {{"kulit": "#hex", "rambut": salah satu dari {rambut},
            "warna_rambut": "#hex", "baju": "#hex", "celana": "#hex", "sepatu": "#hex",
            "mahkota": true/false (raja/ratu/putri/pangeran), "kumis": true/false,
            "gendut": true/false, "kecil": true/false (anak/hewan kecil), "besar": true/false (raksasa),
            "tanduk": true/false, "taring": true/false (raksasa/makhluk sakti),
            "tongkat": true/false (orang tua/pertapa), "gaun": true/false (wanita bangsawan)}}}}
Pilih warna yang khas: pakaian adat (kebaya, beskap, batik, songket), raksasa Buto Ijo kulit hijau, dll.
Narasi dibacakan "Narator" (pendongeng, sudut pandang orang ketiga), dialog dibacakan tokohnya."""


def ada_setan(cerita):
    for a in cerita.get("adegan", []):
        for nama in [a.get("bicara")] + [t.get("nama") if isinstance(t, dict) else t for t in a.get("tokoh") or []]:
            k = karakter.cari(nama)
            if k and karakter.adalah_setan(k):
                return True
    return False


def buang_setan(cerita, cadangan):
    """Fakta unik: buang tokoh hantu/setan. Dialog hantu dipindah ke tokoh manusia yang ada di cerita."""
    manusia = []
    for a in cerita.get("adegan", []):
        for t in a.get("tokoh") or []:
            k = karakter.cari(t.get("nama"))
            if k and not karakter.adalah_setan(k) and not k.get("narator") and k["nama"] not in manusia:
                manusia.append(k["nama"])
    manusia = manusia or [cadangan]
    for i, a in enumerate(cerita.get("adegan", [])):
        kb = karakter.cari(a.get("bicara"))
        if kb and karakter.adalah_setan(kb):
            a["bicara"] = manusia[i % len(manusia)]
        sisa = [t for t in a.get("tokoh") or [] if not (karakter.cari(t.get("nama")) and
                                                       karakter.adalah_setan(karakter.cari(t.get("nama"))))]
        if a["bicara"] != "Narator" and not any(t.get("nama") == a["bicara"] for t in sisa):
            sisa.append({"nama": a["bicara"], "posisi": "tengah", "ekspresi": "senang", "aksi": "diam"})
        if not sisa:
            sisa = [{"nama": manusia[0], "posisi": "tengah", "ekspresi": "senang", "aksi": "diam"}]
        a["tokoh"] = sisa
    return cerita


IDE["horor"] = IDE["horor"] + IDE.get("wonogiri", [])   # mitos asli Wonogiri ikut jadi bahan Horor (kisah nyata)


def buat_cerita(tema=None, jumlah_adegan=16, utama=None, lapor=print, legenda=None, lanjutan=None):
    """Tulis naskah. Mode berbayar: semua tahap memakai model Gemini PRO (alur lebih matang)."""
    global _pakai_pro
    _pakai_pro = bool(getattr(config, "GEMINI_BERBAYAR", False) and getattr(config, "GEMINI_PRO_CERITA", True))
    try:
        return _buat_cerita(tema, jumlah_adegan, utama, lapor, legenda, lanjutan)
    finally:
        _pakai_pro = False


def _buat_cerita(tema=None, jumlah_adegan=16, utama=None, lapor=print, legenda=None, lanjutan=None):
    tema = tema or random.choice(config.TEMA)
    custom = None
    if str(tema).startswith("c_"):   # tema buatan pengguna -> pakai nuansa dasar + deskripsi pengguna
        try:
            import kreasi
            custom = kreasi.ambil_tema(tema)
        except Exception:
            custom = None
        tema = custom["dasar"] if custom else "horor"
    if tema == "wonogiri":            # menu Horor Wonogiri dihapus: jadwal/tombol lama diarahkan ke Horor
        tema = "horor"
    if tema not in GAYA_TEMA:
        tema = "horor"
    hindari = ", ".join(_baca_riwayat()[-25:]) or "-"
    if tema == "kisah":   # Kisah 3D: pemerannya warga desa bergaya 3D sendiri
        utama = karakter.pilih_utama_3d(utama["nama"] if isinstance(utama, dict) else utama)
        pemeran = karakter.daftar_teks_3d()
        jumlah_adegan = max(jumlah_adegan, 22)
    else:
        utama = utama or karakter.pilih_utama()
        if tema == "kisah-kartun" and karakter.adalah_setan(utama):   # kisah realistis: tokoh utama manusia
            utama = karakter.pilih_utama()
        pemeran = karakter.daftar_teks(tanpa_setan=(tema in ("fakta", "kisah-kartun")))   # tanpa tokoh hantu/setan

    ide = _pilih_fakta() if tema == "fakta" else random.choice(IDE[tema])
    if tema in ("legenda", "horor", "fakta", "kisah") and legenda:
        # cocokkan dengan daftar (supaya pakem/fakta ikut terpakai), kalau tidak ada pakai teks bebas
        cocok = [x for x in IDE[tema] if legenda.lower()[:25] in x.lower() or
                 x.split(" - ")[0].split(" | ")[0].split(" (")[0].lower() in legenda.lower()]
        ide = cocok[0] if cocok else legenda
    if custom:
        ide = f"{custom['nama']}: {custom['deskripsi']}"
    try:   # nama tokoh yang sudah diganti pengguna ikut diganti di ide cerita
        import kreasi
        for asli, baru in kreasi._baca()["nama"].items():
            ide = ide.replace(asli, baru)
    except Exception:
        pass
    suasana = random.choice(SUASANA)
    lanjutan_blok = ""
    if lanjutan:  # mode seri: lanjutkan cerita sebelumnya
        part = int(lanjutan.get("part", 1)) + 1
        tamat = part >= 3
        lanjutan_blok = (
            f"\nINI CERITA BERSAMBUNG - PART {part}.\n"
            f"Judul seri: {lanjutan.get('judul_seri')}\n"
            f"Ringkasan part sebelumnya: {lanjutan.get('ringkasan')}\n"
            f"Lanjutkan LANGSUNG dari akhir part sebelumnya dengan tokoh yang sama. Buka dengan 1 kalimat "
            f"pengingat singkat ('Lanjutan cerita kemarin...'). "
            + ("Ini PART TERAKHIR: selesaikan semua misteri dengan ending yang memuaskan dan twist."
               if tamat else "Akhiri dengan CLIFFHANGER yang bikin penonton menunggu part berikutnya "
                             "dan kalimat 'Lanjut part berikutnya?'.")
            + f"\nJudul wajib: \"{lanjutan.get('judul_seri')} - Part {part}\"\n")
        ide = f"Lanjutan cerita: {lanjutan.get('judul_seri')}"
    if "| PAKEM:" in ide:
        judul_ide, pakem = ide.split("| PAKEM:", 1)
        blok_ide = (f"Legenda: {judul_ide.strip()}\nPAKEM CERITA ASLI (WAJIB diikuti urutan, tokoh, dan "
                    f"akhirnya; jangan mengubah fakta cerita, jangan menambah tokoh/benda modern; boleh "
                    f"menambah dialog dan detail suasana):\n{pakem.strip()}")
    elif "| FAKTA:" in ide and tema == "fakta":
        judul_ide, fakta = ide.split("| FAKTA:", 1)
        fakta, _, gambar = fakta.partition(" GAMBAR:")
        fakta, _, kait = fakta.partition(" KAIT:")
        blok_ide = (f"Fakta utama: {judul_ide.strip()}\nFAKTA AKURAT (WAJIB dipakai apa adanya, jangan menambah angka/"
                    f"klaim lain; boleh disederhanakan supaya mudah dimengerti):\n{fakta.strip()}\n"
                    + (f"HOOK PEMBUKA (dialog PERTAMA, diucapkan tokoh dengan ekspresi kaget/heboh, boleh sedikit "
                       f"diubah biar natural): \"{kait.strip()}\"\nJANGAN langsung bongkar jawabannya di 3 dialog "
                       f"pertama: tokoh lain menebak salah dulu, baru dijelaskan.\n" if kait.strip() else "")
                    + f"LATAR: minimal 1 tempat harus memperlihatkan subjek faktanya: {gambar.strip()} "
                    f"(tulis di deskripsi \"gambar\" dalam bahasa Inggris). Tempat lain boleh sekolah, rumah, "
                    f"kebun binatang, perpustakaan, pantai, dll yang cocok.\n"
                    f"Judul wajib bikin penasaran (contoh: \"Ternyata Gurita Punya 3 Jantung?! 🐙\"). Caption wajib "
                    f"memuat #faktaunik #faktamenarik #tahukahkamu.\n" + ALUR_FAKTA)
    elif "| FAKTA:" in ide:
        judul_ide, fakta = ide.split("| FAKTA:", 1)
        blok_ide = (f"Topik: {judul_ide.strip()}\nFAKTA ASLI (WAJIB dipakai apa adanya: nama tempat, "
                    f"kecamatan, mitos, pantangan. Jangan mengarang fakta lain tentang tempat ini. Tokoh dan "
                    f"kejadian boleh fiksi, sampaikan sebagai 'kata warga'/'konon'):\n{fakta.strip()}\n"
                    f"Caption wajib menyebut nama tempat/asal kisahnya dan memuat #kisahnyata #ceritahoror #misteri.")
    elif tema == "legenda":
        blok_ide = (f"Legenda: {ide}\nGunakan versi cerita rakyat yang PALING UMUM dikenal; jangan mengubah "
                    f"tokoh utama, kejadian penting, dan akhir ceritanya.")
    else:
        blok_ide = f"Ide awal (kembangkan dengan kreatif, boleh diubah asal tetap seru): {ide}"
    if tema not in ("legenda", "wonogiri", "fakta") and "| FAKTA:" not in ide and not lanjutan \
            and getattr(config, "PREMIS_AI", True):
        premis = _premis_terbaik(tema, ide, utama, pemeran, hindari, lapor)
        if premis:
            blok_ide += f"\nPREMIS TERPILIH (WAJIB dipakai sebagai inti cerita): {premis}"
    obrolan = None
    if tema == "fakta" and not custom and not lanjutan:
        try:
            obrolan = _tulis_obrolan_fakta(blok_ide, pemeran, utama, lapor)
        except Exception as e:
            print("Obrolan fakta dilewati:", e, flush=True)
        if obrolan:
            blok_ide += "\n\n" + _blok_obrolan(obrolan)
            jumlah_adegan = len(obrolan)
    gaya_tema = GAYA_TEMA[tema]
    if custom:
        gaya_tema = (f"cerita bertema KHUSUS \"{custom['nama']}\": {custom['deskripsi']}\n"
                     f"Nuansa dasar: {GAYA_TEMA[tema]}")
        blok_ide = (f"Tema buatan pemilik channel (WAJIB diikuti): {custom['nama']} - {custom['deskripsi']}. "
                    f"Buat cerita baru yang berbeda setiap kali, tetap sesuai tema ini.")
    if tema != "fakta" and not obrolan:   # semua tema lain: tulis cerita murni dulu, dinilai juri, lalu dikunci
        try:
            obrolan, judul_cerita, tokoh_legenda = _tulis_naskah_cerita(
                tema, gaya_tema, blok_ide, pemeran, utama, hindari, lanjutan_blok, lapor)
        except Exception as e:
            print("Tulis cerita dilewati:", e, flush=True)
            obrolan = None
        if obrolan:
            blok_ide += "\n\n" + _blok_obrolan(obrolan).replace("NASKAH OBROLAN FINAL", "NASKAH CERITA FINAL")
            if judul_cerita and not lanjutan:
                blok_ide += f"\nJudul cerita: \"{judul_cerita}\" (boleh dipakai/diperbaiki sedikit)."
            if tema == "legenda" and tokoh_legenda:
                blok_ide += ("\nDaftar \"pemeran\" yang kamu buat WAJIB memakai nama-nama ini PERSIS: "
                             + ", ".join(tokoh_legenda))
            jumlah_adegan = len(obrolan)
    prompt = f"""Kamu penulis naskah video ANIMASI kartun 2D TikTok berbahasa Indonesia.
Buat {gaya_tema}

Daftar pemeran (HANYA boleh pakai tokoh dari daftar ini, tulis namanya PERSIS):
{pemeran}

Tokoh utama: {utama['nama']} (pusat cerita). Cerita dibawakan NARATOR (pendongeng, suara terpisah,
TIDAK terlihat di layar) dengan sudut pandang orang ketiga.
Tambahkan 1-3 tokoh lain dari daftar yang cocok.

{RESEP_SERU}

{blok_ide}

ATURAN CERITA HARUS NYAMBUNG (paling penting):
- Susun dulu 1 alur sederhana: (1) pembuka: siapa, mau apa, di mana → (2) masalah muncul →
  (3) masalah makin parah, tiap adegan AKIBAT dari adegan sebelumnya ("karena itu..." / "tapi...") →
  (4) klimaks → (5) ending/punchline yang MENJAWAB tujuan di pembuka.
- Satu cerita = satu tujuan & satu masalah utama. Jangan ganti topik di tengah jalan.
- Tempat harus konsisten: kalau di narasi bilang "tenda hajatan", jangan tiba-tiba disebut kos/arisan
  tanpa penjelasan. Pindah tempat harus diceritakan (contoh: "Aku lari ke pos ronda...").
- Tokoh baru harus DIPERKENALKAN dulu di narasi sebelum dia bicara (contoh: "Tiba-tiba Pak RT datang...").
- Dialog harus MENJAWAB / menanggapi kalimat sebelumnya; jangan ada kalimat yang berdiri sendiri.
- Jangan ada kejadian yang bertentangan (contoh: dibilang belum makan, lalu dituduh "sudah numpang makan").
- Bagian LUCU dan bagian SERAM harus berasal dari kejadian yang SAMA: lucunya muncul dari situasi
  seramnya (salah paham, panik, kabur, rencana gagal), bukan lelucon acak yang lepas dari cerita.
- Isi "tokoh", "latar", "ekspresi", "aksi" tiap adegan harus SESUAI isi kalimatnya
  (yang dibicarakan/terlihat ada di layar, tempatnya sama dengan yang diceritakan, ekspresi sesuai emosi).

Aturan naskah:
- Total narasi 270-320 kata (sekitar 1 menit 45 detik). JANGAN kurang dari 260 kata.
- Tepat {jumlah_adegan} adegan, tiap adegan 1-2 kalimat pendek.
- Kalimat pertama langsung bikin penasaran (hook). Bahasa santai, gaul.
- Kalimat yang MENCERITAKAN kejadian (narasi) WAJIB "bicara": "Narator". Narator BUKAN tokoh,
  jangan pernah isi "bicara" dengan nama tokoh untuk kalimat narasi.
  Kalau tokoh ngomong, buat adegan sendiri, isi "bicara" dengan nama tokoh itu dan tulis langsung
  omongannya (tanpa "kata dia"). Selang-seling narasi dan dialog supaya hidup.
- "suasana": suasana adegan itu, pilih satu: seram | tegang | lucu | sedih | lega | heboh.
  Suasana harus sesuai isi kalimatnya (momen hantu muncul = seram/tegang, rencana gagal & panik kocak = lucu/heboh).
- "gaya": cara mengucapkan kalimat itu, singkat (contoh: "berbisik ketakutan", "teriak panik",
  "ngomel cepat", "ketawa ngakak", "lirih seram", "polos penasaran", "lebay dramatis").
- Tandai 1-2 kata penting per adegan: *kata* = kuning, _kata_ = merah (untuk yang seram).
- Judul baru, JANGAN mirip: {hindari}

Aturan visual tiap adegan:
- "latar": kode tempat dari daftar "latar". Pakai 2-4 tempat saja, SESUAI alur. Pindah tempat HANYA
  kalau cerita memang pindah (dan perpindahannya diceritakan). Adegan yang terjadi di tempat yang sama
  WAJIB memakai kode latar yang SAMA. Kalau ada "salah tempat"/"ternyata di tempat lain", tempat itu
  harus sudah jadi latar sejak tokoh masuk ke sana, bukan baru diganti saat ketahuan.
- "shot": variasikan ukuran kamera seperti film:
  "lebar" = seluruh tempat & badan tokoh kecil (pembuka tempat baru),
  "sedang" = tokoh dari lutut ke atas (paling sering, untuk ngobrol),
  "dekat" = close-up wajah (reaksi kaget/takut/punchline). Jangan 2x berturut-turut sama.
- "tokoh": 1-3 tokoh yang terlihat, masing-masing:
   {{"nama", "posisi": kiri|tengah|kanan, "dari": (opsional), "ke": (opsional),
     "ekspresi": normal|senang|takut|kaget|marah|sedih|pusing, "aksi": ...}}
   "dari"/"ke" boleh: luar-kiri, kiri, tengah, kanan, luar-kanan (untuk tokoh berpindah).
   "aksi" — buat tokoh HIDUP dan BERGERAK, jangan cuma diam:
     jalan  = berjalan dari "dari" ke "ke" (contoh masuk layar: dari luar-kiri ke kiri)
     lari   = berlari (kabur, ngejar, panik)
     masuk  = jalan ke pintu lalu masuk ke rumah/ruangan (pintu ada di posisi "ke")
     keluar = muncul dari pintu lalu jalan ke "ke"
     jatuh  = tersandung, jatuh, terkapar, lalu bangun (lucu!)
     lompat = melompat-lompat (pocong selalu lompat)
     melayang = hantu melayang (kunti)
     gemetar = ketakutan, tangan di depan muka
     kaget  = loncat kaget, tangan ke atas
     lambai = melambaikan tangan, tunjuk = menunjuk, joget = joget senang
     naik_motor = mengendarai motor (Bang Jali si ojol paling cocok) masuk dari "dari" ke "ke"
     bonceng = dibonceng di belakang tokoh yang naik_motor di adegan yang sama (pakai "dari"/"ke" sama)
     diam   = berdiri (tangan tetap bergerak saat bicara)
   Minimal separuh adegan pakai aksi selain "diam". Adegan pindah tempat biasanya dibuka
   dengan tokoh jalan/lari masuk layar. Kalau ada aksi masuk/keluar, latar tempat itu
   HARUS punya pintu atau rumah di tengah (tulis "with a door in the center" di deskripsinya).
- "efek": daftar dari: hujan, kabut, petir (sambaran petir + guntur, hanya di luar), goyang,
  gelap, kedip (boleh kosong). Pakai petir/hujan untuk momen menegangkan.
- "kartu": opsional, teks pendek yang muncul di layar (isi chat HP, rating, papan nama, jam).
  Pakai "\\n" untuk baris baru. Kosongkan "" kalau tidak perlu.

Daftar "latar": deskripsi tempat dalam bahasa Inggris untuk gambar latar KOSONG tanpa orang.
  Pilih tempat yang SPESIFIK & beragam sesuai cerita, jangan selalu rumah/gang. Contoh: warung bakso, apotek,
  bengkel, puskesmas, stasiun, terminal, SPBU, pasar malam, kebun teh, sungai, jembatan, air terjun, sawah,
  pantai, pelabuhan, kamar mandi, dapur, kamar kos, ruang kelas, perpustakaan, kantor desa, masjid, dll.
  Tulis "kode" latar dengan nama tempat bahasa Indonesia (contoh: "warung_bakso", "kamar_mandi", "stasiun").
  Tiap tempat HARUS beda jelas (jenis ruangan, warna dominan, waktu, cahaya, benda khas),
  sesuai cerita & suasana Indonesia. Tulis 20-35 kata, sebut: tempat + 3-4 benda khas + waktu + cahaya + warna.
  Contoh: "narrow Indonesian boarding house corridor at midnight, green painted walls, row of
  wooden doors, flickering fluorescent tube light, plastic slippers on the floor, cold teal tones".
  {suasana}
  Wajib nuansa INDONESIA asli: rumah genteng merah, tembok cat kusam, tiang listrik dengan kabel
  kusut, gang sempit, ruko, warung kayu, masjid berkubah di kejauhan, pohon pisang/kelapa/beringin,
  motor parkir, jemuran, spanduk, lampu jalan kuning, pos ronda, sawah, dll (pilih yang cocok).
  Tempat LUAR ruangan: isi "luar": true, "langit": malam|senja|siang|mendung|subuh, dan tulis
  "open sky visible at the top" di deskripsi. Tempat DALAM ruangan: "luar": false.
  JANGAN pakai kata: blood, dead, corpse, kill, body, knife, naked, scream, people, person.

Tambahan wajib:
- "puncak": nomor urut adegan (mulai 0) yang paling seram/kaget/lucu (klimaks) - dipakai sebagai
  cuplikan pembuka video.
- "teks_hook": teks pendek pemancing untuk cuplikan pembuka, maks 6 kata, bikin penasaran
  (contoh: "Jangan scroll, tunggu sampai akhir...", "Ini kejadian paling aneh di kosku").
- "ringkasan": ringkasan cerita 2-3 kalimat (untuk melanjutkan ke part berikutnya).
- "judul": judul yang BIKIN ORANG KLIK: maks 50 karakter, memancing rasa penasaran / kaget / lucu,
  boleh 1 emoji di akhir, jujur sesuai isi (bukan clickbait bohong). Contoh: "Kunti Ngajak Ronda Bareng?! 😱",
  "Emak Salah Kirim Voice Note ke Grup RT 😭".
- "teks_sampul": 2-4 kata SANGAT singkat untuk ditulis besar di sampul video, bikin penasaran,
  tanpa emoji (contoh: "KUNTI MINTA DIPACARIN", "JANGAN BUKA PINTUNYA").
- "caption": 1-2 kalimat pemancing komentar (pertanyaan ke penonton) + 4-6 hashtag relevan
  (campur hashtag umum seperti #fyp #ceritahoror #animasiindonesia dan hashtag spesifik cerita).
{lanjutan_blok}
Tulis "alur" DULU (5 kalimat: pembuka, masalah, makin parah, klimaks, ending), lalu buat semua adegan
MENGIKUTI alur itu persis, berurutan, tanpa loncat.
Balas HANYA JSON:
{{"judul": "...", "caption": "... #hashtag (4-6)", "puncak": 11, "teks_hook": "...", "teks_sampul": "...", "ringkasan": "...",
  "alur": ["pembuka: ...", "masalah: ...", "makin parah: ...", "klimaks: ...", "ending: ..."],
  "latar": [{{"kode": "warung", "luar": true, "langit": "malam", "gambar": "..."}}],
  "adegan": [{{"bicara": "...", "gaya": "...", "suasana": "tegang", "narasi": "...", "latar": "warung", "shot": "lebar",
              "tokoh": [{{"nama": "...", "posisi": "kiri", "ekspresi": "normal", "aksi": "diam"}}],
              "efek": ["hujan"], "kartu": ""}}]}}"""

    if tema == "legenda":
        prompt = _jadikan_legenda(prompt, utama)
    if tema == "kisah":   # Kisah 3D: 2-3 menit
        prompt = prompt.replace("Total narasi 270-320 kata (sekitar 1 menit 45 detik). JANGAN kurang dari 260 kata.",
                                "Total narasi 360-420 kata (sekitar 2,5 menit). JANGAN kurang dari 340 kata. "
                                "Narator boleh bercerita lebih banyak (60-70% narasi), dialog tokoh pendek dan bermakna.")

    lapor("✍️ Menulis naskah dengan AI...")
    for coba in range(3):
        try:
            cerita = _rapikan_struktur(_baca_json(_tanya_gemini(prompt, lapor)))
            break
        except (json.JSONDecodeError, ValueError) as e:
            print("JSON naskah rusak:", e, flush=True)
            if coba == 2:
                raise RuntimeError("AI 3x mengirim naskah rusak, coba tekan lagi sebentar") from e
            lapor("♻️ Naskah dari AI terpotong/rusak, minta ulang...")
    if obrolan and len([a for a in cerita.get("adegan", []) if isinstance(a, dict)]) != len(obrolan):
        lapor("♻️ Jumlah adegan belum pas dengan naskah, ditata ulang...")
        try:
            ulang = _rapikan_struktur(_baca_json(_tanya_gemini(
                prompt + f"\n\nPENTING: buat TEPAT {len(obrolan)} adegan, 1 adegan untuk setiap baris naskah.", lapor)))
            if len(ulang.get("adegan") or []) == len(obrolan):
                cerita = ulang
        except Exception as e:
            print("Tata ulang adegan gagal:", e, flush=True)
    if obrolan:
        cerita = _pakai_obrolan(cerita, obrolan)
    if getattr(config, "EDITOR_AI", True) and cerita.get("obrolan_dikunci"):
        pass   # obrolan fakta sudah ditulis, dinilai juri & dikunci -> tidak diubah lagi oleh editor umum
    elif getattr(config, "EDITOR_AI", True):
        cerita = _rapikan_struktur(_sunting(cerita, tema, blok_ide, lapor))
        cerita = _rapikan_struktur(_cek_logika(cerita, tema, blok_ide, lapor))
        if tema == "fakta":   # video fakta harus berupa OBROLAN yang nyambung, bukan narator bercerita
            masalah = _cek_fakta(cerita)
            if masalah:
                lapor("🧩 Merapikan obrolan fakta supaya nyambung & seru...")
                cerita = _rapikan_struktur(_sunting(cerita, tema, blok_ide, lambda *_: None, perbaiki=masalah))
        kaku = _kalimat_kaku(cerita)
        if len(kaku) >= 3:   # masih banyak kalimat kaku -> santaikan sekali lagi
            lapor(f"🗣️ {len(kaku)} kalimat masih kaku, dibuat lebih santai...")
            cerita = _rapikan_struktur(_sunting(cerita, tema, blok_ide, lambda *_: None, perbaiki=[
                f"adegan {i + 1}: \"{t}\" terlalu kaku, ubah jadi bahasa ngobrol santai yang seru" for i, t in kaku[:10]]))

    adegan = [a for a in cerita.get("adegan", []) if a.get("narasi")]
    if len(adegan) < 8:
        raise ValueError("Naskah dari AI terlalu pendek, coba lagi")
    if tema == "legenda":
        karakter.daftarkan_sementara(cerita.get("pemeran"))
        if not karakter.SEMENTARA:
            raise ValueError("AI tidak membuat daftar pemeran legenda, coba lagi")
    pengisi = karakter.SEMENTARA[0]["nama"] if tema == "legenda" else utama["nama"]
    for a in adegan:
        kb = karakter.cari(a.get("bicara"))
        if tema == "kisah" and kb and not kb.get("gaya3d") and not kb.get("narator"):
            kb = karakter.cari_3d(a.get("bicara"))      # Kisah 3D hanya memakai warga 3D
        elif tema != "kisah" and kb and kb.get("gaya3d"):
            kb = None                                     # warga 3D tidak tampil di cerita kartun biasa
        if not kb:
            a["bicara"] = "Narator"
        elif not kb.get("narator"):
            a["bicara"] = kb["nama"]          # pakai nama resmi terbaru (mis. sudah diganti pengguna)
        if not a.get("tokoh"):
            nama = a["bicara"] if a["bicara"] != "Narator" else pengisi
            a["tokoh"] = [{"nama": nama, "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"}]
        a["tokoh"] = [t if isinstance(t, dict) else {"nama": t, "posisi": "tengah"} for t in a["tokoh"]]
        if tema == "kisah":   # buang tokoh yang bukan warga 3D (gaya gambarnya beda)
            a["tokoh"] = [t for t in a["tokoh"] if karakter.cari_3d(t.get("nama"))] or \
                [{"nama": pengisi, "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"}]
            for t in a["tokoh"]:
                t["nama"] = karakter.cari_3d(t["nama"])["nama"]
            _tata_adegan_3d(a)
        else:
            a["tokoh"] = [t for t in a["tokoh"] if not (karakter.cari(t.get("nama")) or {}).get("gaya3d")] or \
                [{"nama": pengisi, "posisi": "tengah", "ekspresi": "normal", "aksi": "diam"}]
        for t in a["tokoh"]:  # rapikan nilai posisi dari AI
            kt = karakter.cari(t.get("nama"))
            if kt and not kt.get("narator"):
                t["nama"] = kt["nama"]
            for kunci in ("posisi", "dari", "ke"):
                if isinstance(t.get(kunci), str):
                    t[kunci] = t[kunci].strip().lower().replace(" ", "-").replace("_", "-")
    cerita["adegan"] = adegan
    if tema in ("fakta", "kisah-kartun"):
        buang_setan(cerita, pengisi)
    cerita["latar"] = {
        l.get("kode"): {"gambar": l.get("gambar", ""), "luar": bool(l.get("luar")),
                        "langit": str(l.get("langit") or "").lower()}
        for l in cerita.get("latar", []) if l.get("kode")}
    if tema == "kisah" and obrolan:       # Kisah 3D: tempat & waktu dikunci sesuai naskah final
        cerita = _kunci_tempat_kisah(cerita, obrolan)
    elif tema in ALUR_KARTUN and obrolan and not custom:   # Cerita Kartun: sama, dengan tempat dari penulis
        cerita["tema"] = tema
        cerita = _kunci_tempat_kartun(cerita, obrolan)
    cerita["tema"] = tema
    if custom:
        cerita["tema_custom"], cerita["tema_nama"] = custom["kode"], custom["nama"]
    cerita["utama"] = pengisi
    cerita["gaya_gambar"] = GAYA_GAMBAR[tema]
    try:
        cerita["puncak"] = max(1, min(len(adegan) - 1, int(cerita.get("puncak"))))
    except (TypeError, ValueError):
        cerita["puncak"] = int(len(adegan) * 0.75)
    cerita["teks_hook"] = str(cerita.get("teks_hook") or "Tunggu sampai akhir...")[:60]
    cerita["ringkasan"] = str(cerita.get("ringkasan") or "")[:600]
    if lanjutan:
        cerita["part"] = int(lanjutan.get("part", 1)) + 1
        cerita["judul_seri"] = lanjutan.get("judul_seri")
        if not str(cerita.get("judul", "")).lower().endswith(f"part {cerita['part']}"):
            cerita["judul"] = f"{cerita['judul_seri']} - Part {cerita['part']}"
    else:
        cerita["part"] = 1
        cerita["judul_seri"] = cerita.get("judul")
    return cerita
