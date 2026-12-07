import base64
import binascii
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class KlinikRekamMedis(models.Model):
    _name = 'klinik.rekam.medis'
    _description = 'Rekam Medis Kunjungan Pasien Klinik'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'tanggal desc, id desc'

    name = fields.Char(
        string='No. Rekam Medis Kunjungan',
        compute='_compute_name',
        store=True,
    )
    kunjungan_id = fields.Many2one(
        comodel_name='klinik.kunjungan',
        string='Kunjungan',
        required=False,
        ondelete='cascade',
        index=True,
        tracking=True,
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
        related='kunjungan_id.dokter_id',
        string='Dokter Pemeriksa',
        store=True,
        readonly=True,
    )
    tanggal = fields.Date(
        related='kunjungan_id.tanggal',
        string='Tanggal Pemeriksaan',
        store=True,
        readonly=True,
    )
    status_kunjungan = fields.Selection(
        related='kunjungan_id.state',
        string='Status Kunjungan',
        store=True,
        readonly=True,
    )
    keluhan = fields.Text(
        string='Keluhan Utama',
        required=False,
        tracking=True,
    )
    tekanan_darah = fields.Char(
        string='Tekanan Darah (mmHg)',
        help='Contoh: 120/80 mmHg (opsional)',
    )
    berat_badan = fields.Float(
        string='Berat Badan (kg)',
        help='Berat badan pasien dalam kilogram (opsional)',
    )
    suhu_tubuh = fields.Float(
        string='Suhu Tubuh (°C)',
        help='Suhu tubuh pasien dalam derajat Celcius (opsional)',
    )
    kode_icd10 = fields.Char(
        string='Kode ICD-10',
        tracking=True,
    )
    diagnosa = fields.Text(
        string='Diagnosa',
        required=False,
        tracking=True,
    )
    tindakan = fields.Text(
        string='Tindakan Medis',
    )
    catatan_dokter = fields.Text(
        string='Catatan Dokter',
    )
    berkas_ids = fields.One2many(
        comodel_name='klinik.rekam.medis.berkas',
        inverse_name='rekam_medis_id',
        string='Berkas Lampiran Rekam Medis',
    )
    is_locked = fields.Boolean(
        string='Terkunci',
        compute='_compute_is_locked',
    )

    _kunjungan_uniq = models.Constraint(
        'UNIQUE (kunjungan_id)',
        'Setiap kunjungan hanya boleh memiliki satu rekam medis!',
    )

    @api.depends('kunjungan_id.name', 'no_rm')
    def _compute_name(self):
        for rec in self:
            if rec.kunjungan_id and rec.kunjungan_id.name:
                rec.name = f"RM/{rec.kunjungan_id.name}"
            else:
                rec.name = _('Rekam Medis Baru')

    def _is_user_administrator(self):
        user = self.env.user
        return (
            self.env.su
            or user.has_group('base.group_system')
            or user.has_group('sim_klinik.group_klinik_admin')
        )

    @api.depends('kunjungan_id.state')
    @api.depends_context('uid')
    def _compute_is_locked(self):
        is_admin = self._is_user_administrator()
        for rec in self:
            if is_admin:
                rec.is_locked = False
            else:
                rec.is_locked = rec.kunjungan_id.state != 'diperiksa'

    def _validate_required_rekam_medis_vals(self, vals):
        if not vals.get('kunjungan_id'):
            raise ValidationError(_('Kunjungan wajib dipilih pada rekam medis.'))
        if not vals.get('keluhan') or not str(vals.get('keluhan')).strip():
            raise ValidationError(_('Keluhan pasien wajib diisi pada rekam medis.'))
        if not vals.get('diagnosa') or not str(vals.get('diagnosa')).strip():
            raise ValidationError(_('Diagnosa wajib diisi pada rekam medis.'))

    def _check_kunjungan_state_permission(self, kunjungan, action_label='mengubah'):
        if not kunjungan:
            raise ValidationError(_('Kunjungan wajib dipilih pada rekam medis.'))
        if kunjungan.state == 'diperiksa':
            return
        if kunjungan.state == 'selesai' and self._is_user_administrator():
            return
        if kunjungan.state == 'selesai':
            raise ValidationError(
                _('Rekam medis pada kunjungan "%s" yang sudah berstatus Selesai bersifat terkunci (readonly) dan hanya dapat diubah oleh Administrator.')
                % kunjungan.name
            )
        raise ValidationError(
            _('Rekam medis hanya dapat dibuat atau diubah ketika kunjungan berstatus "Diperiksa" (status kunjungan "%s" saat ini: "%s").')
            % (kunjungan.name, kunjungan.state)
        )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._validate_required_rekam_medis_vals(vals)
            kunjungan = self.env['klinik.kunjungan'].browse(vals['kunjungan_id'])
            self._check_kunjungan_state_permission(kunjungan, action_label='membuat')
            existing = self.search_count([('kunjungan_id', '=', kunjungan.id)])
            if existing:
                raise ValidationError(
                    _('Kunjungan "%s" sudah memiliki data rekam medis. Satu kunjungan hanya boleh memiliki satu rekam medis.')
                    % kunjungan.name
                )
        return super().create(vals_list)

    def write(self, vals):
        for rec in self:
            target_kunjungan = (
                self.env['klinik.kunjungan'].browse(vals['kunjungan_id'])
                if vals.get('kunjungan_id')
                else rec.kunjungan_id
            )
            rec._check_kunjungan_state_permission(target_kunjungan, action_label='mengubah')
        res = super().write(vals)
        for rec in self:
            if not rec.keluhan or not str(rec.keluhan).strip():
                raise ValidationError(_('Keluhan pasien wajib diisi pada rekam medis.'))
            if not rec.diagnosa or not str(rec.diagnosa).strip():
                raise ValidationError(_('Diagnosa wajib diisi pada rekam medis.'))
        return res

    def unlink(self):
        for rec in self:
            rec._check_kunjungan_state_permission(rec.kunjungan_id, action_label='menghapus')
        return super().unlink()


class KlinikRekamMedisBerkas(models.Model):
    _name = 'klinik.rekam.medis.berkas'
    _description = 'Berkas Lampiran Rekam Medis Klinik'
    _order = 'id desc'

    rekam_medis_id = fields.Many2one(
        comodel_name='klinik.rekam.medis',
        string='Rekam Medis',
        required=True,
        ondelete='cascade',
        index=True,
    )
    kunjungan_id = fields.Many2one(
        comodel_name='klinik.kunjungan',
        related='rekam_medis_id.kunjungan_id',
        string='Kunjungan',
        store=True,
        readonly=True,
    )
    name = fields.Char(
        string='Nama Berkas',
        required=True,
    )
    file_name = fields.Char(
        string='Nama File Asli',
    )
    file_data = fields.Binary(
        string='Berkas Lampiran',
        attachment=True,
        required=True,
    )
    ukuran_bytes = fields.Integer(
        string='Ukuran (Bytes)',
        readonly=True,
    )
    ukuran_mb = fields.Float(
        string='Ukuran (MB)',
        digits=(16, 2),
        readonly=True,
    )

    @api.model
    def _get_max_upload_mb(self):
        param_val = self.env['ir.config_parameter'].sudo().get_param('sim_klinik.max_upload_mb', '5')
        try:
            max_mb = float(param_val)
            if max_mb <= 0:
                max_mb = 5.0
        except (ValueError, TypeError):
            max_mb = 5.0
        return max_mb

    @api.model
    def _calculate_binary_size_bytes(self, b64_data):
        """Hitung ukuran byte asli dari konten binary / base64."""
        if not b64_data:
            return 0
        if isinstance(b64_data, bytes):
            raw_str = b64_data
        else:
            raw_str = str(b64_data).encode('ascii', errors='ignore')
        raw_str = raw_str.strip()
        if not raw_str:
            return 0
        try:
            decoded = base64.b64decode(raw_str, validate=False)
            return len(decoded)
        except (binascii.Error, ValueError):
            # Fallback hitung panjang base64
            padding = raw_str.count(b'=')
            return max(0, (len(raw_str) * 3) // 4 - padding)

    def _validate_and_compute_size(self, file_data_val):
        size_bytes = self._calculate_binary_size_bytes(file_data_val)
        max_mb = self._get_max_upload_mb()
        max_bytes = int(max_mb * 1024 * 1024)
        size_mb = size_bytes / (1024.0 * 1024.0)

        if size_bytes > max_bytes:
            size_mb_str = f"{size_mb:.2f}".replace('.', ',')
            max_mb_str = f"{max_mb:.2f}".replace('.', ',') if max_mb % 1 else f"{int(max_mb)}"
            raise ValidationError(
                _('Ukuran berkas rekam medis (%s MB) melebihi batas maksimal yang diizinkan (%s MB).')
                % (size_mb_str, max_mb_str)
            )
        return size_bytes, round(size_mb, 2)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') and vals.get('file_name'):
                vals['name'] = vals['file_name']
            if not vals.get('name'):
                raise ValidationError(_('Nama berkas rekam medis wajib diisi.'))
            if not vals.get('file_data'):
                raise ValidationError(_('Berkas lampiran rekam medis wajib diunggah.'))

            if vals.get('rekam_medis_id'):
                rm = self.env['klinik.rekam.medis'].browse(vals['rekam_medis_id'])
                if rm.exists():
                    rm._check_kunjungan_state_permission(rm.kunjungan_id, action_label='menambah berkas')

            size_bytes, size_mb = self._validate_and_compute_size(vals.get('file_data'))
            vals['ukuran_bytes'] = size_bytes
            vals['ukuran_mb'] = size_mb
        return super().create(vals_list)

    def write(self, vals):
        for rec in self:
            if rec.rekam_medis_id and rec.rekam_medis_id.kunjungan_id:
                rec.rekam_medis_id._check_kunjungan_state_permission(
                    rec.rekam_medis_id.kunjungan_id,
                    action_label='mengubah berkas',
                )
        if 'file_data' in vals:
            if not vals.get('file_data'):
                raise ValidationError(_('Berkas lampiran rekam medis tidak boleh dikosongkan.'))
            size_bytes, size_mb = self._validate_and_compute_size(vals['file_data'])
            vals = dict(vals, ukuran_bytes=size_bytes, ukuran_mb=size_mb)
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.rekam_medis_id and rec.rekam_medis_id.kunjungan_id:
                rec.rekam_medis_id._check_kunjungan_state_permission(
                    rec.rekam_medis_id.kunjungan_id,
                    action_label='menghapus berkas',
                )
        return super().unlink()
