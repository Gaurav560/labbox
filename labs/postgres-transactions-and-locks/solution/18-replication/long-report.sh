#!/usr/bin/env bash
# Chapter 18: a long report on the replica, while the primary goes on working.   bash long-report.sh
# The report adds up all wallets, works for 15 seconds, and adds them up again, in one REPEATABLE READ transaction, so
# both sums come from the same moment. Meanwhile the primary changes every wallet and vacuums the table.
start=$SECONDS
report() {
  psql -h 127.0.0.1 -p 5433 -U reports -qAt -v ON_ERROR_STOP=1 <<'SQL'
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT 'replica: first sum   ' || sum(balance_paise) || ' paise' FROM wallets;
SELECT 'replica: 15 s of work' || pg_sleep(15);
SELECT 'replica: second sum  ' || sum(balance_paise) || ' paise' FROM wallets;
COMMIT;
SQL
  if [ $? = 0 ]; then echo "replica: the report FINISHED after $((SECONDS - start)) s"
  else echo "replica: the report was CANCELLED after $((SECONDS - start)) s"; fi
}
report &
sleep 2
echo "primary: every wallet changes, then VACUUM"
psql -q -c "UPDATE wallets SET updated_at = now()"
psql -c "VACUUM (VERBOSE) wallets" 2>&1 | grep -E "^tuples:|^removable cutoff"
wait
