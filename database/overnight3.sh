#!/usr/bin/env bash
# Final pipeline: wait for the last 55-credit harvest -> final bot pass
# (ingests micro-harvest + last fetches) -> finish_dev -> facets.
cd /c/Users/santh/Projects/Doggy/database || exit 1
PY="../backend/.venv312/Scripts/python.exe"
LOG=/tmp/overnight3.log

say() { echo "[$(date +%H:%M)] $*" >> "$LOG"; echo "[$(date +%H:%M)] $*"; }

say "waiting for final 55-credit harvest ..."
while ! grep -q "^done:" /tmp/rf_harvest_last.log; do sleep 60; done
say "last harvest done — final bot pass"

SKIP_SHOPIFY=1 SKIP_PUBLIC=1 RAINFOREST_DUMP_ONLY=1 DISCOVER_ONLY_PETS=dogs,cats \
  DISCOVER_CAP=9000 BOT_AUTO_APPROVE=1 \
  $PY catalog_bot.py --target dev --apply >> /tmp/dev_push4.log 2>&1
say "final finish_dev"
$PY finish_dev.py >> "$LOG" 2>&1
say "facet rebuild"
(cd ../backend && .venv312/Scripts/python.exe -m app.services.product_facets) >> "$LOG" 2>&1
say "ALL DONE — credits fully used, pipeline complete"
