# Data Flow Diagram (DFD) — SIM-Klinik

Dokumen ini memuat rancangan **Data Flow Diagram (DFD)** Level 0 (Diagram Konteks) dan Level 1 untuk sistem **SIM-Klinik (Klinik Sehat Sentosa)** berdasarkan kebutuhan fungsional `KF-01` s.d. `KF-06` dan non-fungsional `KNF-01` s.d. `KNF-04`.

---

## Konvensi Simbol DFD

Dalam dokumen ini, diagram aliran data digambarkan menggunakan Mermaid `flowchart` dengan konvensi bentuk simbol yang mengacu pada notasi DFD (Yourdon/DeMarco & Gane-Sarson) sebagai berikut:
1. **Entitas Luar (*External Entity* / Terminator)**: Digambarkan sebagai **kotak persegi panjang tegas** (`[Nama Entitas]`), merepresentasikan pihak atau aktor di luar batas sistem yang menjadi sumber masukan data atau penerima keluaran informasi, yaitu **Pasien**, **Dokter**, dan **Petugas** (mencakup Petugas Pendaftaran, Petugas Farmasi, Kasir, dan Administrator).
2. **Proses (*Process*)**: Digambarkan sebagai **lingkaran atau persegi panjang bersudut membulat** (`([Nomor & Nama Proses])`), merepresentasikan aktivitas pengolahan atau transformasi data masukan menjadi data keluaran di dalam sistem SIM-Klinik.
3. **Penyimpanan Data (*Data Store*)**: Digambarkan sebagai **bentuk silinder basis data** (`[(Kode & Nama Data Store)]`), merepresentasikan tempat penyimpanan data persisten di dalam sistem (D1 Pasien, D2 Kunjungan, D3 Rekam Medis, D4 Obat/Stok, dan D5 Tagihan).
4. **Aliran Data (*Data Flow*)**: Digambarkan sebagai **garis berpanah berlabel** (`-->|Nama Paket Data|`), merepresentasikan pergerakan data antara entitas luar, proses, dan penyimpanan data.

---

## 1. DFD Level 0 (Diagram Konteks)

Diagram konteks menggambarkan hubungan antara sistem tunggal **0. Sistem Informasi Manajemen Klinik (SIM-Klinik)** dengan tiga entitas luar: **Pasien**, **Dokter**, dan **Petugas**.

```mermaid
flowchart LR
    Pasien["Entitas Luar: Pasien"]
    Dokter["Entitas Luar: Dokter"]
    Petugas["Entitas Luar: Petugas (Pendaftaran, Farmasi, Kasir, Admin)"]

    Sistem(["0. Sistem Informasi Manajemen Klinik (SIM-Klinik)"])

    Pasien -->|"Data Identitas, Keluhan & Pembayaran"| Sistem
    Sistem -->|"Kartu/No. RM, Nomor Antrean, Obat & Bukti Tagihan/Kwitansi"| Pasien

    Sistem -->|"Daftar Antrean & Riwayat Kunjungan Pasien (KF-02)"| Dokter
    Dokter -->|"Data Pemeriksaan, ICD-10, Diagnosa, Berkas <= 5 MB (KF-03) & Resep"| Sistem

    Petugas -->|"Data Pendaftaran & Kunjungan, Konfirmasi Resep/Stok, Transaksi Tagihan & Permintaan Laporan"| Sistem
    Sistem -->|"Nomor Antrean (KF-01), Status Stok (KF-04), Rincian Tagihan/Diskon (KF-05) & Laporan Klinik (KF-06)"| Petugas
```

Hasil render PNG: [`docs/perancangan/dfd_level0.png`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/docs/perancangan/dfd_level0.png)

---

## 2. DFD Level 1

DFD Level 1 menguraikan sistem utama menjadi **5 proses utama** (`1.0 Pendaftaran`, `2.0 Pemeriksaan`, `3.0 Farmasi`, `4.0 Penagihan`, `5.0 Pelaporan`), **5 penyimpanan data (*data store*)** (`D1 Pasien`, `D2 Kunjungan`, `D3 Rekam Medis`, `D4 Obat/Stok`, `D5 Tagihan`), dan **3 entitas luar** (`Pasien`, `Dokter`, `Petugas`).

```mermaid
flowchart TB
    %% Entitas Luar
    E_Pasien["Entitas Luar: Pasien"]
    E_Dokter["Entitas Luar: Dokter"]
    E_Petugas["Entitas Luar: Petugas (Pendaftaran, Farmasi, Kasir, Admin)"]

    %% Proses
    P1(["1.0 Pendaftaran Pasien & Antrean (KF-01)"])
    P2(["2.0 Pemeriksaan & Rekam Medis (KF-02, KF-03)"])
    P3(["3.0 Pelayanan Farmasi & Stok Obat (KF-04)"])
    P4(["4.0 Penagihan & Pembayaran (KF-05)"])
    P5(["5.0 Pelaporan Klinik (KF-06)"])

    %% Penyimpanan Data (Data Store)
    D1[("D1: Data Pasien")]
    D2[("D2: Data Kunjungan")]
    D3[("D3: Data Rekam Medis")]
    D4[("D4: Data Obat / Stok")]
    D5[("D5: Data Tagihan")]

    %% Aliran Data Proses 1.0 Pendaftaran
    E_Pasien -->|"Identitas Pasien & Pilihan Layanan"| P1
    E_Petugas -->|"Input Pendaftaran & Kunjungan"| P1
    P1 -->|"Simpan / Baca Data Pasien & Status Member"| D1
    P1 -->|"Simpan Kunjungan & Nomor Antrean Unik"| D2
    P1 -->|"No. RM & Nomor Antrean"| E_Pasien
    P1 -->|"Konfirmasi Antrean"| E_Petugas

    %% Aliran Data Proses 2.0 Pemeriksaan
    D1 -->|"Profil Pasien & Riwayat Alergi"| P2
    D2 -->|"Data Antrean & Riwayat Kunjungan Terbaru"| P2
    P2 -->|"Riwayat Kunjungan Terurut & Antrean"| E_Dokter
    E_Dokter -->|"Keluhan, ICD-10, Diagnosa, Berkas <= 5 MB & Resep"| P2
    P2 -->|"Simpan Rekam Medis, Berkas & Item Resep"| D3
    P2 -->|"Perbarui Status Kunjungan"| D2

    %% Aliran Data Proses 3.0 Farmasi
    D3 -->|"Daftar Item Resep Obat"| P3
    D4 -->|"Info Ketersediaan Stok Obat"| P3
    E_Petugas -->|"Verifikasi & Proses Pengeluaran Resep"| P3
    P3 -->|"Potong Stok Seluruh Item Resep"| D4
    P3 -->|"Status Stok / Peringatan Stok Tidak Cukup"| E_Petugas
    P3 -->|"Obat Sesuai Resep"| E_Pasien

    %% Aliran Data Proses 4.0 Penagihan
    D1 -->|"Data Pasien & Status Member"| P4
    D2 -->|"Data Kunjungan & Layanan"| P4
    D3 -->|"Data Resep yang Diproses"| P4
    D4 -->|"Harga Jual Obat"| P4
    E_Petugas -->|"Buat Tagihan & Catat Pembayaran"| P4
    E_Pasien -->|"Pembayaran Tagihan"| P4
    P4 -->|"Simpan Tagihan, Diskon Member 10% & Status Lunas"| D5
    P4 -->|"Nota Tagihan / Kwitansi"| E_Pasien

    %% Aliran Data Proses 5.0 Pelaporan
    D2 -->|"Rekap Kunjungan"| P5
    D4 -->|"Rekap Stok Akhir Obat"| P5
    D5 -->|"Rekap Transaksi & Pendapatan"| P5
    E_Petugas -->|"Filter & Permintaan Laporan"| P5
    P5 -->|"Laporan Kunjungan, Stok & Transaksi"| E_Petugas
```

Hasil render PNG: [`docs/perancangan/dfd_level1.png`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/docs/perancangan/dfd_level1.png)

---

## Ringkasan Komponen DFD Level 1

| Jenis Komponen | Kode / Nama | Deskripsi Aliran Data Utama |
| :--- | :--- | :--- |
| **Entitas Luar** | `Pasien` | Memberikan identitas, keluhan, pembayaran; menerima nomor RM, nomor antrean, obat, dan bukti tagihan. |
| **Entitas Luar** | `Dokter` | Menerima daftar antrean dan riwayat kunjungan (`KF-02`); menginput hasil pemeriksaan, kode ICD-10, diagnosa, lampiran berkas $\le 5\text{ MB}$ (`KF-03`), dan resep obat. |
| **Entitas Luar** | `Petugas` | Mewakili Petugas Pendaftaran, Petugas Farmasi, Kasir, dan Administrator sesuai pembagian hak akses `KNF-01`. |
| **Proses** | `1.0 Pendaftaran` | Mengelola registrasi pasien (`D1`) dan pembuatan kunjungan serta nomor antrean unik per dokter per tanggal (`D2`, `KF-01`). |
| **Proses** | `2.0 Pemeriksaan` | Menampilkan riwayat kunjungan terurut (`KF-02`) dan menyimpan rekam medis, berkas $\le 5\text{ MB}$ (`KF-03`), serta resep ke `D3`. |
| **Proses** | `3.0 Farmasi` | Memvalidasi kecukupan stok di `D4` dan memotong stok untuk **semua** item obat pada resep (`KF-04`). |
| **Proses** | `4.0 Penagihan` | Menghitung subtotal layanan (`D2`) + obat (`D3`, `D4`), menerapkan diskon *member* 10% (`D1`), dan menyimpan tagihan ke `D5` (`KF-05`). |
| **Proses** | `5.0 Pelaporan` | Mengagregasi data dari `D2`, `D4`, dan `D5` menjadi laporan kunjungan, stok obat, dan transaksi pendapatan (`KF-06`). |
