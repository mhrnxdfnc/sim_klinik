# ==============================================================================
# setup_teman.ps1 - Skrip 1-Klik Menyalakan & Memulihkan SIM-Klinik (Odoo 19)
# ==============================================================================
# Cara pakai di laptop teman (buka PowerShell di dalam folder sim_klinik):
#   powershell -ExecutionPolicy Bypass -File .\setup_teman.ps1
# ==============================================================================

$ErrorActionPreference = "Stop"

Write-Host "=== [1/4] Menjalankan container Docker Odoo 19 & PostgreSQL 15 ===" -ForegroundColor Cyan
docker compose up -d

Write-Host "Menunggu PostgreSQL siap menerima koneksi (8 detik)..." -ForegroundColor Yellow
Start-Sleep -Seconds 8

$DumpFile = "backup_sebelum\sim_klinik.dump"
$FilestoreArchive = "backup_sebelum\sim_klinik_filestore.tar.gz"

if (-Not (Test-Path $DumpFile)) {
    Write-Host "ERROR: File '$DumpFile' tidak ditemukan! Pastikan folder backup_sebelum ikut disalin." -ForegroundColor Red
    exit 1
}

Write-Host "=== [2/4] Membuat & memulihkan database 'sim_klinik' ===" -ForegroundColor Cyan
docker exec odoo-db psql -U odoo -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'sim_klinik' AND pid <> pg_backend_pid();" 2>$null | Out-Null
docker exec odoo-db psql -U odoo -d postgres -c "DROP DATABASE IF EXISTS sim_klinik;"
docker exec odoo-db psql -U odoo -d postgres -c "CREATE DATABASE sim_klinik OWNER odoo;"

docker cp $DumpFile odoo-db:/tmp/sim_klinik.dump
docker exec odoo-db pg_restore -U odoo -d sim_klinik /tmp/sim_klinik.dump
docker exec odoo-db rm -f /tmp/sim_klinik.dump

if (Test-Path $FilestoreArchive) {
    Write-Host "=== [3/4] Memulihkan filestore aset & lampiran 'sim_klinik' ===" -ForegroundColor Cyan
    docker cp $FilestoreArchive odoo-19:/tmp/sim_klinik_filestore.tar.gz
    docker exec -u root odoo-19 bash -c "rm -rf /var/lib/odoo/filestore/sim_klinik && mkdir -p /var/lib/odoo/filestore && tar -xzf /tmp/sim_klinik_filestore.tar.gz -C /var/lib/odoo/filestore && chown -R odoo:odoo /var/lib/odoo/filestore/sim_klinik && rm -f /tmp/sim_klinik_filestore.tar.gz"
}

Write-Host "=== [4/4] Me-restart container odoo-19 agar siap diakses ===" -ForegroundColor Cyan
docker restart odoo-19
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "==============================================================================" -ForegroundColor Green
Write-Host "SELESAI! SIM-Klinik (Klinik Sehat Sentosa) sudah siap digunakan!" -ForegroundColor Green
Write-Host "Buka browser di: http://localhost:8069/web/login?db=sim_klinik" -ForegroundColor Green
Write-Host "==============================================================================" -ForegroundColor Green
