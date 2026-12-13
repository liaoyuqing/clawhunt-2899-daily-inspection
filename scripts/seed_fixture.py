"""Create and seed a disposable fixture schema with entirely fictional data.

Used to demonstrate the 5 read-only inspection SQL statements on PostgreSQL 16.
Every company, contact, phone number and ticket in this schema is invented;
phones use a 139-prefixed fictional range and e-mails use example.invalid, so nothing
here can reach a real person or a real mailbox.

Usage (connection settings from env - see README):
    python scripts/seed_fixture.py [--schema s2899r1]
"""
import argparse
import random
import sys
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import db

NS = uuid.UUID("6f1b1d2a-0000-0000-0000-000000002899")
TZ = ZoneInfo("Asia/Shanghai")
ORG_A = uuid.uuid5(NS, "org-a")
SITE_A = uuid.uuid5(NS, "site-a")
ORG_B = uuid.uuid5(NS, "org-b")
SITE_B = uuid.uuid5(NS, "site-b")
SYSTEM_USER = uuid.uuid5(NS, "system")
CODE_ALPHABET = "0123456789ABCDEFGHJKLMNPQRTUWXY"

DDL = [
    """CREATE TABLE member_companies (
           id uuid PRIMARY KEY,
           org_id uuid NOT NULL,
           site_id uuid NOT NULL,
           name text NOT NULL,
           industry text,
           member_level text,
           unified_social_credit_code text,
           created_at timestamptz NOT NULL,
           created_by uuid NOT NULL,
           updated_at timestamptz NOT NULL,
           deleted_at timestamptz)""",
    """CREATE TABLE contacts (
           id uuid PRIMARY KEY,
           org_id uuid NOT NULL,
           company_id uuid NOT NULL,
           name text NOT NULL,
           phone text,
           email text,
           title text,
           created_at timestamptz NOT NULL,
           created_by uuid NOT NULL,
           updated_at timestamptz NOT NULL,
           deleted_at timestamptz)""",
    """CREATE TABLE opportunities (
           id uuid PRIMARY KEY,
           org_id uuid NOT NULL,
           company_id uuid NOT NULL,
           title text NOT NULL,
           stage text NOT NULL,
           amount_cents bigint,
           owner_name text,
           created_at timestamptz NOT NULL,
           created_by uuid NOT NULL,
           updated_at timestamptz NOT NULL,
           deleted_at timestamptz)""",
    """CREATE TABLE feedback (
           id uuid PRIMARY KEY,
           org_id uuid NOT NULL,
           source text NOT NULL,
           category text,
           content text NOT NULL,
           severity text,
           status text NOT NULL,
           created_at timestamptz NOT NULL,
           created_by uuid NOT NULL,
           updated_at timestamptz NOT NULL,
           deleted_at timestamptz)""",
    """CREATE TABLE issue_tickets (
           id uuid PRIMARY KEY,
           issue_no text NOT NULL UNIQUE,
           title text NOT NULL,
           severity text NOT NULL,
           status text NOT NULL,
           first_response_at timestamptz,
           created_at timestamptz NOT NULL,
           created_by uuid NOT NULL,
           updated_at timestamptz NOT NULL,
           deleted_at timestamptz)""",
    """CREATE TABLE auth_deleted_log (
           id uuid PRIMARY KEY,
           entity_table text NOT NULL,
           entity_id uuid NOT NULL,
           org_id uuid NOT NULL,
           deleted_at timestamptz NOT NULL,
           deleted_by uuid NOT NULL,
           reason text)""",
    """CREATE TABLE request_log (
           id bigserial PRIMARY KEY,
           route text NOT NULL,
           method text NOT NULL,
           status_code int NOT NULL,
           latency_ms int NOT NULL,
           created_at timestamptz NOT NULL)""",
    """CREATE TABLE server_metrics (
           id uuid PRIMARY KEY,
           metric_date date NOT NULL UNIQUE,
           disk_used_pct numeric(5,2) NOT NULL,
           redis_mem_pct numeric(5,2) NOT NULL,
           db_conn_pct numeric(5,2) NOT NULL,
           backup_ok boolean NOT NULL,
           backup_at timestamptz,
           backup_duration_sec int,
           jobs_total int NOT NULL,
           jobs_failed int NOT NULL)""",
    "CREATE INDEX ix_companies_created ON member_companies (created_at)",
    "CREATE INDEX ix_contacts_phone ON contacts (phone)",
    "CREATE INDEX ix_deleted_log_day ON auth_deleted_log (deleted_at, entity_table)",
    "CREATE INDEX ix_request_log_created ON request_log (created_at)",
]


def at(day, hh, mm, ss=0):
    return datetime.combine(day, time(hh, mm, ss), tzinfo=TZ)


def uid(kind, key):
    return uuid.uuid5(NS, "%s:%s" % (kind, key))


def credit_code(seed_text):
    """18-char code from an alphabet that satisfies the GB 32100 charset."""
    rnd = random.Random("code-" + str(seed_text))
    body = "91" + "".join(rnd.choice(CODE_ALPHABET) for _ in range(16))
    return body


def build(day):
    """Return row dicts for every table, relative to inspection day `day`."""
    d = day
    companies = []
    for i in range(1, 41):
        if i <= 30:
            created = at(d - timedelta(days=6 + (30 - i)), 9, 10 + (i % 40))
            code = credit_code(i)
        elif i <= 38:
            created = at(d - timedelta(days=1), 10, 5 + i)
            code = credit_code(i)
        else:
            created = at(d, 9, 5 + i)
            code = credit_code(i)
        if i in (31, 34):
            code = None
        elif i == 32:
            code = ""
        elif i == 33:
            code = "91310000MA1FL0"
        companies.append(dict(
            id=uid("company", i),
            org_id=ORG_A if i % 2 else ORG_B,
            site_id=SITE_A if i % 2 else SITE_B,
            name="虚构会员企业%02d" % i,
            industry=["先进制造", "现代服务", "数字文创", "供应链"][i % 4],
            member_level=["普通", "银卡", "金卡"][i % 3],
            unified_social_credit_code=code,
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))

    for idx, when in [
        (5, at(d - timedelta(days=1), 16, 20)), (6, at(d - timedelta(days=1), 16, 22)),
        (7, at(d - timedelta(days=1), 16, 25)), (8, at(d - timedelta(days=2), 11, 5)),
        (9, at(d - timedelta(days=2), 11, 7)), (10, at(d - timedelta(days=2), 11, 9)),
    ]:
        companies[idx - 1]["deleted_at"] = when

    contacts = []
    for i in range(1, 55):
        contacts.append(dict(
            id=uid("contact", i),
            org_id=ORG_A if i % 2 else ORG_B,
            company_id=uid("company", 1 + (i % 30)),
            name="虚构联系人%02d" % i,
            phone="1390000%04d" % i,
            email="contact%02d@example.invalid" % i,
            title=["会长", "秘书长", "项目经理", "行政主管"][i % 4],
            created_at=at(d - timedelta(days=20 - (i % 15)), 14, i % 60),
            created_by=SYSTEM_USER,
            updated_at=at(d - timedelta(days=20 - (i % 15)), 14, i % 60),
            deleted_at=None,
        ))
    for j in range(3):
        i = 55 + j
        contacts.append(dict(
            id=uid("contact", i),
            org_id=ORG_A,
            company_id=uid("company", 1),
            name="虚构联系人%02d" % i,
            phone="13900001111",
            email="contact%02d@example.invalid" % i,
            title="招商专员",
            created_at=at(d - timedelta(days=3 - j), 15, 10 + j),
            created_by=SYSTEM_USER,
            updated_at=at(d - timedelta(days=3 - j), 15, 10 + j),
            deleted_at=None,
        ))
    for j, phone in enumerate(["1380000", "139123456789"], start=58):
        contacts.append(dict(
            id=uid("contact", j),
            org_id=ORG_B,
            company_id=uid("company", 2),
            name="虚构联系人%02d" % j,
            phone=phone,
            email="contact%02d@example.invalid" % j,
            title="会员服务",
            created_at=at(d - timedelta(days=2), 16, j % 60),
            created_by=SYSTEM_USER,
            updated_at=at(d - timedelta(days=2), 16, j % 60),
            deleted_at=None,
        ))

    for idx, when in [
        (20, at(d - timedelta(days=1), 15, 40)), (21, at(d - timedelta(days=1), 15, 42)),
        (22, at(d - timedelta(days=1), 15, 45)), (23, at(d - timedelta(days=1), 15, 47)),
        (24, at(d - timedelta(days=1), 15, 50)), (25, at(d - timedelta(days=2), 10, 15)),
        (26, at(d - timedelta(days=2), 10, 17)), (27, at(d - timedelta(days=2), 10, 19)),
        (28, at(d - timedelta(days=2), 10, 21)), (29, at(d - timedelta(days=2), 10, 23)),
    ]:
        contacts[idx - 1]["deleted_at"] = when

    stages = ["NEW", "FOLLOW_UP", "NEGOTIATION", "WON"]
    opportunities = []
    for i in range(1, 31):
        created = at(d - timedelta(days=25 - (i % 20)), 10, i % 60)
        opportunities.append(dict(
            id=uid("opp", i),
            org_id=ORG_A if i % 2 else ORG_B,
            company_id=uid("company", 1 + (i % 30)),
            title="虚构商机%02d · 资源对接" % i,
            stage=stages[i % 4],
            amount_cents=1200000 + i * 25000,
            owner_name="招商员%02d" % (1 + i % 5),
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))
    for idx, when in [
        (1, at(d - timedelta(days=1), 17, 5)), (2, at(d - timedelta(days=1), 17, 8)),
        (3, at(d - timedelta(days=1), 17, 11)), (4, at(d - timedelta(days=1), 17, 14)),
        (5, at(d - timedelta(days=1), 17, 17)), (6, at(d - timedelta(days=1), 17, 20)),
    ]:
        opportunities[idx - 1]["deleted_at"] = when
    for idx, when in [
        (7, at(d - timedelta(days=2), 14, 30)), (8, at(d - timedelta(days=2), 14, 33)),
        (9, at(d - timedelta(days=2), 14, 36)), (10, at(d - timedelta(days=2), 14, 39)),
        (11, at(d - timedelta(days=2), 14, 42)), (12, at(d - timedelta(days=2), 14, 45)),
        (13, at(d - timedelta(days=2), 14, 48)),
    ]:
        opportunities[idx - 1]["deleted_at"] = when

    feedback = []
    for i in range(1, 25):
        created = at(d - timedelta(days=21 - (i % 18)), 11, i % 60)
        feedback.append(dict(
            id=uid("feedback", i),
            org_id=ORG_A,
            source=["小程序", "官网", "工作台", "客服转记"][i % 4],
            category=["功能异常", "体验建议", "数据问题", "其他"][i % 4],
            content="虚构反馈记录 %02d：会员端操作体验建议。" % i,
            severity=["P2", "P3", "P3"][i % 3],
            status="closed",
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))
    for i in range(25, 32):
        created = at(d - timedelta(days=1), 9 + (i % 8), (i * 7) % 60)
        feedback.append(dict(
            id=uid("feedback", i),
            org_id=ORG_A if i % 2 else ORG_B,
            source=["小程序", "官网", "工作台"][i % 3],
            category=["功能异常", "体验建议", "数据问题"][i % 3],
            content="虚构反馈记录 %02d：昨日新增反馈，待值班员定级。" % i,
            severity=None if i <= 28 else ("P2" if i == 29 else "P3"),
            status="new",
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))
    for i in range(32, 38):
        created = at(d - timedelta(days=2), 10 + (i % 6), (i * 11) % 60)
        feedback.append(dict(
            id=uid("feedback", i),
            org_id=ORG_A,
            source="官网",
            category="体验建议",
            content="虚构反馈记录 %02d：前日已闭环反馈，用于环比对照。" % i,
            severity="P3",
            status="closed",
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))

    for idx, when in [(1, at(d - timedelta(days=1), 18, 10))]:
        feedback[idx - 1]["deleted_at"] = when
    for idx in range(2, 9):
        feedback[idx - 1]["deleted_at"] = at(d - timedelta(days=1), 18, 10 + idx)
    for idx in range(9, 16):
        feedback[idx - 1]["deleted_at"] = at(d - timedelta(days=2), 12, 0 + idx)

    tickets = []
    now = datetime.now(TZ)
    today_specs = [
        ("01", "前一日新增企业 3 家缺统一社会信用代码、1 家格式非法", "P2", "in_progress", now - timedelta(minutes=90), now - timedelta(minutes=70)),
        ("02", "虚构联系人58/59 手机号格式错误（2 条）", "P2", "in_progress", now - timedelta(minutes=80), now - timedelta(minutes=60)),
        ("03", "昨日新增反馈 4 条未定级，超 2 小时未处理", "P2", "open", now - timedelta(minutes=70), now - timedelta(minutes=40)),
        ("04", "网关 5xx 瞬时突增 P1 告警待首次响应（超 30 分钟）", "P1", "open", now - timedelta(minutes=75), None),
    ]
    for no, title, sev, status, created, first_resp in today_specs:
        tickets.append(dict(
            id=uid("ticket", "%s-%s" % (d.isoformat(), no)),
            issue_no="ISSUE-%s-%s" % (d.strftime("%Y%m%d"), no),
            title=title,
            severity=sev,
            status=status,
            first_response_at=first_resp,
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created,
            deleted_at=None,
        ))
    for i in range(1, 21):
        created = at(d - timedelta(days=1 + (i % 6)), 9, i % 60)
        status = "closed" if i <= 17 else ("in_progress" if i <= 19 else "open")
        tickets.append(dict(
            id=uid("ticket", "hist-%d" % i),
            issue_no="ISSUE-%s-%02d" % (created.strftime("%Y%m%d"), 10 + i),
            title="虚构历史问题单 %02d" % i,
            severity=["P2", "P3"][i % 2],
            status=status,
            first_response_at=created + timedelta(minutes=12),
            created_at=created,
            created_by=SYSTEM_USER,
            updated_at=created + timedelta(hours=2),
            deleted_at=None,
        ))

    deleted_log = []
    for table, rows in (
        ("member_companies", companies),
        ("contacts", contacts),
        ("opportunities", opportunities),
        ("feedback", feedback),
    ):
        for row in rows:
            if row["deleted_at"]:
                deleted_log.append(dict(
                    id=uid("del", "%s:%s" % (table, row["id"])),
                    entity_table=table,
                    entity_id=row["id"],
                    org_id=row["org_id"],
                    deleted_at=row["deleted_at"],
                    deleted_by=SYSTEM_USER,
                    reason="值班员在演练环境执行的软删除",
                ))

    rnd = random.Random(2899)
    routes = ["/api/v1/members/search", "/api/v1/auth/login", "/api/v1/activities",
              "/api/v1/opportunities", "/api/v1/dashboard/summary"]
    yday = d - timedelta(days=1)
    base = at(yday, 0, 0)
    requests = []
    error_slots = set(rnd.sample(range(620), 5))
    for i in range(620):
        r = rnd.random()
        if r < 0.78:
            latency = rnd.randint(100, 350)
        elif r < 0.985:
            latency = rnd.randint(350, 650)
        else:
            latency = rnd.randint(650, 2500)
        status = 200
        if i in error_slots:
            status = [500, 502, 503][i % 3]
            latency = max(latency, 900)
        requests.append(dict(
            route=routes[i % len(routes)],
            method="GET" if i % 5 else "POST",
            status_code=status,
            latency_ms=latency,
            created_at=base + timedelta(seconds=i * 139),
        ))

    metrics = [
        dict(id=uid("metric", "d-1"), metric_date=yday, disk_used_pct=71.20,
             redis_mem_pct=62.40, db_conn_pct=38.50, backup_ok=True,
             backup_at=at(yday, 2, 0), backup_duration_sec=374, jobs_total=48, jobs_failed=0),
        dict(id=uid("metric", "d-2"), metric_date=d - timedelta(days=2), disk_used_pct=70.60,
             redis_mem_pct=61.10, db_conn_pct=41.20, backup_ok=True,
             backup_at=at(d - timedelta(days=2), 2, 0), backup_duration_sec=361, jobs_total=48, jobs_failed=1),
    ]

    return dict(companies=companies, contacts=contacts, opportunities=opportunities,
                feedback=feedback, tickets=tickets, deleted_log=deleted_log,
                requests=requests, metrics=metrics)


INSERT_SQL = {
    "member_companies": """INSERT INTO member_companies
        (id, org_id, site_id, name, industry, member_level, unified_social_credit_code,
         created_at, created_by, updated_at, deleted_at)
        VALUES (%(id)s, %(org_id)s, %(site_id)s, %(name)s, %(industry)s, %(member_level)s,
                %(unified_social_credit_code)s, %(created_at)s, %(created_by)s, %(updated_at)s, %(deleted_at)s)""",
    "contacts": """INSERT INTO contacts
        (id, org_id, company_id, name, phone, email, title, created_at, created_by, updated_at, deleted_at)
        VALUES (%(id)s, %(org_id)s, %(company_id)s, %(name)s, %(phone)s, %(email)s, %(title)s,
                %(created_at)s, %(created_by)s, %(updated_at)s, %(deleted_at)s)""",
    "opportunities": """INSERT INTO opportunities
        (id, org_id, company_id, title, stage, amount_cents, owner_name, created_at, created_by, updated_at, deleted_at)
        VALUES (%(id)s, %(org_id)s, %(company_id)s, %(title)s, %(stage)s, %(amount_cents)s, %(owner_name)s,
                %(created_at)s, %(created_by)s, %(updated_at)s, %(deleted_at)s)""",
    "feedback": """INSERT INTO feedback
        (id, org_id, source, category, content, severity, status, created_at, created_by, updated_at, deleted_at)
        VALUES (%(id)s, %(org_id)s, %(source)s, %(category)s, %(content)s, %(severity)s, %(status)s,
                %(created_at)s, %(created_by)s, %(updated_at)s, %(deleted_at)s)""",
    "issue_tickets": """INSERT INTO issue_tickets
        (id, issue_no, title, severity, status, first_response_at, created_at, created_by, updated_at, deleted_at)
        VALUES (%(id)s, %(issue_no)s, %(title)s, %(severity)s, %(status)s, %(first_response_at)s,
                %(created_at)s, %(created_by)s, %(updated_at)s, %(deleted_at)s)""",
    "auth_deleted_log": """INSERT INTO auth_deleted_log
        (id, entity_table, entity_id, org_id, deleted_at, deleted_by, reason)
        VALUES (%(id)s, %(entity_table)s, %(entity_id)s, %(org_id)s, %(deleted_at)s, %(deleted_by)s, %(reason)s)""",
    "request_log": """INSERT INTO request_log
        (route, method, status_code, latency_ms, created_at)
        VALUES (%(route)s, %(method)s, %(status_code)s, %(latency_ms)s, %(created_at)s)""",
    "server_metrics": """INSERT INTO server_metrics
        (id, metric_date, disk_used_pct, redis_mem_pct, db_conn_pct, backup_ok,
         backup_at, backup_duration_sec, jobs_total, jobs_failed)
        VALUES (%(id)s, %(metric_date)s, %(disk_used_pct)s, %(redis_mem_pct)s, %(db_conn_pct)s,
                %(backup_ok)s, %(backup_at)s, %(backup_duration_sec)s, %(jobs_total)s, %(jobs_failed)s)""",
}


def p95(values):
    ordered = sorted(values)
    if not ordered:
        return 0
    idx = max(0, int(round(0.95 * (len(ordered) - 1))))
    return ordered[idx]


def main():
    db.ensure_utf8_stdout()
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", default="s2899r1")
    args = parser.parse_args()
    schema = args.schema
    if schema in ("public", "pg_catalog", "information_schema") or not schema.replace("_", "").isalnum():
        raise SystemExit("refusing unsafe schema name: %r" % schema)

    conn = db.connect()
    with conn.cursor() as cur:
        cur.execute("SELECT current_date")
        day = cur.fetchone()[0]
        data = build(day)

        cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % schema)
        cur.execute("CREATE SCHEMA %s" % schema)
        cur.execute("SET search_path TO %s" % schema)
        for stmt in DDL:
            cur.execute(stmt)

        cur.executemany(INSERT_SQL["member_companies"], data["companies"])
        cur.executemany(INSERT_SQL["contacts"], data["contacts"])
        cur.executemany(INSERT_SQL["opportunities"], data["opportunities"])
        cur.executemany(INSERT_SQL["feedback"], data["feedback"])
        cur.executemany(INSERT_SQL["issue_tickets"], data["tickets"])
        cur.executemany(INSERT_SQL["auth_deleted_log"], data["deleted_log"])
        cur.executemany(INSERT_SQL["request_log"], data["requests"])
        cur.executemany(INSERT_SQL["server_metrics"], data["metrics"])
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SET search_path TO %s" % schema)
        print("[seed] schema      : %s" % schema)
        print("[seed] dsn (masked): %s" % db.masked_dsn())
        print("[seed] stat day D  : %s (inspection day, previous day = %s)" % (day, day - timedelta(days=1)))
        for table in ("member_companies", "contacts", "opportunities", "feedback",
                      "issue_tickets", "auth_deleted_log", "request_log", "server_metrics"):
            cur.execute("SELECT count(*) FROM %s" % table)
            print("[seed] %-18s %d rows" % (table, cur.fetchone()[0]))
        lat = [r["latency_ms"] for r in data["requests"]]
        errs = [r for r in data["requests"] if r["status_code"] >= 500]
        print("[seed] request_log p95=%d ms, 5xx=%d/%d" % (p95(lat), len(errs), len(lat)))
    conn.close()
    print("[seed] done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
