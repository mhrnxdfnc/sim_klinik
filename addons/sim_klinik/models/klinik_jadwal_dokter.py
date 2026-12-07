from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


HARI_SELECTION = [
    ('Senin', 'Senin'),
    ('Selasa', 'Selasa'),
    ('Rabu', 'Rabu'),
    ('Kamis', 'Kamis'),
    ('Jumat', 'Jumat'),
    ('Sabtu', 'Sabtu'),
    ('Minggu', 'Minggu'),
]

WEEKDAY_TO_HARI = {
    0: 'Senin',
    1: 'Selasa',
    2: 'Rabu',
    3: 'Kamis',
    4: 'Jumat',
    5: 'Sabtu',
    6: 'Minggu',
}


class KlinikJadwalDokter(models.Model):
    _name = 'klinik.jadwal.dokter'
    _description = 'Jadwal Praktik Dokter Klinik'
    _order = 'dokter_id, id'

    name = fields.Char(
        string='Nama Jadwal',
        compute='_compute_name',
        store=True,
    )
    dokter_id = fields.Many2one(
        comodel_name='hr.employee',
        string='Dokter',
        required=True,
        ondelete='cascade',
        domain="[('kode_dokter', '!=', False)]",
    )
    kode_dokter = fields.Char(
        related='dokter_id.kode_dokter',
        string='Kode Dokter',
        store=True,
        readonly=True,
    )
    spesialis = fields.Char(
        related='dokter_id.spesialis',
        string='Spesialis',
        readonly=True,
    )
    hari = fields.Selection(
        selection=HARI_SELECTION,
        string='Hari',
        required=True,
        index=True,
    )
    jam_mulai = fields.Float(
        string='Jam Mulai',
        required=True,
        default=8.0,
    )
    jam_selesai = fields.Float(
        string='Jam Selesai',
        required=True,
        default=12.0,
    )
    kuota_antrean = fields.Integer(
        string='Kuota Antrean',
        required=True,
        default=25,
    )
    active = fields.Boolean(
        string='Aktif',
        default=True,
    )

    @api.depends('dokter_id.name', 'dokter_id.kode_dokter', 'hari', 'jam_mulai', 'jam_selesai')
    def _compute_name(self):
        for rec in self:
            dokter_name = rec.dokter_id.name or ''
            kode = rec.dokter_id.kode_dokter or ''
            hari = rec.hari or ''
            jm = f"{int(rec.jam_mulai):02d}:{int(round((rec.jam_mulai % 1) * 60)):02d}"
            js = f"{int(rec.jam_selesai):02d}:{int(round((rec.jam_selesai % 1) * 60)):02d}"
            rec.name = f"[{kode}] {dokter_name} - {hari} ({jm}-{js})" if kode else f"{dokter_name} - {hari} ({jm}-{js})"

    @api.constrains('jam_mulai', 'jam_selesai', 'kuota_antrean')
    def _check_jadwal_validity(self):
        for rec in self:
            if rec.jam_selesai <= rec.jam_mulai:
                raise ValidationError(_('Jam selesai harus lebih besar daripada jam mulai.'))
            if rec.kuota_antrean <= 0:
                raise ValidationError(_('Kuota antrean harus lebih besar dari 0.'))
