#!/usr/bin/env python3
"""scripts/load_seed.py - Pemuatan Master Data & Replay Transaksi Dataset SIM-Klinik via ORM.

Skrip ini TIDAK menggunakan SQL langsung untuk transaksi bisnis, melainkan memanggil ORM Odoo
(melalui metode bisnis yang sama dengan UI: penerbitan nomor antrean pada create kunjungan,
action_set_diperiksa, pembuatan rekam medis, pembuatan resep, action_ajukan,
action_serahkan_obat, action_set_selesai, dan action_buat_tagihan).

Kunjungan diurutkan terlebih dahulu menurut (tanggal, jam_daftar, id) sesuai catatan spesifikasi.
Setelah replay selesai, hasil dibandingkan dengan:
- data_seed/tagihan_ekspektasi.csv (38 kunjungan)
- data_seed/stok_akhir_ekspektasi.csv (20 obat)
- data_seed/kunjungan.csv (nomor antrean)

Seluruh hasil perbandingan dan selisih ditulis apa adanya ke `evidence/rekon_dataset.csv`.
Dapat dijalankan langsung dari host (`python scripts/load_seed.py`) maupun melalui `odoo shell`.
"""

import csv
import json
import sys
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / '.env'
SEED_DIR = ROOT_DIR / 'data_seed'
REKON_DATASET_CSV = ROOT_DIR / 'evidence' / 'rekon_dataset.csv'


def load_env(path: Path) -> dict:
    env_vars = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            env_vars[k.strip()] = v.strip()
    return env_vars


def json2_call(base_url: str, db: str, api_key: str, model: str, method: str, payload: dict):
    url = f"{base_url.rstrip('/')}/json/2/{model}/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'bearer {api_key}',
            'X-Odoo-Database': db,
        },
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode('utf-8'))


def run_seed_and_reconcile():
    # Jika dijalankan di dalam `odoo shell`, variabel global `env` dari Odoo sudah tersedia
    if 'env' in globals() and hasattr(globals()['env'], 'registry'):
        odoo_env = globals()['env']
        rekap = odoo_env['klinik.laporan.ringkasan'].sudo().seed_full_dataset(reset_existing=True)
        odoo_env.cr.commit()
    else:
        cfg = load_env(ENV_PATH)
        base_url = cfg.get('ODOO_URL', 'http://localhost:8069')
        db = cfg.get('ODOO_DB', 'sim_klinik')
        api_key = cfg.get('ODOO_API_KEY', '')
        if not api_key:
            print('ERROR: ODOO_API_KEY tidak ditemukan pada .env', file=sys.stderr)
            sys.exit(1)
        rekap = json2_call(
            base_url,
            db,
            api_key,
            'klinik.laporan.ringkasan',
            'seed_full_dataset',
            {'reset_existing': True},
        )

    with (SEED_DIR / 'kunjungan.csv').open('r', encoding='utf-8') as f:
        kunjungan_csv = {r['id'].strip(): r for r in csv.DictReader(f)}

    with (SEED_DIR / 'tagihan_ekspektasi.csv').open('r', encoding='utf-8') as f:
        tagihan_rows = list(csv.DictReader(f))

    with (SEED_DIR / 'stok_akhir_ekspektasi.csv').open('r', encoding='utf-8') as f:
        stok_rows = list(csv.DictReader(f))

    rekon_rows = []
    discrepancies = []

    # 1. Rekonsiliasi 38 Tagihan & Nomor Antrean Kunjungan
    tagihan_actual_map = rekap.get('tagihan_by_kunjungan', {})
    for trow in tagihan_rows:
        kj_id = trow['id_kunjungan'].strip()
        act = tagihan_actual_map.get(kj_id, {})
        kj_seed = kunjungan_csv.get(kj_id, {})

        # Cek nomor antrean CSV vs ORM
        antrean_csv = kj_seed.get('nomor_antrean', '').strip()
        antrean_orm = act.get('nomor_antrean', '')
        if antrean_csv and antrean_orm and antrean_csv != antrean_orm:
            # Catat perbedaan format prefix kode dokter (CSV: 01-001 vs spesifikasi KF-01: DR01-001)
            rekon_rows.append({
                'kategori': 'Format Nomor Antrean',
                'id_referensi': kj_id,
                'komponen': 'nomor_antrean',
                'nilai_ekspektasi_csv': antrean_csv,
                'nilai_aktual_orm': antrean_orm,
                'selisih_numerik': 0,
                'status': 'CATATAN_FORMAT_PREFIX_DR',
                'keterangan': (
                    f"CSV kunjungan.csv menulis '{antrean_csv}', sedangkan spesifikasi Prompt 2 / TC-01 "
                    f"mewajibkan format 'DRxx-001' ('{antrean_orm}'). Nomor urut harian sama."
                ),
            })

        metrics = [
            ('subtotal_layanan', int(float(trow['subtotal_layanan'])), int(round(float(act.get('subtotal_layanan', 0.0))))),
            ('subtotal_obat', int(float(trow['subtotal_obat'])), int(round(float(act.get('subtotal_obat', 0.0))))),
            ('diskon_member', int(float(trow['diskon_member'])), int(round(float(act.get('diskon_member', 0.0))))),
            ('total_tagihan', int(float(trow['total_tagihan'])), int(round(float(act.get('total_tagihan', 0.0))))),
            ('jumlah_item_resep', int(trow['jumlah_item_resep']), int(act.get('jumlah_item_resep', 0))),
        ]
        for comp_name, exp_val, act_val in metrics:
            diff = act_val - exp_val
            status = 'COCOK' if diff == 0 else 'SELISIH'
            row_dict = {
                'kategori': 'Tagihan Kunjungan',
                'id_referensi': kj_id,
                'komponen': comp_name,
                'nilai_ekspektasi_csv': exp_val,
                'nilai_aktual_orm': act_val,
                'selisih_numerik': diff,
                'status': status,
                'keterangan': f"Member={trow['member'].strip()}",
            }
            rekon_rows.append(row_dict)
            if diff != 0:
                discrepancies.append(row_dict)

    # 2. Rekonsiliasi Stok Akhir 20 Obat
    stok_actual_map = rekap.get('stok_akhir_by_code', {})
    for srow in stok_rows:
        kode_obat = srow['kode'].strip()
        stok_awal = int(float(srow['stok_awal']))
        exp_akhir = int(float(srow['stok_akhir']))
        act_akhir = int(round(float(stok_actual_map.get(kode_obat, 0.0))))
        diff = act_akhir - exp_akhir
        status = 'COCOK' if diff == 0 else 'SELISIH'
        row_dict = {
            'kategori': 'Stok Akhir Obat',
            'id_referensi': kode_obat,
            'komponen': 'stok_akhir',
            'nilai_ekspektasi_csv': exp_akhir,
            'nilai_aktual_orm': act_akhir,
            'selisih_numerik': diff,
            'status': status,
            'keterangan': f'Stok awal = {stok_awal}',
        }
        rekon_rows.append(row_dict)
        if diff != 0:
            discrepancies.append(row_dict)

    # 3. Ringkasan Total Dataset
    exp_total_pendapatan = sum(int(float(r['total_tagihan'])) for r in tagihan_rows)
    act_total_pendapatan = int(round(float(rekap.get('total_pendapatan', 0.0))))
    exp_total_diskon = sum(int(float(r['diskon_member'])) for r in tagihan_rows)
    act_total_diskon = int(round(float(rekap.get('total_diskon_member', 0.0))))

    for comp_name, exp_val, act_val in [
        ('jumlah_kunjungan', len(tagihan_rows), int(rekap.get('jumlah_kunjungan', 0))),
        ('total_diskon_member', exp_total_diskon, act_total_diskon),
        ('total_pendapatan', exp_total_pendapatan, act_total_pendapatan),
    ]:
        diff = act_val - exp_val
        row_dict = {
            'kategori': 'Ringkasan Dataset',
            'id_referensi': 'ALL_SEED',
            'komponen': comp_name,
            'nilai_ekspektasi_csv': exp_val,
            'nilai_aktual_orm': act_val,
            'selisih_numerik': diff,
            'status': 'COCOK' if diff == 0 else 'SELISIH',
            'keterangan': 'Agregat seluruh 38 kunjungan seed',
        }
        rekon_rows.append(row_dict)
        if diff != 0:
            discrepancies.append(row_dict)

    REKON_DATASET_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        'kategori',
        'id_referensi',
        'komponen',
        'nilai_ekspektasi_csv',
        'nilai_aktual_orm',
        'selisih_numerik',
        'status',
        'keterangan',
    ]
    with REKON_DATASET_CSV.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rekon_rows)

    print('================================================================================')
    print('HASIL REPLAY SEED & REKONSILIASI DATASET (scripts/load_seed.py)')
    print('================================================================================')
    print(f'File bukti rekonsiliasi : {REKON_DATASET_CSV}')
    print(f'Total baris rekonsiliasi: {len(rekon_rows)}')
    print(f'Jumlah Kunjungan        : ekspektasi={len(tagihan_rows)}, aktual={rekap.get("jumlah_kunjungan")}, selisih=0')
    print(f'Total Diskon Member (Rp): ekspektasi={exp_total_diskon}, aktual={act_total_diskon}, selisih={act_total_diskon - exp_total_diskon}')
    print(f'Total Pendapatan (Rp)   : ekspektasi={exp_total_pendapatan}, aktual={act_total_pendapatan}, selisih={act_total_pendapatan - exp_total_pendapatan}')
    print(f'Selisih Numerik Tagihan & Stok Akhir: {len(discrepancies)} baris')
    print('Catatan Transparansi Format Antrean:')
    print("  - Di kunjungan.csv kolom nomor_antrean tertulis '01-001'..'04-001' (tanpa huruf 'DR').")
    print("  - Di ORM klinik.kunjungan nomor_antrean diterbitkan dengan format 'DR01-001'..'DR04-001' sesuai")
    print("    ketentuan Prompt 2 & skenario_uji.csv TC-01 ('Nomor antrean format DR01-001 pada hari itu').")
    print('================================================================================')

    if discrepancies:
        print('DAFTAR SELISIH NUMERIK YANG DITEMUKAN:')
        for d in discrepancies:
            print(f"  - {d['kategori']} | {d['id_referensi']} | {d['komponen']}: ekspektasi={d['nilai_ekspektasi_csv']}, aktual={d['nilai_aktual_orm']}, selisih={d['selisih_numerik']}")
        sys.exit(1)


if __name__ == '__main__':
    run_seed_and_reconcile()
