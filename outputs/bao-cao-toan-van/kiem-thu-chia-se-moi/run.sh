set -eu
export D=$(cd "$(dirname "$0")" && pwd) PYTHONPATH="$PWD/backend" STORAGE_BACKEND=local MINIO_ENDPOINT="" EMBEDDING_API_KEY="" SECRET_KEY=test-only DOCUMENT_CLEANUP_ENABLED=false
export POSTGRES_PASSWORD=$(openssl rand -hex 20) PGDATABASE=ctk PGUSER=postgres PGHOST=127.0.0.1
export PGPASSWORD="$POSTGRES_PASSWORD"
id=$(docker run --rm --pull=never -d -p 127.0.0.1::5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=ctk pgvector/pgvector:pg18)
trap 'docker stop "$id" >/dev/null' EXIT
export PGPORT=$(docker port "$id" 5432/tcp|cut -d: -f2)
test -n "$PGPORT"
export DATABASE_URL="postgresql+asyncpg://postgres:$PGPASSWORD@$PGHOST:$PGPORT/ctk"
export DOCUMENT_CLEANUP_DATABASE_URL="$DATABASE_URL" TEST_DATABASE_URL="$DATABASE_URL"
for i in {1..50}; do pg_isready -q && break; sleep .4;done
.venv/bin/python -m alembic upgrade head >"$D/db.log" 2>&1
.venv/bin/python "$D/shares.py" >"$D/test.log" 2>&1
cat "$D/tests/shares.csv"
