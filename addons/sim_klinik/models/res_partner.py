from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_pasien = fields.Boolean(
        string='Adalah Pasien',
        default=False,
        index=True,
    )
    jenis_kelamin = fields.Selection(
        selection=[
            ('L', 'Laki-laki'),
            ('P', 'Perempuan'),
        ],
        string='Jenis Kelamin',
    )
    tgl_lahir = fields.Date(
        string='Tanggal Lahir',
    )
    alergi = fields.Text(
        string='Riwayat Alergi',
        default='Tidak ada',
    )
    is_member = fields.Boolean(
        string='Status Member',
        default=False,
    )
    no_member = fields.Char(
        string='Nomor Member',
        copy=False,
    )
    kunjungan_ids = fields.One2many(
        comodel_name='klinik.kunjungan',
        inverse_name='pasien_id',
        string='Riwayat Kunjungan',
    )
    kunjungan_count = fields.Integer(
        string='Jumlah Kunjungan',
        compute='_compute_kunjungan_count',
    )

    _ref_pasien_uniq = models.Constraint(
        'UNIQUE (ref)',
        'Nomor Rekam Medis (No. RM) sudah terdaftar pada pasien lain.',
    )

    @api.depends('kunjungan_ids')
    def _compute_kunjungan_count(self):
        for partner in self:
            partner.kunjungan_count = len(partner.kunjungan_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            is_pasien = vals.get('is_pasien') or self.env.context.get('default_is_pasien')
            if is_pasien:
                vals['is_pasien'] = True
                if not vals.get('ref'):
                    vals['ref'] = self.env['ir.sequence'].next_by_code('sim_klinik.pasien.rm') or 'RM-00001'
            if vals.get('is_member') and not vals.get('no_member'):
                vals['no_member'] = self.env['ir.sequence'].next_by_code('sim_klinik.pasien.member')
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        for partner in self:
            if partner.is_pasien and not partner.ref:
                partner.ref = self.env['ir.sequence'].next_by_code('sim_klinik.pasien.rm') or 'RM-00001'
            if partner.is_member and not partner.no_member:
                partner.no_member = self.env['ir.sequence'].next_by_code('sim_klinik.pasien.member')
        return res

    def unlink(self):
        user = self.env.user
        if (
            not self.env.su
            and not user.has_group('base.group_system')
            and not user.has_group('sim_klinik.group_klinik_admin')
        ):
            raise AccessError(_('Hanya Administrator Klinik yang berhak menghapus data pasien/kontak.'))
        return super().unlink()

    @api.constrains('ref', 'is_pasien')
    def _check_unique_ref_pasien(self):
        for partner in self:
            if partner.ref:
                dup = self.search_count([
                    ('id', '!=', partner.id),
                    ('ref', '=', partner.ref),
                ])
                if dup:
                    raise ValidationError(_('Nomor Rekam Medis (No. RM) "%s" sudah digunakan oleh pasien lain.') % partner.ref)
