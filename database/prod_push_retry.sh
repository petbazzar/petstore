#!/usr/bin/env bash
# Prod push with auto-retry: re-runs the bot until it prints its done marker
# (dedupe makes every restart resume where it left off).
cd /c/Users/santh/Projects/Doggy/database || exit 1
PY="../backend/.venv312/Scripts/python.exe"

for i in $(seq 1 15); do
    if grep -q "=== done:" /tmp/prod_push.log; then
        echo "prod push done marker found — exiting"
        exit 0
    fi
    echo "[$(date +%H:%M)] prod push attempt $i" >> /tmp/prod_retry.log
    SKIP_SHOPIFY=1 SKIP_PUBLIC=1 RAINFOREST_DUMP_ONLY=1 DISCOVER_ONLY_PETS=dogs,cats \
      DISCOVER_CAP=9000 BOT_AUTO_APPROVE=1 \
      $PY catalog_bot.py --target prod --apply >> /tmp/prod_push.log 2>&1
    sleep 15
done
echo "gave up after 15 attempts" >> /tmp/prod_retry.log
