#!/usr/bin/env bash
# Waits for the prod push -> prod finish (reclassify/backfill/clear flags,
# NO shop seeding) -> prod facet rebuild.
cd /c/Users/santh/Projects/Doggy/database || exit 1
PY="../backend/.venv312/Scripts/python.exe"
LOG=/tmp/prod_finish.log
PROD_URL=$(grep '^PROD_DATABASE_URL=' ../backend/.env | cut -d= -f2- | tr -d '"'"'"' ')

say() { echo "[$(date +%H:%M)] $*" >> "$LOG"; echo "[$(date +%H:%M)] $*"; }

say "waiting for prod push ..."
while ! grep -q "=== done:" /tmp/prod_push.log; do sleep 180; done
say "prod push done — finish (prod, no shop seed)"

TARGET=prod SEED_SHOP_ID=0 $PY finish_dev.py >> "$LOG" 2>&1
say "prod facet rebuild"
(cd ../backend && DATABASE_URL="$PROD_URL" .venv312/Scripts/python.exe -m app.services.product_facets) >> "$LOG" 2>&1
say "bucket orphan cleanup"
$PY cleanup_bucket.py --apply >> "$LOG" 2>&1
say "PROD ALL DONE"
