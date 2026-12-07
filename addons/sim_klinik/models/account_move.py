from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    kunjungan_id = fields.Many2one(
        comodel_name='klinik.kunjungan',
        string='Kunjungan Klinik',
        index=True,
        copy=False,
        ondelete='set null',
    )
    no_rm = fields.Char(
        related='kunjungan_id.no_rm',
        string='No. RM',
        store=True,
        readonly=True,
    )
    dokter_klinik_id = fields.Many2one(
        comodel_name='hr.employee',
        related='kunjungan_id.dokter_id',
        string='Dokter Pemeriksa',
        store=True,
        readonly=True,
    )
    is_member_klinik = fields.Boolean(
        related='partner_id.is_member',
        string='Member Klinik',
        store=True,
        readonly=True,
    )
    subtotal_layanan = fields.Float(
        string='Subtotal Layanan',
        default=0.0,
        readonly=True,
        copy=False,
        tracking=True,
    )
    subtotal_obat = fields.Float(
        string='Subtotal Obat',
        default=0.0,
        readonly=True,
        copy=False,
        tracking=True,
    )
    diskon_member = fields.Float(
        string='Diskon Member (10%)',
        default=0.0,
        readonly=True,
        copy=False,
        tracking=True,
    )
    jumlah_item_resep = fields.Integer(
        string='Jumlah Item Resep',
        default=0,
        readonly=True,
        copy=False,
        tracking=True,
    )
    amount_total = fields.Monetary(
        tracking=True,
    )

    @api.constrains('kunjungan_id', 'state', 'move_type')
    def _check_unique_active_invoice_per_kunjungan(self):
        for move in self:
            if move.kunjungan_id and move.move_type == 'out_invoice' and move.state != 'cancel':
                dup = self.search_count([
                    ('id', '!=', move.id),
                    ('kunjungan_id', '=', move.kunjungan_id.id),
                    ('move_type', '=', 'out_invoice'),
                    ('state', '!=', 'cancel'),
                ])
                if dup:
                    raise ValidationError(
                        _('Kunjungan "%s" sudah memiliki tagihan aktif! Satu kunjungan hanya boleh memiliki satu tagihan aktif.')
                        % move.kunjungan_id.name
                    )
