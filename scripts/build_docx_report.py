#!/usr/bin/env python3
"""scripts/build_docx_report.py - Generator Dokumen Microsoft Word (.docx) Laporan SIM-Klinik.

Menghasilkan `evidence/Laporan_Hasil_Uji_SIM_Klinik.docx` (dan salinan di root repo) yang berisi:
1. Ringkasan Fit-Gap Analysis (tabel jumlah kebutuhan per kategori & rincian 10 kebutuhan)
2. Matriks Keterlacakan (Kebutuhan -> Modul/Model -> TC-01..TC-17)
3. Hasil Pengujian TC-01 s.d. TC-17 lengkap
4. Daftar Periksa Keamanan Permenkes 24/2022 (4 aspek)
5. Diagram Perancangan Final (BPMN To-Be, DFD Level 0, DFD Level 1, ERD Aktual) ter-embed
6. Screenshot Antarmuka Odoo 19 SIM-Klinik (Form Kunjungan, Tagihan Member & Non-Member,
   Resep Multi-Item, Rekam Medis, Stok Obat, Dashboard 4 KPI, Laporan Pivot & Graph)
7. Pembahasan 4 Bug yang Ditemukan Saat Pengujian Beserta Perbaikannya
"""

import csv
import shutil
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT_DIR = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT_DIR / 'evidence'
SCREENSHOT_DIR = EVIDENCE_DIR / 'screenshots'
OUT_DOCX_EVIDENCE = EVIDENCE_DIR / 'Laporan_Hasil_Uji_SIM_Klinik.docx'
OUT_DOCX_ROOT = ROOT_DIR / 'Laporan_Hasil_Uji_SIM_Klinik.docx'


def set_cell_bg(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def format_table_header(row, bg_hex='1E3A8A'):
    for cell in row.cells:
        set_cell_bg(cell, bg_hex)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
                run.font.size = Pt(9.5)
                run.font.name = 'Times New Roman'


def style_table_body(table):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_idx, row in enumerate(table.rows):
        if r_idx == 0:
            continue
        bg = 'F8FAFC' if r_idx % 2 == 1 else 'FFFFFF'
        for cell in row.cells:
            set_cell_bg(cell, bg)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)
                    run.font.name = 'Times New Roman'


def add_heading_styled(doc: Document, text: str, level: int):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.name = 'Times New Roman'
        run.font.color.rgb = RGBColor(15, 23, 42)
    return h


def add_para(doc: Document, text: str, bold: bool = False, italic: bool = False, align=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(11)
    run.font.bold = bold
    run.font.italic = italic
    return p


def add_image_with_caption(doc: Document, img_path: Path, caption: str, width_inches: float = 6.2):
    if not img_path.exists():
        add_para(doc, f'[Gambar tidak ditemukan: {img_path.name}]', italic=True)
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_img = p_img.add_run()
    run_img.add_picture(str(img_path), width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_cap = p_cap.add_run(caption)
    run_cap.font.name = 'Times New Roman'
    run_cap.font.size = Pt(9.5)
    run_cap.font.italic = True
    run_cap.font.color.rgb = RGBColor(71, 85, 105)


def build_docx():
    doc = Document()

    # Set margin halaman (A4 / Letter rapi 2 cm)
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    # Judul Utama Dokumen
    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = title_p.add_run(
        'LAPORAN HASIL PENGUJIAN, ANALISIS FIT-GAP, MATRIKS KETERLACAKAN,\n'
        'DIAGRAM PERANCANGAN, DAN PEMBAHASAN BUG SIM-KLINIK'
    )
    r_title.font.name = 'Times New Roman'
    r_title.font.size = Pt(15)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(30, 58, 138)

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = sub_p.add_run(
        'Prototipe Klinik Sehat Sentosa — Odoo 19.0 Community Edition (Docker)\n'
        'Paper: "Perancangan Sistem Informasi Manajemen Klinik Kesehatan Berbasis Odoo ERP"'
    )
    r_sub.font.name = 'Times New Roman'
    r_sub.font.size = Pt(11)
    r_sub.font.italic = True

    doc.add_paragraph()

    # =========================================================================
    # BAB 1: RINGKASAN FIT-GAP ANALYSIS
    # =========================================================================
    add_heading_styled(doc, '1. Ringkasan Analisis Fit-Gap (Fit-Gap Analysis)', level=1)
    add_para(
        doc,
        'Pemetaan 10 kebutuhan sistem (KF-01 s.d. KF-06 dan KNF-01 s.d. KNF-04) terhadap fitur '
        'Odoo 19.0 Community Edition dilakukan berdasarkan implementasi aktual yang berjalan di '
        'repositori (addons/sim_klinik). Seluruh kebutuhan berhasil dipenuhi tanpa menggunakan '
        'modul Odoo Enterprise (0% ketergantungan Enterprise).'
    )

    add_heading_styled(doc, '1.1 Rekapitulasi Jumlah Kebutuhan per Kategori Fit-Gap', level=2)
    fg_summary = [
        ('Kategori Fit-Gap', 'Jumlah Kebutuhan', 'Persentase', 'ID Kebutuhan', 'Keterangan Implementasi'),
        ('1. Standar (Out-of-the-Box)', '1', '10%', 'KNF-04', 'Menggunakan pg_dump -Fc, pg_restore, dan arsip filestore standar Odoo tanpa mengubah kode core.'),
        ('2. Konfigurasi (Configuration)', '2', '20%', 'KNF-01, KNF-02', 'Menggunakan konfigurasi keamanan Odoo 19 (res.groups.privilege, res.groups, ir.model.access.csv, ir.rule, mail.thread) dan parameter modul OCA auth_session_timeout (1800 detik).'),
        ('3. Kustom Ringan (Light Customization)', '7', '70%', 'KF-01, KF-02, KF-03, KF-04, KF-05, KF-06, KNF-03', 'Memperluas modul standar Odoo Community (Contacts, Employees, Inventory, Invoicing) di dalam satu modul kustom addons/sim_klinik.'),
        ('4. Bergantung Edisi Enterprise', '0', '0%', '-', 'Tidak ada fitur yang membutuhkan lisensi Enterprise; view <pivot> dan <graph> berjalan murni di Community Edition.'),
        ('TOTAL', '10', '100%', 'KF-01..KF-06, KNF-01..KNF-04', 'Seluruh kebutuhan fungsional dan non-fungsional terpenuhi 100%.'),
    ]
    t_fg_sum = doc.add_table(rows=len(fg_summary), cols=5)
    t_fg_sum.style = 'Table Grid'
    for r_i, row_data in enumerate(fg_summary):
        for c_i, val in enumerate(row_data):
            t_fg_sum.cell(r_i, c_i).text = val
    format_table_header(t_fg_sum.rows[0])
    style_table_body(t_fg_sum)

    doc.add_paragraph()
    add_heading_styled(doc, '1.2 Rincian Fit-Gap per Kebutuhan dan File Kode Kustom', level=2)
    with (EVIDENCE_DIR / 'ringkasan_fit_gap.csv').open('r', encoding='utf-8') as f:
        fg_rows = list(csv.DictReader(f))

    t_fg = doc.add_table(rows=len(fg_rows) + 1, cols=5)
    t_fg.style = 'Table Grid'
    headers_fg = ['ID', 'Deskripsi Kebutuhan', 'Fitur Odoo 19 yang Dipakai', 'Kategori', 'File Kode Kustom']
    for c_i, h_text in enumerate(headers_fg):
        t_fg.cell(0, c_i).text = h_text
    for r_i, r in enumerate(fg_rows, start=1):
        t_fg.cell(r_i, 0).text = r['id_kebutuhan']
        t_fg.cell(r_i, 1).text = r['deskripsi_kebutuhan']
        t_fg.cell(r_i, 2).text = r['fitur_odoo_yang_dipakai']
        t_fg.cell(r_i, 3).text = r['kategori'].upper()
        t_fg.cell(r_i, 4).text = r['file_kode_kustom']
    format_table_header(t_fg.rows[0])
    style_table_body(t_fg)

    doc.add_page_break()

    # =========================================================================
    # BAB 2: MATRIKS KETERLACAKAN & HASIL UJI TC-01 S.D. TC-17
    # =========================================================================
    add_heading_styled(doc, '2. Matriks Keterlacakan (Kebutuhan -> Modul -> TC) & Hasil Uji TC-01..TC-17', level=1)
    add_para(
        doc,
        'Tabel berikut menyajikan hasil pemeriksaan seluruh 17 skenario pengujian (TC-01 s.d. TC-17) '
        'beserta keterlacakannya terhadap ID Kebutuhan, Modul/Model Odoo, Hasil Diharapkan, Hasil Aktual, '
        'dan Status Kelulusan.'
    )

    tc_table_data = [
        ('TC', 'Kebutuhan', 'Modul & Model Odoo', 'Yang Diuji', 'Hasil Diharapkan', 'Hasil Aktual Pengujian', 'Status'),
        ('TC-01', 'KF-01', 'contacts, hr -> res.partner, hr.employee, klinik.jadwal.dokter, klinik.kunjungan', 'Daftar pasien baru lalu buat kunjungan (DR01, LY01)', 'No. RM unik, nomor antrean terbuat (DR01-001)', 'Pasien tersimpan dengan No. RM unik dari ir.sequence (RM-00001); kunjungan mendapat nomor antrean DR01-001.', 'LULUS'),
        ('TC-02', 'KF-01', 'sim_klinik -> klinik.antrean.counter, klinik.kunjungan', 'Dua petugas buat kunjungan bersamaan (BUG025: 2 thread paralel, 40 kunjungan DR01)', 'Tidak ada nomor antrean ganda (40 unik, 0 duplikat)', '40 request POST /json/2/klinik.kunjungan/create paralel menghasilkan DR01-001 s.d. DR01-040 berurutan, 0 duplikat (tc02_hasil.txt).', 'LULUS'),
        ('TC-03', 'KF-02', 'contacts, sim_klinik -> res.partner, klinik.kunjungan', 'Riwayat kunjungan pasien yang punya kunjungan di 3+ tanggal (RM-00037 / BUG019)', 'Urut dari terbaru ke terlama (tanggal desc, jam_daftar desc)', 'Tab Riwayat Kunjungan pada pasien RM-00037 (Nur Permata) tampil terurut menurun: 17 Nov (KJ-0034) -> 16 Nov (KJ-0032) -> 5 Nov (KJ-0011).', 'LULUS'),
        ('TC-04', 'KF-03', 'sim_klinik -> klinik.rekam.medis, klinik.rekam.medis.berkas', 'Unggah berkas rekam medis berukuran 4,9 MB (PDF)', 'Tersimpan dan bisa dibuka', 'Berkas PDF 4,9 MB (4.900.000 byte <= batas 5 MB) berhasil disimpan pada klinik.rekam.medis.berkas dan dapat dibaca kembali.', 'LULUS'),
        ('TC-05', 'KF-03', 'sim_klinik -> klinik.rekam.medis.berkas (sim_klinik.max_upload_mb)', 'Unggah berkas 5,1 MB (BUG018)', 'Ditolak dengan pesan jelas, tanpa error 500, data kunjungan utuh', 'Ditolak ValidationError: "Ukuran berkas (5.10 MB) melebihi batas maksimal unggahan rekam medis (5.00 MB)..." tanpa error 500.', 'LULUS'),
        ('TC-06', 'KF-04', 'stock, sim_klinik -> klinik.resep, stock.picking, stock.move', 'Resep 1 item (OB01 x 10)', 'Stok OB01 dari 500 menjadi 490', 'stock.picking keluar (WH/OUT) tervalidasi otomatis; stok OB01 di WH/Stock berkurang dari 500 menjadi 490.', 'LULUS'),
        ('TC-07', 'KF-04', 'stock, sim_klinik -> klinik.resep, klinik.resep.line, stock.picking', 'Resep 3 item (BUG031: OB01 x10, OB02 x15, OB08 x10)', 'OB01=490, OB02=285, OB08=290', 'Satu stock.picking memuat 3 stock.move; stok ketiga item berkurang serentak menjadi OB01=490, OB02=285, OB08=290.', 'LULUS'),
        ('TC-08', 'KF-04', 'stock, sim_klinik -> klinik.resep, stock.quant', 'Resep OB11 x 15, stok 12', 'Ditolak, stok tetap 12', 'Ditolak UserError yang menyebut obat [OB11] Salbutamol 2 mg (dibutuhkan 15, tersedia 12); stok OB11 tetap 12.', 'LULUS'),
        ('TC-09', 'KF-05', 'account, sim_klinik -> account.move, klinik.kunjungan', 'Tagihan pasien non-member (RM-00001: LY01 + resep 3 item TC-07)', 'Subtotal Rp119.500, diskon Rp0, total Rp119.500', 'Faktur out_invoice terbentuk tanpa baris diskon: layanan Rp60.000 + obat Rp59.500 = Rp119.500, diskon Rp0.', 'LULUS'),
        ('TC-10', 'KF-05', 'account, sim_klinik -> account.move, account.move.line', 'Tagihan pasien member (BUG037: RM-00003 / MBR-001)', 'Diskon Rp11.950, total Rp107.550', 'Faktur memuat 1 baris negatif "Diskon Member 10%" = -Rp11.950; total tagihan = Rp107.550.', 'LULUS'),
        ('TC-11', 'KNF-03', 'contacts, stock, account, sim_klinik', 'Alur penuh 5 kunjungan (pendaftaran -> kunjungan -> rekam medis -> resep -> stok -> tagihan -> pembayaran)', 'Data kunjungan, stok, dan tagihan konsisten', '5 kunjungan (KJ-0001, KJ-0005, KJ-0008, KJ-0017, KJ-0025) konsisten sampai pelunasan account.payment.register (paid).', 'LULUS'),
        ('TC-12', 'KF-06', 'sim_klinik -> klinik.laporan.ringkasan, klinik.kunjungan, product.product, account.move', 'Laporan vs hitung ulang dataset (38 kunjungan seed)', 'Selisih 0 (38 kunjungan, diskon Rp39.580, pendapatan Rp2.933.520, 20 stok akhir cocok)', 'Selisih = 0 di seluruh 64 baris rekon_laporan.csv dan 251 baris rekon_dataset.csv.', 'LULUS'),
        ('TC-13', 'KNF-01', 'base, sim_klinik -> ir.model.access.csv, JSON-2 API', 'Petugas pendaftaran buka rekam medis dan tagihan lewat URL/ORM dan API', 'Akses ditolak di level data (AccessError / HTTP 403)', 'ORM with_user(pendaftaran1) melempar AccessError; HTTP POST /json/2/klinik.rekam.medis/search_read ditolak HTTP 403 Forbidden.', 'LULUS'),
        ('TC-14', 'KNF-01', 'base, stock, sim_klinik -> ir.model.access.csv, ir.rule', 'Farmasi ubah diagnosa, kasir ubah stok, dokter akses rekam medis dokter lain', 'Semuanya ditolak (AccessError)', 'Farmasi ditolak baca/ubah rekam medis; Kasir ditolak ubah stock.quant; Dokter 2 ditolak Record Rule saat baca rekam medis Dokter 1.', 'LULUS'),
        ('TC-15', 'KNF-02', 'auth_session_timeout (OCA 19.0), sim_klinik -> ir.http', 'Idle 30 menit (BUG012: nilai produksi 1800 detik, diuji HTTP session)', 'Sesi berakhir otomatis, diminta login ulang', 'Setelah melewati batas idle, request ditolak otomatis dengan SessionExpiredException dan sesi logout (tc15_hasil.txt).', 'LULUS'),
        ('TC-16', 'KNF-04', 'PostgreSQL pg_dump/pg_restore + Filestore Odoo', 'Backup database sim_klinik, pulihkan ke sim_klinik_restore', 'Jumlah kunjungan, resep, dan tagihan sama seperti sebelum backup', 'sim_klinik vs sim_klinik_restore: 38 kunjungan, 38 rekam medis, 17 resep, 33 item resep, 38 tagihan (Rp2.933.520) selisih = 0.', 'LULUS'),
        ('TC-17', 'KNF-03', 'sim_klinik -> klinik.kunjungan, klinik.rekam.medis, klinik.resep.line', 'Simpan kunjungan tanpa dokter, resep tanpa jumlah, dan jumlah negatif (-5)', 'Validasi dengan pesan berbahasa Indonesia yang jelas', 'Semua input tidak valid ditolak ValidationError berbahasa Indonesia; rekam medis terkunci setelah kunjungan selesai.', 'LULUS'),
    ]

    t_tc = doc.add_table(rows=len(tc_table_data), cols=7)
    t_tc.style = 'Table Grid'
    for r_i, row_data in enumerate(tc_table_data):
        for c_i, val in enumerate(row_data):
            t_tc.cell(r_i, c_i).text = val
    format_table_header(t_tc.rows[0])
    style_table_body(t_tc)

    doc.add_paragraph()
    add_heading_styled(doc, '2.1 Daftar Periksa Keamanan & Kepatuhan Permenkes 24/2022', level=2)
    with (EVIDENCE_DIR / 'daftar_periksa_keamanan.csv').open('r', encoding='utf-8') as f:
        sec_rows = list(csv.DictReader(f))

    t_sec = doc.add_table(rows=len(sec_rows) + 1, cols=5)
    t_sec.style = 'Table Grid'
    for c_i, h_text in enumerate(['Aspek', 'Butir Pemeriksaan', 'Status', 'TC Pendukung', 'Catatan Verifikasi']):
        t_sec.cell(0, c_i).text = h_text
    for r_i, r in enumerate(sec_rows, start=1):
        t_sec.cell(r_i, 0).text = r['aspek']
        t_sec.cell(r_i, 1).text = r['butir']
        t_sec.cell(r_i, 2).text = r['status'].upper()
        t_sec.cell(r_i, 3).text = r['tc_pendukung']
        t_sec.cell(r_i, 4).text = r['catatan']
    format_table_header(t_sec.rows[0])
    style_table_body(t_sec)

    doc.add_page_break()

    # =========================================================================
    # BAB 3: DIAGRAM PERANCANGAN FINAL (BPMN, DFD, ERD)
    # =========================================================================
    add_heading_styled(doc, '3. Diagram Perancangan Final (BPMN, DFD Level 0, DFD Level 1, & ERD)', level=1)

    add_heading_styled(doc, '3.1 Diagram BPMN To-Be (4 Swimlane: Pendaftaran, Dokter, Farmasi, Kasir)', level=2)
    add_image_with_caption(
        doc,
        SCREENSHOT_DIR / 'bpmn_tobe.png',
        'Gambar 3.1 Diagram Alur Proses Bisnis (BPMN To-Be) SIM-Klinik Sehat Sentosa',
        width_inches=3.2,
    )

    doc.add_page_break()
    add_heading_styled(doc, '3.2 Diagram Konteks (DFD Level 0)', level=2)
    add_image_with_caption(
        doc,
        SCREENSHOT_DIR / 'dfd_level0.png',
        'Gambar 3.2 Diagram Konteks (DFD Level 0) SIM-Klinik',
        width_inches=6.2,
    )

    add_heading_styled(doc, '3.3 Diagram Arus Data (DFD Level 1)', level=2)
    add_image_with_caption(
        doc,
        SCREENSHOT_DIR / 'dfd_level1.png',
        'Gambar 3.3 Diagram Arus Data (DFD Level 1: Proses 1.0 s.d. 5.0 dan Data Store D1..D5)',
        width_inches=6.2,
    )

    doc.add_page_break()
    add_heading_styled(doc, '3.4 Entity Relationship Diagram (ERD Aktual Skema Tabel Odoo 19)', level=2)
    add_image_with_caption(
        doc,
        SCREENSHOT_DIR / 'erd_aktual.png',
        'Gambar 3.4 Entity Relationship Diagram (ERD Aktual) Modul sim_klinik pada Odoo 19.0',
        width_inches=5.2,
    )

    doc.add_page_break()

    # =========================================================================
    # BAB 4: SCREENSHOT TAMPILAN UI ODOO 19 & BUKTI PENGUJIAN TC-01..TC-17
    # =========================================================================
    add_heading_styled(doc, '4. Tangkapan Layar (Screenshot) Antarmuka Odoo 19 & Bukti Uji TC-01..TC-17', level=1)

    screenshots_list = [
        (
            '4.1 Form Kunjungan Pasien & Nomor Antrean Unik (TC-01, TC-11)',
            'ui_02_form_kunjungan_kj0025_tc01_tc11.png',
            'Gambar 4.1 Form Kunjungan KJ-0025 menampilkan Nomor Antrean DR02-001, Data Pasien Member RM-00003, Smart Button Tagihan, dan Chatter Jejak Audit',
        ),
        (
            '4.2 Daftar Kunjungan Pasien Terurut dari Tanggal & Jam Terbaru (TC-01, TC-03)',
            'ui_01_daftar_kunjungan_tc01_tc03.png',
            'Gambar 4.2 Daftar 38 Kunjungan Pasien terurut menurun (tanggal desc, jam_daftar desc) dari KJ-0038 ke KJ-0001',
        ),
        (
            '4.3 Tab Riwayat Kunjungan pada Form Pasien RM-00037 (TC-03 / BUG019)',
            'ui_03_riwayat_pasien_rm00037_tc03.png',
            'Gambar 4.3 Tab Riwayat Kunjungan pada Form Pasien RM-00037 (Nur Permata) terurut dari kunjungan terbaru (17 Nov, 16 Nov, 5 Nov)',
        ),
        (
            '4.4 Bukti Pengujian Konkurensi 40 Pendaftaran Paralel Tanpa Duplikat (TC-02 / BUG025)',
            'ev_tc02_concurrency_40_antrean.png',
            'Gambar 4.4 Hasil Eksekusi scripts/test_concurrency.py: 40 kunjungan paralel DR01 menghasilkan DR01-001..DR01-040 (0 duplikat)',
        ),
        (
            '4.5 Form Rekam Medis, Kode ICD-10, Lampiran Maks. 5 MB, & Penguncian Status (TC-04, TC-05, TC-17)',
            'ui_04_rekam_medis_kj0025_tc04_tc17.png',
            'Gambar 4.5 Form Rekam Medis RM/KJ-0025 dengan Diagnosa ICD-10, Tab Berkas Lampiran (Maks. 5 MB), dan Jejak Audit Chatter',
        ),
        (
            '4.6 Form Resep Farmasi Multi-Item & Pengeluaran Stok WH/OUT (TC-06, TC-07 / BUG031)',
            'ui_05_resep_multi_item_kj0025_tc06_tc07.png',
            'Gambar 4.6 Form Resep Farmasi RSP-0233 (3 item obat pada KJ-0025) berstatus Diserahkan dengan dokumen picking WH/OUT/00238',
        ),
        (
            '4.7 Laporan Stok Obat 20 Item & Indikator Peringatan Stok Minimum (TC-08, TC-12)',
            'ui_06_stok_obat_20_item_tc08_tc12.png',
            'Gambar 4.7 Daftar & Laporan Stok Obat (OB01 s.d. OB20) dengan Stok Tersedia yang cocok 100% dengan stok_akhir_ekspektasi.csv',
        ),
        (
            '4.8 Form Tagihan Pasien Member dengan Baris Negatif Diskon Member 10% (TC-10 / BUG037)',
            'ui_07b_tagihan_member_diskon_kj0025_tc10.png',
            'Gambar 4.8 Faktur Pelanggan Member INV/2026/00025 (KJ-0025, RM-00003) dengan baris negatif Diskon Member 10% (-Rp9.300) dan Total Rp83.700',
        ),
        (
            '4.9 Form Tagihan Pasien Non-Member Tanpa Baris Diskon (TC-09)',
            'ui_07c_tagihan_non_member_kj0008_tc09.png',
            'Gambar 4.9 Faktur Pelanggan Non-Member INV/2026/00008 (KJ-0008, RM-00013) sebesar Rp129.000 tanpa baris diskon',
        ),
        (
            '4.10 Daftar 38 Tagihan & Pembayaran Klinik (TC-09, TC-10, TC-11)',
            'ui_07a_daftar_tagihan_klinik_tc09_tc10_tc11.png',
            'Gambar 4.10 Daftar Tagihan & Pembayaran Klinik menampilkan Subtotal Layanan, Subtotal Obat, Diskon Member, dan Total Tagihan',
        ),
        (
            '4.11 Halaman Dashboard Klinik (4 Kartu KPI) & Ringkasan Laporan (TC-12)',
            'ui_08a_dashboard_klinik_4kpi_tc12.png',
            'Gambar 4.11 Dashboard Klinik Sehat Sentosa dengan 4 Kartu KPI dan Rekapitulasi 38 Kunjungan = Rp2.933.520 (Diskon Rp39.580)',
        ),
        (
            '4.12 Laporan Transaksi & Pendapatan dalam Tampilan Pivot (TC-12)',
            'ui_08b_laporan_transaksi_pivot_tc12.png',
            'Gambar 4.12 Tabel Pivot Laporan Transaksi & Pendapatan Klinik per Hari dan per Dokter',
        ),
        (
            '4.13 Laporan Transaksi & Pendapatan dalam Tampilan Grafik Batang (TC-12)',
            'ui_08c_laporan_transaksi_graph_tc12.png',
            'Gambar 4.13 Grafik Batang (Graph View) Laporan Transaksi & Pendapatan Klinik per Hari dan per Dokter',
        ),
        (
            '4.14 Bukti Log Eksekusi 19 Tes Otomatis Odoo & Penolakan Akses Data ACL / HTTP 403 (TC-13, TC-14, TC-17)',
            'ev_all_odoo_automated_tests.png',
            'Gambar 4.14 Log Eksekusi 19 Tes Otomatis Odoo pada sim_klinik_test (0 failed, 0 errors) termasuk penolakan ACL, Record Rule, dan HTTP 403',
        ),
        (
            '4.15 Bukti Pengujian Pengakhiran Sesi Otomatis Idle 30 Menit (TC-15 / BUG012)',
            'ev_tc15_idle_session_timeout.png',
            'Gambar 4.15 Hasil Eksekusi Pengujian Idle Session Timeout 30 Menit (1800 detik) dengan Modul OCA auth_session_timeout',
        ),
        (
            '4.16 Bukti Pengujian Pencadangan (pg_dump + Filestore) & Pemulihan Data (TC-16 / KNF-04)',
            'ev_tc16_backup_restore_verify.png',
            'Gambar 4.16 Hasil Verifikasi Pemulihan Database sim_klinik ke sim_klinik_restore dengan Selisih 0 di Seluruh Komponen Data',
        ),
    ]

    for sub_heading, img_name, cap_text in screenshots_list:
        add_heading_styled(doc, sub_heading, level=2)
        add_image_with_caption(doc, SCREENSHOT_DIR / img_name, cap_text, width_inches=6.2)

    doc.add_page_break()

    # =========================================================================
    # BAB 5: PEMBAHASAN BUG YANG DITEMUKAN SAAT PENGUJIAN & PERBAIKANNYA
    # =========================================================================
    add_heading_styled(doc, '5. Pembahasan Bug yang Ditemukan Saat Pengujian & Perbaikannya', level=1)
    add_para(
        doc,
        'Selama siklus pengembangan dan pengujian prototipe SIM-Klinik di atas Odoo 19.0 Community Edition, '
        'ditemukan empat bug integrasi dan perilaku spesifik arsitektur Odoo 19. Dokumentasi akar penyebab '
        '(root cause) dan perbaikannya disajikan di bawah ini sebagai bahan pembahasan pada paper.'
    )

    bugs = [
        (
            '5.1 Bug 1: Kegagalan Validasi Pengeluaran Stok Farmasi di Browser UI akibat Interupsi Wizard stock_sms & Variabel _ (Kasus Resep RSP-0001 / Kunjungan KJ-0041)',
            'Saat pengujian otomatis (TransactionCase) dijalankan melalui CLI, pemotongan stok resep berjalan sukses. Namun ketika tombol "Serahkan Obat" diklik langsung dari browser UI pada resep RSP-0001 (kunjungan KJ-0041), muncul pesan galat "Gagal memvalidasi pengeluaran stok" dan dokumen stock.picking tertahan pada status assigned (belum done).',
            '1) Di Odoo 19 Community, ketika modul stock_sms aktif dan partner pasien memiliki nomor telepon, pemanggilan picking.button_validate() di luar mode unit-test tidak langsung memvalidasi picking, melainkan mengembalikan dictionary action untuk membuka wizard konfirmasi pengiriman SMS (confirm.stock.sms) karena flag skip_sms di context bernilai False.\n'
            '2) Pada method action_serahkan_obat(), variabel _ sempat tertimpa oleh tuple unpacking (_, stock_location, _ = self._get_warehouse_and_locations()), sehingga pemanggilan fungsi translasi _() di blok penanganan galat memicu TypeError: "stock.warehouse object is not callable".',
            '1) Menambahkan context flag skip_sms=True, skip_expired=True, skip_backorder=True, cancel_backorder=True pada pemanggilan picking.sudo().with_context(...).button_validate().\n'
            '2) Mengganti nama variabel unpacking menjadi _warehouse, stock_location, _customer_location agar tidak menimpa fungsi gettext _().\n'
            '3) Memperjelas pesan galat agar selalu menyebut nama obat yang bermasalah dan menambahkan tes regresi test_reproduksi_rsp0001_kj0041_stock_sms_dan_pesan_error_spesifik_obat.',
        ),
        (
            '5.2 Bug 2: AccessError pada Field Dokter (hr.employee) saat Diakses oleh Petugas Non-HR (KNF-01)',
            'Ketika pengguna dengan peran Petugas Pendaftaran atau Kasir membuka daftar kunjungan yang menampilkan kode_dokter dan spesialis (berelasi ke hr.employee), Odoo 19 menolak akses dengan AccessError karena pengguna non-HRD hanya diberi akses baca ke hr.employee.public.',
            'Odoo 19 memisahkan secara ketat tabel kepegawaian privat (hr.employee) dan tampilan publik karyawan (hr.employee.public). Field kustom yang ditambahkan pada hr.employee tidak otomatis dapat dibaca melalui relasi oleh pengguna non-HR kecuali didefinisikan juga pada model hr.employee.public.',
            'Memperluas model hr.employee.public di addons/sim_klinik/models/hr_employee.py dengan field is_dokter, kode_dokter, dan spesialis (readonly=True), sehingga seluruh staf klinik dapat melihat informasi dokter pemeriksa tanpa harus diberi hak akses HRD.',
        ),
        (
            '5.3 Bug 3: Normalisasi Operator Domain Boolean pada Filter "Di bawah minimum" (KF-06)',
            'Filter pencarian "Di bawah minimum" dengan domain [("is_stok_minimum", "=", True)] pada Laporan Stok Obat awalnya mengembalikan seluruh 20 obat, padahal stok akhir ke-20 obat pada dataset masih berada di atas stok_minimal.',
            'Pada arsitektur ORM Odoo 19 (odoo/orm/domains.py), ekspresi domain boolean ("is_stok_minimum", "=", True) dinormalisasi secara internal menjadi operator "in", yakni ("is_stok_minimum", "in", [True]). Method pencarian kustom _search_is_stok_minimum yang hanya memeriksa operator == "=" gagal menangkap operator "in" sehingga jatuh ke cabang else.',
            'Memperbarui method _search_is_stok_minimum di addons/sim_klinik/models/product_template.py agar menangani operator "=", "!=", "in", dan "not in" sekaligus, serta menambahkan asersi verifikasinya di dalam tes TC-12.',
        ),
        (
            '5.4 Bug 4: Perubahan Skema XML Grup Keamanan & View di Odoo 19 (res.groups.privilege, group_ids, dan <list>)',
            'Konvensi XML dari versi Odoo terdahulu (seperti tag <tree>, atribut attrs/states, field category_id pada res.groups, dan field groups_id pada res.users) gagal dimuat dan ditolak oleh validator skema RelaxNG Odoo 19.',
            'Odoo 19 menghapus tag <tree> (diganti penuh menjadi <list>), menghapus category_id pada res.groups (diganti dengan model baru res.groups.privilege melalui field privilege_id), serta mengganti nama field relasi grup pada res.users menjadi group_ids.',
            'Memverifikasi langsung contoh nyata di kode sumber Odoo 19 (/usr/lib/python3/dist-packages/odoo/addons) sebelum menulis kode, lalu menerapkan res.groups.privilege, group_ids, tag <list>, dan ekspresi langsung invisible="..." / readonly="..." di seluruh modul sim_klinik.',
        ),
    ]

    for b_title, gejala, penyebab, solusi in bugs:
        add_heading_styled(doc, b_title, level=2)
        add_para(doc, f'Gejala Bug: {gejala}')
        add_para(doc, f'Akar Penyebab (Root Cause):\n{penyebab}')
        add_para(doc, f'Perbaikan yang Dilakukan:\n{solusi}')

    OUT_DOCX_EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX_EVIDENCE))
    shutil.copy2(OUT_DOCX_EVIDENCE, OUT_DOCX_ROOT)
    print(f'Berhasil membuat dokumen Word (.docx):')
    print(f'  1. {OUT_DOCX_EVIDENCE} ({OUT_DOCX_EVIDENCE.stat().st_size:,} bytes)')
    print(f'  2. {OUT_DOCX_ROOT} ({OUT_DOCX_ROOT.stat().st_size:,} bytes)')


if __name__ == '__main__':
    build_docx()
