# SIM-Klinik — Sistem Informasi Manajemen Klinik Kesehatan Berbasis Odoo 19 ERP

Prototipe **SIM-Klinik** untuk klinik fiktif **Klinik Sehat Sentosa** sebagai implementasi penelitian *"Perancangan Sistem Informasi Manajemen Klinik Kesehatan Berbasis Odoo ERP"*. Seluruh data pasien, dokter, rekam medis, resep, dan tagihan di dalam repositori ini merupakan **data sintetis** (bukan data pasien nyata).

---

## Ringkasan Arsitektur & Analisis Fit-Gap

Sistem ini dibangun di atas **Odoo 19.0 Community Edition** (tanpa ketergantungan modul Odoo Enterprise) dengan pendekatan **Light Customization (Kustom Ringan)**: memperluas modul standar Odoo (`Contacts`, `Employees`, `Inventory`, `Invoicing`, `Mail`) di dalam satu modul kustom [`addons/sim_klinik`](addons/sim_klinik/).

| Kategori Fit-Gap | Jumlah Kebutuhan | Persentase | ID Kebutuhan |
| :--- | :---: | :---: | :--- |
| **Standar (*Out-of-the-Box*)** | 1 | 10% | `KNF-04` |
| **Konfigurasi (*Configuration*)** | 2 | 20% | `KNF-01`, `KNF-02` |
| **Kustom Ringan (*Light Customization*)** | 7 | 70% | `KF-01`, `KF-02`, `KF-03`, `KF-04`, `KF-05`, `KF-06`, `KNF-03` |
| **Bergantung Edisi Enterprise** | 0 | 0% | *(Tidak ada — 0%)* |

---

## Fitur Utama

### Kebutuhan Fungsional (`KF-01` s.d. `KF-06`)
- **KF-01 — Pendaftaran Pasien, Jadwal Dokter, & Antrean Aman Konkurensi**:
  - Pasien memperluas `res.partner` (`is_pasien`, No. RM unik `RM-00001` via `ir.sequence`, jenis kelamin, tanggal lahir, alergi, status & nomor member).
  - Dokter memperluas `hr.employee` & `hr.employee.public` (`kode_dokter`, `spesialis`) dengan jadwal praktik (`klinik.jadwal.dokter`) dan validasi kuota.
  - Nomor antrean harian per dokter (`DRxx-001`) diterbitkan secara atomik menggunakan tabel counter (`klinik.antrean.counter` dengan `INSERT ... ON CONFLICT DO UPDATE RETURNING`) + `UNIQUE constraint` database agar bebas nomor ganda saat pendaftaran bersamaan (`TC-02`).
- **KF-02 — Riwayat Kunjungan Terurut Terbaru**:
  - Daftar kunjungan (`klinik.kunjungan`) dan tab **Riwayat Kunjungan** pada form pasien otomatis terurut menurun berdasarkan `tanggal DESC, jam_daftar DESC` (`TC-03`).
- **KF-03 — Rekam Medis & Lampiran Maks. 5 MB**:
  - Model `klinik.rekam.medis` (keluhan, tanda vital opsional, kode ICD-10, diagnosa, tindakan, catatan dokter) dan `klinik.rekam.medis.berkas`.
  - Batas unggahan diatur lewat `ir.config_parameter` (`sim_klinik.max_upload_mb = 5`); berkas > 5 MB ditolak dengan `ValidationError` berbahasa Indonesia tanpa error 500 (`TC-04`, `TC-05`).
  - Rekam medis hanya dapat diisi/diubah saat kunjungan berstatus **Diperiksa** dan otomatis terkunci (`readonly`) saat kunjungan **Selesai** kecuali untuk Administrator Klinik (`TC-17`).
- **KF-04 — Farmasi & Pengelolaan Stok Obat**:
  - Obat menggunakan produk storable standar (`is_storable=True`) di gudang `WH/Stock` dengan indikator peringatan `stok_minimal`.
  - Tombol **"Serahkan Obat"** pada `klinik.resep` memvalidasi kecukupan stok seluruh baris terlebih dahulu; jika kurang, seluruh resep ditolak dan stok tidak berubah (`TC-08`). Jika cukup, sistem membuat 1 `stock.picking` keluar dengan 1 `stock.move` per item obat dan memvalidasinya otomatis (`TC-06`, `TC-07`).
- **KF-05 — Penagihan Terintegrasi & Diskon Member 10%**:
  - Tombol **"Buat Tagihan"** pada kunjungan selesai membuat faktur `account.move` (`out_invoice`, mata uang `IDR`) berisi layanan kunjungan + seluruh obat resep yang sudah diserahkan.
  - Pasien member otomatis mendapat 1 baris negatif **"Diskon Member 10%"** senilai `-round(subtotal * 0.10)` (`TC-09`, `TC-10`, `TC-11`). Pembayaran menggunakan wizard *Register Payment* standar Odoo.
- **KF-06 — Pelaporan (Pivot & Graph Community) & Dashboard Klinik**:
  - Menu **Laporan** (`<pivot>` & `<graph>` murni Odoo Community): **Laporan Kunjungan**, **Laporan Stok Obat** (dilengkapi filter *"Di bawah minimum"*), dan **Laporan Transaksi**.
  - Halaman **Dashboard Klinik** dengan 4 kartu KPI: *Kunjungan Hari Ini*, *Antrean Aktif*, *Obat di Bawah Minimum*, dan *Pendapatan Hari Ini*.

### Kebutuhan Non-Fungsional & Kepatuhan Permenkes 24/2022 (`KNF-01` s.d. `KNF-04`)
- **KNF-01 (Kerahasiaan & Hak Akses)**: 5 peran keamanan (`Petugas Pendaftaran`, `Dokter`, `Farmasi`, `Kasir`, `Administrator Klinik`) dengan ACL (`ir.model.access.csv`) dan *Record Rule* (`ir.rule`) di level data & API JSON-2 (`TC-13`, `TC-14`), serta jejak audit perubahan (`mail.thread` `tracking=True`).
- **KNF-02 (Keamanan Sesi)**: Pengakhiran sesi otomatis setelah 30 menit tidak aktif (`1800` detik) menggunakan modul komunitas OCA `auth_session_timeout` (branch `19.0`) + hook `ir.http` (`TC-15`).
- **KNF-03 (Keutuhan & Konsistensi)**: Transaksi lintas modul konsisten dengan validasi input lengkap (`TC-11`, `TC-17`).
- **KNF-04 (Ketersediaan)**: Pencadangan (`pg_dump -Fc` + arsip filestore) dan pemulihan ke database baru `sim_klinik_restore` (`TC-16`).

---

## Struktur Repositori

```text
sim_klinik/
├── addons/sim_klinik/           # Modul kustom Odoo 19 Community Edition
│   ├── data/                    # Sequence (RM, KJ, RSP) & parameter sistem (max_upload_mb, timeout)
│   ├── models/                  # Model bisnis & perluasan res.partner, hr.employee, product, account.move
│   ├── security/                # 5 grup peran (res.groups.privilege), ACL CSV, & Record Rules
│   ├── tests/                   # 19 tes otomatis Odoo (TC-01..TC-17 termasuk HTTP JSON-2 403)
│   └── views/                   # View list, form, kanban, pivot, graph, search, & menu Klinik
├── config/odoo.conf             # Konfigurasi addons_path & koneksi PostgreSQL untuk Docker
├── data_seed/                   # Dataset sintetis CSV (40 pasien, 4 dokter, 20 obat, 38 kunjungan) & ekspektasi
├── docs/perancangan/            # Analisis PIECES, BPMN To-Be, DFD Level 0 & 1, ERD Aktual (+ gambar PNG)
├── evidence/                    # Bukti uji: matriks keterlacakan, rekonsiliasi, keamanan, log, & screenshot
├── scripts/                     # Skrip otomasi (load_seed, concurrency, session timeout, backup/restore, dll.)
├── docker-compose.yml           # Docker Compose mandiri (Odoo 19 + PostgreSQL 15)
├── setup_teman.ps1              # Skrip setup 1-klik Windows PowerShell (jika menggunakan file dump backup)
├── Laporan_Hasil_Uji_SIM_Klinik.docx  # Laporan lengkap hasil uji, fit-gap, diagram, screenshot, & pembahasan bug
└── .env.example                 # Contoh variabel lingkungan (salin ke .env sebelum menjalankan skrip)
```

---

## Prasyarat & Cara Menjalankan

### 1. Siapkan Modul OCA `auth_session_timeout` (Branch `19.0`)
Folder `oca_addons/` tidak di-commit ke Git. Clone repositori komunitas OCA terlebih dahulu di dalam folder proyek:
```bash
mkdir -p oca_addons
git clone --depth 1 --branch 19.0 https://github.com/OCA/server-auth.git oca_addons/server-auth
```

### 2. Salin Konfigurasi `.env`
Salin `.env.example` menjadi `.env` lalu isi URL, nama database, kredensial admin, dan API key Odoo 19 Anda:
```powershell
Copy-Item .env.example .env
```

### 3. Jalankan Container Docker (Odoo 19 + PostgreSQL 15)
Pastikan Docker Desktop aktif, lalu jalankan:
```powershell
docker compose up -d
```
Akses antarmuka web di: **`http://localhost:8069`**

### 4. Pasang Modul `sim_klinik` & Muat Dataset Seed (38 Kunjungan)
```powershell
# Pasang / upgrade modul pada database sim_klinik
docker exec odoo-19 /entrypoint.sh odoo -d sim_klinik -i sim_klinik -u sim_klinik --without-demo=1 --http-port=8098 --stop-after-init

# Replay 38 transaksi seed lewat ORM & rekonsiliasi ke evidence/rekon_dataset.csv
python scripts/load_seed.py

# Rekonsiliasi laporan ke evidence/rekon_laporan.csv
python scripts/rekon_laporan.py
```

---

## Menjalankan Pengujian (`TC-01` s.d. `TC-17`)

Seluruh 17 skenario uji (`TC-01` s.d. `TC-17`) telah terverifikasi **LULUS** (`0 failed, 0 error(s)` pada 19 tes otomatis Odoo, serta **selisih = 0** pada rekonsiliasi 38 kunjungan = Rp2.933.520, diskon Rp39.580, dan 20 stok akhir obat).

```powershell
# 1. Jalankan seluruh tes otomatis Odoo di database terpisah sim_klinik_test
docker exec odoo-19 /entrypoint.sh odoo -d sim_klinik_test -u sim_klinik --without-demo=1 --http-port=8099 --test-tags /sim_klinik --stop-after-init

# 2. Jalankan tes konkurensi 40 pendaftaran paralel (TC-02)
python scripts/test_concurrency.py

# 3. Jalankan tes idle session timeout HTTP (TC-15)
python scripts/test_session_timeout.py

# 4. Jalankan backup & restore (TC-16) via Git Bash / WSL
bash scripts/backup.sh
bash scripts/restore.sh
python scripts/verify_restore.py

# 5. Bangun ulang matriks keterlacakan, daftar periksa keamanan, & ringkasan fit-gap
python scripts/build_traceability.py
```

---

## Ringkasan Bukti Pengujian (`evidence/`)
- [`evidence/matriks_keterlacakan.csv`](evidence/matriks_keterlacakan.csv) — Status `TC-01` s.d. `TC-17` (`17/17 LULUS`).
- [`evidence/rekon_dataset.csv`](evidence/rekon_dataset.csv) & [`evidence/rekon_laporan.csv`](evidence/rekon_laporan.csv) — Rekonsiliasi 38 kunjungan (`Rp2.933.520`, diskon `Rp39.580`) dan 20 stok akhir obat (`selisih = 0`).
- [`evidence/daftar_periksa_keamanan.csv`](evidence/daftar_periksa_keamanan.csv) — Kepatuhan 4 aspek Permenkes 24/2022.
- [`evidence/ringkasan_fit_gap.csv`](evidence/ringkasan_fit_gap.csv) — Pemetaan Fit-Gap seluruh kebutuhan `KF`/`KNF`.
- [`Laporan_Hasil_Uji_SIM_Klinik.docx`](Laporan_Hasil_Uji_SIM_Klinik.docx) — Dokumen laporan lengkap berisi tabel, diagram (BPMN, DFD, ERD), 16 screenshot tampilan UI & bukti tes, serta pembahasan bug.

---

## Catatan Keamanan
- File `.env`, folder cadangan database (`backup_sebelum/`), berkas uji besar (`test_files/`, `*.pdf`), dan `oca_addons/` dikecualikan melalui `.gitignore` agar kredensial dan berkas besar tidak ikut ter-commit ke repositori publik.
