#!/usr/bin/env bash
# Tail pipeline: wait for dev_push2 + final micro-harvest -> third bot pass
# (ingests the last ~340 walk-gear ASINs) -> finish_dev -> facets.
cd /c/Users/santh/Projects/Doggy/database || exit 1
PY="../backend/.venv312/Scripts/python.exe"
LOG=/tmp/overnight2.log

say() { echo "[$(date +%H:%M)] $*" >> "$LOG"; echo "[$(date +%H:%M)] $*"; }

say "waiting for dev_push2 ..."
while ! grep -q "=== done:" /tmp/dev_push2.log; do sleep 180; done
say "dev_push2 done"

say "waiting for final micro-harvest ..."
while ! grep -q "^done:" /tmp/rf_harvest_final.log; do sleep 120; done
say "micro-harvest done — third bot pass"

SKIP_SHOPIFY=1 SKIP_PUBLIC=1 RAINFOREST_DUMP_ONLY=1 DISCOVER_ONLY_PETS=dogs,cats \
  DISCOVER_CAP=9000 BOT_AUTO_APPROVE=1 \
  $PY catalog_bot.py --target dev --apply >> /tmp/dev_push3.log 2>&1
say "finish_dev pass 3"
$PY finish_dev.py >> "$LOG" 2>&1
say "facet rebuild 3"
(cd ../backend && .venv312/Scripts/python.exe -m app.services.product_facets) >> "$LOG" 2>&1
say "ALL DONE"
