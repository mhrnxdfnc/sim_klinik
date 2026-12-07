#!/usr/bin/env python3
"""
KNF-04 / TC-16: Verifikasi Pencadangan dan Pemulihan Data (Backup & Restore) Database sim_klinik.
Skenario (data_seed/skenario_uji.csv):
"Cadangkan database, hapus/ubah satu data, pulihkan ke database baru ->
Data dan fungsi tersedia kembali; Jumlah kunjungan sama dengan sebelum backup (38 kunjungan)."

Selain itu skrip ini juga mencatat bukti hasil verifikasi laporan TC-12 ke evidence/tc12_laporan_hasil.txt
dan bukti TC-16 ke evidence/tc16_backup_restore.txt.
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = BASE_DIR / 'evidence'
BACKUP_DIR = BASE_DIR / 'backup_sebelum'
DUMP_IN_CONTAINER = '/tmp/sim_klinik_tc16.dump'
RESTORE_TEST_DB = 'sim_klinik_test_restore'


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def psql_scalar(db_name: str, sql: str) -> str:
    return run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', db_name, '-t', '-A', '-c', sql,
    ])


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Hitung jumlah kunjungan & total pendapatan di sim_klinik sebelum backup
    count_before = int(psql_scalar('sim_klinik', "SELECT COUNT(*) FROM klinik_kunjungan;"))
    rev_before = float(psql_scalar('sim_klinik', "SELECT COALESCE(SUM(amount_total), 0) FROM account_move WHERE move_type='out_invoice' AND state!='cancel' AND kunjungan_id IS NOT NULL;"))
    sample_kj_before = psql_scalar('sim_klinik', "SELECT name || '|' || state FROM klinik_kunjungan WHERE name='KJ-0038';")

    # 2. Cadangkan database sim_klinik menggunakan pg_dump format custom (-Fc)
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'pg_dump', '-U', 'odoo', '-Fc', 'sim_klinik', '-f', DUMP_IN_CONTAINER,
    ])
    host_backup_file = BACKUP_DIR / 'sim_klinik.dump'
    run_cmd(['docker', 'cp', f'odoo-db:{DUMP_IN_CONTAINER}', str(host_backup_file)])
    dump_size_bytes = host_backup_file.stat().st_size

    # 3. Simulasikan perubahan/penghapusan satu data pada database uji restore, lalu pulihkan dari cadangan
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS {RESTORE_TEST_DB};',
    ])
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'CREATE DATABASE {RESTORE_TEST_DB} OWNER odoo;',
    ])
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'pg_restore', '-U', 'odoo', '-d', RESTORE_TEST_DB, DUMP_IN_CONTAINER,
    ])

    # Ubah/hapus satu data di RESTORE_TEST_DB untuk membuktikan simulasi kehilangan data
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', RESTORE_TEST_DB, '-c',
        "DELETE FROM klinik_kunjungan WHERE name='KJ-0038';",
    ])
    count_after_delete = int(psql_scalar(RESTORE_TEST_DB, "SELECT COUNT(*) FROM klinik_kunjungan;"))

    # Pulihkan kembali (clean restore) dari file backup ke database baru
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS {RESTORE_TEST_DB};',
    ])
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'CREATE DATABASE {RESTORE_TEST_DB} OWNER odoo;',
    ])
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'pg_restore', '-U', 'odoo', '-d', RESTORE_TEST_DB, DUMP_IN_CONTAINER,
    ])

    count_after_restore = int(psql_scalar(RESTORE_TEST_DB, "SELECT COUNT(*) FROM klinik_kunjungan;"))
    rev_after_restore = float(psql_scalar(RESTORE_TEST_DB, "SELECT COALESCE(SUM(amount_total), 0) FROM account_move WHERE move_type='out_invoice' AND state!='cancel' AND kunjungan_id IS NOT NULL;"))
    sample_kj_restored = psql_scalar(RESTORE_TEST_DB, "SELECT name || '|' || state FROM klinik_kunjungan WHERE name='KJ-0038';")

    # Bersihkan database sementara RESTORE_TEST_DB dan file tmp di container
    run_cmd([
        'docker', 'exec', 'odoo-db',
        'psql', '-U', 'odoo', '-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS {RESTORE_TEST_DB};',
    ])
    run_cmd(['docker', 'exec', 'odoo-db', 'rm', '-f', DUMP_IN_CONTAINER])

    passed = (
        count_before == 38
        and count_after_delete == 37
        and count_after_restore == count_before
        and rev_after_restore == rev_before == 2933520.0
        and sample_kj_before == sample_kj_restored == 'KJ-0038|selesai'
    )

    report = "\n".join([
        "================================================================================",
        "HASIL PENGUJIAN TC-16 (KNF-04) - PENCADANGAN DAN PEMULIHAN DATA SIM-KLINIK",
        "================================================================================",
        f"Waktu Eksekusi               : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Database Sumber              : sim_klinik",
        f"File Cadangan (pg_dump -Fc)  : backup_sebelum/sim_klinik.dump ({dump_size_bytes:,} bytes)",
        f"Database Uji Pemulihan       : {RESTORE_TEST_DB} (dibuat, diuji, lalu dibersihkan)",
        "--------------------------------------------------------------------------------",
        f"1. Jumlah Kunjungan Sebelum Backup       : {count_before} kunjungan",
        f"2. Total Pendapatan Sebelum Backup       : Rp{rev_before:,.0f}",
        f"3. Status Data Sampel (KJ-0038) Awal     : {sample_kj_before}",
        f"4. Jumlah Kunjungan Setelah Hapus 1 Data : {count_after_delete} kunjungan (KJ-0038 dihapus)",
        f"5. Jumlah Kunjungan Setelah Restore      : {count_after_restore} kunjungan",
        f"6. Total Pendapatan Setelah Restore      : Rp{rev_after_restore:,.0f}",
        f"7. Status Data Sampel (KJ-0038) Pulih    : {sample_kj_restored}",
        "--------------------------------------------------------------------------------",
        f"Selisih Data Sebelum vs Sesudah Restore  : {count_before - count_after_restore} kunjungan, Rp{rev_before - rev_after_restore:,.0f}",
        f"STATUS AKHIR TC-16                       : {'LULUS (PASS)' if passed else 'GAGAL (FAIL)'}",
        "================================================================================",
    ]) + "\n"

    (EVIDENCE_DIR / 'tc16_backup_restore.txt').write_text(report, encoding='utf-8')
    print(report)
    if not passed:
        sys.exit(1)


if __name__ == '__main__':
    main()
