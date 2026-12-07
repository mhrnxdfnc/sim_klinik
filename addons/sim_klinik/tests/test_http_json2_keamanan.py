from datetime import date, datetime, timedelta
from http import HTTPStatus
from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'sim_klinik')
class TestHttpJson2Keamanan(HttpCase):

    def test_tc13_http_json2_pendaftaran_baca_rekam_medis_ditolak(self):
        """KNF-01 / TC-13 (HTTP / JSON-2 API):
        User Petugas Pendaftaran dengan API key sendiri mencoba membaca `klinik.rekam.medis`
        dan `account.move` lewat endpoint HTTP `POST /json/2/<model>/search_read` ->
        Wajib ditolak dengan HTTP 403 Forbidden dan error `odoo.exceptions.AccessError`.
        """
        user_pendaftaran = new_test_user(
            self.env,
            login='pendaftaran_http_tc13@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_pendaftaran',
            name='Petugas Pendaftaran HTTP TC13',
        )
        user_dokter = new_test_user(
            self.env,
            login='dokter_http_tc13@sehatsentosa.test',
            groups='base.group_user,sim_klinik.group_klinik_dokter',
            name='Dokter HTTP TC13',
        )

        dr = self.env['hr.employee'].sudo().create({
            'name': 'dr. HTTP TC13',
            'is_dokter': True,
            'kode_dokter': 'DR99',
            'spesialis': 'Dokter Umum',
            'user_id': user_dokter.id,
        })
        self.env['klinik.jadwal.dokter'].sudo().create({
            'dokter_id': dr.id,
            'hari': 'Senin',
            'jam_mulai': 8.0,
            'jam_selesai': 12.0,
            'kuota_antrean': 25,
        })
        layanan = self.env['product.product'].sudo().create({
            'name': 'Layanan HTTP TC13',
            'default_code': 'LY99',
            'type': 'service',
            'list_price': 60000.0,
        })
        pasien = self.env['res.partner'].sudo().create({
            'name': 'Pasien HTTP TC13',
            'is_pasien': True,
        })
        kunjungan = self.env['klinik.kunjungan'].sudo().create({
            'pasien_id': pasien.id,
            'dokter_id': dr.id,
            'layanan_id': layanan.id,
            'tanggal': date(2026, 11, 2),
            'state': 'diperiksa',
        })
        self.env['klinik.rekam.medis'].with_user(user_dokter).create({
            'kunjungan_id': kunjungan.id,
            'keluhan': 'Rahasia Medis HTTP',
            'kode_icd10': 'J00',
            'diagnosa': 'Nasofaringitis Akut',
        })

        # Bangkitkan API Key untuk user_pendaftaran
        api_key = self.env['res.users.apikeys'].with_user(user_pendaftaran).sudo()._generate(
            scope='rpc',
            name='tc13_pendaftaran_key',
            expiration_date=datetime.now() + timedelta(days=1),
        )
        headers = {
            'Authorization': f'bearer {api_key}',
            'X-Odoo-Database': self.env.cr.dbname,
            'Content-Type': 'application/json',
        }

        # Panggil POST /json/2/klinik.rekam.medis/search_read dengan API key Petugas Pendaftaran
        res_rm = self.url_open(
            '/json/2/klinik.rekam.medis/search_read',
            data=b'{"domain": [], "fields": ["keluhan", "diagnosa"]}',
            headers=headers,
        )
        self.assertEqual(
            res_rm.status_code,
            HTTPStatus.FORBIDDEN,
            f'Akses JSON-2 ke klinik.rekam.medis oleh Pendaftaran harus ditolak 403, aktual: {res_rm.status_code} ({res_rm.text})',
        )
        body_rm = res_rm.json()
        self.assertEqual(body_rm.get('name'), 'odoo.exceptions.AccessError')

        # Panggil POST /json/2/account.move/search_read dengan API key Petugas Pendaftaran
        res_inv = self.url_open(
            '/json/2/account.move/search_read',
            data=b'{"domain": [], "fields": ["name", "amount_total"]}',
            headers=headers,
        )
        self.assertEqual(
            res_inv.status_code,
            HTTPStatus.FORBIDDEN,
            f'Akses JSON-2 ke account.move oleh Pendaftaran harus ditolak 403, aktual: {res_inv.status_code}',
        )
        body_inv = res_inv.json()
        self.assertEqual(body_inv.get('name'), 'odoo.exceptions.AccessError')
