set -eu
export D=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export PYTHONPATH="$PWD/backend" PY="$PWD/.venv/bin/python" STORAGE_BACKEND=local MINIO_ENDPOINT="" EMBEDDING_API_KEY="" SECRET_KEY="test-only-ctk48b" DOCUMENT_CLEANUP_ENABLED=false
export PGPASSWORD=$(cat /private/tmp/checkdacs0/ctkpw) PGHOST=127.0.0.1 PGUSER=postgres PGPORT=$(docker port ctk48b-temp-110943 5432/tcp|cut -d: -f2) PGDATABASE=ctk
test -n "$PGPORT"
export URI="postgresql+asyncpg://postgres:$PGPASSWORD@$PGHOST:$PGPORT"
export DATABASE_URL="$URI/ctk" TEST_DATABASE_URL="$URI/ctk" STATS_TEST_DATABASE_URL="$URI/ctk" PHASE6_LOCAL_DATABASE_URL="$URI/ctk" CLEAN_CHAIN_DATABASE_URL="$URI/clean" LIFECYCLE_TEST_DSN="postgresql://postgres:$PGPASSWORD@$PGHOST:$PGPORT/ctk"
export DOCUMENT_CLEANUP_DATABASE_URL="$DATABASE_URL"
