import csv
import os
from datetime import date
from pathlib import Path
from odoo import Command, api, fields, models, _


class KlinikLaporanRingkasan(models.TransientModel):
    _name = 'klinik.laporan.ringkasan'
    _description = 'Ringkasan Laporan Kunjungan, Stok, dan Transaksi Klinik (KF-06)'

    tanggal_mulai = fields.Date(
        string='Tanggal Mulai',
        default=lambda self: date(2026, 11, 1),
    )
    tanggal_selesai = fields.Date(
        string='Tanggal Selesai',
        default=lambda self: date(2026, 11, 30),
    )
    tanggal_referensi = fields.Date(
        string='Tanggal Hari Ini (KPI)',
        default=lambda self: fields.Date.context_today(self),
    )
    # 4 Kartu KPI Dashboard Klinik
    kpi_kunjungan_hari_ini = fields.Integer(
        string='Kunjungan Hari Ini',
        compute='_compute_ringkasan',
    )
    kpi_antrean_aktif = fields.Integer(
        string='Antrean Aktif',
        compute='_compute_ringkasan',
    )
    kpi_obat_dibawah_minimum = fields.Integer(
        string='Obat di Bawah Minimum',
        compute='_compute_ringkasan',
    )
    kpi_pendapatan_hari_ini = fields.Float(
        string='Pendapatan Hari Ini (Rp)',
        compute='_compute_ringkasan',
    )

    total_kunjungan = fields.Integer(
        string='Total Kunjungan',
        compute='_compute_ringkasan',
    )
    total_kunjungan_selesai = fields.Integer(
        string='Kunjungan Selesai',
        compute='_compute_ringkasan',
    )
    total_tagihan_count = fields.Integer(
        string='Jumlah Tagihan',
        compute='_compute_ringkasan',
    )
    total_subtotal_layanan = fields.Float(
        string='Total Pendapatan Layanan (Rp)',
        compute='_compute_ringkasan',
    )
    total_subtotal_obat = fields.Float(
        string='Total Pendapatan Obat (Rp)',
        compute='_compute_ringkasan',
    )
    total_diskon_member = fields.Float(
        string='Total Diskon Member (Rp)',
        compute='_compute_ringkasan',
    )
    total_pendapatan_bersih = fields.Float(
        string='Total Pendapatan Bersih (Rp)',
        compute='_compute_ringkasan',
    )
    total_jenis_obat = fields.Integer(
        string='Jumlah Jenis Obat',
        compute='_compute_ringkasan',
    )
    total_obat_stok_minimum = fields.Integer(
        string='Obat Stok Menipis',
        compute='_compute_ringkasan',
    )

    @api.depends('tanggal_mulai', 'tanggal_selesai', 'tanggal_referensi')
    def _compute_ringkasan(self):
        for rec in self:
            tgl_ref = rec.tanggal_referensi or fields.Date.context_today(rec)
            kj_hari_ini = self.env['klinik.kunjungan'].sudo().search([
                ('tanggal', '=', tgl_ref),
                ('state', '!=', 'dibatalkan'),
            ])
            rec.kpi_kunjungan_hari_ini = len(kj_hari_ini)

            antrean_aktif = self.env['klinik.kunjungan'].sudo().search([
                ('state', 'in', ('menunggu', 'diperiksa')),
            ])
            rec.kpi_antrean_aktif = len(antrean_aktif)

            moves_hari_ini = self.env['account.move'].sudo().search([
                ('move_type', '=', 'out_invoice'),
                ('kunjungan_id', '!=', False),
                ('state', '!=', 'cancel'),
                ('invoice_date', '=', tgl_ref),
            ])
            rec.kpi_pendapatan_hari_ini = sum(moves_hari_ini.mapped('amount_total'))

            domain_kj = []
            if rec.tanggal_mulai:
                domain_kj.append(('tanggal', '>=', rec.tanggal_mulai))
            if rec.tanggal_selesai:
                domain_kj.append(('tanggal', '<=', rec.tanggal_selesai))

            kunjungans = self.env['klinik.kunjungan'].sudo().search(domain_kj)
            rec.total_kunjungan = len(kunjungans)
            rec.total_kunjungan_selesai = len(kunjungans.filtered(lambda k: k.state == 'selesai'))

            moves = kunjungans.mapped('move_id').filtered(
                lambda m: m.move_type == 'out_invoice' and m.state != 'cancel'
            )
            rec.total_tagihan_count = len(moves)
            rec.total_subtotal_layanan = sum(moves.mapped('subtotal_layanan'))
            rec.total_subtotal_obat = sum(moves.mapped('subtotal_obat'))
            rec.total_diskon_member = sum(moves.mapped('diskon_member'))
            rec.total_pendapatan_bersih = sum(moves.mapped('amount_total'))

            obats = self.env['product.product'].sudo().search([('is_obat', '=', True)])
            rec.total_jenis_obat = len(obats)
            below_min_count = len(obats.filtered(lambda p: p.is_stok_minimum))
            rec.total_obat_stok_minimum = below_min_count
            rec.kpi_obat_dibawah_minimum = below_min_count

    def action_buka_laporan_kunjungan(self):
        return self.env.ref('sim_klinik.action_klinik_laporan_kunjungan').read()[0]

    def action_buka_laporan_stok_minimum(self):
        action = self.env.ref('sim_klinik.action_klinik_laporan_stok').read()[0]
        action['context'] = {'search_default_filter_dibawah_minimum': 1}
        return action

    def action_buka_laporan_transaksi(self):
        return self.env.ref('sim_klinik.action_klinik_laporan_transaksi').read()[0]

    @api.model
    def get_rekap_laporan_klinik(self, tanggal_mulai=False, tanggal_selesai=False):
        """KF-06 / TC-12: Hitung rekapitulasi laporan kunjungan, stok akhir per kode obat, dan transaksi pendapatan."""
        domain_kj = []
        if tanggal_mulai:
            domain_kj.append(('tanggal', '>=', tanggal_mulai))
        if tanggal_selesai:
            domain_kj.append(('tanggal', '<=', tanggal_selesai))

        kunjungans = self.env['klinik.kunjungan'].sudo().search(domain_kj, order='name asc')
        moves = kunjungans.mapped('move_id').filtered(
            lambda m: m.move_type == 'out_invoice' and m.state != 'cancel'
        )

        warehouse = self.env['stock.warehouse'].sudo().search([
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)
        stock_location = warehouse.lot_stock_id

        obats = self.env['product.product'].sudo().search([('is_obat', '=', True)], order='default_code asc')
        stok_akhir_by_code = {}
        for ob in obats:
            ob.invalidate_recordset(['qty_available'])
            qty = self.env['stock.quant'].sudo()._get_available_quantity(ob, stock_location)
            stok_akhir_by_code[ob.default_code] = qty

        tagihan_by_kunjungan = {}
        for kj in kunjungans:
            mv = kj.move_id
            tagihan_by_kunjungan[kj.name] = {
                'nomor_antrean': kj.nomor_antrean,
                'kode_dokter': kj.kode_dokter,
                'tanggal': str(kj.tanggal),
                'jam_daftar': kj.jam_daftar,
                'subtotal_layanan': mv.subtotal_layanan if mv else 0.0,
                'subtotal_obat': mv.subtotal_obat if mv else 0.0,
                'member': 'Ya' if kj.pasien_id.is_member else 'Tidak',
                'diskon_member': mv.diskon_member if mv else 0.0,
                'total_tagihan': mv.amount_total if mv else 0.0,
                'jumlah_item_resep': mv.jumlah_item_resep if mv else 0,
            }

        return {
            'jumlah_kunjungan': len(kunjungans),
            'total_subtotal_layanan': sum(moves.mapped('subtotal_layanan')),
            'total_subtotal_obat': sum(moves.mapped('subtotal_obat')),
            'total_diskon_member': sum(moves.mapped('diskon_member')),
            'total_pendapatan': sum(moves.mapped('amount_total')),
            'stok_akhir_by_code': stok_akhir_by_code,
            'tagihan_by_kunjungan': tagihan_by_kunjungan,
        }

    @api.model
    def seed_full_dataset(self, data_seed_dir=None, reset_existing=True):
        """Muat seluruh data_seed/*.csv (pasien, dokter, jadwal, layanan, obat, staf_peran,
        38 kunjungan, 38 rekam medis, 33 item resep, serah obat farmasi, dan 38 tagihan).
        """
        if data_seed_dir:
            seed_path = Path(data_seed_dir)
        else:
            candidates = [
                Path('/mnt/data_seed'),
                Path(__file__).resolve().parents[3] / 'data_seed',
                Path(__file__).resolve().parents[4] / 'data_seed',
            ]
            seed_path = next((p for p in candidates if p.exists()), candidates[0])

        def read_csv_file(filename):
            fpath = seed_path / filename
            with fpath.open('r', encoding='utf-8') as f:
                return list(csv.DictReader(f))

        # Pastikan IDR aktif
        idr = self.env['res.currency'].with_context(active_test=False).sudo().search([('name', '=', 'IDR')], limit=1)
        if idr:
            idr.active = True
            self.env.company.sudo().currency_id = idr

        warehouse = self.env['stock.warehouse'].sudo().search([
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)
        stock_location = warehouse.lot_stock_id

        if reset_existing:
            # Bersihkan transaksi kunjungan/resep/tagihan klinik sebelumnya agar perhitungan TC-12 bersih
            existing_kj = self.env['klinik.kunjungan'].sudo().search([])
            existing_moves = existing_kj.mapped('move_ids')
            for mv in existing_moves:
                if mv.state == 'posted':
                    mv.button_draft()
                if mv.state != 'cancel':
                    mv.button_cancel()
            existing_moves.unlink()
            self.env['klinik.resep'].sudo().search([]).unlink()
            self.env['klinik.rekam.medis'].sudo().search([]).unlink()
            existing_kj.unlink()
            self.env['klinik.antrean.counter'].sudo().search([]).unlink()

        # 1. Seed Layanan (layanan.csv)
        layanan_by_code = {}
        for row in read_csv_file('layanan.csv'):
            kode = row['kode'].strip()
            prod = self.env['product.product'].sudo().search([('default_code', '=', kode)], limit=1)
            vals = {
                'default_code': kode,
                'name': row['nama'].strip(),
                'type': 'service',
                'list_price': float(row['harga']),
            }
            if not prod:
                prod = self.env['product.product'].sudo().create(vals)
            else:
                prod.sudo().write(vals)
            layanan_by_code[kode] = prod

        # 2. Seed Obat & Reset Stok Awal di WH/Stock (obat.csv)
        obat_by_code = {}
        for row in read_csv_file('obat.csv'):
            kode = row['kode'].strip()
            prod = self.env['product.product'].sudo().search([('default_code', '=', kode)], limit=1)
            vals = {
                'default_code': kode,
                'name': row['nama'].strip(),
                'type': 'consu',
                'is_storable': True,
                'is_obat': True,
                'satuan_klinik': row['satuan'].strip(),
                'list_price': float(row['harga_jual']),
                'standard_price': float(row['harga_pokok']),
                'stok_minimal': float(row['stok_minimal']),
            }
            if not prod:
                prod = self.env['product.product'].sudo().create(vals)
            else:
                prod.sudo().write(vals)

            target_qty = float(row['stok_awal'])
            cur_qty = self.env['stock.quant'].sudo()._get_available_quantity(prod, stock_location)
            if cur_qty != target_qty:
                self.env['stock.quant'].sudo()._update_available_quantity(prod, stock_location, target_qty - cur_qty)
            prod.sudo().write({'stok_tersedia_stored': target_qty})
            obat_by_code[kode] = prod

        # 3. Seed Staf & Peran Pengguna (staf_peran.csv) dengan password dari environment variable
        demo_password = (
            os.environ.get('ODOO_DEMO_USER_PASSWORD')
            or os.environ.get('ODOO_ADMIN_PASSWORD')
        )
        peran_to_group_xmlid = {
            'Petugas Pendaftaran': 'sim_klinik.group_klinik_pendaftaran',
            'Dokter': 'sim_klinik.group_klinik_dokter',
            'Farmasi': 'sim_klinik.group_klinik_farmasi',
            'Kasir': 'sim_klinik.group_klinik_kasir',
            'Administrator': 'sim_klinik.group_klinik_admin',
        }
        all_klinik_groups = [
            self.env.ref(xmlid) for xmlid in peran_to_group_xmlid.values()
        ]
        group_user = self.env.ref('base.group_user')

        for row in read_csv_file('staf_peran.csv'):
            login = row['login'].strip()
            nama = row['nama'].strip()
            peran = row['peran'].strip()
            target_group = self.env.ref(peran_to_group_xmlid[peran])
            user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
            group_cmds = [Command.link(group_user.id), Command.link(target_group.id)]
            for grp in all_klinik_groups:
                if grp.id != target_group.id:
                    group_cmds.append(Command.unlink(grp.id))
            user_vals = {
                'name': nama,
                'login': login,
                'email': login,
                'group_ids': group_cmds,
            }
            if demo_password:
                user_vals['password'] = demo_password
            if not user:
                user = self.env['res.users'].sudo().create(user_vals)
            else:
                write_vals = {'name': nama, 'group_ids': group_cmds}
                if demo_password:
                    write_vals['password'] = demo_password
                user.sudo().write(write_vals)

        # 4. Seed Dokter (dokter.csv) & Jadwal Dokter (jadwal_dokter.csv)
        dokter_by_code = {}
        for row in read_csv_file('dokter.csv'):
            kode = row['kode'].strip()
            login = row['login'].strip()
            user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
            dr = self.env['hr.employee'].sudo().search([('kode_dokter', '=', kode)], limit=1)
            vals = {
                'name': row['nama'].strip(),
                'is_dokter': True,
                'kode_dokter': kode,
                'spesialis': row['spesialis'].strip(),
                'work_email': login,
                'user_id': user.id if user else False,
            }
            if not dr:
                dr = self.env['hr.employee'].sudo().create(vals)
            else:
                dr.sudo().write(vals)
            dokter_by_code[kode] = dr

        for row in read_csv_file('jadwal_dokter.csv'):
            dr = dokter_by_code[row['kode_dokter'].strip()]
            hari = row['hari'].strip()
            jm_parts = [int(x) for x in row['jam_mulai'].strip().split(':')]
            js_parts = [int(x) for x in row['jam_selesai'].strip().split(':')]
            jm = jm_parts[0] + (jm_parts[1] / 60.0)
            js = js_parts[0] + (js_parts[1] / 60.0)
            kuota = int(row['kuota_antrean'])
            jadwal = self.env['klinik.jadwal.dokter'].sudo().search([
                ('dokter_id', '=', dr.id),
                ('hari', '=', hari),
            ], limit=1)
            vals = {
                'dokter_id': dr.id,
                'hari': hari,
                'jam_mulai': jm,
                'jam_selesai': js,
                'kuota_antrean': kuota,
                'active': True,
            }
            if not jadwal:
                self.env['klinik.jadwal.dokter'].sudo().create(vals)
            else:
                jadwal.sudo().write(vals)

        # 5. Seed Pasien (pasien.csv)
        pasien_by_rm = {}
        for row in read_csv_file('pasien.csv'):
            no_rm = row['no_rm'].strip()
            pasien = self.env['res.partner'].sudo().search([('ref', '=', no_rm)], limit=1)
            vals = {
                'ref': no_rm,
                'name': row['nama'].strip(),
                'is_pasien': True,
                'jenis_kelamin': row['jk'].strip(),
                'tgl_lahir': row['tgl_lahir'].strip(),
                'phone': row['telepon'].strip(),
                'street': row['alamat'].strip(),
                'alergi': row['alergi'].strip(),
                'is_member': row['member'].strip() == 'Ya',
                'no_member': row['no_member'].strip() or False,
            }
            if not pasien:
                pasien = self.env['res.partner'].sudo().create(vals)
            else:
                pasien.sudo().write(vals)
            pasien_by_rm[no_rm] = pasien

        # 6. Seed Kunjungan (kunjungan.csv), Rekam Medis (rekam_medis.csv), Resep (resep_item.csv), & Tagihan
        rm_by_kj = {row['id_kunjungan'].strip(): row for row in read_csv_file('rekam_medis.csv')}
        resep_lines_by_kj = {}
        for row in read_csv_file('resep_item.csv'):
            resep_lines_by_kj.setdefault(row['id_kunjungan'].strip(), []).append(row)

        kunjungan_rows = sorted(
            read_csv_file('kunjungan.csv'),
            key=lambda r: (r['tanggal'].strip(), r['jam_daftar'].strip(), r['id'].strip()),
        )
        kunjungan_by_code = {}
        for row in kunjungan_rows:
            kode_kj = row['id'].strip()
            pasien = pasien_by_rm[row['no_rm'].strip()]
            dokter = dokter_by_code[row['kode_dokter'].strip()]
            layanan = layanan_by_code[row['kode_layanan'].strip()]

            kj = self.env['klinik.kunjungan'].sudo().create({
                'name': kode_kj,
                'tanggal': row['tanggal'].strip(),
                'jam_daftar': row['jam_daftar'].strip(),
                'pasien_id': pasien.id,
                'dokter_id': dokter.id,
                'layanan_id': layanan.id,
                'state': 'menunggu',
            })
            kj.sudo().action_set_diperiksa()

            rm_row = rm_by_kj.get(kode_kj)
            if rm_row:
                self.env['klinik.rekam.medis'].sudo().create({
                    'kunjungan_id': kj.id,
                    'keluhan': rm_row['keluhan'].strip(),
                    'kode_icd10': rm_row['kode_icd10'].strip(),
                    'diagnosa': rm_row['diagnosa'].strip(),
                })

            r_items = resep_lines_by_kj.get(kode_kj, [])
            if r_items:
                resep = self.env['klinik.resep'].sudo().create({
                    'kunjungan_id': kj.id,
                    'dokter_id': dokter.id,
                    'line_ids': [
                        Command.create({
                            'product_id': obat_by_code[item['kode_obat'].strip()].id,
                            'jumlah': float(item['jumlah']),
                        })
                        for item in r_items
                    ],
                })
                resep.sudo().action_ajukan()
                resep.sudo().action_serahkan_obat()

            kj.sudo().action_set_selesai()
            kj.sudo().action_buat_tagihan()
            kunjungan_by_code[kode_kj] = kj

        for ob in obat_by_code.values():
            qty_akhir = self.env['stock.quant'].sudo()._get_available_quantity(ob, stock_location)
            ob.sudo().write({'stok_tersedia_stored': qty_akhir})

        return self.get_rekap_laporan_klinik()
