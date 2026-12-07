from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    is_dokter = fields.Boolean(
        string='Adalah Dokter',
        readonly=True,
    )
    kode_dokter = fields.Char(
        string='Kode Dokter',
        readonly=True,
    )
    spesialis = fields.Char(
        string='Spesialis',
        readonly=True,
    )


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_dokter = fields.Boolean(
        string='Adalah Dokter',
        default=False,
        index=True,
    )
    kode_dokter = fields.Char(
        string='Kode Dokter',
        copy=False,
        index=True,
        help='Kode unik dokter, misalnya DR01, DR02.',
    )
    spesialis = fields.Char(
        string='Spesialis',
        help='Bidang spesialisasi dokter, misalnya Dokter Umum, Dokter Gigi, KIA / Kebidanan.',
    )
    jadwal_dokter_ids = fields.One2many(
        comodel_name='klinik.jadwal.dokter',
        inverse_name='dokter_id',
        string='Jadwal Praktik',
    )

    _kode_dokter_uniq = models.Constraint(
        'UNIQUE (kode_dokter)',
        'Kode Dokter harus unik.',
    )

    @api.constrains('kode_dokter')
    def _check_kode_dokter_unique(self):
        for emp in self:
            if emp.kode_dokter:
                dup = self.search_count([
                    ('id', '!=', emp.id),
                    ('kode_dokter', '=', emp.kode_dokter),
                ])
                if dup:
                    raise ValidationError(_('Kode Dokter "%s" sudah digunakan.') % emp.kode_dokter)
