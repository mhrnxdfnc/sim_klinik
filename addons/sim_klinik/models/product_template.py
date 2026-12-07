from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_obat = fields.Boolean(
        string='Adalah Obat Klinik',
        default=False,
        index=True,
    )
    satuan_klinik = fields.Char(
        string='Satuan Obat',
        help='Satuan kemasan obat klinik, misalnya tablet, kapsul, sachet, botol.',
    )
    stok_minimal = fields.Float(
        string='Stok Minimal',
        default=0.0,
        help='Batas stok minimum untuk memicu peringatan stok menipis pada daftar obat.',
    )
    stok_tersedia_stored = fields.Float(
        string='Stok Saat Ini',
        default=0.0,
        help='Stok tersedia di lokasi internal (disimpan agar dapat dianalisis pada view pivot dan graph).',
    )
    is_stok_minimum = fields.Boolean(
        string='Di Bawah Stok Minimum',
        compute='_compute_is_stok_minimum',
        search='_search_is_stok_minimum',
    )
    status_stok_label = fields.Char(
        string='Status Stok',
        compute='_compute_is_stok_minimum',
    )

    @api.depends('qty_available', 'stok_minimal', 'is_storable')
    def _compute_is_stok_minimum(self):
        for tmpl in self:
            if tmpl.is_storable and tmpl.stok_minimal > 0 and tmpl.qty_available <= tmpl.stok_minimal:
                tmpl.is_stok_minimum = True
                tmpl.status_stok_label = 'Stok Menipis!'
            else:
                tmpl.is_stok_minimum = False
                tmpl.status_stok_label = 'Aman'

    def _search_is_stok_minimum(self, operator, value):
        warehouse = self.env['stock.warehouse'].sudo().search([
            ('company_id', 'in', [self.env.company.id, False]),
        ], limit=1)
        stock_location = warehouse.lot_stock_id
        products = self.env['product.product'].sudo().search([('is_storable', '=', True)])
        below_tmpl_ids = []
        for prod in products:
            qty = self.env['stock.quant'].sudo()._get_available_quantity(prod, stock_location)
            if prod.stok_minimal > 0 and qty <= prod.stok_minimal:
                below_tmpl_ids.append(prod.product_tmpl_id.id)
        want_below = (
            (operator == '=' and bool(value))
            or (operator == '!=' and not bool(value))
            or (operator == 'in' and True in value)
            or (operator == 'not in' and True not in value)
        )
        if want_below:
            return [('id', 'in', below_tmpl_ids)]
        return [('id', 'not in', below_tmpl_ids)]
