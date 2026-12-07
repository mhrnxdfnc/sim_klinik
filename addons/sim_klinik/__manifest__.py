{
    'name': 'SIM-Klinik (Klinik Sehat Sentosa)',
    'version': '19.0.1.0.0',
    'category': 'Healthcare',
    'summary': 'Sistem Informasi Manajemen Klinik Kesehatan Berbasis Odoo ERP',
    'description': """
Prototipe SIM-Klinik untuk Klinik Sehat Sentosa.
Mencakup:
- Pendaftaran Pasien (res.partner) & Antrean Kunjungan Unik per Dokter per Tanggal (KF-01)
- Riwayat Kunjungan Terurut Terbaru (KF-02)
- Jadwal Praktik & Kuota Dokter (hr.employee, klinik.jadwal.dokter)
    """,
    'author': 'Klinik Sehat Sentosa',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'contacts',
        'hr',
        'stock',
        'sale_management',
        'account',
        'calendar',
        'mail',
        'auth_session_timeout',
    ],
    'data': [
        'security/sim_klinik_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'views/res_partner_views.xml',
        'views/hr_employee_views.xml',
        'views/klinik_jadwal_dokter_views.xml',
        'views/klinik_kunjungan_views.xml',
        'views/klinik_rekam_medis_views.xml',
        'views/klinik_resep_views.xml',
        'views/account_move_views.xml',
        'views/klinik_laporan_views.xml',
        'views/klinik_menus.xml',
    ],
    'installable': True,
    'application': True,
}
