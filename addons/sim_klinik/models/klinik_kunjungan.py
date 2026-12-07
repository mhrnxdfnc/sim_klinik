from datetime import datetime
from odoo import Command, api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .klinik_jadwal_dokter import WEEKDAY_TO_HARI


class KlinikAntreanCounter(models.Model):
    _name = 'klinik.antrean.counter'
    _description = 'Penghitung Nomor Antrean Dokter Harian (Atomik)'

    dokter_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Dokter',
        required=True,
        ondelete='cascade',
        index=True,
    )
    tanggal = fields.Date(
        string='Tanggal',
        required=True,
        index=True,
    )
    last_number = fields.Integer(
        string='Nomor Terakhir',
        required=True,
        default=0,
    )

    _dokter_tanggal_uniq = models.Constraint(
        'UNIQUE (dokter_id, tanggal)',
        'Counter antrean hanya boleh satu baris per dokter per tanggal.',
    )


class KlinikKunjungan(models.Model):
    _name = 'klinik.kunjungan'
    _description = 'Kunjungan dan Antrean Pasien Klinik'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'tanggal desc, jam_daftar desc, id desc'

    name = fields.Char(
        string='No. Kunjungan',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Baru'),
    )
    pasien_id = fields.Many2one(
        comodel_name='res.partner',
        string='Pasien',
        required=False,
        index=True,
        tracking=True,
        domain="[('is_pasien', '=', True)]",
    )
    no_rm = fields.Char(
        related='pasien_id.ref',
        string='No. RM',
        store=True,
        readonly=True,
    )
    is_member = fields.Boolean(
        related='pasien_id.is_member',
        string='Member',
        store=True,
        readonly=True,
    )
    dokter_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Dokter',
        required=False,
        index=True,
        tracking=True,
        domain="[('kode_dokter', '!=', False)]",
    )
    kode_dokter = fields.Char(
        related='dokter_id.kode_dokter',
        string='Kode Dokter',
        store=True,
        readonly=True,
    )
    layanan_id = fields.Many2one(
        comodel_name='product.product',
        string='Layanan Medis',
        required=False,
        tracking=True,
        domain="[('type', '=', 'service')]",
    )
    harga_layanan = fields.Float(
        related='layanan_id.list_price',
        string='Tarif Layanan',
        readonly=True,
    )
    tanggal = fields.Date(
        string='Tanggal Kunjungan',
        required=True,
        default=fields.Date.context_today,
        index=True,
        tracking=True,
    )
    jam_daftar = fields.Char(
        string='Jam Daftar',
        required=True,
        default=lambda self: datetime.now().strftime('%H:%M:%S'),
    )
    jadwal_id = fields.Many2one(
        comodel_name='klinik.jadwal.dokter',
        string='Jadwal Dokter',
        compute='_compute_jadwal_id',
        store=True,
    )
    no_urut = fields.Integer(
        string='Nomor Urut',
        readonly=True,
        copy=False,
    )
    nomor_antrean = fields.Char(
        string='Nomor Antrean',
        readonly=True,
        copy=False,
        index=True,
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('menunggu', 'Menunggu'),
            ('diperiksa', 'Diperiksa'),
            ('selesai', 'Selesai'),
            ('dibatalkan', 'Dibatalkan'),
        ],
        string='Status',
        default='menunggu',
        required=True,
        index=True,
        tracking=True,
    )
    catatan = fields.Text(
        string='Catatan Pendaftaran',
    )
    rekam_medis_ids = fields.One2many(
        comodel_name='klinik.rekam.medis',
        inverse_name='kunjungan_id',
        string='Daftar Rekam Medis',
    )
    rekam_medis_id = fields.Many2one(
        comodel_name='klinik.rekam.medis',
        string='Rekam Medis',
        compute='_compute_rekam_medis_id',
        store=True,
    )
    resep_ids = fields.One2many(
        comodel_name='klinik.resep',
        inverse_name='kunjungan_id',
        string='Daftar Resep Obat',
    )
    resep_count = fields.Integer(
        string='Jumlah Resep',
        compute='_compute_resep_count',
    )
    move_ids = fields.One2many(
        comodel_name='account.move',
        inverse_name='kunjungan_id',
        string='Daftar Tagihan',
    )
    move_id = fields.Many2one(
        comodel_name='account.move',
        string='Tagihan (Invoice)',
        compute='_compute_move_id',
        store=True,
        copy=False,
    )
    move_count = fields.Integer(
        string='Jumlah Tagihan',
        compute='_compute_move_id',
        store=True,
    )
    payment_state = fields.Selection(
        related='move_id.payment_state',
        string='Status Pembayaran',
        readonly=True,
    )
    amount_total_tagihan = fields.Monetary(
        related='move_id.amount_total',
        string='Total Tagihan',
        currency_field='currency_id',
        readonly=True,
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Mata Uang',
        default=lambda self: self.env.company.currency_id,
    )

    _antrean_dokter_tanggal_uniq = models.Constraint(
        'UNIQUE (dokter_id, tanggal, nomor_antrean)',
        'Nomor antrean harus unik untuk setiap dokter pada tanggal yang sama!',
    )

    @api.depends('move_ids', 'move_ids.state', 'move_ids.move_type')
    def _compute_move_id(self):
        for rec in self:
            active_moves = rec.move_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state != 'cancel')
            rec.move_id = active_moves[:1].id if active_moves else False
            rec.move_count = len(active_moves)

    def _check_kasir_permission(self):
        user = self.env.user
        if (
            self.env.su
            or user.has_group('base.group_system')
            or user.has_group('sim_klinik.group_klinik_admin')
            or user.has_group('sim_klinik.group_klinik_kasir')
        ):
            return
        raise UserError(_('Hanya petugas Kasir atau Administrator yang berhak membuat tagihan kunjungan.'))

    def action_buat_tagihan(self):
        """KF-05 (TC-09, TC-10/BUG037, TC-11):
        Buat tagihan (account.move out_invoice) untuk kunjungan yang sudah berstatus 'selesai':
        - Baris 1: layanan kunjungan (product jasa) tanpa pajak
        - Satu baris untuk setiap item resep yang sudah berstatus 'diserahkan' (harga jual obat) tanpa pajak
        - Jika pasien member: tambahkan SATU baris 'Diskon Member 10%' bernilai negatif = -round(subtotal * 0.10)
        - Jika bukan member: tidak ada baris diskon
        - Satu kunjungan hanya boleh punya satu tagihan aktif.
        """
        self._check_kasir_permission()
        for rec in self:
            if rec.state != 'selesai':
                raise UserError(
                    _('Tagihan hanya dapat dibuat untuk kunjungan yang sudah berstatus "Selesai" (status kunjungan "%s" saat ini: "%s").')
                    % (rec.name, rec.state)
                )

            existing_active = self.env['account.move'].sudo().search([
                ('kunjungan_id', '=', rec.id),
                ('move_type', '=', 'out_invoice'),
                ('state', '!=', 'cancel'),
            ], limit=1)
            if existing_active:
                raise UserError(
                    _('Kunjungan "%s" sudah memiliki tagihan aktif (%s). Satu kunjungan hanya boleh memiliki satu tagihan aktif!')
                    % (rec.name, existing_active.name)
                )

            # Pastikan mata uang IDR aktif
            idr = self.env['res.currency'].with_context(active_test=False).sudo().search([('name', '=', 'IDR')], limit=1)
            if idr and not idr.active:
                idr.active = True
            currency = idr or self.env.company.currency_id

            # Ambil jurnal penjualan standar
            sale_journal = self.env['account.journal'].sudo().search([
                ('type', '=', 'sale'),
                ('company_id', '=', self.env.company.id),
            ], limit=1)
            if not sale_journal:
                raise UserError(_('Jurnal Penjualan (type=sale) belum tersedia pada perusahaan ini.'))

            invoice_lines = []
            # 1. Baris layanan kunjungan
            harga_layanan = float(rec.layanan_id.list_price or 0.0)
            subtotal_layanan = harga_layanan
            invoice_lines.append(Command.create({
                'product_id': rec.layanan_id.id,
                'name': rec.layanan_id.display_name,
                'quantity': 1.0,
                'price_unit': harga_layanan,
                'tax_ids': [Command.clear()],
            }))

            # 2. Satu baris per item resep yang sudah berstatus 'diserahkan'
            subtotal_obat = 0.0
            jumlah_item_resep = 0
            resep_diserahkan = rec.resep_ids.filtered(lambda r: r.state == 'diserahkan')
            for resep in resep_diserahkan:
                for rline in resep.line_ids:
                    harga_obat = float(rline.product_id.list_price or 0.0)
                    qty_obat = float(rline.jumlah or 0.0)
                    subtotal_obat += round(harga_obat * qty_obat)
                    jumlah_item_resep += 1
                    invoice_lines.append(Command.create({
                        'product_id': rline.product_id.id,
                        'name': f"{rline.product_id.display_name} ({resep.name})",
                        'quantity': qty_obat,
                        'price_unit': harga_obat,
                        'tax_ids': [Command.clear()],
                    }))

            subtotal = subtotal_layanan + subtotal_obat
            diskon_member = 0.0
            if rec.pasien_id.is_member:
                diskon_member = float(round(subtotal * 0.10))
                if diskon_member > 0:
                    invoice_lines.append(Command.create({
                        'name': 'Diskon Member 10%',
                        'quantity': 1.0,
                        'price_unit': -diskon_member,
                        'tax_ids': [Command.clear()],
                    }))

            move_vals = {
                'move_type': 'out_invoice',
                'partner_id': rec.pasien_id.id,
                'journal_id': sale_journal.id,
                'currency_id': currency.id,
                'invoice_date': rec.tanggal or fields.Date.context_today(self),
                'invoice_origin': rec.name,
                'kunjungan_id': rec.id,
                'subtotal_layanan': subtotal_layanan,
                'subtotal_obat': subtotal_obat,
                'diskon_member': diskon_member,
                'jumlah_item_resep': jumlah_item_resep,
                'invoice_line_ids': invoice_lines,
            }
            move = self.env['account.move'].sudo().create(move_vals)
            move.action_post()
            rec.sudo()._compute_move_id()
            rec.sudo().message_post(
                body=_('Tagihan %s telah dibuat dengan total Rp%s.')
                % (move.name, f"{move.amount_total:,.0f}".replace(',', '.'))
            )

        if len(self) == 1 and self.move_id:
            return self.action_open_tagihan()
        return True

    def action_register_payment_kunjungan(self):
        """Pembayaran memakai wizard register payment standar Odoo (account.payment.register)."""
        self.ensure_one()
        self._check_kasir_permission()
        if not self.move_id:
            raise UserError(_('Kunjungan "%s" belum memiliki tagihan.') % self.name)
        if self.move_id.state == 'draft':
            self.move_id.sudo().action_post()
        return self.move_id.action_register_payment()

    def action_open_tagihan(self):
        self.ensure_one()
        if not self.move_id:
            raise UserError(_('Kunjungan "%s" belum memiliki tagihan aktif.') % self.name)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Tagihan Kunjungan'),
            'res_model': 'account.move',
            'res_id': self.move_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.depends('resep_ids')
    def _compute_resep_count(self):
        for rec in self:
            rec.resep_count = len(rec.resep_ids)

    def action_open_resep(self):
        self.ensure_one()
        if self.resep_ids:
            if len(self.resep_ids) == 1:
                return {
                    'type': 'ir.actions.act_window',
                    'name': _('Resep Obat'),
                    'res_model': 'klinik.resep',
                    'res_id': self.resep_ids[0].id,
                    'view_mode': 'form',
                    'target': 'current',
                }
            return {
                'type': 'ir.actions.act_window',
                'name': _('Resep Obat'),
                'res_model': 'klinik.resep',
                'view_mode': 'list,form',
                'domain': [('kunjungan_id', '=', self.id)],
                'context': {
                    'default_kunjungan_id': self.id,
                    'default_dokter_id': self.dokter_id.id,
                },
                'target': 'current',
            }
        return {
            'type': 'ir.actions.act_window',
            'name': _('Buat Resep Obat'),
            'res_model': 'klinik.resep',
            'view_mode': 'form',
            'context': {
                'default_kunjungan_id': self.id,
                'default_dokter_id': self.dokter_id.id,
            },
            'target': 'current',
        }

    @api.depends('rekam_medis_ids')
    def _compute_rekam_medis_id(self):
        for rec in self:
            rec.rekam_medis_id = rec.rekam_medis_ids[:1].id if rec.rekam_medis_ids else False

    def action_open_rekam_medis(self):
        self.ensure_one()
        if self.rekam_medis_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Rekam Medis'),
                'res_model': 'klinik.rekam.medis',
                'res_id': self.rekam_medis_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        return {
            'type': 'ir.actions.act_window',
            'name': _('Buat Rekam Medis'),
            'res_model': 'klinik.rekam.medis',
            'view_mode': 'form',
            'context': {
                'default_kunjungan_id': self.id,
            },
            'target': 'current',
        }

    @api.depends('dokter_id', 'tanggal')
    def _compute_jadwal_id(self):
        for rec in self:
            if rec.dokter_id and rec.tanggal:
                hari = WEEKDAY_TO_HARI.get(rec.tanggal.weekday())
                jadwal = self.env['klinik.jadwal.dokter'].search([
                    ('dokter_id', '=', rec.dokter_id.id),
                    ('hari', '=', hari),
                    ('active', '=', True),
                ], limit=1)
                rec.jadwal_id = jadwal.id if jadwal else False
            else:
                rec.jadwal_id = False

    def _validate_required_fields_vals(self, vals):
        if not vals.get('pasien_id'):
            raise ValidationError(_('Pasien wajib diisi pada pendaftaran kunjungan.'))
        if not vals.get('dokter_id'):
            raise ValidationError(_('Dokter wajib diisi pada pendaftaran kunjungan.'))
        if not vals.get('layanan_id'):
            raise ValidationError(_('Layanan medis wajib diisi pada pendaftaran kunjungan.'))

    def _next_nomor_antrean_atomic(self, dokter, tanggal):
        """Bangkitkan nomor antrean unik per (dokter, tanggal) dengan penguncian baris atomik di PostgreSQL."""
        hari = WEEKDAY_TO_HARI.get(tanggal.weekday())
        jadwal = self.env['klinik.jadwal.dokter'].search([
            ('dokter_id', '=', dokter.id),
            ('hari', '=', hari),
            ('active', '=', True),
        ], limit=1)
        if not jadwal:
            raise ValidationError(
                _('Dokter %s tidak memiliki jadwal praktik pada hari %s (%s).')
                % (dokter.name, hari, tanggal)
            )

        # Upsert atomik pada tabel klinik_antrean_counter dengan row-level lock PostgreSQL
        self.env.cr.execute(
            """
            INSERT INTO klinik_antrean_counter (dokter_id, tanggal, last_number, create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 1, %s, NOW(), %s, NOW())
            ON CONFLICT (dokter_id, tanggal)
            DO UPDATE SET
                last_number = klinik_antrean_counter.last_number + 1,
                write_uid = EXCLUDED.write_uid,
                write_date = NOW()
            RETURNING last_number
            """,
            (dokter.id, tanggal, self.env.uid, self.env.uid),
        )
        next_num = self.env.cr.fetchone()[0]

        if next_num > jadwal.kuota_antrean:
            raise ValidationError(
                _('Kuota antrean untuk dokter %s pada hari %s (%s) sudah penuh (maksimal %d pasien).')
                % (dokter.name, hari, tanggal, jadwal.kuota_antrean)
            )

        prefix = dokter.kode_dokter or f"DR{dokter.id:02d}"
        nomor_antrean = f"{prefix}-{next_num:03d}"
        return next_num, nomor_antrean

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._validate_required_fields_vals(vals)
            if not vals.get('tanggal'):
                vals['tanggal'] = fields.Date.context_today(self)
            tanggal_val = fields.Date.to_date(vals['tanggal'])
            dokter = self.env['hr.employee'].browse(vals['dokter_id'])

            if not vals.get('nomor_antrean'):
                no_urut, nomor_antrean = self._next_nomor_antrean_atomic(dokter, tanggal_val)
                vals['no_urut'] = no_urut
                vals['nomor_antrean'] = nomor_antrean

            if not vals.get('name') or vals.get('name') == _('Baru'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sim_klinik.kunjungan') or 'KJ-0001'

        return super().create(vals_list)

    @api.constrains('pasien_id', 'dokter_id', 'layanan_id', 'tanggal')
    def _check_kunjungan_constraints(self):
        for rec in self:
            if not rec.pasien_id:
                raise ValidationError(_('Pasien wajib diisi pada pendaftaran kunjungan.'))
            if not rec.dokter_id:
                raise ValidationError(_('Dokter wajib diisi pada pendaftaran kunjungan.'))
            if not rec.layanan_id:
                raise ValidationError(_('Layanan medis wajib diisi pada pendaftaran kunjungan.'))
            if rec.tanggal and rec.dokter_id:
                hari = WEEKDAY_TO_HARI.get(rec.tanggal.weekday())
                jadwal = self.env['klinik.jadwal.dokter'].search([
                    ('dokter_id', '=', rec.dokter_id.id),
                    ('hari', '=', hari),
                    ('active', '=', True),
                ], limit=1)
                if not jadwal:
                    raise ValidationError(
                        _('Dokter %s tidak memiliki jadwal praktik pada hari %s (%s).')
                        % (rec.dokter_id.name, hari, rec.tanggal)
                    )

    def write(self, vals):
        # Dokter hanya boleh mengubah status (state) atau catatan pada kunjungan, tidak boleh mengubah pasien/dokter/layanan
        user = self.env.user
        if (
            not self.env.su
            and not user.has_group('base.group_system')
            and not user.has_group('sim_klinik.group_klinik_admin')
            and not user.has_group('sim_klinik.group_klinik_pendaftaran')
            and user.has_group('sim_klinik.group_klinik_dokter')
        ):
            allowed_dokter_keys = {'state', 'catatan'}
            disallowed = set(vals.keys()) - allowed_dokter_keys
            if disallowed:
                raise AccessError(
                    _('Peran Dokter hanya diizinkan memperbarui status pemeriksaan pada kunjungan (tidak diizinkan mengubah field: %s).')
                    % ', '.join(sorted(disallowed))
                )
        return super().write(vals)

    def action_set_draft(self):
        self.write({'state': 'draft'})

    def action_set_menunggu(self):
        self.write({'state': 'menunggu'})

    def action_set_diperiksa(self):
        self.write({'state': 'diperiksa'})

    def action_set_selesai(self):
        self.write({'state': 'selesai'})

    def action_set_dibatalkan(self):
        self.write({'state': 'dibatalkan'})
