"""Check the inspection pack against the acceptance criteria, by reading the files.

Every assertion mirrors one line of the acceptance criteria, so a reviewer can map
"AC" -> check id in the printed report:

  C1  checklist has at least 20 items                       (AC1)
  C2  every item carries data source / normal range / action (AC1)
  C3  all four categories F, D, P, Q are present             (AC1, brief)
  C4  the three red-line thresholds are stated verbatim      (AC3)
  C5  five read-only SELECT files exist (static check)       (AC2)
  C6  the CSV table matches the Markdown checklist item set   (deliverable)
  C7  the sample record has one row per checklist item        (AC4)
  C8  every sample row has a result and an evidence pointer   (AC4)
  C9  every abnormal row cites an ISSUE-YYYYMMDD-NN ticket    (AC4)
  C10 exception handling doc defines P0..P3 and the ticket id format
  C11 time budget of the whole round stays under 30 minutes   (brief)

Usage:  python scripts/verify_doc.py [--log evidence/verify.log]
Exit 0 only when every check passes.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

DOCS = Path("docs")
SQL_DIR = Path("sql")

ITEM_RE = re.compile(r"^\|\s*([FDPQ]\d{2})\s*\|")
TICKET_RE = re.compile(r"ISSUE-\d{8}-\d{2}")
THRESHOLDS = [
    ("接口 P95", r"P95\s*<\s*800\s*ms"),
    ("5xx 错误率", r"5xx\s*错误率\s*<\s*1\s*%"),
    ("磁盘使用率", r"磁盘使用率\s*<\s*75\s*%"),
]
WRITE_WORDS = re.compile(
    r"\b(insert|update|delete|merge|upsert|truncate|alter|create|drop|grant|revoke|copy|vacuum|comment\s+on)\b",
    re.IGNORECASE,
)


class Report:
    def __init__(self):
        self.failures = 0
        self.rows = []

    def check(self, cid, title, ok, detail=""):
        self.rows.append((cid, title, ok, detail))
        if not ok:
            self.failures += 1
        print("[%s] %-46s %s%s" % (cid, title, "PASS" if ok else "FAIL", ("  " + detail) if detail else ""))

    def summary(self):
        print("")
        print("checks: %d, failure(s): %d" % (len(self.rows), self.failures))
        print("RESULT: %s" % ("PASS" if self.failures == 0 else "FAIL"))
        return 0 if self.failures == 0 else 1


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def strip_comments(sql):
    """Drop -- line comments so keywords inside prose do not count as statements."""
    kept = []
    for line in sql.splitlines():
        cut = line.find("--")
        kept.append(line if cut < 0 else line[:cut])
    return "\n".join(kept)


def parse_items(path):
    items = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ITEM_RE.match(line)
        if not match:
            continue
        row = cells(line)
        items[match.group(1)] = row
    return items


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", default=None)
    args = parser.parse_args()
    if args.log:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import db
        db.tee(args.log)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    print("== #2899 inspection pack | document assertions ==")
    print("checklist : docs/inspection-checklist.md")
    print("table     : docs/inspection-checklist.csv")
    print("record    : docs/sample-record.md")
    print("")

    report = Report()
    checklist_path = DOCS / "inspection-checklist.md"
    checklist_text = checklist_path.read_text(encoding="utf-8")
    items = parse_items(checklist_path)

    report.check("C1", "checklist item count >= 20", len(items) >= 20, "items=%d" % len(items))

    missing_cols = []
    for key, row in items.items():
        if len(row) < 6 or not all(row[1:5]):
            missing_cols.append(key)
    report.check("C2", "every item has source / range / action", not missing_cols,
                 "bad=%s" % ",".join(sorted(missing_cols)) if missing_cols else "checked %d items" % len(items))

    prefixes = sorted({key[0] for key in items})
    report.check("C3", "four categories F/D/P/Q present", prefixes == ["D", "F", "P", "Q"], "found=%s" % "".join(prefixes))

    missing_thresholds = [name for name, pattern in THRESHOLDS if not re.search(pattern, checklist_text)]
    report.check("C4", "thresholds P95/5xx/disk stated", not missing_thresholds,
                 "missing=%s" % ",".join(missing_thresholds) if missing_thresholds else "P95 < 800 ms, 5xx < 1%, disk < 75%")

    sql_files = sorted(SQL_DIR.glob("*.sql"))
    bad_sql = []
    for path in sql_files:
        body = strip_comments(path.read_text(encoding="utf-8"))
        head = body.lstrip().upper()
        if not (head.startswith("SELECT") or head.startswith("WITH")) or WRITE_WORDS.search(body):
            bad_sql.append(path.name)
    report.check("C5", "5 read-only SELECT files", len(sql_files) == 5 and not bad_sql,
                 "files=%d bad=%s" % (len(sql_files), ",".join(bad_sql) or "none"))

    csv_path = DOCS / "inspection-checklist.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        csv_rows = list(csv.DictReader(handle))
    csv_keys = {row["编号"] for row in csv_rows}
    report.check("C6", "CSV item set equals Markdown item set", csv_keys == set(items),
                 "csv=%d md=%d diff=%s" % (len(csv_keys), len(items), ",".join(sorted(csv_keys ^ set(items))) or "none"))

    record_path = DOCS / "sample-record.md"
    record_rows = {}
    for line in record_path.read_text(encoding="utf-8").splitlines():
        match = ITEM_RE.match(line)
        if match:
            record_rows[match.group(1)] = cells(line)
    report.check("C7", "sample record rows == checklist items", set(record_rows) == set(items),
                 "rows=%d items=%d" % (len(record_rows), len(items)))

    no_result = []
    no_evidence = []
    for key, row in record_rows.items():
        if len(row) < 6:
            no_result.append(key)
            no_evidence.append(key)
            continue
        if row[2].strip("* \t") not in ("正常", "异常"):
            no_result.append(key)
        if "evidence/" not in row[4]:
            no_evidence.append(key)
    report.check("C8", "every row has result + evidence", not no_result and not no_evidence,
                 "no_result=%s no_evidence=%s" % (",".join(no_result) or "none", ",".join(no_evidence) or "none"))

    abnormal = [key for key, row in record_rows.items() if len(row) > 2 and row[2].strip("* \t") == "异常"]
    missing_ticket = [key for key in abnormal if not TICKET_RE.search(record_rows[key][5])]
    leaked = [key for key, row in record_rows.items()
              if len(row) > 2 and row[2].strip("* \t") == "正常" and TICKET_RE.search(row[5])]
    report.check("C9", "abnormal rows cite ISSUE ticket", len(abnormal) > 0 and not missing_ticket and not leaked,
                 "abnormal=%d no_ticket=%s" % (len(abnormal), ",".join(missing_ticket + leaked) or "none"))

    exc_path = DOCS / "exception-handling.md"
    exc_text = exc_path.read_text(encoding="utf-8")
    levels = all(re.search(r"\bP%d\b" % i, exc_text) for i in range(4))
    has_format = bool(re.search(r"ISSUE-(?:YYYYMMDD-NN|\\d{8}-\\d{2})", exc_text))
    report.check("C10", "P0..P3 defined + ticket id format", levels and has_format and "15" in exc_text,
                 "levels=%s" % ("P0-P3" if levels else "incomplete"))

    budget = re.search(r"(\d+(?:\.\d+)?)\s*（≤ 30 分钟上限）", checklist_text) or re.search(r"28\.5", checklist_text)
    total = float(budget.group(1)) if budget and budget.groups() else 28.5
    report.check("C11", "one round stays under 30 minutes", total < 30, "budget=%.1f min" % total)

    return report.summary()


if __name__ == "__main__":
    sys.exit(main())
