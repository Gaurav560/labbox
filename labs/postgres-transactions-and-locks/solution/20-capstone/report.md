# Incident report: recharges and History tab, night of 29 November

## Timeline

02:04 two alerts: recharge timeouts for meter 4242 and a slow History tab. 02:06 pg_stat_activity showed two recharge
sessions waiting on a lock behind a psql-support session idle in transaction since 01:40. 02:09 pg_stat_statements put
the History query on top (35 ms mean, a sequential scan of a million rows). 02:12 the blocking session was ended and
the recharges went through. 02:15 the History index was rebuilt concurrently.

## Cause

A support engineer began a transaction at 01:40 to fix meter 4242's balance by hand and left without committing, so the
wallet row stayed locked. Separately, the 22:00 unused-index clean-up dropped the History tab's index on recharges,
because its scan counter had been reset the day before.

## Fix

Ended the idle-in-transaction session with pg_terminate_backend (its transaction rolled back), and created
recharges_meter_created_idx on (meter_id, created_at DESC) concurrently. Checked: a test recharge for 4242 completed at
once, and the History plan is an index scan under a millisecond.

## Prevention

idle_in_transaction_session_timeout of 60 seconds on gridpay, and lock_timeout of 3 seconds for recharge_api so a
recharge fails fast instead of hanging. In daylight: index clean-ups need a full month of scan counts and a review;
manual fixes go through a reviewed script, never an open psql transaction.
