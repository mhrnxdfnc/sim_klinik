# Laporan Hasil Pengujian, Analisis Fit-Gap, Matriks Keterlacakan, Diagram Perancangan, dan Pembahasan Bug SIM-Klinik
**Klinik Sehat Sentosa — Odoo 19.0 Community Edition**  
*Paper: "Perancangan Sistem Informasi Manajemen Klinik Kesehatan Berbasis Odoo ERP"*

---

## 1. Ringkasan Analisis Fit-Gap (*Fit-Gap Analysis*)

Seluruh **10 kebutuhan sistem** (`KF-01` s.d. `KF-06` dan `KNF-01` s.d. `KNF-04`) dipetakan terhadap fitur Odoo 19.0 Community Edition berdasarkan kode yang benar-benar diimplementasikan di repositori (`evidence/ringkasan_fit_gap.csv`).

### 1.1 Rekapitulasi Jumlah Kebutuhan per Kategori Fit-Gap

| Kategori Fit-Gap | Jumlah Kebutuhan | Persentase | Daftar ID Kebutuhan | Keterangan |
| :--- | :---: | :---: | :--- | :--- |
| **1. Standar (*Out-of-the-Box*)** | **1** | **10%** | `KNF-04` | Memakai mekanisme standar `pg_dump -Fc`, `pg_restore`, dan arsip filestore Odoo tanpa mengubah kode core. |
| **2. Konfigurasi (*Configuration*)** | **2** | **20%** | `KNF-01`, `KNF-02` | Memakai konfigurasi keamanan standar Odoo (`res.groups.privilege`, `res.groups`, `ir.model.access.csv`, `ir.rule`, `mail.thread`) dan parameter modul komunitas OCA `auth_session_timeout` (`1800` detik). |
| **3. Kustom Ringan (*Light Customization*)** | **7** | **70%** | `KF-01`, `KF-02`, `KF-03`, `KF-04`, `KF-05`, `KF-06`, `KNF-03` | Memperluas modul standar Odoo Community (`Contacts`, `Employees`, `Inventory`, `Invoicing`) di dalam satu modul `addons/sim_klinik`. |
| **4. Bergantung Edisi Enterprise** | **0** | **0%** | *(Tidak ada)* | **0% ketergantungan Enterprise** — seluruh laporan (`<pivot>`, `<graph>`) dan fitur berjalan murni di Odoo 19.0 Community Edition. |
| **Total** | **10** | **100%** | `KF-01`..`KF-06`, `KNF-01`..`KNF-04` | Seluruh kebutuhan terpenuhi tanpa lisensi Enterprise. |

### 1.2 Tabel Rincian Fit-Gap per Kebutuhan

| ID | Deskripsi Kebutuhan | Fitur / Modul Standar Odoo yang Dipakai | Kategori | File Kode Kustom di Repositori |
| :--- | :--- | :--- | :---: | :--- |
| **KF-01** | Pendaftaran pasien, jadwal dokter, dan nomor antrean unik per dokter per tanggal yang aman terhadap pendaftaran bersamaan | `Contacts` (`res.partner`), `Employees` (`hr.employee`), `ir.sequence` + tabel `klinik.antrean.counter` (`INSERT ... ON CONFLICT DO UPDATE RETURNING`) | **Kustom Ringan** | `addons/sim_klinik/models/res_partner.py`, `hr_employee.py`, `klinik_jadwal_dokter.py`, `klinik_kunjungan.py` |
| **KF-02** | Riwayat kunjungan pasien terurut otomatis dari yang terbaru (`tanggal desc, jam_daftar desc`) | ORM `_order` pada `klinik.kunjungan` & relasi `One2many` `kunjungan_ids` pada tab *Riwayat Kunjungan* di form `res.partner` | **Kustom Ringan** | `addons/sim_klinik/models/klinik_kunjungan.py`, `views/res_partner_views.xml` |
| **KF-03** | Pencatatan rekam medis (ICD-10, diagnosa, tanda vital) & unggah berkas lampiran maks. 5 MB dengan pesan galat jelas (tanpa error 500) | Binary attachment & `ir.config_parameter` (`sim_klinik.max_upload_mb = 5`) pada `klinik.rekam.medis` dan `klinik.rekam.medis.berkas` | **Kustom Ringan** | `addons/sim_klinik/models/klinik_rekam_medis.py`, `views/klinik_rekam_medis_views.xml` |
| **KF-04** | Farmasi: stok obat berkurang sesuai SEMUA item resep (termasuk resep >1 item); stok tidak cukup ditolak | `Inventory` (`product.product` `is_storable=True`, `stock.quant` `WH/Stock`, `stock.picking`, `stock.move`) + `klinik.resep`, `klinik.resep.line` | **Kustom Ringan** | `addons/sim_klinik/models/product_template.py`, `klinik_resep.py`, `views/klinik_resep_views.xml` |
| **KF-05** | Penagihan terhubung ke layanan & obat resep yang diserahkan, memperhitungkan diskon member 10% (`-round(subtotal * 0.10)`) | `Invoicing` (`account.move` `out_invoice`, `account.move.line`, `account.payment.register`, mata uang `IDR`) + `action_buat_tagihan()` | **Kustom Ringan** | `addons/sim_klinik/models/account_move.py`, `klinik_kunjungan.py`, `views/account_move_views.xml` |
| **KF-06** | Laporan Kunjungan, Laporan Stok Obat (filter *"Di bawah minimum"*), Laporan Transaksi (`pivot` & `graph`), dan Dashboard Klinik 4 KPI | View `<pivot>`, `<graph>`, `<list>`, `<search>` Odoo 19 Community + `klinik.laporan.ringkasan` & `_search_is_stok_minimum` | **Kustom Ringan** | `addons/sim_klinik/models/klinik_laporan.py`, `views/klinik_laporan_views.xml`, `views/klinik_menus.xml` |
| **KNF-01** | Hak akses menurut 5 peran (Pendaftaran, Dokter, Farmasi, Kasir, Administrator) diuji pada data/aksi (ACL + Record Rule) + jejak audit | Odoo Security (`res.groups.privilege`, `res.groups`, `ir.model.access.csv`, `ir.rule`) + `mail.thread` (`tracking=True`) | **Konfigurasi** | `addons/sim_klinik/security/sim_klinik_security.xml`, `security/ir.model.access.csv` |
| **KNF-02** | Sesi berakhir otomatis setelah 30 menit tidak aktif (*idle session timeout* 1800 detik) | Modul komunitas OCA `auth_session_timeout` (branch `19.0`, `inactive_session_time_out_delay = 1800`) + hook `ir.http` | **Konfigurasi** | `oca_addons/server-auth/auth_session_timeout`, `addons/sim_klinik/models/ir_http.py` |
| **KNF-03** | Konsistensi data lintas modul (kunjungan, rekam medis, stok farmasi, tagihan) dan validasi input | Transaksi atomik PostgreSQL/ORM Odoo, `models.Constraint`, `@api.constrains` berbahasa Indonesia | **Kustom Ringan** | `addons/sim_klinik/models/klinik_kunjungan.py`, `klinik_resep.py`, `account_move.py` |
| **KNF-04** | Pencadangan (*backup*) dan pemulihan (*restore*) database beserta filestore | PostgreSQL `pg_dump -Fc`, `pg_restore`, arsip `.tar.gz` filestore `/var/lib/odoo/filestore` | **Standar** | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/verify_restore.py` |

---

## 2. Matriks Keterlacakan (*Traceability Matrix*: Kebutuhan $\rightarrow$ Modul/Model $\rightarrow$ TC)

| ID TC | Kebutuhan | Modul Standar & Model Kustom (`sim_klinik`) | Yang Diuji (Skenario) | Hasil Diharapkan | Hasil Aktual & Bukti Uji | Status |
| :---: | :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | `KF-01` | `contacts`, `hr` $\rightarrow$ `res.partner`, `hr.employee`, `klinik.jadwal.dokter`, `klinik.kunjungan` | Daftar pasien baru lalu buat kunjungan (`DR01`, `LY01`) | No. RM unik (`RM-00001`), nomor antrean terbuat (`DR01-001`) | Pasien tersimpan dengan No. RM unik dari `ir.sequence`; kunjungan mendapat nomor antrean `DR01-001`. | **LULUS** |
| **TC-02** | `KF-01` | `sim_klinik` $\rightarrow$ `klinik.antrean.counter`, `klinik.kunjungan` | Dua petugas buat kunjungan bersamaan (`BUG025`: 2 thread paralel, 40 kunjungan `DR01`) | Tidak ada nomor antrean ganda (40 nomor berurutan, 0 duplikat) | 40 kunjungan paralel menghasilkan `DR01-001` s.d. `DR01-040`, 40 unik, **0 duplikat** (`evidence/tc02_hasil.txt`). | **LULUS** |
| **TC-03** | `KF-02` | `contacts`, `sim_klinik` $\rightarrow$ `res.partner`, `klinik.kunjungan` | Riwayat kunjungan pasien yang punya kunjungan di 3+ tanggal (`RM-00037` / `BUG019`) | Urut dari terbaru ke terlama (`tanggal desc, jam_daftar desc`) | Riwayat kunjungan pasien `RM-00037` (Nur Permata) tampil terurut: `17 Nov` (`KJ-0034`) $\rightarrow$ `16 Nov` (`KJ-0032`) $\rightarrow$ `05 Nov` (`KJ-0011`). | **LULUS** |
| **TC-04** | `KF-03` | `sim_klinik` $\rightarrow$ `klinik.rekam.medis`, `klinik.rekam.medis.berkas` | Unggah berkas rekam medis berukuran `4,9 MB` (PDF) | Tersimpan dan bisa dibuka | Berkas PDF `4,9 MB` (`4.900.000` byte $\le$ batas `5 MB`) berhasil disimpan pada `klinik.rekam.medis.berkas` dan dapat dibaca kembali. | **LULUS** |
| **TC-05** | `KF-03` | `sim_klinik` $\rightarrow$ `klinik.rekam.medis.berkas` (`sim_klinik.max_upload_mb`) | Unggah berkas `5,1 MB` (`BUG018`) | Ditolak dengan pesan jelas, tanpa error 500, data kunjungan utuh | Ditolak `ValidationError`: *"Ukuran berkas 'hasil_lab_5_1mb.pdf' (5.10 MB) melebihi batas maksimal unggahan rekam medis (5.00 MB)..."* tanpa error 500. | **LULUS** |
| **TC-06** | `KF-04` | `stock`, `sim_klinik` $\rightarrow$ `klinik.resep`, `stock.picking`, `stock.move` | Farmasi memproses resep 1 item (`OB01 x 10`) | Stok `OB01` dari `500` menjadi `490` | `stock.picking` keluar (`WH/OUT/...`) tervalidasi otomatis; stok `OB01` di `WH/Stock` berkurang dari `500` menjadi `490`. | **LULUS** |
| **TC-07** | `KF-04` | `stock`, `sim_klinik` $\rightarrow$ `klinik.resep`, `klinik.resep.line`, `stock.picking` | Farmasi memproses resep 3 item (`BUG031`: `OB01 x10`, `OB02 x15`, `OB08 x10`) | `OB01=490`, `OB02=285`, `OB08=290` | Satu `stock.picking` memuat 3 `stock.move`; stok ketiga obat berkurang serentak menjadi `OB01=490`, `OB02=285`, `OB08=290`. | **LULUS** |
| **TC-08** | `KF-04` | `stock`, `sim_klinik` $\rightarrow$ `klinik.resep`, `stock.quant` | Resep `OB11 x 15` padahal stok `12` | Ditolak dengan pesan jelas, stok tetap `12` | Ditolak `UserError` yang menyebut obat `[OB11] Salbutamol 2 mg` (dibutuhkan 15, tersedia 12); stok `OB11` tetap `12`. | **LULUS** |
| **TC-09** | `KF-05` | `account`, `sim_klinik` $\rightarrow$ `account.move`, `klinik.kunjungan` | Tagihan pasien non-member (`RM-00001`: `LY01` + resep 3 item `TC-07`) | Subtotal `Rp119.500`, diskon `Rp0`, total `Rp119.500` | Faktur `out_invoice` terbentuk tanpa baris diskon: `subtotal_layanan=60.000`, `subtotal_obat=59.500`, `diskon=0`, `total=Rp119.500`. | **LULUS** |
| **TC-10** | `KF-05` | `account`, `sim_klinik` $\rightarrow$ `account.move`, `account.move.line` | Tagihan pasien member (`BUG037`: `RM-00003` / `MBR-001` untuk layanan & resep yang sama) | Diskon `Rp11.950`, total `Rp107.550` | Faktur memuat 1 baris negatif `Diskon Member 10%` sebesar `-Rp11.950`; `amount_total = Rp107.550` (cocok 100% dengan ekspektasi). | **LULUS** |
| **TC-11** | `KNF-03` | `contacts`, `stock`, `account`, `sim_klinik` | Alur penuh 5 kunjungan: pendaftaran $\rightarrow$ kunjungan $\rightarrow$ rekam medis $\rightarrow$ resep $\rightarrow$ stok $\rightarrow$ tagihan $\rightarrow$ pembayaran | Data kunjungan, pengurangan stok, dan total tagihan konsisten | 5 kunjungan (`KJ-0001`, `KJ-0005`, `KJ-0008`, `KJ-0017`, `KJ-0025`) dieksekusi sampai pelunasan `account.payment.register` (`payment_state='paid'`); angka sama persis dengan `tagihan_ekspektasi.csv`. | **LULUS** |
| **TC-12** | `KF-06` | `sim_klinik` $\rightarrow$ `klinik.laporan.ringkasan`, `klinik.kunjungan`, `product.product`, `account.move` | Bandingkan laporan kunjungan, stok akhir, dan transaksi dengan hitung ulang dataset | Selisih `0` (`38` kunjungan, diskon `Rp39.580`, pendapatan `Rp2.933.520`, 20 stok akhir cocok) | **Selisih = 0** pada seluruh 64 baris `evidence/rekon_laporan.csv` dan 213 baris `evidence/rekon_dataset.csv`. | **LULUS** |
| **TC-13** | `KNF-01` | `base`, `sim_klinik` $\rightarrow$ `ir.model.access.csv`, JSON-2 API Controller | Login sebagai petugas pendaftaran (`pendaftaran1`); buka rekam medis & tagihan lewat ORM/URL dan API JSON-2 | Akses ditolak di level data (`AccessError` / HTTP `403`) | ORM `with_user(pendaftaran1)` melempar `AccessError`; HTTP `POST /json/2/klinik.rekam.medis/search_read` & `account.move/search_read` ditolak dengan **HTTP 403 Forbidden**. | **LULUS** |
| **TC-14** | `KNF-01` | `base`, `stock`, `sim_klinik` $\rightarrow$ `ir.model.access.csv`, `ir.rule` | Farmasi mencoba ubah diagnosa; Kasir mencoba ubah stok; Dokter akses rekam medis dokter lain | Semuanya ditolak (`AccessError`) | Farmasi ditolak baca/ubah `klinik.rekam.medis`; Kasir ditolak `create`/`write`/`unlink` `stock.quant`; Dokter 2 ditolak *Record Rule* saat mengakses rekam medis Dokter 1. | **LULUS** |
| **TC-15** | `KNF-02` | `auth_session_timeout` (OCA 19.0), `sim_klinik` $\rightarrow$ `ir.http` | Login lalu diam 30 menit (`BUG012`; diuji dengan batas uji sementara & dikembalikan ke 1800 detik) | Sesi berakhir otomatis, diminta login ulang | Setelah melewati batas *idle*, request berikutnya ditolak dengan `SessionExpiredException` dan sesi pengguna dihapus otomatis (`evidence/tc15_hasil.txt`). | **LULUS** |
| **TC-16** | `KNF-04` | PostgreSQL `pg_dump`/`pg_restore` + Filestore Odoo | Cadangkan database `sim_klinik`, pulihkan ke database baru `sim_klinik_restore` | Jumlah kunjungan, resep, dan tagihan sama seperti sebelum backup | `sim_klinik` vs `sim_klinik_restore`: 38 kunjungan, 38 rekam medis, 17 resep, 33 item resep, 38 tagihan (`Rp2.933.520`) **selisih = 0** (`evidence/tc16_hasil.txt`). | **LULUS** |
| **TC-17** | `KNF-03` | `sim_klinik` $\rightarrow$ `klinik.kunjungan`, `klinik.rekam.medis`, `klinik.resep.line` | Simpan kunjungan tanpa dokter, resep tanpa jumlah, dan jumlah negatif (`-5`) | Penyimpanan ditolak dengan pesan validasi berbahasa Indonesia yang jelas | Ketiga skenario input tidak valid ditolak `ValidationError` berbahasa Indonesia; rekam medis juga terkunci (`readonly`) setelah kunjungan `selesai`. | **LULUS** |

---

## 3. Diagram Perancangan Final (`docs/perancangan/`)

### 3.1 Diagram BPMN *To-Be* (4 *Swimlane*: Pendaftaran, Dokter, Farmasi, Kasir)
![Diagram BPMN To-Be SIM-Klinik](screenshots/bpmn_tobe.png)

### 3.2 Diagram Konteks / DFD Level 0
![DFD Level 0 SIM-Klinik](screenshots/dfd_level0.png)

### 3.3 Diagram DFD Level 1 (Proses 1.0 s.d. 5.0 & *Data Store* D1..D5)
![DFD Level 1 SIM-Klinik](screenshots/dfd_level1.png)

### 3.4 Entity Relationship Diagram (ERD Aktual Skema Tabel Odoo 19)
![ERD Aktual SIM-Klinik](screenshots/erd_aktual.png)

---

## 4. Bukti Screenshot Antarmuka Odoo 19 & Hasil Eksekusi `TC-01` s.d. `TC-17`

### 4.1 Form Kunjungan (`KJ-0025`), Daftar Kunjungan, Riwayat Pasien (`RM-00037`), & Konkurensi 40 Antrean (`TC-01`, `TC-02`, `TC-03`)
![Form Kunjungan KJ-0025 (TC-01, TC-11)](screenshots/ui_02_form_kunjungan_kj0025_tc01_tc11.png)
![Daftar 38 Kunjungan Terurut Terbaru (TC-01, TC-03)](screenshots/ui_01_daftar_kunjungan_tc01_tc03.png)
![Tab Riwayat Kunjungan Pasien RM-00037 (TC-03 / BUG019)](screenshots/ui_03_riwayat_pasien_rm00037_tc03.png)
![Bukti Eksekusi TC-02 Konkurensi 40 Antrean Paralel (BUG025)](screenshots/ev_tc02_concurrency_40_antrean.png)

### 4.2 Form Rekam Medis & Lampiran Maks. 5 MB (`TC-04`, `TC-05`, `TC-17`)
![Form Rekam Medis RM/KJ-0025 (TC-04, TC-05, TC-17)](screenshots/ui_04_rekam_medis_kj0025_tc04_tc17.png)

### 4.3 Form Resep Farmasi Multi-Item (`BUG031`) & Laporan Stok Obat 20 Item (`TC-06`, `TC-07`, `TC-08`)
![Form Resep Farmasi Multi-Item RSP-0233 (TC-06, TC-07)](screenshots/ui_05_resep_multi_item_kj0025_tc06_tc07.png)
![Laporan Stok Obat 20 Item (TC-08, TC-12)](screenshots/ui_06_stok_obat_20_item_tc08_tc12.png)

### 4.4 Tagihan Pasien Member Diskon 10% (`BUG037`), Non-Member, & Daftar Tagihan (`TC-09`, `TC-10`, `TC-11`)
![Detail Tagihan Pasien Member INV/2026/00025 dengan Diskon Member 10% (TC-10 / BUG037)](screenshots/ui_07b_tagihan_member_diskon_kj0025_tc10.png)
![Detail Tagihan Pasien Non-Member INV/2026/00008 Tanpa Diskon (TC-09)](screenshots/ui_07c_tagihan_non_member_kj0008_tc09.png)
![Daftar 38 Tagihan & Pembayaran Klinik (TC-09, TC-10, TC-11)](screenshots/ui_07a_daftar_tagihan_klinik_tc09_tc10_tc11.png)

### 4.5 Dashboard Klinik (4 Kartu KPI) & Laporan Transaksi Pivot / Graph (`TC-12`)
![Dashboard Klinik 4 Kartu KPI & Ringkasan Laporan (TC-12)](screenshots/ui_08a_dashboard_klinik_4kpi_tc12.png)
![Laporan Transaksi Pivot per Hari dan Dokter (TC-12)](screenshots/ui_08b_laporan_transaksi_pivot_tc12.png)
![Laporan Transaksi Grafik Batang per Hari dan Dokter (TC-12)](screenshots/ui_08c_laporan_transaksi_graph_tc12.png)

### 4.6 Log Pengujian Otomatis Odoo, Keamanan ACL/Record Rule/HTTP 403, Sesi Idle 30 Menit, & Backup-Restore (`TC-13`..`TC-17`)
![Log Eksekusi 19 Tes Otomatis Odoo & Keamanan (TC-01..TC-17)](screenshots/ev_all_odoo_automated_tests.png)
![Bukti Pengujian TC-15 Sesi Idle 30 Menit (BUG012)](screenshots/ev_tc15_idle_session_timeout.png)
![Bukti Pengujian TC-16 Backup & Restore Database (KNF-04)](screenshots/ev_tc16_backup_restore_verify.png)

---

## 5. Pembahasan Bug yang Ditemukan Saat Pengujian & Perbaikannya

### 5.1 Bug 1 — Kegagalan Validasi Pengeluaran Stok Farmasi di Browser UI akibat Interupsi Wizard `stock_sms` & Variabel `_` (*Kasus Resep `RSP-0001` / Kunjungan `KJ-0041`*)
- **Gejala Bug**: Saat seluruh tes otomatis (`TransactionCase`) dijalankan di CLI, pemotongan stok resep berjalan sukses. Namun, ketika pengguna mengklik tombol **"Serahkan Obat"** langsung dari browser UI pada resep `RSP-0001` (kunjungan `KJ-0041`), muncul galat `"Gagal memvalidasi pengeluaran stok"` dan status `stock.picking` tertahan di `assigned` (belum `done`).
- **Akar Penyebab (*Root Cause*)**:
  1. Di Odoo 19 Community, ketika modul `stock_sms` terpasang dan partner pasien memiliki nomor telepon (`phone`), pemanggilan `picking.button_validate()` di luar mode test (`not getattr(threading.current_thread(), 'testing', False)`) **tidak langsung memvalidasi picking**, melainkan mengembalikan *action dictionary* untuk membuka wizard konfirmasi SMS (`confirm.stock.sms`) karena `self.env.context.get('skip_sms')` bernilai `False`.
  2. Pada blok `except` di `action_serahkan_obat()`, variabel `_` sempat tertimpa oleh *tuple unpacking* (`_, stock_location, _ = self._get_warehouse_and_locations()`), sehingga memanggil `_('Gagal...')` memicu `TypeError: 'stock.warehouse' object is not callable`.
- **Perbaikan yang Dilakukan**:
  1. Menambahkan *context flag* `skip_sms=True, skip_expired=True, skip_backorder=True, cancel_backorder=True` saat memanggil `picking.sudo().with_context(...).button_validate()`.
  2. Mengganti nama variabel *unpacking* menjadi `_warehouse, stock_location, _customer_location` agar tidak menimpa fungsi translasi `_()`.
  3. Memperjelas pesan galat agar selalu mencantumkan kode dan nama obat yang bermasalah beserta status picking-nya, serta menambahkan tes regresi `test_reproduksi_rsp0001_kj0041_stock_sms_dan_pesan_error_spesifik_obat` di `addons/sim_klinik/tests/test_farmasi_resep.py`.

### 5.2 Bug 2 — `AccessError` pada Field Dokter (`hr.employee`) saat Diakses oleh Petugas Non-HR (`KNF-01`)
- **Gejala Bug**: Ketika akun `Petugas Pendaftaran` atau `Kasir` membuka daftar kunjungan yang menampilkan `kode_dokter` dan `spesialis` (berelasi ke `hr.employee`), Odoo 19 melempar `AccessError` karena pengguna biasa hanya memiliki akses baca ke `hr.employee.public`, bukan tabel privat `hr.employee`.
- **Akar Penyebab (*Root Cause*)**: Odoo 19 memisahkan secara ketat field kepegawaian privat (`hr.employee`) dan profil publik karyawan (`hr.employee.public`). Setiap field kustom yang ditambahkan ke `hr.employee` tidak otomatis terekspos ke pengguna non-HR kecuali didefinisikan juga dengan nama yang sama pada `hr.employee.public`.
- **Perbaikan yang Dilakukan**: Memperluas `hr.employee.public` di `addons/sim_klinik/models/hr_employee.py` dengan field `is_dokter`, `kode_dokter`, dan `spesialis` (`readonly=True`), sehingga semua peran klinik dapat melihat nama dan kode dokter pemeriksa tanpa perlu diberi hak akses administrator HRD.

### 5.3 Bug 3 — Normalisasi Operator Domain Boolean pada Filter *"Di bawah minimum"* (`KF-06`)
- **Gejala Bug**: Filter pencarian `<filter string="Di bawah minimum" domain="[('is_stok_minimum', '=', True)]"/>` pada `product.product` awalnya mengembalikan seluruh 20 obat, padahal semua obat sedang berada di atas batas `stok_minimal`.
- **Akar Penyebab (*Root Cause*)**:
  1. Pada arsitektur ORM Odoo 19 (`odoo/orm/domains.py`), ekspresi domain boolean `('is_stok_minimum', '=', True)` dinormalisasi secara internal menjadi operator `'in'`, yaitu `('is_stok_minimum', 'in', [True])`.
  2. Fungsi pencarian kustom `_search_is_stok_minimum(self, operator, value)` yang hanya memeriksa `operator == '='` gagal menangkap `operator == 'in'`, sehingga jatuh ke cabang `else` (`[('id', 'not in', below_tmpl_ids)]`).
- **Perbaikan yang Dilakukan**: Memperbarui `_search_is_stok_minimum` di `addons/sim_klinik/models/product_template.py` untuk menangani operator `'='`, `'!='`, `'in'`, dan `'not in'` sekaligus, serta memverifikasinya di `TC-12`.

### 5.4 Bug 4 — Perubahan Arsitektur Grup Keamanan & View di Odoo 19 (`res.groups.privilege`, `group_ids`, dan `<list>`)
- **Gejala Bug**: Pola XML lama Odoo (seperti tag `<tree>`, atribut `attrs="{'invisible': ...}"`, `category_id` pada `res.groups`, serta field `groups_id` pada `res.users`) ditolak oleh *schema validator* Odoo 19.
- **Perbaikan yang Dilakukan**:
  1. Memverifikasi kode sumber Odoo 19 langsung di `/usr/lib/python3/dist-packages/odoo/addons` sebelum menulis XML/Python.
  2. Menggunakan model baru `res.groups.privilege` (`privilege_id`) di `sim_klinik_security.xml`, field `group_ids` pada `res.users`, tag `<list>` untuk seluruh tampilan tabel, dan ekspresi langsung `invisible="..."` / `readonly="..."`.
