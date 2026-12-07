import csv
import time
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestLaporanKeamananSesi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Buat user dengan 5 peran eksplisit sesuai data_seed/staf_peran.csv
        cls.user_pendaftaran = new_test_user(
            cls.env,
            login='pendaftaran1@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_pendaftaran',
            name='Dewi Lestari',
        )
        cls.user_dokter_1 = new_test_user(
            cls.env,
            login='dokter1@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_dokter',
            name='dr. Ratna Wulandari',
        )
        cls.user_dokter_2 = new_test_user(
            cls.env,
            login='dokter2@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_dokter',
            name='dr. Bagas Prakoso',
        )
        cls.user_farmasi = new_test_user(
            cls.env,
            login='farmasi1@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_farmasi',
            name='Rina Anggraini',
        )
        cls.user_kasir = new_test_user(
            cls.env,
            login='kasir1@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_kasir',
            name='Teguh Hartono',
        )
        cls.user_admin = new_test_user(
            cls.env,
            login='admin.klinik@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_admin',
            name='Administrator Klinik',
        )

    def _find_data_seed_dir(self) -> Path:
        candidates = [
            Path('/mnt/data_seed'),
            Path(__file__).resolve().parents[3] / 'data_seed',
            Path(__file__).resolve().parents[4] / 'data_seed',
        ]
        return next((p for p in candidates if p.exists()), candidates[0])

    def test_tc12_laporan_kunjungan_stok_akhir_dan_transaksi_selisih_nol(self):
        """KF-06 / TC-12: Bandingkan laporan kunjungan, stok akhir, dan transaksi dengan hitung ulang dataset.
        Ekspektasi (data_seed/skenario_uji.csv, tagihan_ekspektasi.csv, stok_akhir_ekspektasi.csv):
        - 38 kunjungan
        - Total pendapatan = Rp2.933.520 (selisih 0)
        - Stok akhir ke-20 obat sama persis dengan stok_akhir_ekspektasi.csv (selisih 0)
        - Rincian tiap tagihan sama persis dengan tagihan_ekspektasi.csv (selisih 0).
        """
        seed_dir = self._find_data_seed_dir()
        rekap = self.env['klinik.laporan.ringkasan'].seed_full_dataset(
            data_seed_dir=str(seed_dir),
            reset_existing=True,
        )

        # 1. Verifikasi 38 kunjungan, total diskon member Rp39.580, & total pendapatan Rp2.933.520
        self.assertEqual(rekap['jumlah_kunjungan'], 38, 'Jumlah kunjungan pada laporan harus 38.')
        self.assertEqual(
            rekap['total_subtotal_layanan'],
            2255000.0,
            f"Total subtotal layanan harus Rp2.255.000, aktual: {rekap['total_subtotal_layanan']}",
        )
        self.assertEqual(
            rekap['total_subtotal_obat'],
            718100.0,
            f"Total subtotal obat harus Rp718.100, aktual: {rekap['total_subtotal_obat']}",
        )
        self.assertEqual(
            rekap['total_diskon_member'],
            39580.0,
            f"Total diskon member harus Rp39.580 (selisih 0), aktual: {rekap['total_diskon_member']}",
        )
        self.assertEqual(
            rekap['total_pendapatan'],
            2933520.0,
            f"Total pendapatan harus Rp2.933.520 (selisih 0), aktual: {rekap['total_pendapatan']}",
        )

        # 2. Verifikasi stok akhir 20 obat terhadap data_seed/stok_akhir_ekspektasi.csv
        stok_exp_path = seed_dir / 'stok_akhir_ekspektasi.csv'
        if stok_exp_path.exists():
            with stok_exp_path.open('r', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    kode = row['kode'].strip()
                    exp_akhir = float(row['stok_akhir'])
                    actual_akhir = rekap['stok_akhir_by_code'].get(kode)
                    self.assertEqual(
                        actual_akhir,
                        exp_akhir,
                        f"Selisih stok akhir pada {kode}: ekspektasi {exp_akhir}, aktual {actual_akhir}",
                    )

        # 2b. Verifikasi filter "Di bawah minimum" (domain=[('is_stok_minimum', '=', True)])
        # Setelah 38 kunjungan seed, seluruh 20 obat memiliki stok_akhir > stok_minimal (mis. OB11 stok 12 > min 10).
        obat_below_min_initial = self.env['product.product'].sudo().search([
            ('is_obat', '=', True),
            ('is_stok_minimum', '=', True),
        ])
        self.assertEqual(len(obat_below_min_initial), 0, 'Setelah seed, semua obat masih di atas stok_minimal.')

        # Jika batas stok_minimal OB11 dinaikkan ke 15 (saat stok=12), filter "Di bawah minimum" harus menampilkan OB11
        ob11 = self.env['product.product'].sudo().search([('default_code', '=', 'OB11')], limit=1)
        ob11.sudo().write({'stok_minimal': 15.0})
        obat_below_min = self.env['product.product'].sudo().search([
            ('is_obat', '=', True),
            ('is_stok_minimum', '=', True),
        ])
        self.assertEqual(
            obat_below_min.mapped('default_code'),
            ['OB11'],
            f"Filter 'Di bawah minimum' harus menemukan OB11, aktual: {obat_below_min.mapped('default_code')}",
        )
        ob11.sudo().write({'stok_minimal': 10.0})

        # 3. Verifikasi rincian 38 tagihan terhadap data_seed/tagihan_ekspektasi.csv
        tagihan_exp_path = seed_dir / 'tagihan_ekspektasi.csv'
        if tagihan_exp_path.exists():
            with tagihan_exp_path.open('r', encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    kj_code = row['id_kunjungan'].strip()
                    actual_tg = rekap['tagihan_by_kunjungan'].get(kj_code)
                    self.assertIsNotNone(actual_tg, f"Tagihan untuk kunjungan {kj_code} harus ada.")
                    self.assertEqual(actual_tg['subtotal_layanan'], float(row['subtotal_layanan']), f"Selisih subtotal_layanan {kj_code}")
                    self.assertEqual(actual_tg['subtotal_obat'], float(row['subtotal_obat']), f"Selisih subtotal_obat {kj_code}")
                    self.assertEqual(actual_tg['diskon_member'], float(row['diskon_member']), f"Selisih diskon_member {kj_code}")
                    self.assertEqual(actual_tg['total_tagihan'], float(row['total_tagihan']), f"Selisih total_tagihan {kj_code}")
                    self.assertEqual(actual_tg['jumlah_item_resep'], int(row['jumlah_item_resep']), f"Selisih jumlah_item_resep {kj_code}")

        # 4. Verifikasi model transient Dashboard Klinik & Ringkasan Laporan UI (4 kartu KPI)
        wiz = self.env['klinik.laporan.ringkasan'].create({
            'tanggal_referensi': date(2026, 11, 20),
            'tanggal_mulai': date(2026, 11, 1),
            'tanggal_selesai': date(2026, 11, 30),
        })
        self.assertEqual(wiz.total_kunjungan, 38)
        self.assertEqual(wiz.total_diskon_member, 39580.0)
        self.assertEqual(wiz.total_pendapatan_bersih, 2933520.0)
        self.assertEqual(wiz.kpi_obat_dibawah_minimum, 0)
        self.assertGreaterEqual(wiz.kpi_kunjungan_hari_ini, 0)
        self.assertEqual(wiz.kpi_antrean_aktif, 0)

    def test_tc13_keamanan_akses_data_petugas_pendaftaran_ditolak_rekam_medis_resep_dan_tagihan(self):
        """KNF-01 / TC-13: Login sebagai petugas pendaftaran (pendaftaran1);
        - Pendaftaran: pasien C/R/U (tanpa D), kunjungan C/R/U (tanpa D), jadwal R (tanpa C/U/D).
        - TIDAK boleh akses (R/W/C/D) rekam medis, resep, dan tagihan -> AccessError.
        """
        dr = self.env['hr.employee'].sudo().create({
            'name': 'dr. Uji TC13',
            'is_dokter': True,
            'kode_dokter': 'DR91',
            'spesialis': 'Dokter Umum',
            'user_id': self.user_dokter_1.id,
        })
        jadwal = self.env['klinik.jadwal.dokter'].sudo().create({
            'dokter_id': dr.id,
            'hari': 'Senin',
            'jam_mulai': 8.0,
            'jam_selesai': 12.0,
            'kuota_antrean': 25,
        })
        layanan = self.env['product.product'].sudo().create({
            'name': 'Layanan Uji TC13',
            'default_code': 'LY91',
            'type': 'service',
            'list_price': 60000.0,
        })

        # 1. Pendaftaran berhak C/R/U Pasien & Kunjungan, serta R Jadwal Dokter
        pasien = self.env['res.partner'].with_user(self.user_pendaftaran).create({
            'name': 'Pasien TC13',
            'is_pasien': True,
        })
        pasien.with_user(self.user_pendaftaran).write({'phone': '08123456789'})
        # Pendaftaran TIDAK boleh menghapus (Unlink) pasien
        with self.assertRaises(AccessError):
            pasien.with_user(self.user_pendaftaran).unlink()

        # Pendaftaran boleh membaca jadwal, tetapi TIDAK boleh mengubah/menghapus jadwal
        _ = jadwal.with_user(self.user_pendaftaran).hari
        with self.assertRaises(AccessError):
            jadwal.with_user(self.user_pendaftaran).write({'kuota_antrean': 99})
        with self.assertRaises(AccessError):
            jadwal.with_user(self.user_pendaftaran).unlink()

        kunjungan = self.env['klinik.kunjungan'].with_user(self.user_pendaftaran).create({
            'pasien_id': pasien.id,
            'dokter_id': dr.id,
            'layanan_id': layanan.id,
            'tanggal': date(2026, 11, 2),
        })
        # Pendaftaran TIDAK boleh menghapus kunjungan
        with self.assertRaises(AccessError):
            kunjungan.with_user(self.user_pendaftaran).unlink()

        kunjungan.sudo().action_set_diperiksa()

        # Dokter 1 membuat rekam medis & resep
        rm = self.env['klinik.rekam.medis'].with_user(self.user_dokter_1).create({
            'kunjungan_id': kunjungan.id,
            'keluhan': 'Keluhan Rahasia Medis',
            'kode_icd10': 'J06.9',
            'diagnosa': 'ISPA',
        })
        resep = self.env['klinik.resep'].with_user(self.user_dokter_1).create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': dr.id,
        })
        kunjungan.sudo().action_set_selesai()
        kunjungan.with_user(self.user_kasir).action_buat_tagihan()
        tagihan = kunjungan.sudo().move_id

        # 2. Petugas Pendaftaran mencoba membaca, mengubah, dan menghapus Rekam Medis -> AccessError
        with self.assertRaises(AccessError):
            self.env['klinik.rekam.medis'].with_user(self.user_pendaftaran).search([])
        with self.assertRaises(AccessError):
            _ = rm.with_user(self.user_pendaftaran).diagnosa
        with self.assertRaises(AccessError):
            rm.with_user(self.user_pendaftaran).write({'diagnosa': 'Ubah Ilegal'})
        with self.assertRaises(AccessError):
            rm.with_user(self.user_pendaftaran).unlink()

        # 3. Petugas Pendaftaran mencoba membaca, mengubah, dan menghapus Resep -> AccessError
        with self.assertRaises(AccessError):
            self.env['klinik.resep'].with_user(self.user_pendaftaran).search([])
        with self.assertRaises(AccessError):
            resep.with_user(self.user_pendaftaran).write({'catatan': 'Ubah Ilegal'})
        with self.assertRaises(AccessError):
            resep.with_user(self.user_pendaftaran).unlink()

        # 4. Petugas Pendaftaran mencoba membaca, mengubah, dan menghapus Tagihan (account.move) -> AccessError
        with self.assertRaises(AccessError):
            self.env['account.move'].with_user(self.user_pendaftaran).search([])
        with self.assertRaises(AccessError):
            _ = tagihan.with_user(self.user_pendaftaran).amount_total
        with self.assertRaises(AccessError):
            tagihan.with_user(self.user_pendaftaran).write({'narration': 'Ubah Ilegal'})
        with self.assertRaises(AccessError):
            tagihan.with_user(self.user_pendaftaran).unlink()

    def test_tc14_keamanan_akses_data_farmasi_kasir_dan_record_rule_dokter(self):
        """KNF-01 / TC-14:
        - Farmasi mencoba membaca/mengubah/menghapus diagnosa (rekam medis) -> Ditolak (AccessError).
        - Kasir mencoba mengubah/menghapus stok obat (stock.quant) dan rekam medis -> Ditolak (AccessError).
        - Dokter hanya boleh C/R/U rekam medis untuk kunjungannya sendiri (Record Rule) dan hanya boleh U status pada kunjungan.
        """
        dr1 = self.env['hr.employee'].sudo().create({
            'name': 'dr. Uji TC14 Satu',
            'is_dokter': True,
            'kode_dokter': 'DR92',
            'spesialis': 'Dokter Umum',
            'user_id': self.user_dokter_1.id,
            'work_email': self.user_dokter_1.login,
        })
        dr2 = self.env['hr.employee'].sudo().create({
            'name': 'dr. Uji TC14 Dua',
            'is_dokter': True,
            'kode_dokter': 'DR93',
            'spesialis': 'Dokter Umum',
            'user_id': self.user_dokter_2.id,
            'work_email': self.user_dokter_2.login,
        })
        for dr in (dr1, dr2):
            self.env['klinik.jadwal.dokter'].sudo().create({
                'dokter_id': dr.id,
                'hari': 'Senin',
                'jam_mulai': 8.0,
                'jam_selesai': 12.0,
                'kuota_antrean': 25,
            })
        layanan = self.env['product.product'].sudo().create({
            'name': 'Layanan Uji TC14',
            'default_code': 'LY92',
            'type': 'service',
            'list_price': 60000.0,
        })
        obat = self.env['product.product'].sudo().create({
            'name': 'Obat Uji TC14',
            'default_code': 'OB92',
            'type': 'consu',
            'is_storable': True,
            'is_obat': True,
            'list_price': 2000.0,
        })
        wh = self.env['stock.warehouse'].sudo().search([('company_id', 'in', [self.env.company.id, False])], limit=1)
        self.env['stock.quant'].sudo()._update_available_quantity(obat, wh.lot_stock_id, 100.0)
        quant = self.env['stock.quant'].sudo().search([
            ('product_id', '=', obat.id),
            ('location_id', '=', wh.lot_stock_id.id),
        ], limit=1)

        pasien = self.env['res.partner'].sudo().create({
            'name': 'Pasien TC14',
            'is_pasien': True,
        })
        kunjungan_dr1 = self.env['klinik.kunjungan'].sudo().create({
            'pasien_id': pasien.id,
            'dokter_id': dr1.id,
            'layanan_id': layanan.id,
            'tanggal': date(2026, 11, 2),
            'state': 'diperiksa',
        })
        rm_dr1 = self.env['klinik.rekam.medis'].with_user(self.user_dokter_1).create({
            'kunjungan_id': kunjungan_dr1.id,
            'keluhan': 'Nyeri kepala',
            'kode_icd10': 'R51',
            'diagnosa': 'Cephalgia',
        })

        # 1. Farmasi mencoba membaca, mengubah, atau menghapus diagnosa/rekam medis -> Ditolak (AccessError)
        with self.assertRaises(AccessError):
            _ = rm_dr1.with_user(self.user_farmasi).diagnosa
        with self.assertRaises(AccessError):
            rm_dr1.with_user(self.user_farmasi).write({'diagnosa': 'Diagnosa Diubah Farmasi'})
        with self.assertRaises(AccessError):
            rm_dr1.with_user(self.user_farmasi).unlink()

        # 2. Kasir mencoba mengubah/menghapus stok obat (stock.quant) & rekam medis -> Ditolak (AccessError)
        with self.assertRaises(AccessError):
            quant.with_user(self.user_kasir).write({'quantity': 999.0})
        with self.assertRaises(AccessError):
            quant.with_user(self.user_kasir).unlink()
        with self.assertRaises(AccessError):
            self.env['stock.quant'].with_user(self.user_kasir).create({
                'product_id': obat.id,
                'location_id': wh.lot_stock_id.id,
                'quantity': 500.0,
            })
        with self.assertRaises(AccessError):
            rm_dr1.with_user(self.user_kasir).write({'diagnosa': 'Diagnosa Diubah Kasir'})

        # 3. Record Rule Dokter: Dokter 2 TIDAK boleh membaca/mengubah rekam medis milik Dokter 1
        with self.assertRaises(AccessError):
            _ = rm_dr1.with_user(self.user_dokter_2).diagnosa
        with self.assertRaises(AccessError):
            rm_dr1.with_user(self.user_dokter_2).write({'diagnosa': 'Diubah Dokter Lain'})
        # Dokter 1 juga TIDAK boleh menghapus (unlink) rekam medis
        with self.assertRaises(AccessError):
            rm_dr1.with_user(self.user_dokter_1).unlink()

        # 4. Dokter hanya boleh mengubah status pada kunjungan (tidak boleh mengubah pasien_id/layanan_id)
        with self.assertRaises(AccessError):
            kunjungan_dr1.with_user(self.user_dokter_1).write({'tanggal': date(2026, 11, 9)})

    def test_tc15_keamanan_sesi_idle_timeout_30_menit_oca(self):
        """KNF-02 / TC-15 (BUG012):
        - Pastikan modul OCA `auth_session_timeout` terpasang dan parameter `inactive_session_time_out_delay` = 1800 detik (30 menit).
        - Pastikan batas bisa diturunkan sementara ke 60 detik untuk pengujian.
        - Pastikan sesi berakhir otomatis setelah melewati batas waktu idle.
        """
        icp = self.env['ir.config_parameter'].sudo()
        oca_module = self.env['ir.module.module'].sudo().search([('name', '=', 'auth_session_timeout')], limit=1)
        self.assertEqual(oca_module.state, 'installed', 'Modul OCA auth_session_timeout wajib berstatus installed.')

        delay_prod = int(icp.get_param('inactive_session_time_out_delay', '0'))
        self.assertEqual(delay_prod, 1800, 'Nilai produksi inactive_session_time_out_delay harus 1800 detik (30 menit).')

        # Simulasikan penurunan sementara ke 60 detik (1 menit) untuk pengujian sesuai TC-15
        icp.set_param('inactive_session_time_out_delay', '60')
        self.assertEqual(self.env['ir.config_parameter']._auth_timeout_get_parameter_delay(), 60)

        class DummySession(dict):
            def __init__(self, uid):
                super().__init__()
                self.uid = uid
                self.context = {'lang': 'id_ID'}
                self.logged_out = False

            def logout(self, keep_db=False):
                self.uid = None
                self.logged_out = True
                self.pop('sim_klinik_last_activity', None)

        dummy_session = DummySession(uid=self.user_dokter_1.id)
        dummy_req = MagicMock()
        dummy_req.session = dummy_session
        dummy_req.env = self.env

        # Request pertama mencatat aktivitas
        expired_1 = self.env['ir.http']._check_and_update_session_idle_timeout(req=dummy_req)
        self.assertFalse(expired_1)
        self.assertIn('sim_klinik_last_activity', dummy_session)

        # Idle 65 detik (> 60 detik batas uji) -> sesi berakhir otomatis
        dummy_session['sim_klinik_last_activity'] = time.time() - 65.0
        expired_2 = self.env['ir.http']._check_and_update_session_idle_timeout(req=dummy_req)
        self.assertTrue(expired_2)
        self.assertTrue(dummy_session.logged_out)
        self.assertIsNone(dummy_session.uid)

        # Kembalikan ke nilai produksi 1800 detik
        icp.set_param('inactive_session_time_out_delay', '1800')
