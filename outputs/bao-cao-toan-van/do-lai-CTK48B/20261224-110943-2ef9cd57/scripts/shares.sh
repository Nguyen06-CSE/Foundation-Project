source "$(dirname "$0")/env.sh"
export PGDATABASE="flows$1"
createdb -T lib "$PGDATABASE"
export DATABASE_URL="$URI/$PGDATABASE" DOCUMENT_CLEANUP_DATABASE_URL="$URI/$PGDATABASE" DOCUMENT_CLEANUP_ENABLED=true
"$PY" "$D/scripts/shares.py" >"$D/tests/share$1.log" 2>&1 || tail -8 "$D/http/flow$1.log"
