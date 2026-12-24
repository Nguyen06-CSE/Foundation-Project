set -eu
umask 077
openssl rand -hex 18 > /private/tmp/checkdacs0/ctkpw
export POSTGRES_PASSWORD=$(cat /private/tmp/checkdacs0/ctkpw)
docker run --name ctk48b-temp-110943 --pull=never --rm -d -p 127.0.0.1::5432 -e POSTGRES_PASSWORD -e POSTGRES_DB=ctk pgvector/pgvector:pg18
source "$(dirname "$0")/env.sh"
for i in {1..50}; do pg_isready -q && break; sleep 0.4; done
createdb clean
"$PY" -m alembic upgrade head >"$D/environment/migrate.log" 2>&1 || { tail -5 "$D/environment/migrate.log";exit 1; }
{ date; git rev-parse HEAD; sw_vers; sysctl hw.memsize hw.ncpu machdep.cpu.brand_string; docker info --format '{{.ServerVersion}} {{.NCPU}} {{.MemTotal}}'; "$PY" -V; "$PY" -m pip list |grep -Ei 'sqlalchemy|asyncpg|psycopg'; psql -X -c "select version(); table alembic_version; select extname,extversion from pg_extension; select name,setting,unit from pg_settings where name in ('transaction_isolation','shared_buffers','work_mem','effective_cache_size','jit','max_parallel_workers','synchronous_commit','fsync');"; } >"$D/environment/system.txt"
pg_dump -s --no-owner --no-acl >"$D/environment/schema.sql" || docker exec ctk48b-temp-110943 pg_dump -U postgres -d ctk -s --no-owner --no-acl >"$D/environment/schema.sql"
cat "$D/environment/system.txt"
createdb -T ctk stats
createdb -T ctk lib
createdb retrieval
createdb -T ctk gin_a
STATS_TEST_DATABASE_URL="$URI/stats" "$PY" backend/tests/evaluation/benchmark_document_stats.py >"$D/stats/integrated.csv"
