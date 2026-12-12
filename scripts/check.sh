#!/bin/bash
set -eu
export REQUESTS_PER_MINUTE=900 DATA_DIR="$(mktemp -d)" DAILY_LIMIT=0 USE_CATALOG=0 DATABASE_URL="" ADMIN_TOKEN="" ANTHROPIC_API_KEY=""
export RECOVERY_KEY="$(python -c 'import secrets;print(secrets.token_hex(32))')"
export ATLAS_TEST_DB=1
bash scripts/start.sh &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..30};do
  if curl -fsS http://127.0.0.1:8000/api/health 2>/dev/null;then break;fi
  sleep 1
done
python -m pytest -q
if [[ "${BROWSER:-0}" == "1" ]];then python tests/browser.py; fi
