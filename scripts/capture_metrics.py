"""Capture the numbers for the performance / resource / data-quality items.

These are the queries listed in appendix A of docs/inspection-checklist.md.
They are supporting queries; the five sample statements live in sql/.
All reads happen in a READ ONLY session and the output is written to
evidence/metrics.log by the caller (see README).
"""
import argparse
import sys

import db

Q_P95 = """
SELECT round(percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms))::int AS p95_ms,
       count(*)                                                             AS requests,
       count(*) FILTER (WHERE status_code >= 500)                            AS err5xx,
       round(100.0 * count(*) FILTER (WHERE status_code >= 500) / count(*), 2) AS err5xx_pct
FROM request_log
WHERE created_at >= current_date - 1
  AND created_at <  current_date"""

Q_CONN = """
SELECT count(*)                                                       AS backends,
       count(*) FILTER (WHERE state = 'idle in transaction'
                          AND now() - state_change > interval '5 minutes') AS idle_in_tx_over_5m,
       current_setting('max_connections')::int                       AS max_connections,
       round(100.0 * count(*) / current_setting('max_connections')::int, 1) AS used_pct
FROM pg_stat_activity
WHERE datname = current_database()"""

Q_OPP = """
SELECT count(*)                                                        AS opp_total,
       count(*) FILTER (WHERE amount_cents IS NULL OR amount_cents < 0)  AS amount_invalid
FROM opportunities
WHERE deleted_at IS NULL"""

Q_RES = """
SELECT metric_date, disk_used_pct, redis_mem_pct, db_conn_pct,
       backup_ok, backup_at, backup_duration_sec, jobs_total, jobs_failed
FROM server_metrics
WHERE metric_date = current_date - 1"""


def main():
    db.ensure_utf8_stdout()
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", default="s2899r1")
    parser.add_argument("--log", default=None, help="also write the console output to this UTF-8 file")
    args = parser.parse_args()
    if args.log:
        db.tee(args.log)
    conn = db.connect(schema=args.schema, read_only=True)
    with conn.cursor() as cur:
        cur.execute("SELECT version()")
        print("== #2899 supporting metrics (appendix A) ==")
        print("db version : %s" % cur.fetchone()[0].split(" on ")[0])
        print("session    : READ ONLY")
        print("")

        cur.execute(Q_P95)
        p95, requests, err5xx, err5xx_pct = cur.fetchone()
        print("[M1] api_p95_ms             = %s   (< 800 ms)" % p95)
        print("[M2] api_5xx_rate           = %s%%  (%s / %s, < 1%%)" % (err5xx_pct, err5xx, requests))

        cur.execute(Q_CONN)
        backends, idle_tx, max_conn, used_pct = cur.fetchone()
        print("[M3] db_backends            = %s / %s (%s%%)" % (backends, max_conn, used_pct))
        print("[M4] db_idle_in_tx_over_5m  = %s" % idle_tx)

        cur.execute(Q_OPP)
        opp_total, amount_invalid = cur.fetchone()
        print("[M5] opp_amount_invalid     = %s / %s" % (amount_invalid, opp_total))

        cur.execute(Q_RES)
        row = cur.fetchone()
        if row is None:
            print("[M6] server_metrics         = missing for D-1")
            return 1
        (mdate, disk, redis, dbconn, backup_ok, backup_at, duration, jobs_total, jobs_failed) = row
        print("[M6] disk_used_pct          = %s%%   (< 75%%)" % disk)
        print("[M7] redis_mem_pct          = %s%%   (< 70%%)" % redis)
        print("[M8] backup_ok              = %s   (%s, %s s)" % (backup_ok, backup_at.isoformat(), duration))
        print("[M9] scheduled_jobs_failed  = %s / %s   (%s)" % (jobs_failed, jobs_total, mdate))
        print("")
        print("RESULT: OK")
    conn.rollback()
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
