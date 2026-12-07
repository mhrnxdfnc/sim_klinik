# Analisis PIECES — SIM-Klinik (Klinik Sehat Sentosa)

Dokumen ini menyajikan analisis masalah menggunakan kerangka **PIECES** (*Performance, Information, Economy, Control, Efficiency, Service*) untuk perancangan prototipe **SIM-Klinik** pada klinik fiktif **Klinik Sehat Sentosa**.

> [!IMPORTANT]
> Seluruh analisis di bawah ini disusun **hanya** berdasarkan bahan kasus simulasi yang tersedia: masalah pada **Bab 1** paper (*duplikasi data, keterlambatan layanan, kesulitan memperoleh informasi, tidak ada rekam medis elektronik terintegrasi*), daftar cacat produk (**daftar bug dataset**: `BUG012`, `BUG018`, `BUG019`, `BUG025`, `BUG031`, `BUG037` di `data_seed/skenario_uji.csv`), dan spesifikasi kebutuhan (`KF-01` s.d. `KF-06`, `KNF-01` s.d. `KNF-04`). Tidak ada data hasil wawancara atau observasi lapangan.

---

## Tabel Analisis PIECES

| Dimensi PIECES | Masalah | Sumber | Kebutuhan yang Menjawab |
| :--- | :--- | :--- | :--- |
| **Performance** (*Kinerja*) | Keterlambatan layanan kepada pasien dalam alur operasional klinik dari pendaftaran hingga pembayaran. | Bab 1 | **KF-01** (Pendaftaran pasien & antrean otomatis), **KF-04** (Pemrosesan resep farmasi & pemotongan stok otomatis), **KF-05** (Penagihan terhubung langsung ke layanan & obat) |
| **Performance** (*Kinerja*) | Kegagalan sistem (berpotensi menimbulkan *error* 500 / kegagalan transaksi) ketika pengguna mengunggah berkas lampiran rekam medis berukuran melebihi batas 5 MB (mis. 5,1 MB pada TC-05). | daftar bug dataset (`BUG018`) | **KF-03** (Berkas rekam medis dapat diunggah dengan batas 5 MB; galat ditangani dengan pesan jelas tanpa *error* 500 dan data kunjungan tetap utuh) |
| **Information** (*Informasi*) | Duplikasi data pencatatan pasien dan kunjungan serta belum adanya rekam medis elektronik yang terintegrasi lintas bagian. | Bab 1 | **KF-01** (Pendaftaran pasien dengan No. RM unik & nomor antrean unik), **KF-03** (Rekam medis elektronik beserta unggah berkas), **KNF-03** (Konsistensi data lintas modul: kunjungan, stok, tagihan) |
| **Information** (*Informasi*) | Kesulitan memperoleh informasi operasional dan manajerial klinik secara akurat dan cepat. | Bab 1 | **KF-02** (Riwayat kunjungan pasien), **KF-06** (Laporan kunjungan, stok obat, dan transaksi pendapatan) |
| **Information** (*Informasi*) | Daftar riwayat kunjungan pasien yang memiliki kunjungan di beberapa tanggal tidak terurut dari tanggal dan jam terbaru ke terlama (diuji pada TC-03). | daftar bug dataset (`BUG019`) | **KF-02** (Riwayat kunjungan pasien ditampilkan terurut menurun dari yang terbaru) |
| **Information** (*Informasi*) | Perhitungan total tagihan pasien berstatus *member* tidak memperhitungkan potongan diskon *member* 10% secara benar dari subtotal layanan dan obat (diuji pada TC-10). | daftar bug dataset (`BUG037`) | **KF-05** (Penagihan memperhitungkan diskon *member* 10% dari subtotal layanan + obat, terhubung ke layanan dan obat), **KNF-03** (Konsistensi data lintas modul) |
| **Economy** (*Ekonomi*) | tidak ada data pada kasus simulasi | tidak ada data pada kasus simulasi | tidak ada data pada kasus simulasi |
| **Control** (*Pengendalian & Keamanan*) | Sesi pengguna (*login session*) yang sedang tidak aktif (*idle*) tidak berakhir secara otomatis setelah mencapai batas waktu 30 menit (diuji pada TC-15). | daftar bug dataset (`BUG012`) | **KNF-02** (Sesi berakhir otomatis setelah 30 menit tidak aktif dan pengguna diminta *login* ulang), **KNF-01** (Hak akses menurut peran yang ditegakkan pada level data/aksi melalui ACL & *record rule*) |
| **Control** (*Pengendalian & Keamanan*) | Muncul nomor antrean ganda (duplikat) ketika dua petugas pendaftaran mendaftarkan kunjungan untuk dokter dan tanggal yang sama secara bersamaan / paralel (diuji pada TC-02). | daftar bug dataset (`BUG025`) | **KF-01** (Nomor antrean unik per dokter per tanggal walau beberapa petugas mendaftar bersamaan), **KNF-03** (Konsistensi dan integritas data) |
| **Control** (*Pengendalian & Keamanan*) | Saat farmasi memproses resep yang terdiri dari lebih dari satu item obat (mis. 3 item obat pada TC-07), pengurangan stok tidak memotong seluruh item resep secara lengkap dan konsisten. | daftar bug dataset (`BUG031`) | **KF-04** (Stok obat berkurang sesuai SEMUA item resep termasuk resep > 1 item; stok tidak cukup ditolak), **KNF-03** (Konsistensi data lintas modul kunjungan, stok, dan tagihan) |
| **Efficiency** (*Efisiensi*) | Duplikasi entri data antarbagian akibat belum terintegrasinya pencatatan pendaftaran, rekam medis, resep farmasi, dan kasir, sehingga data yang sama harus dicatat berulang kali. | Bab 1 | **KF-01**, **KF-03**, **KF-04**, **KF-05**, **KNF-03** (Integrasi alur penuh satu kali input dari pendaftaran, rekam medis, pemotongan stok resep, hingga pembuatan tagihan otomatis) |
| **Service** (*Layanan*) | Keterlambatan pelayanan pasien di klinik serta kesulitan menelusuri riwayat medis pasien saat berobat ulang karena tidak adanya rekam medis elektronik terintegrasi. | Bab 1 | **KF-01** (Penomoran antrean terstruktur per dokter per tanggal), **KF-02** (Riwayat kunjungan terurut dari yang terbaru), **KF-03** (Rekam medis elektronik terintegrasi dengan lampiran berkas), **KF-05** (Transparansi tagihan dan diskon *member*) |

---

## Ringkasan Pemetaan Daftar Bug Dataset ke Kebutuhan & Skenario Uji

| ID Bug | Deskripsi Cacat pada Produk SIM-Klinik | Dimensi PIECES | ID Kebutuhan | ID Skenario Uji (`skenario_uji.csv`) |
| :--- | :--- | :--- | :--- | :--- |
| `BUG012` | Sesi pengguna tidak berakhir otomatis setelah *idle* 30 menit. | Control | `KNF-02` | `TC-15` |
| `BUG018` | Unggah berkas rekam medis > 5 MB (5,1 MB) tidak ditangani dengan pesan galat yang bersih / memicu *error* 500. | Performance | `KF-03` | `TC-05` |
| `BUG019` | Riwayat kunjungan pasien tidak terurut dari tanggal dan jam terbaru ke terlama. | Information | `KF-02` | `TC-03` |
| `BUG025` | Nomor antrean ganda saat pendaftaran kunjungan dilakukan bersamaan (*concurrent*) untuk dokter dan tanggal yang sama. | Control | `KF-01` | `TC-02` |
| `BUG031` | Pengurangan stok obat di farmasi tidak memproses seluruh item pada resep multi-item (> 1 item). | Control | `KF-04` | `TC-07` |
| `BUG037` | Diskon *member* (10% dari subtotal layanan + obat) tidak terhitung dengan benar pada tagihan pasien *member*. | Information | `KF-05` | `TC-10` |
