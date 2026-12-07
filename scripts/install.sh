#!/usr/bin/env bash
# Skrip instalasi / upgrade modul sim_klinik ke database sim_klinik (Odoo 19 Community)
set -euo pipefail

CONTAINER_NAME="${ODOO_CONTAINER:-odoo-19}"
DB_NAME="${ODOO_DB:-sim_klinik}"
MODULE_NAME="sim_klinik"

echo "=== Memasang / Upgrade modul '${MODULE_NAME}' pada database '${DB_NAME}' di container '${CONTAINER_NAME}' ==="
docker exec "${CONTAINER_NAME}" /entrypoint.sh odoo \
    -d "${DB_NAME}" \
    -i "${MODULE_NAME}" \
    -u "${MODULE_NAME}" \
    --without-demo=1 \
    --http-port=8098 \
    --stop-after-init

echo "=== Memuat ulang proses utama Odoo di container '${CONTAINER_NAME}' ==="
docker exec "${CONTAINER_NAME}" kill -HUP 1 || docker restart "${CONTAINER_NAME}"

echo "=== Selesai memasang / upgrade '${MODULE_NAME}' pada database '${DB_NAME}' ==="
