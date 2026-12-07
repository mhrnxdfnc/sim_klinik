import base64
from datetime import date
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestRekamMedis(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Pastikan parameter batas unggah 5 MB
        cls.env['ir.config_parameter'].sudo().set_param('sim_klinik.max_upload_mb', '5')

        # Buat Dokter DR01 & Jadwal Senin..Jumat
        cls.dokter_dr01 = cls.env['hr.employee'].create({
            'name': 'dr. Ratna Wulandari',
            'is_dokter': True,
            'kode_dokter': 'DR01',
            'spesialis': 'Dokter Umum',
        })
        for hari in ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat']:
            cls.env['klinik.jadwal.dokter'].create({
                'dokter_id': cls.dokter_dr01.id,
                'hari': hari,
                'jam_mulai': 8.0,
                'jam_selesai': 12.0,
                'kuota_antrean': 25,
            })

        # Buat Layanan LY01
        cls.layanan_ly01 = cls.env['product.product'].create({
            'name': 'Konsultasi Dokter Umum',
            'default_code': 'LY01',
            'type': 'service',
            'list_price': 60000.0,
        })

        # Buat Pasien
        cls.pasien = cls.env['res.partner'].create({
            'name': 'Pasien Uji Rekam Medis',
            'is_pasien': True,
            'jenis_kelamin': 'P',
        })

        # Buat user non-admin (Dokter biasa) dan user Administrator Klinik
        cls.user_dokter = new_test_user(
            cls.env,
            login='dokter_uji_rm',
            groups='base.group_user,sim_klinik.group_klinik_dokter',
        )
        cls.user_admin = new_test_user(
            cls.env,
            login='admin_uji_rm',
            groups='base.group_user,sim_klinik.group_klinik_admin',
        )

    @staticmethod
    def _make_pdf_base64(size_bytes: int) -> bytes:
        header = b"%PDF-1.4\n% SIM-KLINIK TEST\n"
        footer = b"\n%%EOF\n"
        body_len = max(0, size_bytes - len(header) - len(footer))
        raw_bytes = header + (b"X" * body_len) + footer
        return base64.b64encode(raw_bytes)

    def _create_kunjungan_diperiksa(self, tgl=date(2026, 11, 2)):
        kunjungan = self.env['klinik.kunjungan'].create({
            'pasien_id': self.pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl,
            'state': 'diperiksa',
        })
        return kunjungan

    def test_tc04_unggah_berkas_rekam_medis_4_9_mb_berhasil(self):
        """KF-03 / TC-04: Unggah berkas rekam medis berukuran 4,9 MB (PDF).
        Berkas tersimpan dengan benar dan dapat dibuka/dibaca kembali.
        """
        kunjungan = self._create_kunjungan_diperiksa(date(2026, 11, 2))
        rekam_medis = self.env['klinik.rekam.medis'].create({
            'kunjungan_id': kunjungan.id,
            'keluhan': 'Batuk pilek 3 hari',
            'tekanan_darah': '120/80 mmHg',
            'berat_badan': 58.5,
            'suhu_tubuh': 37.2,
            'kode_icd10': 'J06.9',
            'diagnosa': 'ISPA',
            'tindakan': 'Pemeriksaan fisik & edukasi',
            'catatan_dokter': 'Istirahat cukup',
        })

        size_4_9_mb = int(4.9 * 1024 * 1024)  # 5,138,022 bytes
        b64_4_9_mb = self._make_pdf_base64(size_4_9_mb)

        berkas = self.env['klinik.rekam.medis.berkas'].create({
            'rekam_medis_id': rekam_medis.id,
            'name': 'Hasil Lab 4,9 MB.pdf',
            'file_name': 'hasil_lab_4_9mb.pdf',
            'file_data': b64_4_9_mb,
        })

        self.assertTrue(berkas.id, 'Berkas 4,9 MB harus berhasil disimpan.')
        self.assertEqual(berkas.ukuran_bytes, size_4_9_mb)
        self.assertAlmostEqual(berkas.ukuran_mb, 4.90, places=2)
        self.assertTrue(berkas.file_data, 'Data binary berkas harus tersimpan dan dapat dibaca.')

    def test_tc05_unggah_berkas_5_1_mb_ditolak_pesan_jelas(self):
        """KF-03 / TC-05 (BUG018): Unggah berkas 5,1 MB ditolak dengan pesan jelas berbahasa Indonesia
        yang menyebut ukuran berkas dan batasnya (5 MB), tanpa error 500, dan data kunjungan tetap utuh.
        """
        kunjungan = self._create_kunjungan_diperiksa(date(2026, 11, 3))
        rekam_medis = self.env['klinik.rekam.medis'].create({
            'kunjungan_id': kunjungan.id,
            'keluhan': 'Mual dan perih lambung',
            'kode_icd10': 'K29.7',
            'diagnosa': 'Gastritis',
        })

        size_5_1_mb = int(5.1 * 1024 * 1024)  # 5,347,737 bytes
        b64_5_1_mb = self._make_pdf_base64(size_5_1_mb)

        # 1. Uji penolakan pada create()
        with self.assertRaises(ValidationError) as ctx_create:
            self.env['klinik.rekam.medis.berkas'].create({
                'rekam_medis_id': rekam_medis.id,
                'name': 'Hasil Rontgen 5,1 MB.pdf',
                'file_name': 'rontgen_5_1mb.pdf',
                'file_data': b64_5_1_mb,
            })

        pesan_err = str(ctx_create.exception)
        self.assertIn('5,10 MB', pesan_err, f'Pesan galat harus menyebut ukuran berkas (5,10 MB): {pesan_err}')
        self.assertIn('5 MB', pesan_err, f'Pesan galat harus menyebut batas maksimal (5 MB): {pesan_err}')

        # 2. Uji penolakan pada write() ketika berkas valid diubah menjadi 5,1 MB
        b64_1_mb = self._make_pdf_base64(1 * 1024 * 1024)
        berkas_valid = self.env['klinik.rekam.medis.berkas'].create({
            'rekam_medis_id': rekam_medis.id,
            'name': 'Berkas Awal 1 MB.pdf',
            'file_data': b64_1_mb,
        })
        with self.assertRaises(ValidationError) as ctx_write:
            berkas_valid.write({'file_data': b64_5_1_mb})
        self.assertIn('5,10 MB', str(ctx_write.exception))

        # 3. Pastikan data kunjungan dan rekam medis tetap utuh
        self.assertTrue(kunjungan.exists(), 'Data kunjungan harus tetap utuh setelah unggah berkas > 5 MB ditolak.')
        self.assertEqual(kunjungan.state, 'diperiksa')
        self.assertEqual(rekam_medis.diagnosa, 'Gastritis')

    def test_tc17_validasi_isian_wajib_dan_kunci_status_rekam_medis(self):
        """KNF-03 / TC-17 & Aturan Status Rekam Medis:
        - Isian wajib (kunjungan, keluhan, diagnosa) ditolak jika kosong dengan pesan jelas.
        - Rekam medis hanya bisa dibuat/diubah saat kunjungan berstatus 'diperiksa'.
        - Kunjungan 'selesai' membuat rekam medis terkunci (readonly) bagi pengguna non-admin,
          tetapi masih dapat diubah oleh Administrator.
        """
        # 1. Buat kunjungan masih berstatus 'menunggu' -> buat rekam medis harus ditolak
        kunjungan = self.env['klinik.kunjungan'].create({
            'pasien_id': self.pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': date(2026, 11, 4),
            'state': 'menunggu',
        })
        with self.assertRaises(ValidationError):
            self.env['klinik.rekam.medis'].with_user(self.user_dokter).create({
                'kunjungan_id': kunjungan.id,
                'keluhan': 'Demam tinggi',
                'diagnosa': 'Demam',
            })

        # 2. Ubah status kunjungan ke 'diperiksa', uji validasi isian wajib (keluhan / diagnosa kosong)
        kunjungan.action_set_diperiksa()
        with self.assertRaises(ValidationError):
            self.env['klinik.rekam.medis'].with_user(self.user_dokter).create({
                'kunjungan_id': kunjungan.id,
                'keluhan': '',
                'diagnosa': 'Demam',
            })
        with self.assertRaises(ValidationError):
            self.env['klinik.rekam.medis'].with_user(self.user_dokter).create({
                'kunjungan_id': kunjungan.id,
                'keluhan': 'Demam sejak kemarin',
                'diagnosa': '',
            })

        # 3. Buat rekam medis saat status 'diperiksa' -> berhasil
        rm = self.env['klinik.rekam.medis'].with_user(self.user_dokter).create({
            'kunjungan_id': kunjungan.id,
            'keluhan': 'Demam sejak kemarin',
            'kode_icd10': 'R50.9',
            'diagnosa': 'Demam',
        })
        self.assertFalse(rm.with_user(self.user_dokter).is_locked)

        # 4. Selesaikan kunjungan -> rekam medis terkunci (readonly) untuk dokter (non-admin)
        kunjungan.action_set_selesai()
        rm.invalidate_recordset(['is_locked'])
        self.assertTrue(rm.with_user(self.user_dokter).is_locked, 'Rekam medis harus terkunci bagi non-admin saat kunjungan selesai.')

        with self.assertRaises(ValidationError):
            rm.with_user(self.user_dokter).write({'diagnosa': 'Demam Berdarah'})

        # 5. Administrator tetap diizinkan mengubah rekam medis pada kunjungan yang sudah selesai
        self.assertFalse(rm.with_user(self.user_admin).is_locked, 'Administrator tidak boleh terkunci.')
        rm.with_user(self.user_admin).write({'catatan_dokter': 'Koreksi catatan oleh Administrator'})
        self.assertEqual(rm.catatan_dokter, 'Koreksi catatan oleh Administrator')
