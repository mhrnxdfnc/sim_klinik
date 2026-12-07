# Entity Relationship Diagram (ERD) — SIM-Klinik

Dokumen ini memuat **ERD Rancangan Awal** serta **ERD Implementasi Aktual (Pasca-Prompt 8)** untuk modul kustom `sim_klinik` pada Odoo 19.0 Community Edition, lengkap dengan tabel perbandingan perbedaan antara rancangan awal dan model kode Python aktual di `addons/sim_klinik/models/`.

---

## 1. Pemetaan Entitas ke Model Odoo 19 Community (Implementasi Aktual)

| Entitas Domain Klinik | Nama Model Teknis Odoo | File Kode Sumber (`addons/sim_klinik/models/`) | Jenis Model |
| :--- | :--- | :--- | :--- |
| **Partner / Pasien** | `res.partner` | [`res_partner.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/res_partner.py) | Inherit Model Standar (`contacts`) |
| **Employee / Dokter** | `hr.employee` | [`hr_employee.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/hr_employee.py) | Inherit Model Standar (`hr`) |
| **Jadwal Dokter** | `klinik.jadwal.dokter` | [`klinik_jadwal_dokter.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_jadwal_dokter.py) | Model Kustom Baru |
| **Counter Antrean Harian** | `klinik.antrean.counter` | [`klinik_kunjungan.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_kunjungan.py) | Model Kustom Baru (Atomik `ON CONFLICT DO UPDATE`) |
| **Kunjungan & Antrean** | `klinik.kunjungan` | [`klinik_kunjungan.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_kunjungan.py) | Model Kustom Baru (`mail.thread`) |
| **Rekam Medis** | `klinik.rekam.medis` | [`klinik_rekam_medis.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_rekam_medis.py) | Model Kustom Baru (`mail.thread`, 1 per kunjungan) |
| **Berkas Rekam Medis** | `klinik.rekam.medis.berkas` | [`klinik_rekam_medis.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_rekam_medis.py) | Model Kustom Baru (`Binary(attachment=True)`, $\le 5\text{ MB}$) |
| **Resep Obat (Header)** | `klinik.resep` | [`klinik_resep.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_resep.py) | Model Kustom Baru (`mail.thread`) |
| **Item Resep (Line)** | `klinik.resep.line` | [`klinik_resep.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_resep.py) | Model Kustom Baru |
| **Product / Obat & Layanan** | `product.template` (`product.product`) | [`product_template.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/product_template.py) | Inherit Model Standar (`product`/`stock`) |
| **Stok & Pergerakan Stok** | `stock.quant`, `stock.picking`, `stock.move` | Modul Standar `stock` | Model Standar (`stock`) |
| **Tagihan / Invoice** | `account.move`, `account.move.line` | [`account_move.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/account_move.py) | Inherit Model Standar (`account`) |
| **Ringkasan Laporan** | `klinik.laporan.ringkasan` | [`klinik_laporan.py`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/addons/sim_klinik/models/klinik_laporan.py) | Model Transient (`TransientModel`, `KF-06`) |

---

## 2. Diagram Mermaid `erDiagram` — Rancangan Awal (Pra-Implementasi)

```mermaid
erDiagram
    RES_PARTNER {
        int id PK
        string ref UK "no_rm (RM-00001)"
        string name "Nama Pasien"
        boolean is_pasien
        string jk "L / P"
        date tgl_lahir
        string phone
        string street
        text alergi
        boolean is_member
        string no_member "MBR-001"
    }

    HR_EMPLOYEE {
        int id PK
        string kode_dokter UK "DR01..DR04"
        string name "Nama Dokter / Staf"
        boolean is_dokter
        string spesialis "Dokter Umum / Gigi / KIA"
        string work_email
        int user_id FK "res.users"
    }

    KLINIK_JADWAL_DOKTER {
        int id PK
        int dokter_id FK "hr.employee"
        string hari "Senin..Sabtu"
        float jam_mulai
        float jam_selesai
        int kuota_antrean "25 atau 15"
    }

    KLINIK_KUNJUNGAN {
        int id PK
        string name UK "KJ-0001"
        date tanggal
        string jam_daftar
        int pasien_id FK "res.partner"
        int dokter_id FK "hr.employee"
        int jadwal_id FK "klinik.jadwal.dokter"
        int layanan_id FK "product.product (service)"
        int no_urut
        string nomor_antrean "DR01-001"
        string state
        int move_id FK "account.move"
    }

    KLINIK_REKAM_MEDIS {
        int id PK
        int kunjungan_id FK "klinik.kunjungan (unique)"
        int pasien_id FK "res.partner"
        int dokter_id FK "hr.employee"
        date tanggal
        text keluhan
        string kode_icd10
        text diagnosa
    }

    KLINIK_REKAM_MEDIS_BERKAS {
        int id PK
        int rekam_medis_id FK "klinik.rekam.medis"
        string nama_berkas
        binary file_data
        int file_size
        string mimetype
    }

    KLINIK_RESEP {
        int id PK
        string name UK "RSP-0001"
        int kunjungan_id FK "klinik.kunjungan"
        int rekam_medis_id FK "klinik.rekam.medis"
        int pasien_id FK "res.partner"
        int dokter_id FK "hr.employee"
        int picking_id FK "stock.picking"
        string state
    }

    KLINIK_RESEP_LINE {
        int id PK
        int resep_id FK "klinik.resep"
        int product_id FK "product.product"
        float jumlah
        float harga_satuan
        float subtotal
    }

    PRODUCT_PRODUCT {
        int id PK
        string default_code UK
        string name
        string type
        boolean is_storable
        float list_price
        float standard_price
        float stok_minimal
    }

    STOCK_QUANT {
        int id PK
        int product_id FK
        int location_id FK
        float quantity
    }

    STOCK_PICKING {
        int id PK
        string name UK
        string origin
        string state
    }

    STOCK_MOVE {
        int id PK
        int picking_id FK
        int product_id FK
        float product_uom_qty
        float quantity
        string state
    }

    ACCOUNT_MOVE {
        int id PK
        string name UK
        string move_type
        int partner_id FK
        int kunjungan_id FK
        float subtotal_layanan
        float subtotal_obat
        boolean is_member
        float diskon_member
        float amount_total
        string state
        string payment_state
    }

    ACCOUNT_MOVE_LINE {
        int id PK
        int move_id FK
        int product_id FK
        string name
        float quantity
        float price_unit
        float price_subtotal
    }

    RES_PARTNER ||--o{ KLINIK_KUNJUNGAN : "melakukan"
    RES_PARTNER ||--o{ KLINIK_REKAM_MEDIS : "memiliki_riwayat"
    RES_PARTNER ||--o{ ACCOUNT_MOVE : "ditagih_pada"
    HR_EMPLOYEE ||--o{ KLINIK_JADWAL_DOKTER : "memiliki_jadwal"
    HR_EMPLOYEE ||--o{ KLINIK_KUNJUNGAN : "menangani"
    HR_EMPLOYEE ||--o{ KLINIK_REKAM_MEDIS : "mencatat"
    KLINIK_JADWAL_DOKTER ||--o{ KLINIK_KUNJUNGAN : "mengatur_slot"
    PRODUCT_PRODUCT ||--o{ KLINIK_KUNJUNGAN : "sebagai_layanan"
    KLINIK_KUNJUNGAN ||--o| KLINIK_REKAM_MEDIS : "menghasilkan"
    KLINIK_REKAM_MEDIS ||--o{ KLINIK_REKAM_MEDIS_BERKAS : "melampirkan"
    KLINIK_KUNJUNGAN ||--o{ KLINIK_RESEP : "memiliki_resep"
    KLINIK_REKAM_MEDIS ||--o{ KLINIK_RESEP : "merujuk_resep"
    KLINIK_RESEP ||--|{ KLINIK_RESEP_LINE : "terdiri_dari"
    PRODUCT_PRODUCT ||--o{ KLINIK_RESEP_LINE : "diresepkan"
    PRODUCT_PRODUCT ||--o{ STOCK_QUANT : "tersimpan_di"
    KLINIK_RESEP ||--o| STOCK_PICKING : "memicu_pengeluaran"
    STOCK_PICKING ||--|{ STOCK_MOVE : "memuat_mutasi"
    PRODUCT_PRODUCT ||--o{ STOCK_MOVE : "bergerak_pada"
    KLINIK_KUNJUNGAN ||--o| ACCOUNT_MOVE : "ditagihkan_ke"
    ACCOUNT_MOVE ||--|{ ACCOUNT_MOVE_LINE : "memuat_baris"
    PRODUCT_PRODUCT ||--o{ ACCOUNT_MOVE_LINE : "tercantum_di"
```

---

## 3. Diagram Mermaid `erDiagram` — Implementasi Aktual di Kode (`addons/sim_klinik/models/`)

Diagram berikut dibuat ulang langsung dari definisi kelas dan field pada file kode sumber di `addons/sim_klinik/models/`:

```mermaid
erDiagram
    RES_PARTNER {
        int id PK
        string ref UK "No. RM unik (RM-00001)"
        string name
        boolean is_pasien
        string jenis_kelamin "Selection: L / P"
        date tgl_lahir
        string phone
        string street
        text alergi
        boolean is_member
        string no_member "MBR-001"
        int kunjungan_count "Computed"
    }

    HR_EMPLOYEE {
        int id PK
        string kode_dokter UK "DR01..DR04"
        string name
        boolean is_dokter
        string spesialis
        string work_email
        int user_id FK "res.users"
    }

    KLINIK_JADWAL_DOKTER {
        int id PK
        string name "Computed"
        int dokter_id FK "hr.employee"
        string kode_dokter "Related stored"
        string hari "Senin..Minggu"
        float jam_mulai
        float jam_selesai
        int kuota_antrean
        boolean active
    }

    KLINIK_ANTREAN_COUNTER {
        int id PK
        int dokter_id FK "hr.employee (UK bersama tanggal)"
        date tanggal "UK bersama dokter_id"
        int last_number "Di-update atomik via ON CONFLICT DO UPDATE"
    }

    KLINIK_KUNJUNGAN {
        int id PK
        string name "KJ-0001"
        int pasien_id FK "res.partner"
        string no_rm "Related stored"
        boolean is_member "Related stored"
        int dokter_id FK "hr.employee"
        string kode_dokter "Related stored"
        int layanan_id FK "product.product (type=service)"
        float harga_layanan "Related"
        date tanggal "UK bersama dokter_id & nomor_antrean"
        string jam_daftar
        int jadwal_id FK "klinik.jadwal.dokter (Computed stored)"
        int no_urut
        string nomor_antrean "DR01-001 (UK per dokter_id, tanggal)"
        string state "draft / menunggu / diperiksa / selesai / dibatalkan"
        int rekam_medis_id FK "klinik.rekam.medis (Computed stored)"
        int move_id FK "account.move (Computed stored)"
        int move_count "Computed stored"
        text catatan
    }

    KLINIK_REKAM_MEDIS {
        int id PK
        string name "RM/KJ-0001 (Computed stored)"
        int kunjungan_id FK "klinik.kunjungan (UNIQUE)"
        int pasien_id FK "res.partner (Related stored)"
        string no_rm "Related stored"
        int dokter_id FK "hr.employee (Related stored)"
        date tanggal "Related stored"
        string status_kunjungan "Related stored"
        text keluhan
        string tekanan_darah "Opsional"
        float berat_badan "Opsional (kg)"
        float suhu_tubuh "Opsional (C)"
        string kode_icd10
        text diagnosa
        text tindakan
        text catatan_dokter
        boolean is_locked "Computed (readonly jika selesai kecuali Admin)"
    }

    KLINIK_REKAM_MEDIS_BERKAS {
        int id PK
        int rekam_medis_id FK "klinik.rekam.medis"
        int kunjungan_id FK "klinik.kunjungan (Related stored)"
        string name "Nama Berkas"
        string file_name "Nama File Asli"
        binary file_data "Binary(attachment=True)"
        int ukuran_bytes "Divalidasi <= sim_klinik.max_upload_mb (5 MB)"
        float ukuran_mb
    }

    KLINIK_RESEP {
        int id PK
        string name "RSP-0001"
        int kunjungan_id FK "klinik.kunjungan"
        int rekam_medis_id FK "klinik.rekam.medis (Related stored)"
        int pasien_id FK "res.partner (Related stored)"
        string no_rm "Related stored"
        int dokter_id FK "hr.employee"
        date tanggal "Related stored"
        string state "draft / diajukan / diserahkan / dibatalkan"
        int picking_id FK "stock.picking"
        float total_obat "Computed stored"
        text catatan
    }

    KLINIK_RESEP_LINE {
        int id PK
        int resep_id FK "klinik.resep"
        int product_id FK "product.product (is_storable=True)"
        string kode_obat "Related"
        float jumlah "Wajib > 0"
        string satuan "Computed stored"
        string aturan_pakai
        float harga_satuan "Related"
        float subtotal "Computed stored"
        float stok_tersedia "Related qty_available"
    }

    PRODUCT_TEMPLATE {
        int id PK
        string default_code
        string name
        string type "service / consu"
        boolean is_storable
        boolean is_obat
        string satuan_klinik "tablet / kapsul / sachet / botol"
        float list_price
        float standard_price
        float stok_minimal
        boolean is_stok_minimum "Computed"
        string status_stok_label "Computed (Aman / Stok Menipis!)"
    }

    STOCK_PICKING {
        int id PK
        string name
        int partner_id FK "res.partner"
        string origin
        int location_id FK "WH/Stock"
        int location_dest_id FK "Customers"
        string state "draft / assigned / done"
    }

    STOCK_MOVE {
        int id PK
        int picking_id FK "stock.picking"
        int product_id FK "product.product"
        float product_uom_qty
        float quantity
        boolean picked
        string state
    }

    STOCK_QUANT {
        int id PK
        int product_id FK "product.product"
        int location_id FK "WH/Stock"
        float quantity
        float reserved_quantity
    }

    ACCOUNT_MOVE {
        int id PK
        string name
        string move_type "out_invoice"
        int partner_id FK "res.partner"
        int kunjungan_id FK "klinik.kunjungan (1 aktif per kunjungan)"
        string no_rm "Related stored"
        int dokter_klinik_id FK "hr.employee (Related stored)"
        boolean is_member_klinik "Related stored"
        float subtotal_layanan
        float subtotal_obat
        float diskon_member "round(subtotal * 0.10)"
        int jumlah_item_resep
        float amount_total
        string state "draft / posted / cancel"
        string payment_state "not_paid / in_payment / paid"
    }

    ACCOUNT_MOVE_LINE {
        int id PK
        int move_id FK "account.move"
        int product_id FK "product.product (NULL untuk baris Diskon Member 10%)"
        string name
        float quantity
        float price_unit "Negatif untuk baris Diskon Member 10%"
        float price_subtotal
    }

    RES_PARTNER ||--o{ KLINIK_KUNJUNGAN : "pasien_id"
    RES_PARTNER ||--o{ ACCOUNT_MOVE : "partner_id"
    HR_EMPLOYEE ||--o{ KLINIK_JADWAL_DOKTER : "dokter_id"
    HR_EMPLOYEE ||--o{ KLINIK_ANTREAN_COUNTER : "dokter_id"
    HR_EMPLOYEE ||--o{ KLINIK_KUNJUNGAN : "dokter_id"
    HR_EMPLOYEE ||--o{ KLINIK_RESEP : "dokter_id"
    KLINIK_JADWAL_DOKTER ||--o{ KLINIK_KUNJUNGAN : "jadwal_id"
    PRODUCT_TEMPLATE ||--o{ KLINIK_KUNJUNGAN : "layanan_id"
    KLINIK_KUNJUNGAN ||--o| KLINIK_REKAM_MEDIS : "kunjungan_id (UNIQUE)"
    KLINIK_REKAM_MEDIS ||--o{ KLINIK_REKAM_MEDIS_BERKAS : "rekam_medis_id"
    KLINIK_KUNJUNGAN ||--o{ KLINIK_RESEP : "kunjungan_id"
    KLINIK_RESEP ||--|{ KLINIK_RESEP_LINE : "resep_id"
    PRODUCT_TEMPLATE ||--o{ KLINIK_RESEP_LINE : "product_id"
    PRODUCT_TEMPLATE ||--o{ STOCK_QUANT : "product_id"
    KLINIK_RESEP ||--o| STOCK_PICKING : "picking_id"
    STOCK_PICKING ||--|{ STOCK_MOVE : "picking_id"
    PRODUCT_TEMPLATE ||--o{ STOCK_MOVE : "product_id"
    KLINIK_KUNJUNGAN ||--o| ACCOUNT_MOVE : "kunjungan_id (1 tagihan aktif)"
    ACCOUNT_MOVE ||--|{ ACCOUNT_MOVE_LINE : "move_id"
    PRODUCT_TEMPLATE ||--o{ ACCOUNT_MOVE_LINE : "product_id"
```

Hasil render PNG ERD Aktual: [`docs/perancangan/erd_aktual.png`](file:///d:/AKULIAHHH/SEMESTER%205/PROJECT%20MANAGEMENT/sim_klinik/docs/perancangan/erd_aktual.png)

---

## 4. Tabel Perbedaan Rancangan Awal vs Implementasi Aktual di Kode

| No. | Model / Entitas | Pada Rancangan Awal | Pada Implementasi Aktual (`addons/sim_klinik/models/`) | Alasan Teknis Perubahan |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Tabel Counter Antrean (`klinik.antrean.counter`)** | Belum digambarkan sebagai tabel tersendiri pada ERD awal (hanya disebutkan di aturan validasi `VAL-02`). | Ditambahkan model persisten `klinik.antrean.counter` dengan constraint `UNIQUE(dokter_id, tanggal)` dan kolom `last_number`. | Menjamin pembangkitan nomor antrean (`DRxx-001`) bebas *race condition* pada pendaftaran konkuren 2+ thread (`TC-02` / `BUG025`) melalui query atomik PostgreSQL `INSERT ... ON CONFLICT (dokter_id, tanggal) DO UPDATE ... RETURNING last_number`. |
| 2 | **Pasien (`res.partner`)** | Field jenis kelamin bernama `jk`. | Field diberi nama `jenis_kelamin` (`Selection([('L', 'Laki-laki'), ('P', 'Perempuan')])`) dan ditambah field terhitung `kunjungan_count`. | Penamaan `jenis_kelamin` lebih deskriptif di kode dan tampilan form Odoo; `kunjungan_count` memudahkan tampilan jumlah riwayat kunjungan di daftar pasien. |
| 3 | **Status Kunjungan (`klinik.kunjungan.state`)** | `draft / antre / diperiksa / farmasi / tagihan / selesai`. | `draft / menunggu / diperiksa / selesai / dibatalkan`. | Disesuaikan dengan spesifikasi siklus hidup kunjungan (`draft, menunggu, diperiksa, selesai, dibatalkan`) sementara status resep dikelola di `klinik.resep.state` dan status tagihan di `account.move.state`/`payment_state`. |
| 4 | **Tanda Vital & Tindakan pada Rekam Medis (`klinik.rekam.medis`)** | Hanya memuat `keluhan`, `kode_icd10`, `diagnosa`. | Ditambahkan field `tekanan_darah`, `berat_badan`, `suhu_tubuh` (opsional), `tindakan`, `catatan_dokter`, serta `is_locked` (computed). | Memenuhi kebutuhan pencatatan pemeriksaan fisik dokter serta penguncian otomatis (`readonly`) rekam medis setelah kunjungan berstatus `selesai` bagi pengguna selain Administrator. |
| 5 | **Berkas Rekam Medis (`klinik.rekam.medis.berkas`)** | Field `nama_berkas`, `file_data`, `file_size`, `mimetype`. | Field `name`, `file_name`, `file_data` (`attachment=True`), `ukuran_bytes`, dan `ukuran_mb` (divalidasi terhadap `ir.config_parameter` `sim_klinik.max_upload_mb`). | Mengikuti konvensi widget binary Odoo (`filename="file_name"`) serta menampilkan ukuran berkas dalam satuan MB (`ukuran_mb`) secara langsung di tabel lampiran (`TC-04`, `TC-05`). |
| 6 | **Status & Baris Resep (`klinik.resep`, `klinik.resep.line`)** | Status `draft / diproses / selesai`; baris resep hanya `product_id`, `jumlah`, `harga_satuan`, `subtotal`. | Status `draft / diajukan / diserahkan / dibatalkan`; baris resep dilengkapi `satuan`, `aturan_pakai`, dan `stok_tersedia`. | Menyesuaikan dengan alur pengajuan resep dari Dokter ke Farmasi serta menampilkan sisa stok obat langsung di baris resep sebelum tombol **"Serahkan Obat"** ditekan. |
| 7 | **Model Ringkasan Laporan (`klinik.laporan.ringkasan`)** | Belum ada di ERD awal. | Ditambahkan `TransientModel` `klinik.laporan.ringkasan` untuk agregasi laporan kunjungan, stok, dan transaksi (`KF-06` / `TC-12`). | Menyediakan dasbor ringkasan laporan terpadu per rentang tanggal di menu **Klinik $\rightarrow$ Laporan** sekaligus metode verifikasi otomatis `TC-12`. |
