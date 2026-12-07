#!/usr/bin/env python3
"""
KF-01 / TC-02 (BUG025): Pengujian Pendaftaran Kunjungan Bersamaan (Concurrency Test).
Skenario (data_seed/skenario_uji.csv):
"Dua petugas membuat kunjungan untuk DR01 pada tanggal yang sama dalam waktu hampir bersamaan
(skrip paralel 2 thread, 20 pasangan)" -> 40 kunjungan, 40 nomor berbeda berurutan, 0 duplikat.

Menggunakan API JSON-2 Odoo 19:
POST /json/2/<model>/<method>
Header:
  Authorization: bearer <ODOO_API_KEY>
  X-Odoo-Database: <ODOO_DB>
  Content-Type: application/json
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / '.env'
EVIDENCE_DIR = BASE_DIR / 'evidence'
EVIDENCE_FILE = EVIDENCE_DIR / 'tc02_hasil.txt'
PASIEN_CSV = BASE_DIR / 'data_seed' / 'pasien.csv'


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


def json2_call(base_url: str, db_name: str, api_key: str, model: str, method: str, payload: dict, max_retries: int = 5):
    url = f"{base_url.rstrip('/')}/json/2/{model}/{method}"
    data = json.dumps(payload).encode('utf-8')
    headers = {
        'Authorization': f'bearer {api_key}',
        'X-Odoo-Database': db_name,
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode('utf-8')
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode('utf-8', errors='replace')
            # Jika terjadi serialization failure / lock contention di PostgreSQL saat transaksi paralel, retry
            if exc.code == 500 and ('could not serialize' in err_body.lower() or 'concurrent update' in err_body.lower() or 'deadlock' in err_body.lower()):
                if attempt < max_retries:
                    time.sleep(0.05 * attempt)
                    continue
            raise RuntimeError(f"HTTP {exc.code} pada {url}: {err_body}") from exc


def prepare_test_data(base_url: str, db_name: str, api_key: str, test_date: str):
    """Pastikan 40 pasien (RM-00001..RM-00040), dokter DR01, jadwal DR01 (kuota >= 40), dan layanan LY01 tersedia."""
    # 1. Pastikan Dokter DR01 ada
    dr_ids = json2_call(base_url, db_name, api_key, 'hr.employee', 'search', {
        'domain': [['kode_dokter', '=', 'DR01']],
        'limit': 1,
    })
    if dr_ids:
        dr01_id = dr_ids[0]
    else:
        created = json2_call(base_url, db_name, api_key, 'hr.employee', 'create', {
            'vals_list': [{
                'name': 'dr. Ratna Wulandari',
                'is_dokter': True,
                'kode_dokter': 'DR01',
                'spesialis': 'Dokter Umum',
            }],
        })
        dr01_id = created[0] if isinstance(created, list) else created

    # 2. Pastikan Jadwal DR01 untuk hari Senin s.d. Minggu tersedia dengan kuota_antrean >= 40 untuk uji TC-02
    jadwal_ids = json2_call(base_url, db_name, api_key, 'klinik.jadwal.dokter', 'search', {
        'domain': [['dokter_id', '=', dr01_id]],
    })
    original_quotas = {}
    if jadwal_ids:
        jadwals = json2_call(base_url, db_name, api_key, 'klinik.jadwal.dokter', 'read', {
            'ids': jadwal_ids,
            'fields': ['id', 'hari', 'kuota_antrean'],
        })
        for j in jadwals:
            original_quotas[j['id']] = j['kuota_antrean']
            if j['kuota_antrean'] < 40:
                json2_call(base_url, db_name, api_key, 'klinik.jadwal.dokter', 'write', {
                    'ids': [j['id']],
                    'vals': {'kuota_antrean': 40},
                })
    else:
        for hari in ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat']:
            created_j = json2_call(base_url, db_name, api_key, 'klinik.jadwal.dokter', 'create', {
                'vals_list': [{
                    'dokter_id': dr01_id,
                    'hari': hari,
                    'jam_mulai': 8.0,
                    'jam_selesai': 12.0,
                    'kuota_antrean': 40,
                }],
            })
            jid = created_j[0] if isinstance(created_j, list) else created_j
            original_quotas[jid] = 25

    # 3. Pastikan Layanan LY01 ada
    ly_ids = json2_call(base_url, db_name, api_key, 'product.product', 'search', {
        'domain': [['default_code', '=', 'LY01']],
        'limit': 1,
    })
    if ly_ids:
        ly01_id = ly_ids[0]
    else:
        created_ly = json2_call(base_url, db_name, api_key, 'product.product', 'create', {
            'vals_list': [{
                'name': 'Konsultasi Dokter Umum',
                'default_code': 'LY01',
                'type': 'service',
                'list_price': 60000.0,
            }],
        })
        ly01_id = created_ly[0] if isinstance(created_ly, list) else created_ly

    # 4. Pastikan 40 Pasien RM-00001 s.d. RM-00040 ada
    pasien_rows = []
    if PASIEN_CSV.exists():
        with PASIEN_CSV.open('r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            pasien_rows = list(reader)

    pasien_ids = []
    for i in range(1, 41):
        no_rm = f"RM-{i:05d}"
        existing = json2_call(base_url, db_name, api_key, 'res.partner', 'search', {
            'domain': [['ref', '=', no_rm]],
            'limit': 1,
        })
        if existing:
            pasien_ids.append((no_rm, existing[0]))
        else:
            row = pasien_rows[i - 1] if i - 1 < len(pasien_rows) else {}
            vals = {
                'ref': no_rm,
                'name': row.get('nama', f'Pasien {no_rm}'),
                'is_pasien': True,
                'jenis_kelamin': row.get('jk', 'P'),
                'tgl_lahir': row.get('tgl_lahir', '1995-01-01'),
                'phone': row.get('telepon', f'08120000{i:04d}'),
                'street': row.get('alamat', 'Kota Contoh'),
                'alergi': row.get('alergi', 'Tidak ada'),
                'is_member': row.get('member') == 'Ya',
                'no_member': row.get('no_member') or False,
            }
            created_p = json2_call(base_url, db_name, api_key, 'res.partner', 'create', {
                'vals_list': [vals],
            })
            pid = created_p[0] if isinstance(created_p, list) else created_p
            pasien_ids.append((no_rm, pid))

    # 5. Bersihkan kunjungan uji dan counter pada tanggal uji test_date jika ada sisa eksekusi sebelumnya
    old_kunj = json2_call(base_url, db_name, api_key, 'klinik.kunjungan', 'search', {
        'domain': [['dokter_id', '=', dr01_id], ['tanggal', '=', test_date]],
    })
    if old_kunj:
        json2_call(base_url, db_name, api_key, 'klinik.kunjungan', 'unlink', {'ids': old_kunj})

    old_counter = json2_call(base_url, db_name, api_key, 'klinik.antrean.counter', 'search', {
        'domain': [['dokter_id', '=', dr01_id], ['tanggal', '=', test_date]],
    })
    if old_counter:
        json2_call(base_url, db_name, api_key, 'klinik.antrean.counter', 'unlink', {'ids': old_counter})

    return dr01_id, ly01_id, pasien_ids, original_quotas


def restore_quotas(base_url: str, db_name: str, api_key: str, original_quotas: dict, dr01_id: int, test_date: str, created_ids: list):
    # Hapus kunjungan uji TC-02 pada tanggal khusus uji agar tidak mengotori data seed utama
    if created_ids:
        json2_call(base_url, db_name, api_key, 'klinik.kunjungan', 'unlink', {'ids': created_ids})
    old_counter = json2_call(base_url, db_name, api_key, 'klinik.antrean.counter', 'search', {
        'domain': [['dokter_id', '=', dr01_id], ['tanggal', '=', test_date]],
    })
    if old_counter:
        json2_call(base_url, db_name, api_key, 'klinik.antrean.counter', 'unlink', {'ids': old_counter})
    for jid, quota in original_quotas.items():
        json2_call(base_url, db_name, api_key, 'klinik.jadwal.dokter', 'write', {
            'ids': [jid],
            'vals': {'kuota_antrean': quota},
        })


def main():
    env_vars = load_dotenv(ENV_PATH)
    base_url = os.environ.get('ODOO_URL') or env_vars.get('ODOO_URL', 'http://localhost:8069')
    db_name = os.environ.get('ODOO_DB') or env_vars.get('ODOO_DB', 'sim_klinik')
    api_key = os.environ.get('ODOO_API_KEY') or env_vars.get('ODOO_API_KEY', '')

    if not api_key:
        print("ERROR: ODOO_API_KEY tidak ditemukan di .env atau environment.", file=sys.stderr)
        sys.exit(1)

    # Gunakan tanggal Senin 2026-11-23 (DR01 berjadwal Senin)
    test_date = '2026-11-23'
    dr01_id, ly01_id, pasien_ids, original_quotas = prepare_test_data(base_url, db_name, api_key, test_date)

    def worker_create_kunjungan(idx: int, no_rm: str, pasien_id: int, thread_tag: str):
        t0 = time.perf_counter()
        payload = {
            'vals_list': [{
                'pasien_id': pasien_id,
                'dokter_id': dr01_id,
                'layanan_id': ly01_id,
                'tanggal': test_date,
                'jam_daftar': f"08:{10 + (idx % 45):02d}:00",
            }],
        }
        res = json2_call(base_url, db_name, api_key, 'klinik.kunjungan', 'create', payload)
        kid = res[0] if isinstance(res, list) else res
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            'index': idx,
            'no_rm': no_rm,
            'kunjungan_id': kid,
            'thread': thread_tag,
            'elapsed_ms': elapsed_ms,
        }

    results = []
    errors = []
    start_all = time.perf_counter()

    # 2 thread paralel (Petugas 1 & Petugas 2), 20 pasangan = 40 kunjungan
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = []
        for idx, (no_rm, pid) in enumerate(pasien_ids, start=1):
            petugas_label = f"Petugas-{(idx % 2) + 1}"
            futures.append(executor.submit(worker_create_kunjungan, idx, no_rm, pid, petugas_label))

        for fut in as_completed(futures):
            try:
                results.append(fut.result())
            except Exception as exc:
                errors.append(str(exc))

    total_duration_s = time.perf_counter() - start_all
    created_ids = [r['kunjungan_id'] for r in results]

    records = []
    if created_ids:
        records = json2_call(base_url, db_name, api_key, 'klinik.kunjungan', 'read', {
            'ids': created_ids,
            'fields': ['id', 'name', 'nomor_antrean', 'no_urut', 'no_rm', 'tanggal', 'jam_daftar'],
        })

    # Kembalikan kuota awal dan bersihkan data uji sementara
    restore_quotas(base_url, db_name, api_key, original_quotas, dr01_id, test_date, created_ids)

    rec_by_id = {r['id']: r for r in records}
    nomor_list = [r['nomor_antrean'] for r in records]
    unique_nomor = sorted(set(nomor_list))
    expected_nomor = [f"DR01-{i:03d}" for i in range(1, 41)]
    duplicates = len(nomor_list) - len(unique_nomor)

    passed = (
        len(errors) == 0
        and len(records) == 40
        and duplicates == 0
        and unique_nomor == expected_nomor
    )

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "================================================================================",
        "HASIL PENGUJIAN TC-02 (KF-01 / BUG025) - CONCURRENCY NOMOR ANTREAN SIM-KLINIK",
        "================================================================================",
        f"Waktu Eksekusi   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Endpoint API     : POST {base_url.rstrip('/')}/json/2/klinik.kunjungan/create",
        f"Database Target  : {db_name} (Header X-Odoo-Database: {db_name})",
        f"Autentikasi      : Authorization: bearer <ODOO_API_KEY dari .env>",
        f"Dokter & Tanggal : DR01 (dr. Ratna Wulandari) | Tanggal: {test_date} (Senin)",
        f"Konfigurasi Uji  : 2 Thread Paralel (20 pasangan = 40 kunjungan, RM-00001..RM-00040)",
        f"Total Durasi     : {total_duration_s:.3f} detik",
        "--------------------------------------------------------------------------------",
        f"Jumlah Request Berhasil : {len(records)} / 40",
        f"Jumlah Error            : {len(errors)}",
        f"Jumlah Nomor Unik       : {len(unique_nomor)}",
        f"Jumlah Nomor Duplikat   : {duplicates}",
        f"Rentang Nomor Antrean   : {unique_nomor[0] if unique_nomor else '-'} s.d. {unique_nomor[-1] if unique_nomor else '-'}",
        f"Berurutan Lengkap 1..40 : {'YA' if unique_nomor == expected_nomor else 'TIDAK'}",
        f"STATUS AKHIR TC-02      : {'LULUS (PASS)' if passed else 'GAGAL (FAIL)'}",
        "--------------------------------------------------------------------------------",
        "RINCIAN 40 KUNJUNGAN YANG DIBUAT SECARA PARALEL:",
        f"{'No':>3} | {'ID':>5} | {'No. Kunjungan':<10} | {'No. Antrean':<10} | {'No. RM':<10} | {'Petugas':<10} | {'Waktu (ms)':>10}",
        "-" * 80,
    ]

    for i, r in enumerate(sorted(results, key=lambda x: rec_by_id.get(x['kunjungan_id'], {}).get('no_urut', 0)), start=1):
        krec = rec_by_id.get(r['kunjungan_id'], {})
        lines.append(
            f"{i:>3} | {r['kunjungan_id']:>5} | {krec.get('name', '-'):<10} | "
            f"{krec.get('nomor_antrean', '-'):<10} | {r['no_rm']:<10} | {r['thread']:<10} | {r['elapsed_ms']:>10.1f}"
        )

    if errors:
        lines.append("--------------------------------------------------------------------------------")
        lines.append("DAFTAR ERROR:")
        for e in errors:
            lines.append(f"- {e}")

    lines.append("================================================================================")
    report_text = "\n".join(lines) + "\n"
    EVIDENCE_FILE.write_text(report_text, encoding='utf-8')
    print(report_text)

    if not passed:
        sys.exit(1)


if __name__ == '__main__':
    main()
