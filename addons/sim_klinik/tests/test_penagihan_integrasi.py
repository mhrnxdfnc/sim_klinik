from datetime import date
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestPenagihanIntegrasi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Pastikan IDR aktif dan menjadi mata uang perusahaan
        idr = cls.env['res.currency'].with_context(active_test=False).search([('name', '=', 'IDR')], limit=1)
        if idr:
            idr.active = True
            cls.env.company.currency_id = idr

        # Gudang & lokasi WH/Stock
        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', 'in', [cls.env.company.id, False]),
        ], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id

        # Buat / perbarui produk Layanan sesuai data_seed/layanan.csv
        layanan_data = [
            ('LY01', 'Konsultasi Dokter Umum', 60000.0),
            ('LY02', 'Konsultasi Dokter Gigi', 90000.0),
            ('LY03', 'Pemeriksaan KIA / Kehamilan', 80000.0),
            ('LY04', 'Perawatan Luka Ringan', 75000.0),
            ('LY05', 'Cek Gula Darah', 25000.0),
            ('LY06', 'Surat Keterangan Sehat', 30000.0),
        ]
        cls.layanan_by_code = {}
        for kode, nama, harga in layanan_data:
            prod = cls.env['product.product'].search([('default_code', '=', kode)], limit=1)
            if not prod:
                prod = cls.env['product.product'].create({
                    'default_code': kode,
                    'name': nama,
                    'type': 'service',
                    'list_price': harga,
                })
            else:
                prod.write({'name': nama, 'type': 'service', 'list_price': harga})
            cls.layanan_by_code[kode] = prod

        # Buat / perbarui produk Obat & stok awal di WH/Stock sesuai data_seed/obat.csv
        obat_data = [
            ('OB01', 'Paracetamol 500 mg', 'tablet', 1000.0, 400.0, 500.0, 100.0),
            ('OB02', 'Amoxicillin 500 mg', 'kapsul', 2500.0, 1200.0, 300.0, 60.0),
            ('OB03', 'Ibuprofen 400 mg', 'tablet', 1500.0, 600.0, 250.0, 50.0),
            ('OB08', 'Vitamin C 500 mg', 'tablet', 1200.0, 500.0, 300.0, 60.0),
            ('OB10', 'Ambroxol 30 mg', 'tablet', 1200.0, 450.0, 250.0, 50.0),
            ('OB13', 'Amlodipine 5 mg', 'tablet', 2000.0, 800.0, 220.0, 40.0),
            ('OB14', 'Captopril 25 mg', 'tablet', 1200.0, 450.0, 200.0, 40.0),
            ('OB16', 'Chlorpheniramine 4 mg', 'tablet', 500.0, 150.0, 400.0, 80.0),
            ('OB20', 'Multivitamin Anak', 'botol', 25000.0, 15000.0, 40.0, 8.0),
        ]
        cls.obat_by_code = {}
        for kode, nama, satuan, hj, hp, sa, sm in obat_data:
            prod = cls.env['product.product'].search([('default_code', '=', kode)], limit=1)
            vals = {
                'default_code': kode,
                'name': nama,
                'type': 'consu',
                'is_storable': True,
                'is_obat': True,
                'satuan_klinik': satuan,
                'list_price': hj,
                'standard_price': hp,
                'stok_minimal': sm,
            }
            if not prod:
                prod = cls.env['product.product'].create(vals)
            else:
                prod.write(vals)
            cur = cls.env['stock.quant']._get_available_quantity(prod, cls.stock_location)
            if cur != sa:
                cls.env['stock.quant']._update_available_quantity(prod, cls.stock_location, sa - cur)
            cls.obat_by_code[kode] = prod

        # Buat Dokter DR01..DR04 beserta jadwalnya sesuai data_seed/dokter.csv & jadwal_dokter.csv
        dokter_data = [
            ('DR01', 'dr. Ratna Wulandari', 'Dokter Umum', ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat'], 8.0, 12.0, 25),
            ('DR02', 'dr. Bagas Prakoso', 'Dokter Umum', ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat'], 13.0, 17.0, 25),
            ('DR03', 'drg. Salsabila Nur', 'Dokter Gigi', ['Selasa', 'Kamis', 'Sabtu'], 9.0, 14.0, 15),
            ('DR04', 'dr. Maya Kusumawati', 'KIA / Kebidanan', ['Rabu', 'Jumat'], 14.0, 18.0, 15),
        ]
        cls.dokter_by_code = {}
        for kode, nama, spesialis, hari_list, jm, js, kuota in dokter_data:
            dr = cls.env['hr.employee'].search([('kode_dokter', '=', kode)], limit=1)
            if not dr:
                dr = cls.env['hr.employee'].create({
                    'name': nama,
                    'is_dokter': True,
                    'kode_dokter': kode,
                    'spesialis': spesialis,
                })
            for hari in hari_list:
                existing_j = cls.env['klinik.jadwal.dokter'].search([
                    ('dokter_id', '=', dr.id),
                    ('hari', '=', hari),
                ], limit=1)
                if not existing_j:
                    cls.env['klinik.jadwal.dokter'].create({
                        'dokter_id': dr.id,
                        'hari': hari,
                        'jam_mulai': jm,
                        'jam_selesai': js,
                        'kuota_antrean': kuota,
                    })
            cls.dokter_by_code[kode] = dr

        # Buat Pasien sesuai data_seed/pasien.csv
        cls.pasien_rm00001 = cls._get_or_create_pasien('RM-00001', 'Nur Rahmawati', 'P', False, False)
        cls.pasien_rm00003 = cls._get_or_create_pasien('RM-00003', 'Sari Santoso', 'P', True, 'MBR-001')
        cls.pasien_rm00013 = cls._get_or_create_pasien('RM-00013', 'Budi Hidayat', 'P', False, False)
        cls.pasien_rm00015 = cls._get_or_create_pasien('RM-00015', 'Budi Firmansyah', 'P', True, 'MBR-004')
        cls.pasien_rm00019 = cls._get_or_create_pasien('RM-00019', 'Agus Ramadhan', 'P', False, False)

        # User Farmasi & Kasir
        cls.user_farmasi = new_test_user(
            cls.env,
            login='farmasi_uji_tagihan',
            groups='base.group_user,sim_klinik.group_klinik_farmasi',
        )
        cls.user_kasir = new_test_user(
            cls.env,
            login='kasir_uji_tagihan',
            groups='base.group_user,sim_klinik.group_klinik_kasir',
        )

    @classmethod
    def _get_or_create_pasien(cls, no_rm, nama, jk, is_member, no_member):
        partner = cls.env['res.partner'].search([('ref', '=', no_rm)], limit=1)
        vals = {
            'ref': no_rm,
            'name': nama,
            'is_pasien': True,
            'jenis_kelamin': jk,
            'is_member': is_member,
            'no_member': no_member,
        }
        if not partner:
            return cls.env['res.partner'].create(vals)
        partner.write(vals)
        return partner

    def _get_stok_wh(self, kode_obat: str) -> float:
        prod = self.obat_by_code[kode_obat]
        prod.invalidate_recordset(['qty_available'])
        return self.env['stock.quant']._get_available_quantity(prod, self.stock_location)

    def test_tc09_tagihan_pasien_non_member(self):
        """KF-05 / TC-09: Tagihan pasien non-member (RM-00001) untuk resep 3 item di TC-07
        (OB01 x 10 = Rp10.000, OB02 x 15 = Rp37.500, OB08 x 10 = Rp12.000 -> obat Rp59.500) + LY01 (Rp60.000).
        Ekspektasi: Subtotal Rp119.500; diskon Rp0; total Rp119.500 (tanpa baris diskon).
        """
        kunjungan = self.env['klinik.kunjungan'].create({
            'pasien_id': self.pasien_rm00001.id,
            'dokter_id': self.dokter_by_code['DR01'].id,
            'layanan_id': self.layanan_by_code['LY01'].id,
            'tanggal': date(2026, 11, 2),
            'state': 'diperiksa',
        })
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_by_code['DR01'].id,
            'line_ids': [
                Command.create({'product_id': self.obat_by_code['OB01'].id, 'jumlah': 10.0}),
                Command.create({'product_id': self.obat_by_code['OB02'].id, 'jumlah': 15.0}),
                Command.create({'product_id': self.obat_by_code['OB08'].id, 'jumlah': 10.0}),
            ],
        })
        resep.with_user(self.user_farmasi).action_serahkan_obat()
        kunjungan.action_set_selesai()

        # Kasir membuat tagihan
        kunjungan.with_user(self.user_kasir).action_buat_tagihan()
        tagihan = kunjungan.move_id

        self.assertTrue(tagihan, 'Tagihan harus terbentuk dan terhubung ke kunjungan.')
        self.assertEqual(tagihan.move_type, 'out_invoice')
        self.assertEqual(tagihan.state, 'posted')
        self.assertEqual(tagihan.subtotal_layanan, 60000.0)
        self.assertEqual(tagihan.subtotal_obat, 59500.0)
        self.assertEqual(tagihan.diskon_member, 0.0)
        self.assertEqual(tagihan.amount_total, 119500.0)
        self.assertEqual(len(tagihan.invoice_line_ids), 4, 'Non-member hanya boleh punya 4 baris (1 layanan + 3 obat, tanpa baris diskon).')

        # Pastikan satu kunjungan hanya boleh punya satu tagihan aktif
        with self.assertRaises(UserError):
            kunjungan.with_user(self.user_kasir).action_buat_tagihan()

    def test_tc10_tagihan_pasien_member_diskon_10_persen(self):
        """KF-05 / TC-10 (BUG037): Tagihan pasien member (RM-00003 / MBR-001) untuk resep dan layanan yang sama dengan TC-09.
        Ekspektasi: Subtotal Rp119.500; satu baris negatif 'Diskon Member 10%' = -Rp11.950; diskon Rp11.950; total Rp107.550.
        """
        kunjungan = self.env['klinik.kunjungan'].create({
            'pasien_id': self.pasien_rm00003.id,
            'dokter_id': self.dokter_by_code['DR01'].id,
            'layanan_id': self.layanan_by_code['LY01'].id,
            'tanggal': date(2026, 11, 3),
            'state': 'diperiksa',
        })
        resep = self.env['klinik.resep'].create({
            'kunjungan_id': kunjungan.id,
            'dokter_id': self.dokter_by_code['DR01'].id,
            'line_ids': [
                Command.create({'product_id': self.obat_by_code['OB01'].id, 'jumlah': 10.0}),
                Command.create({'product_id': self.obat_by_code['OB02'].id, 'jumlah': 15.0}),
                Command.create({'product_id': self.obat_by_code['OB08'].id, 'jumlah': 10.0}),
            ],
        })
        resep.with_user(self.user_farmasi).action_serahkan_obat()
        kunjungan.action_set_selesai()

        # Kasir membuat tagihan
        kunjungan.with_user(self.user_kasir).action_buat_tagihan()
        tagihan = kunjungan.move_id

        self.assertTrue(tagihan)
        self.assertEqual(tagihan.subtotal_layanan, 60000.0)
        self.assertEqual(tagihan.subtotal_obat, 59500.0)
        self.assertEqual(tagihan.diskon_member, 11950.0)
        self.assertEqual(tagihan.amount_total, 107550.0)

        # Pastikan ada satu baris 'Diskon Member 10%' dengan price_unit = -11950
        baris_diskon = tagihan.invoice_line_ids.filtered(lambda l: l.name == 'Diskon Member 10%')
        self.assertEqual(len(baris_diskon), 1, 'Harus ada tepat satu baris Diskon Member 10%.')
        self.assertEqual(baris_diskon.price_unit, -11950.0)
        self.assertEqual(baris_diskon.price_subtotal, -11950.0)

    def test_tc11_integrasi_alur_penuh_pendaftaran_rekam_medis_resep_stok_tagihan_pembayaran(self):
        """KNF-03 / TC-11: Alur penuh pendaftaran, kunjungan, rekam medis, resep, stok, tagihan, pembayaran
        pada 5 kunjungan dari data_seed/kunjungan.csv (KJ-0001, KJ-0005, KJ-0008, KJ-0017, KJ-0025)
        dan verifikasi kesesuaiannya terhadap data_seed/tagihan_ekspektasi.csv.
        """
        skenario_5_kunjungan = [
            {
                'kode_kj': 'KJ-0001',
                'tanggal': date(2026, 11, 2),
                'pasien': self.pasien_rm00019,  # Non-member
                'dokter': self.dokter_by_code['DR01'],
                'layanan': self.layanan_by_code['LY06'],  # 30.000
                'keluhan': 'Gatal dan kemerahan kulit',
                'icd10': 'L30.9',
                'diagnosa': 'Dermatitis',
                'resep_items': [],
                'exp_subtotal_layanan': 30000.0,
                'exp_subtotal_obat': 0.0,
                'exp_diskon': 0.0,
                'exp_total': 30000.0,
                'exp_jml_item': 0,
            },
            {
                'kode_kj': 'KJ-0005',
                'tanggal': date(2026, 11, 3),
                'pasien': self.pasien_rm00015,  # Member MBR-004
                'dokter': self.dokter_by_code['DR03'],
                'layanan': self.layanan_by_code['LY02'],  # 90.000
                'keluhan': 'Gigi berlubang dan nyeri',
                'icd10': 'K02.9',
                'diagnosa': 'Karies gigi',
                'resep_items': [('OB03', 10.0), ('OB02', 10.0)],  # 15.000 + 25.000 = 40.000
                'exp_subtotal_layanan': 90000.0,
                'exp_subtotal_obat': 40000.0,
                'exp_diskon': 13000.0,
                'exp_total': 117000.0,
                'exp_jml_item': 2,
            },
            {
                'kode_kj': 'KJ-0008',
                'tanggal': date(2026, 11, 4),
                'pasien': self.pasien_rm00013,  # Non-member
                'dokter': self.dokter_by_code['DR04'],
                'layanan': self.layanan_by_code['LY03'],  # 80.000
                'keluhan': 'Kontrol kehamilan',
                'icd10': 'Z34.9',
                'diagnosa': 'Pemeriksaan kehamilan normal',
                'resep_items': [('OB08', 20.0), ('OB20', 1.0)],  # 24.000 + 25.000 = 49.000
                'exp_subtotal_layanan': 80000.0,
                'exp_subtotal_obat': 49000.0,
                'exp_diskon': 0.0,
                'exp_total': 129000.0,
                'exp_jml_item': 2,
            },
            {
                'kode_kj': 'KJ-0017',
                'tanggal': date(2026, 11, 9),
                'pasien': self.pasien_rm00015,  # Member MBR-004
                'dokter': self.dokter_by_code['DR02'],
                'layanan': self.layanan_by_code['LY01'],  # 60.000
                'keluhan': 'Kontrol tekanan darah',
                'icd10': 'I10',
                'diagnosa': 'Hipertensi',
                'resep_items': [('OB14', 19.0), ('OB13', 15.0)],  # 22.800 + 30.000 = 52.800
                'exp_subtotal_layanan': 60000.0,
                'exp_subtotal_obat': 52800.0,
                'exp_diskon': 11280.0,
                'exp_total': 101520.0,
                'exp_jml_item': 2,
            },
            {
                'kode_kj': 'KJ-0025',
                'tanggal': date(2026, 11, 12),
                'pasien': self.pasien_rm00003,  # Member MBR-001
                'dokter': self.dokter_by_code['DR02'],
                'layanan': self.layanan_by_code['LY01'],  # 60.000
                'keluhan': 'Batuk pilek 3 hari',
                'icd10': 'J06.9',
                'diagnosa': 'ISPA',
                'resep_items': [('OB10', 5.0), ('OB08', 15.0), ('OB16', 18.0)],  # 6.000 + 18.000 + 9.000 = 33.000
                'exp_subtotal_layanan': 60000.0,
                'exp_subtotal_obat': 33000.0,
                'exp_diskon': 9300.0,
                'exp_total': 83700.0,
                'exp_jml_item': 3,
            },
        ]

        stok_awal_map = {kode: self._get_stok_wh(kode) for kode in self.obat_by_code}
        total_dipakai_map = {kode: 0.0 for kode in self.obat_by_code}

        for item in skenario_5_kunjungan:
            # 1. Pendaftaran & Kunjungan
            kunjungan = self.env['klinik.kunjungan'].create({
                'name': item['kode_kj'],
                'pasien_id': item['pasien'].id,
                'dokter_id': item['dokter'].id,
                'layanan_id': item['layanan'].id,
                'tanggal': item['tanggal'],
            })
            self.assertEqual(kunjungan.state, 'menunggu')

            # 2. Mulai Pemeriksaan & Isi Rekam Medis
            kunjungan.action_set_diperiksa()
            rm = self.env['klinik.rekam.medis'].create({
                'kunjungan_id': kunjungan.id,
                'keluhan': item['keluhan'],
                'kode_icd10': item['icd10'],
                'diagnosa': item['diagnosa'],
            })
            self.assertEqual(kunjungan.rekam_medis_id, rm)

            # 3. Resep & Penyerahan Obat Farmasi (jika ada item resep)
            if item['resep_items']:
                resep = self.env['klinik.resep'].create({
                    'kunjungan_id': kunjungan.id,
                    'dokter_id': item['dokter'].id,
                    'line_ids': [
                        Command.create({
                            'product_id': self.obat_by_code[kode_ob].id,
                            'jumlah': qty,
                        })
                        for kode_ob, qty in item['resep_items']
                    ],
                })
                resep.action_ajukan()
                resep.with_user(self.user_farmasi).action_serahkan_obat()
                self.assertEqual(resep.state, 'diserahkan')
                for kode_ob, qty in item['resep_items']:
                    total_dipakai_map[kode_ob] += qty

            # 4. Selesaikan Kunjungan & Buat Tagihan
            kunjungan.action_set_selesai()
            kunjungan.with_user(self.user_kasir).action_buat_tagihan()
            tagihan = kunjungan.move_id

            self.assertEqual(tagihan.subtotal_layanan, item['exp_subtotal_layanan'], f"Selisih subtotal_layanan pada {item['kode_kj']}")
            self.assertEqual(tagihan.subtotal_obat, item['exp_subtotal_obat'], f"Selisih subtotal_obat pada {item['kode_kj']}")
            self.assertEqual(tagihan.diskon_member, item['exp_diskon'], f"Selisih diskon_member pada {item['kode_kj']}")
            self.assertEqual(tagihan.amount_total, item['exp_total'], f"Selisih total_tagihan pada {item['kode_kj']}")
            self.assertEqual(tagihan.jumlah_item_resep, item['exp_jml_item'], f"Selisih jumlah_item_resep pada {item['kode_kj']}")

            # 5. Pembayaran memakai register payment standar
            self.env['account.payment.register'].with_context(
                active_model='account.move',
                active_ids=tagihan.ids,
            ).create({
                'payment_date': item['tanggal'],
            })._create_payments()

            self.assertIn(
                tagihan.payment_state,
                ('paid', 'in_payment'),
                f"Status pembayaran tagihan {item['kode_kj']} harus paid/in_payment, aktual: {tagihan.payment_state}",
            )

        # 6. Verifikasi konsistensi pengurangan stok lintas modul
        for kode_ob, dipakai in total_dipakai_map.items():
            self.assertEqual(
                self._get_stok_wh(kode_ob),
                stok_awal_map[kode_ob] - dipakai,
                f"Stok akhir obat {kode_ob} harus berkurang tepat sebesar {dipakai}.",
            )
