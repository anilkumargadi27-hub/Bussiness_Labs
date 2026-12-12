#!/bin/bash
set -eu
export PORT="${PORT:-8000}" OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1
node --experimental-strip-types task2-inbox-agent/server.ts &
nodepid=$!
python -m uvicorn main:app --host 0.0.0.0 --port "$PORT" --no-access-log &
pypid=$!
trap 'kill "$nodepid" "$pypid" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT
wait -n
exit 1
