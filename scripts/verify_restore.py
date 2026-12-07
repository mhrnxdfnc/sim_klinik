#!/usr/bin/env python3
"""
KNF-04 / TC-16: Skrip verifikasi hasil pemulihan (scripts/verify_restore.py).
Membandingkan jumlah kunjungan, jumlah resep (beserta baris resep), dan jumlah/total tagihan
antara database asli (`sim_klinik`) dan database hasil pemulihan (`sim_klinik_restore`).
Mencatat hasilnya ke `evidence/tc16_hasil.txt` dan `evidence/tc16_backup_restore.txt`.
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = BASE_DIR / 'evidence'
BACKUP_DIR = BASE_DIR / 'backup_sebelum'
SRC_DB = 'sim_klinik'
RESTORE_DB = 'sim_klinik_restore'


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def psql_query(db_name: str, sql: str) -> str:
    return run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', db_name, '-t', '-A', '-c', sql,
    ])


def get_db_metrics(db_name: str) -> dict:
    kunjungan_count = int(psql_query(db_name, "SELECT COUNT(*) FROM klinik_kunjungan;"))
    rekam_medis_count = int(psql_query(db_name, "SELECT COUNT(*) FROM klinik_rekam_medis;"))
    resep_count = int(psql_query(db_name, "SELECT COUNT(*) FROM klinik_resep;"))
    resep_line_count = int(psql_query(db_name, "SELECT COUNT(*) FROM klinik_resep_line;"))
    tagihan_count = int(psql_query(
        db_name,
        "SELECT COUNT(*) FROM account_move WHERE move_type='out_invoice' AND state!='cancel' AND kunjungan_id IS NOT NULL;",
    ))
    tagihan_total = float(psql_query(
        db_name,
        "SELECT COALESCE(SUM(amount_total), 0) FROM account_move WHERE move_type='out_invoice' AND state!='cancel' AND kunjungan_id IS NOT NULL;",
    ))
    return {
        'kunjungan_count': kunjungan_count,
        'rekam_medis_count': rekam_medis_count,
        'resep_count': resep_count,
        'resep_line_count': resep_line_count,
        'tagihan_count': tagihan_count,
        'tagihan_total': tagihan_total,
    }


def ensure_backup_and_restore():
    """Jalankan backup (pg_dump -Fc + filestore) dan restore ke sim_klinik_restore jika belum dijalankan."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dump_file = BACKUP_DIR / f'{SRC_DB}.dump'
    fs_archive = BACKUP_DIR / f'{SRC_DB}_filestore.tar.gz'

    # 1. Backup pg_dump -Fc
    run_cmd(['docker', 'exec', 'odoo-db', 'pg_dump', '-U', 'odoo', '-Fc', SRC_DB, '-f', f'/tmp/{SRC_DB}.dump'])
    run_cmd(['docker', 'cp', f'odoo-db:/tmp/{SRC_DB}.dump', str(dump_file)])
    run_cmd(['docker', 'exec', 'odoo-db', 'rm', '-f', f'/tmp/{SRC_DB}.dump'])

    # 2. Backup filestore
    run_cmd([
        'docker', 'exec', 'odoo-19', 'bash', '-c',
        f'mkdir -p /var/lib/odoo/filestore/{SRC_DB} && tar -czf /tmp/{SRC_DB}_filestore.tar.gz -C /var/lib/odoo/filestore {SRC_DB}',
    ])
    run_cmd(['docker', 'cp', f'odoo-19:/tmp/{SRC_DB}_filestore.tar.gz', str(fs_archive)])
    run_cmd(['docker', 'exec', 'odoo-19', 'rm', '-f', f'/tmp/{SRC_DB}_filestore.tar.gz'])

    # 3. Restore ke database baru sim_klinik_restore
    run_cmd([
        'docker', 'exec', 'odoo-db', 'psql', '-U', 'odoo', '-d', 'postgres', '-c',
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{RESTORE_DB}' AND pid <> pg_backend_pid();",
    ])
    run_cmd(['docker', 'exec', 'odoo-db', 'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS {RESTORE_DB};'])
    run_cmd(['docker', 'exec', 'odoo-db', 'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'CREATE DATABASE {RESTORE_DB} OWNER odoo;'])
    run_cmd(['docker', 'cp', str(dump_file), f'odoo-db:/tmp/{RESTORE_DB}.dump'])
    run_cmd(['docker', 'exec', 'odoo-db', 'pg_restore', '-U', 'odoo', '-d', RESTORE_DB, f'/tmp/{RESTORE_DB}.dump'])
    run_cmd(['docker', 'exec', 'odoo-db', 'rm', '-f', f'/tmp/{RESTORE_DB}.dump'])

    # 4. Restore filestore
    run_cmd(['docker', 'cp', str(fs_archive), f'odoo-19:/tmp/{RESTORE_DB}_filestore.tar.gz'])
    run_cmd([
        'docker', 'exec', '-u', 'root', 'odoo-19', 'bash', '-c',
        f'rm -rf /var/lib/odoo/filestore/{RESTORE_DB} && mkdir -p /var/lib/odoo/filestore/{RESTORE_DB} && '
        f'tar -xzf /tmp/{RESTORE_DB}_filestore.tar.gz -C /var/lib/odoo/filestore/{RESTORE_DB} --strip-components=1 && '
        f'chown -R odoo:odoo /var/lib/odoo/filestore/{RESTORE_DB} && rm -f /tmp/{RESTORE_DB}_filestore.tar.gz',
    ])
    return dump_file.stat().st_size, fs_archive.stat().st_size


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    dump_size, fs_size = ensure_backup_and_restore()

    src_m = get_db_metrics(SRC_DB)
    res_m = get_db_metrics(RESTORE_DB)

    diff_kunjungan = src_m['kunjungan_count'] - res_m['kunjungan_count']
    diff_rm = src_m['rekam_medis_count'] - res_m['rekam_medis_count']
    diff_resep = src_m['resep_count'] - res_m['resep_count']
    diff_resep_line = src_m['resep_line_count'] - res_m['resep_line_count']
    diff_tagihan = src_m['tagihan_count'] - res_m['tagihan_count']
    diff_total = src_m['tagihan_total'] - res_m['tagihan_total']

    passed = (
        src_m['kunjungan_count'] == 38
        and diff_kunjungan == 0
        and diff_rm == 0
        and diff_resep == 0
        and diff_resep_line == 0
        and diff_tagihan == 0
        and diff_total == 0.0
    )

    report = "\n".join([
        "================================================================================",
        "HASIL VERIFIKASI PEMULIHAN CADANGAN TC-16 (KNF-04) - SIM-KLINIK",
        "================================================================================",
        f"Waktu Eksekusi               : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Database Asli                : {SRC_DB}",
        f"Database Hasil Pemulihan     : {RESTORE_DB}",
        f"File Dump Database (-Fc)     : backup_sebelum/{SRC_DB}.dump ({dump_size:,} bytes)",
        f"Arsip Filestore              : backup_sebelum/{SRC_DB}_filestore.tar.gz ({fs_size:,} bytes)",
        "--------------------------------------------------------------------------------",
        f"{'Komponen Data':<28} | {SRC_DB:>15} | {RESTORE_DB:>18} | {'Selisih':>10}",
        "-" * 80,
        f"{'1. Jumlah Kunjungan':<28} | {src_m['kunjungan_count']:>15} | {res_m['kunjungan_count']:>18} | {diff_kunjungan:>10}",
        f"{'2. Jumlah Rekam Medis':<28} | {src_m['rekam_medis_count']:>15} | {res_m['rekam_medis_count']:>18} | {diff_rm:>10}",
        f"{'3. Jumlah Resep (Header)':<28} | {src_m['resep_count']:>15} | {res_m['resep_count']:>18} | {diff_resep:>10}",
        f"{'4. Jumlah Baris Item Resep':<28} | {src_m['resep_line_count']:>15} | {res_m['resep_line_count']:>18} | {diff_resep_line:>10}",
        f"{'5. Jumlah Tagihan (Invoice)':<28} | {src_m['tagihan_count']:>15} | {res_m['tagihan_count']:>18} | {diff_tagihan:>10}",
        f"{'6. Total Nilai Tagihan (Rp)':<28} | {src_m['tagihan_total']:>15,.0f} | {res_m['tagihan_total']:>18,.0f} | {diff_total:>10,.0f}",
        "--------------------------------------------------------------------------------",
        f"STATUS AKHIR TC-16           : {'LULUS (PASS)' if passed else 'GAGAL (FAIL)'}",
        "================================================================================",
    ]) + "\n"

    (EVIDENCE_DIR / 'tc16_hasil.txt').write_text(report, encoding='utf-8')
    (EVIDENCE_DIR / 'tc16_backup_restore.txt').write_text(report, encoding='utf-8')
    print(report)
    if not passed:
        sys.exit(1)


if __name__ == '__main__':
    main()
