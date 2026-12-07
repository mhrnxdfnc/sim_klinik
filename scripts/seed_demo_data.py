#!/usr/bin/env python3
"""
Skrip pemuat dataset penuh dan user demo (data_seed/staf_peran.csv) ke database sim_klinik.
Password user demo diambil dari variabel lingkungan ODOO_DEMO_USER_PASSWORD atau ODOO_ADMIN_PASSWORD di .env.
"""
import os
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / '.env'


def load_dotenv(env_path: Path) -> dict:
    env_vars = {}
    if env_path.exists():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            env_vars[k.strip()] = v.strip()
    return env_vars


def main():
    env_vars = load_dotenv(ENV_PATH)
    db_name = os.environ.get('ODOO_DB') or env_vars.get('ODOO_DB', 'sim_klinik')
    demo_pw = (
        os.environ.get('ODOO_DEMO_USER_PASSWORD')
        or env_vars.get('ODOO_DEMO_USER_PASSWORD')
        or os.environ.get('ODOO_ADMIN_PASSWORD')
        or env_vars.get('ODOO_ADMIN_PASSWORD', '')
    )

    py_code = (
        "import odoo\n"
        "from odoo.modules.registry import Registry\n"
        "odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf', '--db_host', 'odoo-db', '--db_port', '5432', '--db_user', 'odoo', '--db_password', 'odoo'])\n"
        f"reg = Registry('{db_name}')\n"
        "with reg.cursor() as cr:\n"
        "    env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})\n"
        "    rekap = env['klinik.laporan.ringkasan'].seed_full_dataset(data_seed_dir='/mnt/data_seed', reset_existing=True)\n"
        "    cr.commit()\n"
        "    print('SEEDED_USERS_AND_DATA:', rekap['jumlah_kunjungan'], 'kunjungan, Rp', rekap['total_pendapatan'])\n"
    )
    subprocess.run(
        ['docker', 'exec', '-e', f'ODOO_DEMO_USER_PASSWORD={demo_pw}', 'odoo-19', 'python3', '-c', py_code],
        check=True,
    )


if __name__ == '__main__':
    main()
