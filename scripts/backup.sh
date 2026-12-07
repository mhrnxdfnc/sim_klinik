#!/usr/bin/env bash
# KNF-04 / TC-16: Skrip pencadangan database sim_klinik (pg_dump -Fc) + arsip filestore
set -euo pipefail

DB_CONTAINER="${POSTGRES_CONTAINER:-odoo-db}"
WEB_CONTAINER="${ODOO_CONTAINER:-odoo-19}"
DB_NAME="${ODOO_DB:-sim_klinik}"
BACKUP_DIR="${BACKUP_DIR:-backup_sebelum}"

mkdir -p "${BACKUP_DIR}"

echo "=== [1/2] Mencadangkan database '${DB_NAME}' dengan pg_dump -Fc ==="
docker exec "${DB_CONTAINER}" pg_dump -U odoo -Fc "${DB_NAME}" -f "/tmp/${DB_NAME}.dump"
docker cp "${DB_CONTAINER}:/tmp/${DB_NAME}.dump" "${BACKUP_DIR}/${DB_NAME}.dump"
docker exec "${DB_CONTAINER}" rm -f "/tmp/${DB_NAME}.dump"

echo "=== [2/2] Mengarsipkan filestore '/var/lib/odoo/filestore/${DB_NAME}' ==="
docker exec "${WEB_CONTAINER}" bash -c "mkdir -p /var/lib/odoo/filestore/${DB_NAME} && tar -czf /tmp/${DB_NAME}_filestore.tar.gz -C /var/lib/odoo/filestore ${DB_NAME}"
docker cp "${WEB_CONTAINER}:/tmp/${DB_NAME}_filestore.tar.gz" "${BACKUP_DIR}/${DB_NAME}_filestore.tar.gz"
docker exec "${WEB_CONTAINER}" rm -f "/tmp/${DB_NAME}_filestore.tar.gz"

echo "=== Selesai mencadangkan ke '${BACKUP_DIR}/${DB_NAME}.dump' dan '${BACKUP_DIR}/${DB_NAME}_filestore.tar.gz' ==="
ls -lh "${BACKUP_DIR}/${DB_NAME}.dump" "${BACKUP_DIR}/${DB_NAME}_filestore.tar.gz"
