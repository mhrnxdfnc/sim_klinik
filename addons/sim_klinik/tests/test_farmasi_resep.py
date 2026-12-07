import csv
from datetime import date
from pathlib import Path
from unittest.mock import patch
from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestFarmasiResep(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Gudang & lokasi WH/Stock
        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', 'in', [cls.env.company.id, False]),
        ], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id

        # Muat data obat & stok awal dari data_seed/obat.csv ke WH/Stock
        cls.obat_by_code = {}
        obat_csv_path = Path(__file__).resolve().parents[4] / 'data_seed' / 'obat.csv'
        if obat_csv_path.exists():
            with obat_csv_path.open('r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                obat_rows = list(reader)
        else:
            # Fallback dataset sesuai data_seed/obat.csv jika dijalankan dari path berbeda
            obat_rows = [
                {'kode': 'OB01', 'nama': 'Paracetamol 500 mg', 'satuan': 'tablet', 'harga_jual': '1000', 'harga_pokok': '400', 'stok_awal': '500', 'stok_minimal': '100'},
                {'kode': 'OB02', 'nama': 'Amoxicillin 500 mg', 'satuan': 'kapsul', 'harga_jual': '2500', 'harga_pokok': '1200', 'stok_awal': '300', 'stok_minimal': '60'},
                {'kode': 'OB08', 'nama': 'Vitamin C 500 mg', 'satuan': 'tablet', 'harga_jual': '1200', 'harga_pokok': '500', 'stok_awal': '300', 'stok_minimal': '60'},
                {'kode': 'OB11', 'nama': 'Salbutamol 2 mg', 'satuan': 'tablet', 'harga_jual': '1000', 'harga_pokok': '350', 'stok_awal': '12', 'stok_minimal': '10'},
                {'kode': 'OB15', 'nama': 'Dexamethasone 0,5 mg', 'satuan': 'tablet', 'harga_jual': '800', 'harga_pokok': '250', 'stok_awal': '300', 'stok_minimal': '50'},
            ]

        for row in obat_rows:
            kode = row['kode']
            prod = cls.env['product.product'].search([('default_code', '=', kode)], limit=1)
            if not prod:
                prod = cls.env['product.product'].create({
                    'default_code': kode,
                    'name': row['nama'],
                    'type': 'consu',
                    'is_storable': True,
                    'is_obat': True,
                    'satuan_klinik': row['satuan'],
                    'list_price': float(row['harga_jual']),
                    'standard_price': float(row['harga_pokok']),
                    'stok_minimal': float(row['stok_minimal']),
                })
            else:
                prod.write({
                    'type': 'consu',
                    'is_storable': True,
                    'is_obat': True,
                    'satuan_klinik': row['satuan'],
                    'list_price': float(row['harga_jual']),
                    'standard_price': float(row['harga_pokok']),
                    'stok_minimal': float(row['stok_minimal']),
                })

            # Set stok awal di WH/Stock sesuai data_seed/obat.csv
            current_qty = cls.env['stock.quant']._get_available_quantity(prod, cls.stock_location)
            target_qty = float(row['stok_awal'])
            if current_qty != target_qty:
                cls.env['stock.quant']._update_available_quantity(prod, cls.stock_location, target_qty - current_qty)

            cls.obat_by_code[kode] = prod

        # Buat Dokter DR01, Jadwal, Layanan LY01, dan Pasien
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
        cls.layanan_ly01 = cls.env['product.product'].create({
            'name': 'Konsultasi Dokter Umum',
            'default_code': 'LY01',
            'type': 'service',
            'list_price': 60000.0,
        })
        cls.pasien = cls.env['res.partner'].create({
            'name': 'Pasien Uji Farmasi',
            'is_pasien': True,
            'jenis_kelamin': 'L',
        })
        cls.user_farmasi = new_test_user(
            cls.env,
            login='farmasi_uji',
            groups='base.group_user,sim_klinik.group_klinik_farmasi',
        )

    def _get_stok_wh(self, kode_obat: str) -> float:
        prod = self.obat_by_code[kode_obat]
        prod.invalidate_recordset(['qty_available'])
        return self.env['stock.quant']._get_available_quantity(prod, self.stock_location)

    def _create_kunjungan(self, tgl=date(2026, 11, 2)):
        return self.env['klinik.kunjungan'].create({
            'pasien_id': self.pasien.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': tgl,
            'state': 'diperiksa',
        })

    def test_tc06_farmasi_resep_1_item(self):
        """KF-04 / TC-06: Farmasi memproses resep 1 item (OB01 x 10).
        Stok awal OB01 = 500 -> Stok OB01 berkurang 10 menjadi 490.
        """
        self.assertEqual(self._get_stok_wh('OB01'), 500.0)
        kunjungan = self._create_kunjungan(date(2026, 11, 2))
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({
                    'product_id': self.obat_by_code['OB01'].id,
                    'jumlah': 10.0,
                    'aturan_pakai': '3x1 tablet sesudah makan',
                }),
            ],
        })
        resep.action_ajukan()
        self.assertEqual(resep.state, 'diajukan')

        resep.with_user(self.user_farmasi).action_serahkan_obat()
        self.assertEqual(resep.state, 'diserahkan')
        self.assertTrue(resep.picking_id)
        self.assertEqual(resep.picking_id.state, 'done')
        self.assertEqual(len(resep.picking_id.move_ids), 1)
        self.assertEqual(self._get_stok_wh('OB01'), 490.0)

    def test_tc07_farmasi_resep_3_item_multi_line(self):
        """KF-04 / TC-07 (BUG031): Farmasi memproses resep 3 item (OB01 x 10, OB02 x 15, OB08 x 10).
        Stok awal OB01=500, OB02=300, OB08=300 -> Stok ketiga item berkurang menjadi OB01=490, OB02=285, OB08=290.
        """
        self.assertEqual(self._get_stok_wh('OB01'), 500.0)
        self.assertEqual(self._get_stok_wh('OB02'), 300.0)
        self.assertEqual(self._get_stok_wh('OB08'), 300.0)

        kunjungan = self._create_kunjungan(date(2026, 11, 3))
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({
                    'product_id': self.obat_by_code['OB01'].id,
                    'jumlah': 10.0,
                    'aturan_pakai': '3x1 tablet',
                }),
                Command.create({
                    'product_id': self.obat_by_code['OB02'].id,
                    'jumlah': 15.0,
                    'aturan_pakai': '3x1 kapsul habiskan',
                }),
                Command.create({
                    'product_id': self.obat_by_code['OB08'].id,
                    'jumlah': 10.0,
                    'aturan_pakai': '1x1 tablet pagi',
                }),
            ],
        })
        resep.action_ajukan()
        resep.with_user(self.user_farmasi).action_serahkan_obat()

        self.assertEqual(resep.state, 'diserahkan')
        self.assertEqual(len(resep.picking_id.move_ids), 3, 'Picking harus memiliki 3 stock.move untuk 3 baris resep.')
        self.assertEqual(self._get_stok_wh('OB01'), 490.0, 'Stok OB01 harus menjadi 490.')
        self.assertEqual(self._get_stok_wh('OB02'), 285.0, 'Stok OB02 harus menjadi 285.')
        self.assertEqual(self._get_stok_wh('OB08'), 290.0, 'Stok OB08 harus menjadi 290.')

    def test_tc08_resep_stok_tidak_cukup_ditolak(self):
        """KF-04 / TC-08: Resep OB11 x 15 padahal stok 12.
        Ditolak dengan UserError yang menyebut obat dan sisa stok; stok tidak berubah (tetap 12).
        Termasuk jika digabung dengan obat lain yang stoknya cukup, seluruh resep ditolak dan stok obat lain pun tidak berubah.
        """
        self.assertEqual(self._get_stok_wh('OB11'), 12.0)
        self.assertEqual(self._get_stok_wh('OB01'), 500.0)

        kunjungan = self._create_kunjungan(date(2026, 11, 4))
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({
                    'product_id': self.obat_by_code['OB01'].id,
                    'jumlah': 5.0,
                }),
                Command.create({
                    'product_id': self.obat_by_code['OB11'].id,
                    'jumlah': 15.0,
                }),
            ],
        })
        resep.action_ajukan()

        with self.assertRaises(UserError) as ctx:
            resep.with_user(self.user_farmasi).action_serahkan_obat()

        pesan = str(ctx.exception)
        self.assertIn('Salbutamol 2 mg', pesan, f'Pesan galat harus menyebut nama obat OB11: {pesan}')
        self.assertIn('12', pesan, f'Pesan galat harus menyebut sisa stok tersedia (12): {pesan}')

        # Pastikan status resep belum diserahkan dan stok OB11 maupun OB01 TIDAK berubah
        self.assertNotEqual(resep.state, 'diserahkan')
        self.assertFalse(resep.picking_id)
        self.assertEqual(self._get_stok_wh('OB11'), 12.0, 'Stok OB11 harus tetap 12.')
        self.assertEqual(self._get_stok_wh('OB01'), 500.0, 'Stok OB01 harus tetap 500 (tidak ikut terpotong).')

    def test_resep_tidak_bisa_diserahkan_dua_kali_dan_peringatan_stok_minimum(self):
        """KF-04 & KNF-03 (TC-17):
        - Resep yang sudah diserahkan tidak bisa diserahkan dua kali.
        - Baris resep tanpa jumlah atau jumlah negatif (-5) ditolak dengan ValidationError.
        - Peringatan stok minimum aktif ketika stok <= stok_minimal.
        """
        kunjungan = self._create_kunjungan(date(2026, 11, 5))

        # 1. Uji TC-17: baris resep dengan jumlah negatif (-5) atau 0 harus ditolak
        with self.assertRaises(ValidationError):
            self.env['klinik.resep'].create({
                'kunjungan_id': kunjungan.id,
                'dokter_id': self.dokter_dr01.id,
                'line_ids': [
                    Command.create({
                        'product_id': self.obat_by_code['OB01'].id,
                        'jumlah': -5.0,
                    }),
                ],
            })

        # 2. Buat resep OB11 x 3 (stok awal 12 -> sisa 9, di bawah stok_minimal=10)
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({
                    'product_id': self.obat_by_code['OB11'].id,
                    'jumlah': 3.0,
                }),
            ],
        })
        resep.with_user(self.user_farmasi).action_serahkan_obat()
        self.assertEqual(resep.state, 'diserahkan')
        self.assertEqual(self._get_stok_wh('OB11'), 9.0)

        # 3. Peringatan stok minimum pada OB11 (stok 9 <= stok_minimal 10)
        ob11_tmpl = self.obat_by_code['OB11'].product_tmpl_id
        ob11_tmpl.invalidate_recordset(['qty_available', 'is_stok_minimum', 'status_stok_label'])
        self.assertTrue(ob11_tmpl.is_stok_minimum, 'Peringatan stok minimum harus aktif saat stok (9) <= stok_minimal (10).')
        self.assertEqual(ob11_tmpl.status_stok_label, 'Stok Menipis!')

        # 4. Coba serahkan resep yang sama untuk kedua kalinya -> wajib ditolak dengan UserError
        with self.assertRaises(UserError):
            resep.with_user(self.user_farmasi).action_serahkan_obat()
        self.assertEqual(self._get_stok_wh('OB11'), 9.0, 'Stok tidak boleh berkurang lagi saat percobaan serah kedua ditolak.')

    def test_reproduksi_rsp0001_kj0041_stock_sms_dan_pesan_error_spesifik_obat(self):
        """KF-04 (Reproduksi Bug RSP-0001 / KJ-0041):
        Saat di UI produksi (modules.module.current_test = False), pasien memiliki nomor telepon (phone),
        dan company.has_received_warning_stock_sms = False, modul stock_sms menginterupsi button_validate()
        dengan wizard confirm.stock.sms jika skip_sms=True tidak disertakan.
        Pastikan dengan skip_sms=True resep 4 item (OB02 x10, OB01 x10, OB08 x10, OB15 x10) berhasil diserahkan
        dan stok keempat obat berkurang, serta jika validasi gagal pesan error menyebut nama obat yang bermasalah.
        """
        pasien_telp = self.env['res.partner'].create({
            'name': 'Pasien KJ-0041 Dengan Telepon',
            'is_pasien': True,
            'phone': '081200000001',
        })
        self.env.company.sudo().has_received_warning_stock_sms = False

        kunjungan = self.env['klinik.kunjungan'].create({
            'name': 'KJ-0041',
            'pasien_id': pasien_telp.id,
            'dokter_id': self.dokter_dr01.id,
            'layanan_id': self.layanan_ly01.id,
            'tanggal': date(2026, 11, 6),
            'state': 'diperiksa',
        })
        resep = self.env['klinik.resep'].create({
            'name': 'RSP-0001-TEST',
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({'product_id': self.obat_by_code['OB02'].id, 'jumlah': 10.0}),
                Command.create({'product_id': self.obat_by_code['OB01'].id, 'jumlah': 10.0}),
                Command.create({'product_id': self.obat_by_code['OB08'].id, 'jumlah': 10.0}),
                Command.create({'product_id': self.obat_by_code['OB15'].id, 'jumlah': 10.0}),
            ],
        })

        # Simulasikan eksekusi di luar test runner (current_test = False) seperti klik tombol di browser
        with patch('odoo.modules.module.current_test', False):
            resep.with_user(self.user_farmasi).action_serahkan_obat()

        self.assertEqual(resep.state, 'diserahkan')
        self.assertEqual(resep.picking_id.state, 'done')
        self.assertEqual(self._get_stok_wh('OB01'), 490.0)
        self.assertEqual(self._get_stok_wh('OB02'), 290.0)
        self.assertEqual(self._get_stok_wh('OB08'), 290.0)
        self.assertEqual(self._get_stok_wh('OB15'), 290.0)

        # Uji juga bahwa jika button_validate gagal mengubah state move menjadi 'done',
        # pesan error ke pengguna menyebut nama obat yang bermasalah secara spesifik
        kunjungan_2 = self._create_kunjungan(date(2026, 11, 6))
        resep_gagal = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan_2.id,
            'dokter_id': self.dokter_dr01.id,
            'line_ids': [
                Command.create({'product_id': self.obat_by_code['OB15'].id, 'jumlah': 5.0}),
            ],
        })
        with patch.object(type(self.env['stock.picking']), 'button_validate', return_value=False):
            with self.assertRaises(UserError) as ctx_err:
                resep_gagal.with_user(self.user_farmasi).action_serahkan_obat()
        self.assertIn('Dexamethasone 0,5 mg', str(ctx_err.exception))

