from datetime import date
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestPendaftaranKunjungan(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Buat Dokter DR01
        cls.dokter_dr01 = cls.env['hr.employee'].create({
            'name': 'dr. Ratna Wulandari',
            'is_dokter': True,
            'kode_dokter': 'DR01',
            'spesialis': 'Dokter Umum',
        })
        # Buat Jadwal Dokter DR01 untuk Senin s.d. Jumat (kuota 25)
        for hari in ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat']:
            cls.env['klinik.jadwal.dokter'].create({
                'dokter_id': cls.dokter_dr01.id,
                'hari': hari,
                'jam_mulai': 8.0,
                'jam_selesai': 12.0,
                'kuota_antrean': 25,
            })
        # Buat Pasien
        cls.user_admin_klinik = cls.env.ref('base.user_admin')
        cls.layanan_ly01 = cls.env['product.product'].create({
            'name': 'Konsultasi Dokter Umum',
            'default_code': 'LY01',
            'type': 'service',
            'list_price': 60000.0,
        })

    def test_tc01_pendaftaran_pasien_baru_dan_kunjungan(self):
        """KF-01 / TC-01: Petugas pendaftaran mendaftarkan pasien baru lalu membuat kunjungan.
        Pasien tersimpan dengan No. RM unik (format RM-XXXXX); kunjungan mendapat nomor antrean format DR01-001.
        """
        pasien_baru = self.env['res.partner'].create({
            'name': 'Pasien Uji TC01',
            'is_pasien': True,
            'jenis_kelamin': 'P',
            'tgl_lahir': '1998-04-12',
            'phone': '081299990001',
            'alergi': 'Tidak ada',
            'is_member': False,
        })
        self.assertTrue(pasien_baru.ref, 'Pasien baru harus mendapat No. RM otomatis.')
        self.assertTrue(pasien_baru.ref.startswith('RM-'), f'Format No. RM harus RM-XXXXX, aktual: {pasien_baru.ref}')
        self.assertEqual(len(pasien_baru.ref), 8, f'Panjang No. RM harus 8 karakter (RM-00001), aktual: {pasien_baru.ref}')

        # Tanggal Senin 2026-11-02 (DR01 punya jadwal Senin)
        tgl_kunjungan = date(2026, 11, 2)
        kunjungan = self.env['klinik.kunjungan'].create({
            'pasien_id': pasien_baru.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl_kunjungan,
            'jam_daftar': '08:10:00',
        })
        self.assertEqual(
            kunjungan.nomor_antrean,
            'DR01-001',
            f'Nomor antrean pertama DR01 pada hari itu harus DR01-001, aktual: {kunjungan.nomor_antrean}',
        )

        # Kunjungan kedua pada tanggal dan dokter yang sama harus DR01-002
        kunjungan_2 = self.env['klinik.kunjungan'].create({
            'pasien_id': pasien_baru.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl_kunjungan,
            'jam_daftar': '08:25:00',
        })
        self.assertEqual(kunjungan_2.nomor_antrean, 'DR01-002')

    def test_tc03_riwayat_kunjungan_terurut_terbaru(self):
        """KF-02 / TC-03 (BUG019): Buka riwayat kunjungan satu pasien yang punya kunjungan di 3+ tanggal.
        Daftar riwayat kunjungan harus terurut menurun dari tanggal dan jam terbaru ke terlama.
        """
        pasien = self.env['res.partner'].create({
            'name': 'Nur Permata (RM-00037)',
            'is_pasien': True,
            'jenis_kelamin': 'P',
        })

        # Buat 3 kunjungan pada 3 tanggal berbeda (Kamis 5 Nov, Senin 16 Nov, Selasa 17 Nov 2026)
        k1 = self.env['klinik.kunjungan'].create({
            'pasien_id': pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': date(2026, 11, 5),
            'jam_daftar': '09:10:00',
        })
        k3 = self.env['klinik.kunjungan'].create({
            'pasien_id': pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': date(2026, 11, 17),
            'jam_daftar': '13:10:00',
        })
        k2 = self.env['klinik.kunjungan'].create({
            'pasien_id': pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': date(2026, 11, 16),
            'jam_daftar': '13:10:00',
        })

        # Ambil riwayat kunjungan lewat relasi pasien.kunjungan_ids maupun search default
        pasien.invalidate_recordset(['kunjungan_ids'])
        riwayat = pasien.kunjungan_ids
        self.assertEqual(
            list(riwayat.ids),
            [k3.id, k2.id, k1.id],
            'Riwayat kunjungan harus terurut dari tanggal dan jam terbaru ke terlama (KF-02 / TC-03).',
        )

    def test_validasi_jadwal_kuota_dan_isian_wajib(self):
        """KF-01 & KNF-03: Validasi dokter wajib punya jadwal pada hari tersebut, kuota tidak terlampaui, dan isian wajib."""
        pasien = self.env['res.partner'].create({
            'name': 'Pasien Validasi',
            'is_pasien': True,
        })

        # 1. Isian wajib: tanpa dokter harus gagal dengan pesan jelas
        with self.assertRaises(ValidationError):
            self.env['klinik.kunjungan'].create({
                'pasien_id': pasien.id,
                'dokter_id': False,
                'layanan_id': self.layanan_ly01.id,
                'tanggal': date(2026, 11, 2),
            })

        # 2. Hari Minggu (2026-11-08) DR01 tidak punya jadwal
        with self.assertRaises(ValidationError):
            self.env['klinik.kunjungan'].create({
                'pasien_id': pasien.id,
                'dokter_id': self.dokter_dr01.id,
                'layanan_id': self.layanan_ly01.id,
                'tanggal': date(2026, 11, 8),
            })

        # 3. Kuota terlampaui: buat jadwal khusus hari Sabtu dengan kuota 2
        self.env['klinik.jadwal.dokter'].create({
            'dokter_id': self.dokter_dr01.id,
            'hari': 'Sabtu',
            'jam_mulai': 8.0,
            'jam_selesai': 10.0,
            'kuota_antrean': 2,
        })
        tgl_sabtu = date(2026, 11, 7)
        self.env['klinik.kunjungan'].create({
            'pasien_id': pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl_sabtu,
        })
        self.env['klinik.kunjungan'].create({
            'pasien_id': pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl_sabtu,
        })
        with self.assertRaises(ValidationError):
            self.env['klinik.kunjungan'].create({
                'pasien_id': pasien.id,
                'dokter_id': self.dokter_dr01.id,
                'layanan_id': self.layanan_ly01.id,
                'tanggal': tgl_sabtu,
            })
