# Proses Bisnis Usulan (To-Be) — SIM-Klinik

Dokumen ini menggambarkan alur proses bisnis usulan (*to-be*) pada **SIM-Klinik (Klinik Sehat Sentosa)** yang terbagi ke dalam empat jalur peran (*swimlane*): **Petugas Pendaftaran**, **Dokter**, **Farmasi**, dan **Kasir**.

> [!NOTE]
> Diagram di bawah ini disusun dalam sintaks **Mermaid (`flowchart` dengan `subgraph` per jalur/swimlane)** dan dirender menjadi berkas gambar [`bpmn_tobe.png`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/docs/perancangan/bpmn_tobe.png) menggunakan `mmdc` (*mermaid-cli*).
> **Catatan untuk penulisan paper**: Karena Mermaid menggunakan pendekatan *flowchart subgraph* sebagai representasi *swimlane*, **gambar akhir untuk naskah paper sebaiknya digambar ulang menggunakan perangkat lunak berstandar notasi BPMN 2.0 penuh** (seperti **bpmn.io**, **Camunda Modeler**, atau **draw.io**) agar simbol *Pool*, *Lane*, *Start/End Event*, *Exclusive Gateway*, dan *Message/Sequence Flow* sesuai standar ISO/IEC 19510 (BPMN).

---

## Ringkasan Alur Proses Usulan (To-Be)

1. **Petugas Pendaftaran**:
   - Memeriksa apakah pasien sudah terdaftar. Jika pasien baru, petugas mencatat data pasien dan sistem menerbitkan Nomor Rekam Medis (`no_rm`, format `RM-XXXXX`) secara unik (`KF-01`).
   - Membuat data kunjungan dengan memilih dokter, tanggal/jam, dan layanan medis.
   - Sistem memvalidasi jadwal dan kuota dokter serta menerbitkan **Nomor Antrean** unik per dokter per tanggal (format `DRXX-XXX` atau `XX-XXX`, bebas duplikat walau diakses bersamaan/`BUG025`).
2. **Dokter**:
   - Memanggil pasien sesuai antrean dan meninjau riwayat kunjungan pasien yang terurut dari kunjungan terbaru (`KF-02`, perbaikan `BUG019`).
   - Melakukan pemeriksaan fisik/medis, mencatat keluhan, kode ICD-10, diagnosa, serta mengunggah berkas lampiran rekam medis (PDF/gambar maksimal 5 MB; jika > 5 MB ditolak dengan pesan jelas tanpa *error* 500 sesuai `KF-03` / `BUG018`).
   - Jika pasien membutuhkan obat, dokter menyusun resep elektronik (satu atau beberapa item obat dengan jumlah > 0). Jika tidak membutuhkan obat, kunjungan langsung diteruskan ke tahap penagihan di Kasir.
3. **Farmasi**:
   - Menerima dan memeriksa resep elektronik dari dokter.
   - Sistem memeriksa kecukupan stok untuk **seluruh** item obat pada resep (`KF-04`). Jika ada satu saja item obat yang stoknya tidak mencukupi (mis. `TC-08`), pemrosesan ditolak dengan pesan peringatan dan stok tidak berubah.
   - Jika stok mencukupi, petugas farmasi menyerahkan obat dan mengonfirmasi pengeluaran barang; sistem memotong stok semua item obat yang diresepkan secara atomik (`BUG031`).
4. **Kasir**:
   - Membuka kunjungan yang telah selesai diperiksa/ditebus obatnya dan membuat tagihan (*invoice*).
   - Sistem menarik biaya layanan dan seluruh item obat dari kunjungan tersebut (`KF-05`).
   - Sistem memeriksa status keanggotaan (*member*) pasien: jika pasien adalah *member* aktif, sistem menerapkan **diskon member sebesar 10%** dari subtotal (layanan + obat) (`BUG037`).
   - Kasir menerima pembayaran dari pasien, mencatat pelunasan tagihan, dan proses kunjungan selesai (`KNF-03`).

---

## Diagram Mermaid (Swimlane Flowchart)

```mermaid
flowchart TD
    subgraph L1["Jalur 1: Petugas Pendaftaran"]
        Start(["Mulai: Pasien Datang"]) --> CekPasien{"Pasien Sudah Terdaftar?"}
        CekPasien -- "Belum (Pasien Baru)" --> InputPasien["Input Data Pasien Baru & Generate No. RM Unik (KF-01)"]
        CekPasien -- "Sudah (Pasien Lama)" --> CariPasien["Cari Data Pasien Berdasarkan No. RM / Nama"]
        InputPasien --> BuatKunjungan["Pilih Dokter, Layanan, Tanggal & Buat Kunjungan"]
        CariPasien --> BuatKunjungan
        BuatKunjungan --> GenAntrean["Validasi Jadwal/Kuota & Generate Nomor Antrean Unik per Dokter per Tanggal (KF-01)"]
    end

    subgraph L2["Jalur 2: Dokter"]
        GenAntrean --> LihatRiwayat["Panggil Pasien & Lihat Riwayat Kunjungan Terurut Terbaru (KF-02)"]
        LihatRiwayat --> Periksa["Pemeriksaan Medis: Input Keluhan, Kode ICD-10 & Diagnosa"]
        Periksa --> CekBerkas{"Unggah Berkas Lampiran?"}
        CekBerkas -- "Ya" --> ValidasiBerkas{"Ukuran Berkas <= 5 MB? (KF-03)"}
        ValidasiBerkas -- "Tidak (> 5 MB)" --> TolakBerkas["Tampilkan Pesan GalatUkuran > 5 MB Tanpa Error 500"]
        TolakBerkas --> CekBerkas
        ValidasiBerkas -- "Ya (<= 5 MB)" --> SimpanBerkas["Simpan Berkas Rekam Medis"]
        CekBerkas -- "Tidak" --> SimpanRM["Simpan Rekam Medis Kunjungan"]
        SimpanBerkas --> SimpanRM
        SimpanRM --> CekPerluObat{"Perlu Resep Obat?"}
        CekPerluObat -- "Ya" --> BuatResep["Input Resep Elektronik (1 atau Multi-Item Obat, Jumlah > 0)"]
    end

    subgraph L3["Jalur 3: Farmasi"]
        BuatResep --> TerimaResep["Terima Resep & Verifikasi Daftar Item Obat"]
        TerimaResep --> CekStok{"Stok Cukup untuk SEMUA Item? (KF-04)"}
        CekStok -- "Tidak Cukup" --> TolakStok["Tolak Pengeluaran & Tampilkan Pesan Stok Tidak Cukup (Stok Tetap)"]
        TolakStok --> RevisiResep["Konfirmasi ke Dokter untuk Penyesuaian Resep"]
        RevisiResep --> BuatResep
        CekStok -- "Cukup" --> SerahObat["Serahkan Obat ke Pasien & Kurangi Stok Semua Item Resep (KF-04)"]
    end

    subgraph L4["Jalur 4: Kasir"]
        CekPerluObat -- "Tidak (Tanpa Resep)" --> BuatTagihan["Buat Tagihan dari Data Layanan & Obat Kunjungan (KF-05)"]
        SerahObat --> BuatTagihan
        BuatTagihan --> CekMember{"Pasien Member Aktif?"}
        CekMember -- "Ya (Member)" --> HitungDiskon["Hitung Diskon Member 10% dari Subtotal (Layanan + Obat)"]
        CekMember -- "Tidak (Non-Member)" --> TanpaDiskon["Diskon = Rp0 (Total = Subtotal Layanan + Obat)"]
        HitungDiskon --> TerimaBayar["Terima Pembayaran & Konfirmasi Pelunasan Tagihan"]
        TanpaDiskon --> TerimaBayar
        TerimaBayar --> Selesai(["Selesai: Kunjungan & Pembayaran Tuntas"])
    end
```

---

## Hasil Render Gambar (PNG)

Gambar hasil render dengan `mmdc`: [`docs/perancangan/bpmn_tobe.png`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/docs/perancangan/bpmn_tobe.png)
