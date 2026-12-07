#!/usr/bin/env python3
"""Skrip Rekonsiliasi Laporan SIM-Klinik (KF-06 / TC-12).

Membandingkan hasil laporan di database Odoo `sim_klinik` (38 kunjungan seed)
dengan nilai ekspektasi pada:
- data_seed/skenario_uji.csv (38 kunjungan, total pendapatan Rp2.933.520, diskon Rp39.580)
- data_seed/tagihan_ekspektasi.csv (38 baris tagihan)
- data_seed/stok_akhir_ekspektasi.csv (20 obat OB01..OB20)

Mencetak hasil rekonsiliasi dan selisih per laporan ke `evidence/rekon_laporan.csv`.
"""

import csv
import os
import sys
import urllib.parse
import urllib.request
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / '.env'
SEED_DIR = ROOT_DIR / 'data_seed'
EVIDENCE_CSV = ROOT_DIR / 'evidence' / 'rekon_laporan.csv'


def load_env(path: Path) -> dict:
    env = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip()
    return env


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
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    env = load_env(ENV_PATH)
    base_url = env.get('ODOO_URL', 'http://localhost:8069')
    db = env.get('ODOO_DB', 'sim_klinik')
    api_key = env.get('ODOO_API_KEY', '')

    if not api_key:
        print('ERROR: ODOO_API_KEY tidak ditemukan di .env', file=sys.stderr)
        sys.exit(1)

    # Pastikan dataset seed 38 kunjungan termuat bersih sesuai Prompt 7/8 (TC-12)
    rekap = json2_call(
        base_url,
        db,
        api_key,
        'klinik.laporan.ringkasan',
        'seed_full_dataset',
        {'reset_existing': True},
    )

    # Baca ekspektasi dari data_seed/tagihan_ekspektasi.csv & stok_akhir_ekspektasi.csv
    with (SEED_DIR / 'tagihan_ekspektasi.csv').open('r', encoding='utf-8') as f:
        tagihan_rows = list(csv.DictReader(f))

    with (SEED_DIR / 'stok_akhir_ekspektasi.csv').open('r', encoding='utf-8') as f:
        stok_rows = list(csv.DictReader(f))

    exp_kunjungan = len(tagihan_rows)  # 38
    exp_subtotal_layanan = sum(int(float(r['subtotal_layanan'])) for r in tagihan_rows)  # 2310000
    exp_subtotal_obat = sum(int(float(r['subtotal_obat'])) for r in tagihan_rows)  # 663100
    exp_diskon_member = sum(int(float(r['diskon_member'])) for r in tagihan_rows)  # 39580
    exp_total_pendapatan = sum(int(float(r['total_tagihan'])) for r in tagihan_rows)  # 2933520

    act_kunjungan = int(rekap['jumlah_kunjungan'])
    act_subtotal_layanan = int(round(rekap['total_subtotal_layanan']))
    act_subtotal_obat = int(round(rekap['total_subtotal_obat']))
    act_diskon_member = int(round(rekap['total_diskon_member']))
    act_total_pendapatan = int(round(rekap['total_pendapatan']))

    rows_out = []

    # 1. Ringkasan Laporan Kunjungan & Transaksi
    summary_items = [
        ('Laporan Kunjungan', 'TOTAL_KUNJUNGAN', 'Jumlah Kunjungan (Seed)', exp_kunjungan, act_kunjungan),
        ('Laporan Transaksi', 'JUMLAH_TAGIHAN', 'Jumlah Tagihan Kunjungan', exp_kunjungan, len(rekap['tagihan_by_kunjungan'])),
        ('Laporan Transaksi', 'SUBTOTAL_LAYANAN', 'Total Subtotal Layanan (Rp)', exp_subtotal_layanan, act_subtotal_layanan),
        ('Laporan Transaksi', 'SUBTOTAL_OBAT', 'Total Subtotal Obat (Rp)', exp_subtotal_obat, act_subtotal_obat),
        ('Laporan Transaksi', 'DISKON_MEMBER', 'Total Diskon Member (Rp)', exp_diskon_member, act_diskon_member),
        ('Laporan Transaksi', 'TOTAL_PENDAPATAN', 'Total Pendapatan Bersih (Rp)', exp_total_pendapatan, act_total_pendapatan),
    ]
    for kat, kode, metrik, exp_val, act_val in summary_items:
        selisih = act_val - exp_val
        rows_out.append({
            'laporan': kat,
            'kode_item': kode,
            'keterangan': metrik,
            'nilai_ekspektasi': exp_val,
            'nilai_aktual_sistem': act_val,
            'selisih': selisih,
            'status': 'COCOK' if selisih == 0 else 'SELISIH',
        })

    # 2. Laporan Stok Obat (20 Obat dari data_seed/stok_akhir_ekspektasi.csv)
    stok_akhir_map = rekap.get('stok_akhir_by_code', {})
    for srow in stok_rows:
        kode_obat = srow['kode'].strip()
        stok_awal = int(float(srow['stok_awal']))
        exp_akhir = int(float(srow['stok_akhir']))
        act_akhir = int(round(float(stok_akhir_map.get(kode_obat, 0.0))))
        selisih = act_akhir - exp_akhir
        rows_out.append({
            'laporan': 'Laporan Stok Obat',
            'kode_item': kode_obat,
            'keterangan': f'Stok Akhir {kode_obat} (Stok Awal {stok_awal})',
            'nilai_ekspektasi': exp_akhir,
            'nilai_aktual_sistem': act_akhir,
            'selisih': selisih,
            'status': 'COCOK' if selisih == 0 else 'SELISIH',
        })

    # 3. Laporan Transaksi per Kunjungan (38 Tagihan dari data_seed/tagihan_ekspektasi.csv)
    tagihan_map = rekap.get('tagihan_by_kunjungan', {})
    for trow in tagihan_rows:
        kj_id = trow['id_kunjungan'].strip()
        exp_total = int(float(trow['total_tagihan']))
        exp_diskon = int(float(trow['diskon_member']))
        act_info = tagihan_map.get(kj_id, {})
        act_total = int(round(float(act_info.get('total_tagihan', 0.0))))
        act_diskon = int(round(float(act_info.get('diskon_member', 0.0))))
        selisih = act_total - exp_total
        rows_out.append({
            'laporan': 'Laporan Transaksi (Per Kunjungan)',
            'kode_item': kj_id,
            'keterangan': f"Tagihan {kj_id} (Member: {trow['member'].strip()}, Diskon: Rp{act_diskon})",
            'nilai_ekspektasi': exp_total,
            'nilai_aktual_sistem': act_total,
            'selisih': selisih,
            'status': 'COCOK' if (selisih == 0 and act_diskon == exp_diskon) else 'SELISIH',
        })

    EVIDENCE_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        'laporan',
        'kode_item',
        'keterangan',
        'nilai_ekspektasi',
        'nilai_aktual_sistem',
        'selisih',
        'status',
    ]
    with EVIDENCE_CSV.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    mismatch_count = sum(1 for r in rows_out if r['selisih'] != 0 or r['status'] != 'COCOK')
    print(f"Rekonsiliasi selesai -> {EVIDENCE_CSV}")
    print(f"Total baris diperiksa: {len(rows_out)}, Total selisih: {mismatch_count}")
    print(f"- Jumlah Kunjungan : ekspektasi={exp_kunjungan}, aktual={act_kunjungan}, selisih={act_kunjungan - exp_kunjungan}")
    print(f"- Total Diskon     : ekspektasi={exp_diskon_member}, aktual={act_diskon_member}, selisih={act_diskon_member - exp_diskon_member}")
    print(f"- Total Pendapatan : ekspektasi={exp_total_pendapatan}, aktual={act_total_pendapatan}, selisih={act_total_pendapatan - exp_total_pendapatan}")
    if mismatch_count > 0:
        sys.exit(1)


if __name__ == '__main__':
    main()
