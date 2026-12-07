from collections import defaultdict
from odoo import Command, api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class KlinikResep(models.Model):
    _name = 'klinik.resep'
    _description = 'Resep Obat Kunjungan Pasien Klinik'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'tanggal desc, id desc'

    name = fields.Char(
        string='No. Resep',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Baru'),
    )
    kunjungan_id = fields.Many2one(
        comodel_name='klinik.kunjungan',
        string='Kunjungan',
        required=True,
        ondelete='cascade',
        index=True,
        tracking=True,
    )
    rekam_medis_id = fields.Many2one(
        comodel_name='klinik.rekam.medis',
        related='kunjungan_id.rekam_medis_id',
        string='Rekam Medis',
        store=True,
        readonly=True,
    )
    pasien_id = fields.Many2one(
        comodel_name='res.partner',
        related='kunjungan_id.pasien_id',
        string='Pasien',
        store=True,
        readonly=True,
    )
    no_rm = fields.Char(
        related='kunjungan_id.no_rm',
        string='No. RM',
        store=True,
        readonly=True,
    )
    dokter_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Dokter',
        required=True,
        tracking=True,
        domain="[('kode_dokter', '!=', False)]",
    )
    tanggal = fields.Date(
        related='kunjungan_id.tanggal',
        string='Tanggal Resep',
        store=True,
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('diajukan', 'Diajukan'),
            ('diserahkan', 'Diserahkan'),
            ('dibatalkan', 'Dibatalkan'),
        ],
        string='Status',
        default='draft',
        required=True,
        index=True,
        tracking=True,
    )
    line_ids = fields.One2many(
        comodel_name='klinik.resep.line',
        inverse_name='resep_id',
        string='Daftar Item Obat',
    )
    picking_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Pengeluaran Stok (Picking)',
        readonly=True,
        copy=False,
    )
    total_obat = fields.Float(
        string='Total Biaya Obat',
        compute='_compute_total_obat',
        store=True,
        tracking=True,
    )
    total_jumlah_item = fields.Float(
        string='Total Jumlah Obat Diresepkan',
        compute='_compute_total_obat',
        store=True,
        tracking=True,
    )
    catatan = fields.Text(
        string='Catatan Farmasi',
    )

    @api.depends('line_ids.subtotal', 'line_ids.jumlah')
    def _compute_total_obat(self):
        for rec in self:
            rec.total_obat = sum(rec.line_ids.mapped('subtotal'))
            rec.total_jumlah_item = sum(rec.line_ids.mapped('jumlah'))

    @api.onchange('kunjungan_id')
    def _onchange_kunjungan_id(self):
        if self.kunjungan_id and self.kunjungan_id.dokter_id and not self.dokter_id:
            self.dokter_id = self.kunjungan_id.dokter_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('kunjungan_id') and not vals.get('dokter_id'):
                kunj = self.env['klinik.kunjungan'].browse(vals['kunjungan_id'])
                if kunj.dokter_id:
                    vals['dokter_id'] = kunj.dokter_id.id
            if not vals.get('name') or vals.get('name') == _('Baru'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sim_klinik.resep') or 'RSP-0001'
        return super().create(vals_list)

    def action_ajukan(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError(_('Resep "%s" belum memiliki baris item obat.') % rec.name)
            if rec.state == 'diserahkan':
                raise UserError(_('Resep "%s" sudah diserahkan dan tidak dapat diajukan ulang.') % rec.name)
            rec.state = 'diajukan'

    def action_batal(self):
        for rec in self:
            if rec.state == 'diserahkan':
                raise UserError(_('Resep "%s" yang sudah diserahkan tidak dapat dibatalkan.') % rec.name)
            rec.state = 'dibatalkan'

    def action_set_draft(self):
        for rec in self:
            if rec.state == 'diserahkan':
                raise UserError(_('Resep "%s" yang sudah diserahkan tidak dapat dikembalikan ke draft.') % rec.name)
            rec.state = 'draft'

    def _check_farmasi_permission(self):
        user = self.env.user
        if (
            self.env.su
            or user.has_group('base.group_system')
            or user.has_group('sim_klinik.group_klinik_admin')
            or user.has_group('sim_klinik.group_klinik_farmasi')
        ):
            return
        raise UserError(_('Hanya petugas Farmasi atau Administrator yang berhak menyerahkan obat dan memotong stok.'))

    def _get_warehouse_and_locations(self):
        warehouse = self.env['stock.warehouse'].sudo().search([
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)
        if not warehouse:
            raise UserError(_('Gudang (Warehouse) standar tidak ditemukan di sistem.'))
        stock_location = warehouse.lot_stock_id
        customer_location = self.env.ref('stock.stock_location_customers', raise_if_not_found=False)
        if not customer_location:
            customer_location = self.env['stock.location'].sudo().search([('usage', '=', 'customer')], limit=1)
        picking_type_out = warehouse.out_type_id
        return warehouse, stock_location, customer_location, picking_type_out

    def action_serahkan_obat(self):
        """KF-04 (TC-06, TC-07/BUG031, TC-08):
        1. Pastikan resep belum pernah diserahkan (tidak bisa diserahkan dua kali).
        2. Periksa ketersediaan stok SEMUA baris di WH/Stock lebih dulu. Jika ada satu saja yang kurang,
           tolak seluruh resep dengan UserError berbahasa Indonesia yang menyebut nama obat dan sisa stok,
           dan stok TIDAK berubah.
        3. Jika semua cukup, buat satu stock.picking keluar dengan satu stock.move untuk SETIAP baris resep,
           lalu validasi picking sehingga stok berkurang sebesar jumlah tiap baris.
        """
        self._check_farmasi_permission()
        _warehouse, stock_location, customer_location, picking_type_out = self._get_warehouse_and_locations()

        for rec in self:
            if rec.state == 'diserahkan' or rec.picking_id:
                raise UserError(
                    _('Resep "%s" sudah diserahkan sebelumnya dan tidak dapat diserahkan dua kali!')
                    % rec.name
                )
            if rec.state == 'dibatalkan':
                raise UserError(_('Resep "%s" sudah dibatalkan dan tidak dapat diserahkan.') % rec.name)
            if not rec.line_ids:
                raise UserError(_('Resep "%s" harus memiliki minimal satu baris obat sebelum diserahkan.') % rec.name)

            # 1. Validasi jumlah > 0 dan akumulasi kebutuhan per produk untuk SEMUA baris resep
            needed_by_product = defaultdict(float)
            for line in rec.line_ids:
                if line.jumlah <= 0:
                    raise ValidationError(_('Jumlah obat "%s" pada resep harus lebih besar dari 0.') % line.product_id.display_name)
                needed_by_product[line.product_id] += line.jumlah

            # 2. Periksa ketersediaan stok di WH/Stock untuk SEMUA produk dalam resep terlebih dahulu
            insufficient_items = []
            for product, total_needed in needed_by_product.items():
                available_qty = self.env['stock.quant'].sudo()._get_available_quantity(product, stock_location)
                if available_qty < total_needed:
                    insufficient_items.append(
                        _('%s (dibutuhkan: %s, sisa stok tersedia: %s)')
                        % (product.display_name, int(total_needed) if total_needed.is_integer() else total_needed,
                           int(available_qty) if available_qty.is_integer() else available_qty)
                    )

            if insufficient_items:
                raise UserError(
                    _('Stok obat tidak cukup untuk memproses resep "%s": %s. Seluruh resep ditolak dan stok tidak berubah.')
                    % (rec.name, '; '.join(insufficient_items))
                )

            # 3. Buat satu stock.picking keluar dengan satu stock.move untuk SETIAP baris resep
            move_commands = []
            for line in rec.line_ids:
                move_commands.append(Command.create({
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.jumlah,
                    'quantity': line.jumlah,
                    'product_uom': line.product_id.uom_id.id,
                    'location_id': stock_location.id,
                    'location_dest_id': customer_location.id,
                }))

            picking = self.env['stock.picking'].sudo().create({
                'picking_type_id': picking_type_out.id,
                'partner_id': rec.pasien_id.id if rec.pasien_id else False,
                'origin': f"{rec.name} ({rec.kunjungan_id.name})",
                'location_id': stock_location.id,
                'location_dest_id': customer_location.id,
                'move_ids': move_commands,
            })

            picking.action_confirm()
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
                move.picked = True
            picking.with_context(
                skip_backorder=True,
                cancel_backorder=True,
                skip_sms=True,
                skip_expired=True,
            ).button_validate()

            failed_moves = picking.move_ids.filtered(lambda m: m.state != 'done')
            if picking.state != 'done' or failed_moves:
                target_moves = failed_moves or picking.move_ids
                detail_obat = []
                for m in target_moves:
                    avail = self.env['stock.quant'].sudo()._get_available_quantity(m.product_id, stock_location)
                    detail_obat.append(
                        _('%s (diminta: %s, stok tersedia: %s, status mutasi: %s)')
                        % (
                            m.product_id.display_name,
                            int(m.product_uom_qty) if m.product_uom_qty.is_integer() else m.product_uom_qty,
                            int(avail) if avail.is_integer() else avail,
                            m.state,
                        )
                    )
                raise UserError(
                    _('Gagal memvalidasi pengeluaran stok pada resep "%s" untuk obat berikut: %s.')
                    % (rec.name, '; '.join(detail_obat))
                )

            rec.sudo().write({
                'picking_id': picking.id,
                'state': 'diserahkan',
            })
        return True


class KlinikResepLine(models.Model):
    _name = 'klinik.resep.line'
    _description = 'Baris Item Resep Obat Klinik'
    _order = 'id asc'

    resep_id = fields.Many2one(
        comodel_name='klinik.resep',
        string='Resep',
        required=True,
        ondelete='cascade',
        index=True,
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Obat',
        required=True,
        domain="[('is_storable', '=', True)]",
    )
    kode_obat = fields.Char(
        related='product_id.default_code',
        string='Kode Obat',
        readonly=True,
    )
    jumlah = fields.Float(
        string='Jumlah',
        required=False,
        default=1.0,
    )
    satuan = fields.Char(
        string='Satuan',
        compute='_compute_satuan',
        store=True,
        readonly=False,
    )
    aturan_pakai = fields.Char(
        string='Aturan Pakai',
        help='Contoh: 3x1 tablet sesudah makan',
    )
    harga_satuan = fields.Float(
        related='product_id.list_price',
        string='Harga Satuan',
        readonly=True,
    )
    subtotal = fields.Float(
        string='Subtotal',
        compute='_compute_subtotal',
        store=True,
    )
    stok_tersedia = fields.Float(
        related='product_id.qty_available',
        string='Stok Tersedia',
        readonly=True,
    )

    @api.depends('product_id', 'product_id.satuan_klinik', 'product_id.uom_id.name')
    def _compute_satuan(self):
        for line in self:
            if line.product_id:
                line.satuan = line.product_id.satuan_klinik or line.product_id.uom_id.name or 'unit'
            elif not line.satuan:
                line.satuan = ''

    @api.depends('jumlah', 'harga_satuan')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = (line.jumlah or 0.0) * (line.harga_satuan or 0.0)

    def _validate_jumlah_value(self, jumlah_val):
        if jumlah_val is None or jumlah_val is False or jumlah_val <= 0:
            raise ValidationError(_('Jumlah obat pada resep wajib diisi dan harus lebih besar dari 0.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('product_id'):
                raise ValidationError(_('Obat wajib dipilih pada baris resep.'))
            if 'jumlah' not in vals or vals.get('jumlah') is False or vals.get('jumlah') is None or vals.get('jumlah') <= 0:
                raise ValidationError(_('Jumlah obat pada resep wajib diisi dan harus lebih besar dari 0.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'jumlah' in vals:
            self._validate_jumlah_value(vals.get('jumlah'))
            for line in self:
                old_qty = line.jumlah
                new_qty = vals.get('jumlah')
                if line.resep_id and old_qty != new_qty:
                    line.resep_id.message_post(
                        body=_('Jumlah obat %s diubah dari %s menjadi %s.')
                        % (line.product_id.display_name, old_qty, new_qty)
                    )
        return super().write(vals)

    @api.constrains('jumlah', 'product_id')
    def _check_jumlah_positive(self):
        for line in self:
            if not line.product_id:
                raise ValidationError(_('Obat wajib dipilih pada baris resep.'))
            self._validate_jumlah_value(line.jumlah)
