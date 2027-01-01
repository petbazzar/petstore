#!/usr/bin/env bash
# Overnight pipeline: wait for push -> finish -> wait for wide harvest ->
# second bot pass (picks up newly harvested ASINs) -> finish again -> facets.
cd /c/Users/santh/Projects/Doggy/database || exit 1
PY="../backend/.venv312/Scripts/python.exe"
LOG=/tmp/overnight.log

say() { echo "[$(date +%H:%M)] $*" >> "$LOG"; echo "[$(date +%H:%M)] $*"; }

say "waiting for dev push to finish ..."
while ! grep -q "=== done:" /tmp/dev_push.log; do sleep 120; done
say "push done — finish_dev pass 1"
$PY finish_dev.py >> "$LOG" 2>&1
say "facet rebuild 1"
(cd ../backend && .venv312/Scripts/python.exe -m app.services.product_facets) >> "$LOG" 2>&1

say "waiting for wide harvest to finish ..."
while ! grep -q "^done:" /tmp/rf_harvest_wide.log; do sleep 300; done
say "harvest done — second bot pass for new ASINs"
SKIP_SHOPIFY=1 SKIP_PUBLIC=1 RAINFOREST_DUMP_ONLY=1 DISCOVER_ONLY_PETS=dogs,cats \
  DISCOVER_CAP=9000 BOT_AUTO_APPROVE=1 \
  $PY catalog_bot.py --target dev --apply >> /tmp/dev_push2.log 2>&1
say "finish_dev pass 2"
$PY finish_dev.py >> "$LOG" 2>&1
say "facet rebuild 2"
(cd ../backend && .venv312/Scripts/python.exe -m app.services.product_facets) >> "$LOG" 2>&1
say "ALL DONE"
