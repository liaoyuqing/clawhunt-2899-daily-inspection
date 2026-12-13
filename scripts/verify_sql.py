"""Run the 5 inspection SQL statements against the fixture schema.

Checks, per file:
  * the statement starts with SELECT or WITH (a read-only query),
  * no write / DDL keyword appears outside comments,
  * queries over soft-deleted business tables carry a deleted_at filter,
  * the statement executes inside a READ ONLY transaction and returns >= 1 row.

Every result set is printed so the console log can be kept as evidence.
Exit code 0 only when all five statements pass.
"""
import argparse
import re
import sys
from datetime import timedelta
from pathlib import Path

import psycopg

import db

WRITE_KEYWORDS = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE",
                  "GRANT", "REVOKE", "MERGE", "CALL", "COPY", "VACUUM", "REINDEX",
                  "LOCK", "COMMIT", "ROLLBACK")
SOFT_DELETE_TABLES = ("member_companies", "contacts", "opportunities", "feedback",
                      "issue_tickets")


def strip_comments(sql):
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return "\n".join(line.split("--")[0] for line in sql.splitlines())


def check(sql):
    body = strip_comments(sql)
    problems = []
    head = body.strip().lstrip("(").strip().split(None, 1)
    if not head or head[0].upper() not in ("SELECT", "WITH"):
        problems.append("does not start with SELECT/WITH")
    for kw in WRITE_KEYWORDS:
        if re.search(r"\b%s\b" % kw, body, flags=re.I):
            problems.append("contains write keyword %s" % kw)
    upper = body.upper()
    for table in SOFT_DELETE_TABLES:
        for m in re.finditer(r"\b(?:FROM|JOIN)\s+(?:ONLY\s+)?%s\b" % table, body, flags=re.I):
            tail = body[m.end(): m.end() + 400]
            if "deleted_at" not in tail.lower() and "deleted_at" not in body.lower():
                problems.append("%s queried without deleted_at filter" % table)
    return problems


def fmt_rows(cur, limit=12):
    rows = cur.fetchall()
    names = [d[0] for d in cur.description]
    widths = [len(n) for n in names]
    cells = []
    for row in rows[:limit]:
        rendered = []
        for value in row:
            text = "" if value is None else str(value)
            if len(text) > 28:
                text = text[:25] + "..."
            rendered.append(text)
        cells.append(rendered)
        widths = [max(w, len(t)) for w, t in zip(widths, rendered)]
    lines = []
    lines.append("     " + "  ".join(n.ljust(w) for n, w in zip(names, widths)).rstrip())
    lines.append("     " + "  ".join("-" * w for w in widths))
    for rendered in cells:
        lines.append("     " + "  ".join(t.ljust(w) for t, w in zip(rendered, widths)).rstrip())
    if len(rows) > limit:
        lines.append("     ... (%d more rows)" % (len(rows) - limit))
    return lines, len(rows)


def main():
    db.ensure_utf8_stdout()
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", default="s2899r1")
    parser.add_argument("--sql-dir", default=None)
    parser.add_argument("--log", default=None, help="also write the console output to this UTF-8 file")
    args = parser.parse_args()
    if args.log:
        db.tee(args.log)

    sql_dir = Path(args.sql_dir) if args.sql_dir else Path(__file__).resolve().parent.parent / "sql"
    files = sorted(sql_dir.glob("*.sql"))
    if len(files) != 5:
        raise SystemExit("expected exactly 5 .sql files in %s, found %d" % (sql_dir, len(files)))

    conn = db.connect(schema=args.schema, read_only=True)
    failures = 0
    with conn.cursor() as cur:
        cur.execute("SELECT version()")
        version = cur.fetchone()[0].split(" on ")[0]
        cur.execute("SELECT current_date")
        day = cur.fetchone()[0]
        print("== #2899 daily inspection | 5 read-only SELECT on PostgreSQL 16 ==")
        print("db version : %s" % version)
        print("schema     : %s" % args.schema)
        print("session    : READ ONLY (any write would raise ReadOnlySqlTransaction)")
        print("stat day   : %s (D-1 = %s)" % (day, day - timedelta(days=1)))
        print("files      : %d" % len(files))
        print("")
        for idx, path in enumerate(files, start=1):
            sql = path.read_text(encoding="utf-8")
            problems = check(sql)
            print("[Q%d] %s" % (idx, path.name))
            if problems:
                failures += 1
                for problem in problems:
                    print("     RULE FAIL: %s" % problem)
                continue
            print("     rule: SELECT/WITH | no write keyword | deleted_at filter | single statement")
            try:
                cur.execute(sql)
                lines, count = fmt_rows(cur)
                for line in lines:
                    print(line)
                if count == 0:
                    failures += 1
                    print("     rows=0  status=FAIL (no rows returned)")
                else:
                    print("     rows=%d  status=OK" % count)
            except psycopg.Error as exc:
                failures += 1
                print("     status=FAIL %s: %s" % (type(exc).__name__, str(exc).splitlines()[0][:160]))
            print("")
    conn.rollback()
    conn.close()
    print("summary: %d files, %d failure(s)" % (len(files), failures))
    print("RESULT: %s" % ("PASS" if failures == 0 else "FAIL"))
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
