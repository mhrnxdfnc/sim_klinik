#!/usr/bin/env bash
# KNF-04 / TC-16: Skrip pemulihan cadangan ke database baru sim_klinik_restore (pg_restore + filestore)
set -euo pipefail

DB_CONTAINER="${POSTGRES_CONTAINER:-odoo-db}"
WEB_CONTAINER="${ODOO_CONTAINER:-odoo-19}"
SRC_DB="${ODOO_DB:-sim_klinik}"
TARGET_DB="${RESTORE_DB:-sim_klinik_restore}"
BACKUP_DIR="${BACKUP_DIR:-backup_sebelum}"

DUMP_FILE="${BACKUP_DIR}/${SRC_DB}.dump"
FILESTORE_ARCHIVE="${BACKUP_DIR}/${SRC_DB}_filestore.tar.gz"

if [ ! -f "${DUMP_FILE}" ]; then
    echo "ERROR: File cadangan '${DUMP_FILE}' tidak ditemukan. Jalankan scripts/backup.sh terlebih dahulu." >&2
    exit 1
fi

echo "=== [1/3] Menyiapkan database baru '${TARGET_DB}' di container '${DB_CONTAINER}' ==="
docker exec "${DB_CONTAINER}" psql -U odoo -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${TARGET_DB}' AND pid <> pg_backend_pid();" >/dev/null 2>&1 || true
docker exec "${DB_CONTAINER}" psql -U odoo -d postgres -c "DROP DATABASE IF EXISTS ${TARGET_DB};"
docker exec "${DB_CONTAINER}" psql -U odoo -d postgres -c "CREATE DATABASE ${TARGET_DB} OWNER odoo;"

echo "=== [2/3] Memulihkan dump database ke '${TARGET_DB}' dengan pg_restore ==="
docker cp "${DUMP_FILE}" "${DB_CONTAINER}:/tmp/${TARGET_DB}.dump"
docker exec "${DB_CONTAINER}" pg_restore -U odoo -d "${TARGET_DB}" "/tmp/${TARGET_DB}.dump"
docker exec "${DB_CONTAINER}" rm -f "/tmp/${TARGET_DB}.dump"

if [ -f "${FILESTORE_ARCHIVE}" ]; then
    echo "=== [3/3] Memulihkan arsip filestore ke '/var/lib/odoo/filestore/${TARGET_DB}' ==="
    docker cp "${FILESTORE_ARCHIVE}" "${WEB_CONTAINER}:/tmp/${TARGET_DB}_filestore.tar.gz"
    docker exec -u root "${WEB_CONTAINER}" bash -c "rm -rf /var/lib/odoo/filestore/${TARGET_DB} && mkdir -p /var/lib/odoo/filestore/${TARGET_DB} && tar -xzf /tmp/${TARGET_DB}_filestore.tar.gz -C /var/lib/odoo/filestore/${TARGET_DB} --strip-components=1 && chown -R odoo:odoo /var/lib/odoo/filestore/${TARGET_DB} && rm -f /tmp/${TARGET_DB}_filestore.tar.gz"
fi

echo "=== Selesai memulihkan database ke '${TARGET_DB}' ==="
