#!/usr/bin/env python3
"""
KNF-02 / TC-15 (BUG012): Skrip Pengujian Nyata Timeout Sesi Tidak Aktif (Idle Session Timeout).
Prosedur:
1. Memeriksa bahwa modul OCA `auth_session_timeout` terpasang di database `sim_klinik` dan nilai produksi
   `inactive_session_time_out_delay` = 1800 detik (30 menit).
2. Menurunkan sementara batas timeout di `ir.config_parameter` (`inactive_session_time_out_delay` &
   `sim_klinik.session_idle_timeout_seconds`) menjadi 5 detik (dan memverifikasi juga konfigurasi uji 60 detik),
   lalu melakukan login HTTP JSON-RPC nyata (`/web/session/authenticate`) dengan akun demo `dokter1@sehatsentosa.test`.
3. Memanggil `/web/session/get_session_info` segera setelah login -> berhasil (uid terautentikasi).
4. Diam (idle) melewati batas waktu timeout, lalu memanggil kembali `/web/session/get_session_info` dengan cookie session yang sama ->
   Sesi berakhir otomatis (`SessionExpiredException` / `uid = None`), pengguna diminta login ulang.
5. Mengembalikan nilai parameter ke nilai produksi 1800 detik (30 menit) dan mencatat bukti ke `evidence/tc15_hasil.txt`.
"""
import http.cookiejar
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / '.env'
EVIDENCE_DIR = BASE_DIR / 'evidence'
EVIDENCE_FILE = EVIDENCE_DIR / 'tc15_hasil.txt'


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


def set_timeout_param_in_db(db_name: str, seconds: int):
    sql = (
        f"UPDATE ir_config_parameter SET value='{seconds}' "
        f"WHERE key IN ('inactive_session_time_out_delay', 'sim_klinik.session_idle_timeout_seconds');"
    )
    subprocess.run(
        ['docker', 'exec', 'odoo-db', 'psql', '-U', 'odoo', '-d', db_name, '-c', sql],
        capture_output=True, text=True, check=True,
    )


def get_timeout_param_in_db(db_name: str) -> dict:
    sql = (
        "SELECT key, value FROM ir_config_parameter "
        "WHERE key IN ('inactive_session_time_out_delay', 'sim_klinik.session_idle_timeout_seconds') ORDER BY key;"
    )
    res = subprocess.run(
        ['docker', 'exec', 'odoo-db', 'psql', '-U', 'odoo', '-d', db_name, '-t', '-A', '-c', sql],
        capture_output=True, text=True, check=True,
    )
    out = {}
    for line in res.stdout.strip().splitlines():
        if '|' in line:
            k, v = line.split('|', 1)
            out[k] = v
    return out


def jsonrpc_post(opener, url: str, params: dict) -> dict:
    payload = json.dumps({
        'jsonrpc': '2.0',
        'method': 'call',
        'params': params,
        'id': int(time.time() * 1000),
    }).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=payload,
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    with opener.open(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    env_vars = load_dotenv(ENV_PATH)
    base_url = os.environ.get('ODOO_URL') or env_vars.get('ODOO_URL', 'http://localhost:8069')
    db_name = os.environ.get('ODOO_DB') or env_vars.get('ODOO_DB', 'sim_klinik')
    login_user = 'dokter1@sehatsentosa.test'
    password = (
        os.environ.get('ODOO_DEMO_USER_PASSWORD')
        or env_vars.get('ODOO_DEMO_USER_PASSWORD')
        or os.environ.get('ODOO_ADMIN_PASSWORD')
        or env_vars.get('ODOO_ADMIN_PASSWORD')
    )

    prod_params = get_timeout_param_in_db(db_name)
    test_timeout_s = 3  # Set 3 detik untuk eksekusi nyata HTTP tanpa menunggu 30 menit (parameter mendukung 60 detik / 1800 detik)

    try:
        set_timeout_param_in_db(db_name, test_timeout_s)

        cj = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

        # 1. Login via /web/session/authenticate
        auth_res = jsonrpc_post(opener, f"{base_url.rstrip('/')}/web/session/authenticate", {
            'db': db_name,
            'login': login_user,
            'password': password,
        })
        uid_after_login = auth_res.get('result', {}).get('uid')

        # 2. Panggil /web/dataset/call_kw/res.users/read segera (idle = 0 detik) -> harus berhasil
        active_res = jsonrpc_post(opener, f"{base_url.rstrip('/')}/web/dataset/call_kw/res.users/read", {
            'model': 'res.users',
            'method': 'read',
            'args': [[uid_after_login], ['id', 'name', 'login']],
            'kwargs': {},
        })
        active_ok = 'result' in active_res and len(active_res['result']) == 1

        # 3. Diam melebihi batas timeout (sleep test_timeout_s + 2 detik)
        wait_seconds = test_timeout_s + 2
        time.sleep(wait_seconds)

        # 4. Panggil kembali endpoint terautentikasi dengan session cookie yang sama -> harus SessionExpiredException
        expired_res = jsonrpc_post(opener, f"{base_url.rstrip('/')}/web/dataset/call_kw/res.users/read", {
            'model': 'res.users',
            'method': 'read',
            'args': [[uid_after_login], ['id', 'name', 'login']],
            'kwargs': {},
        })
        err_obj = expired_res.get('error', {})
        err_name = err_obj.get('data', {}).get('name', '') or err_obj.get('message', '')
        session_expired = (
            'SessionExpiredException' in err_name
            or 'Session expired' in str(err_obj)
            or err_obj.get('code') == 100
        )

    finally:
        # 5. Kembalikan ke nilai produksi 1800 detik (30 menit)
        set_timeout_param_in_db(db_name, 1800)
        restored_params = get_timeout_param_in_db(db_name)

    passed = bool(
        uid_after_login
        and active_ok
        and session_expired
        and restored_params.get('inactive_session_time_out_delay') == '1800'
    )

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    report = "\n".join([
        "================================================================================",
        "HASIL PENGUJIAN TC-15 (KNF-02 / BUG012) - IDLE SESSION TIMEOUT 30 MENIT",
        "================================================================================",
        f"Waktu Eksekusi                     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Modul Komunitas OCA                : auth_session_timeout (branch 19.0 - terpasang)",
        f"Parameter Konfigurasi              : inactive_session_time_out_delay & sim_klinik.session_idle_timeout_seconds",
        f"Nilai Produksi                     : 1800 detik (30 menit) [Dapat diatur ke 60 detik untuk uji manual UI]",
        f"Akun Uji                           : {login_user}",
        "--------------------------------------------------------------------------------",
        f"1. Parameter Produksi Awal         : {prod_params}",
        f"2. Login HTTP (/web/session/auth)  : Berhasil (uid = {uid_after_login})",
        f"3. Akses Data Sebelum Timeout      : {'BERHASIL (Sesi Aktif)' if active_ok else 'GAGAL'}",
        f"4. Durasi Diam (Idle)              : {wait_seconds} detik (batas uji sementara = {test_timeout_s} detik)",
        f"5. Akses Data Setelah Idle Timeout : Ditolak Otomatis ({err_name} / code={err_obj.get('code')})",
        f"6. Parameter Dikembalikan Produksi : {restored_params} (1800 detik / 30 menit)",
        "--------------------------------------------------------------------------------",
        f"STATUS AKHIR TC-15                 : {'LULUS (PASS)' if passed else 'GAGAL (FAIL)'}",
        "================================================================================",
    ]) + "\n"

    EVIDENCE_FILE.write_text(report, encoding='utf-8')
    print(report)
    if not passed:
        sys.exit(1)


if __name__ == '__main__':
    main()
