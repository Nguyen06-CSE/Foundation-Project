source "$(dirname "$0")/env.sh"
mkdir -p /private/tmp/checkdacs0/cache
cp backend/tests/evaluation/.runtime/phase2/vectors.json /private/tmp/checkdacs0/cache/
export PA3_TEST=1
set +e
DATABASE_URL="$URI/retrieval" "$PY" backend/tests/evaluation/run_hybrid_benchmark.py --k 5 --configured-database --offline --require-pgvector --cache-dir /private/tmp/checkdacs0/cache --out-dir "$D/retrieval" >"$D/retrieval/run.log" 2>&1
echo "retrieval $?"
"$PY" -m pytest -q -rs --tb=short backend/tests/test_{migration_clean_chain,batch2_integrity_constraints,document_storage,storage_dedup,shares,document_lifecycle_pg,document_lifecycle_http,postgresql_pa3,postgresql_activity,schema_sync_shares_and_community_stats,search_unaccent_integration,document_insights,document_indexing,hybrid_search,phase6_local_permissions,embedding_gateway,embedding_rate_limit,document_preview_and_summary}.py --junitxml="$D/tests/pytest.xml" >"$D/tests/pytest.log" 2>&1
echo "pytest $?"
tail -6 "$D/tests/pytest.log"
