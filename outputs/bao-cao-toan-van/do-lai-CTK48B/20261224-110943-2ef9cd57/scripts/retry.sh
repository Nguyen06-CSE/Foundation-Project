source "$(dirname "$0")/env.sh"
DATABASE_URL="$URI/retrieval" "$PY" "$D/scripts/retrieval.py" --k 5 --configured-database --offline --require-pgvector --cache-dir /private/tmp/checkdacs0/cache --out-dir "$D/retrieval" >"$D/retrieval/final.log" 2>&1 || grep -m1 'Error:' "$D/retrieval/final.log"|cut -c1-150
export POSTGRES_PASSWORD="$PGPASSWORD"
id=$(docker run -d --rm --pull=never -p 127.0.0.1::5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=clean pgvector/pgvector:pg18)
trap 'docker stop "$id" >/dev/null' EXIT
port=$(docker port "$id" 5432/tcp |cut -d: -f2)
for i in {1..50}; do pg_isready -p "$port" -d clean -q && break; sleep 0.4;done
CLEAN_CHAIN_DATABASE_URL="postgresql+asyncpg://postgres:$PGPASSWORD@127.0.0.1:$port/clean" "$PY" -m pytest -q --tb=short backend/tests/test_migration_clean_chain.py --junitxml="$D/tests/chain.xml" >"$D/tests/chain.log" 2>&1
