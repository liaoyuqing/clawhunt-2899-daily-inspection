# 试运行每日巡检包（#2899 / S4-GO-003）

一套可直接落地的**每日巡检表 + 只读巡检 SQL + 异常处置说明 + 填写示例**，面向协会/商会类 CRM 小程序的试运行阶段（Stage iv）。
单次巡检预算 **28.5 分钟**（上限 30 分钟），共 **22 项**，分四类：功能抽检 6 项、数据质量 5 项、性能与资源 7 项、反馈与问题 4 项。

> 本仓库中的企业、联系人、反馈、问题单数据**全部虚构**（企业名以「虚构」开头，手机号为 139 开头的虚构号段（139****0000），邮箱域名 example.invalid），不含任何真实客户或个人信息；凭证一律从环境变量读取，日志中的 DSN 打码为 `postgresql+psycopg://***@***:5433/***`。

## 1. 交付物

| 文件 | 说明 |
| --- | --- |
| `docs/inspection-checklist.md` | 巡检表模板（22 项，每项含数据来源/正常范围/异常处置动作/耗时预算），含阈值红线表与离线复核 SQL 附录 |
| `docs/inspection-checklist.csv` | 同一张表的表格版（UTF-8 BOM，可直接导入 Excel / 飞书多维表） |
| `sql/q1_member_credit_code.sql` | 前一日新增会员企业缺统一社会信用代码 / 格式非法（D01） |
| `sql/q2_contact_phone.sql` | 在册联系人手机号缺失 / 格式错误（D02） |
| `sql/q3_duplicate_contacts.sql` | 同组织同手机号疑似重复联系人（D03） |
| `sql/q4_soft_delete_delta.sql` | 软删除记录数按实体表的日环比，超 ±20% 报警（D04） |
| `sql/q5_feedback_issue.sql` | 新增反馈、未定级反馈、超时未响应 P0/P1、近 7 日闭环率（Q01–Q04） |
| `docs/exception-handling.md` | 异常分级（P0–P3）、响应与处置时限、`ISSUE-YYYYMMDD-NN` 编号规则、22 项处置动作库、升级/降级与复盘 |
| `docs/sample-record.md` | 一份用虚构数据填写的完整巡检记录（22 行结果 + 4 张问题单 + 交接与签字） |
| `scripts/verify_sql.py` | 断言 5 条 SQL 只读、单语句、含 `deleted_at IS NULL`，并在 READ ONLY 事务里执行、打印结果集 |
| `scripts/verify_doc.py` | 断言巡检表 ≥20 项、四类齐全、三项阈值齐备、示例记录条数与异常项问题单编号 |
| `scripts/smoke_check.py` | 六条功能链路冒烟（登录/会员搜索/活动报名/商机流转/小程序首页/驾驶舱），可打接口桩或真实网关 |
| `scripts/capture_metrics.py` | 附录 A 的离线复核读数（P95、5xx、连接数、磁盘、Redis、备份、定时任务） |
| `scripts/seed_fixture.py` | 在指定 schema 建 8 张虚构业务表并灌入与「统计日」联动的数据 |
| `scripts/render_terminal_png.py` | 把真实控制台日志逐字渲染成 PNG（不是截图软件伪造） |

## 2. 环境要求

- **PostgreSQL 16**（开发验证用 16.16 + pgvector 0.8.7；仅用到核心特性，14 以上均可）
- **Python 3.11+**，依赖见 `requirements.txt`：`psycopg[binary]`、`Pillow`
- 只读巡检账号即可跑 SQL 部分；`seed_fixture.py` 需要建表权限（仅用于演练库）

## 3. 快速开始

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # 填入你的 PostgreSQL 连接信息（不要提交 .env）
```

```bash
# 1) 建演练数据（虚构）：8 张表 + 与 current_date 联动的数据
python scripts/seed_fixture.py --schema s2899r1

# 2) 静态断言 + 只读执行 5 条巡检 SQL，结果落日志
python scripts/verify_sql.py --schema s2899r1 --log evidence/check-sql.log

# 3) 文档断言：项数、四类、阈值、示例记录与问题单
python scripts/verify_doc.py --log evidence/verify.log

# 4) 功能六链路冒烟（默认起内置接口桩；打真实网关见下）
python scripts/smoke_check.py --log evidence/smoke.log
python scripts/smoke_check.py --base-url https://your-gateway.example.com --log evidence/smoke.log

# 5) 附录 A 的离线读数
python scripts/capture_metrics.py --schema s2899r1 --log evidence/metrics.log

# 6) 把 SQL 日志渲染成 PNG
python scripts/render_terminal_png.py --log evidence/check-sql.log --out evidence/check-sql.png
```

连接参数按 `PGHOST / PGPORT / PGUSER / PGPASSWORD / PGDATABASE` 读取，也可直接给 `CLAWHUNT_PG_DSN`（完整 DSN）。
脚本内置 4 次重试（2/4/6 秒退避），只把打码后的 DSN 打到日志。

## 4. 实测结果（2026-12-13，PostgreSQL 16.16，schema s2899r1）

| 对象 | 命令 | 结果 |
| --- | --- | --- |
| 5 条巡检 SQL | `verify_sql.py` | 5/5 OK，单语句只读，READ ONLY 事务内执行；`RESULT: PASS` |
| 文档断言 | `verify_doc.py` | 11 项检查全部 PASS（22 项、四类、三项阈值、22 行记录、4 张问题单） |
| 功能六链路 | `smoke_check.py` | 6/6 PASS（登录 200；搜索命中 3 条；报名 200 后重复 409；商机 3 步 200 且终态回退 409；首页 5 模块；驾驶舱 6 卡） |
| P95 / 5xx | `capture_metrics.py` | 608 ms（< 800 ms）、0.81%（5/620，< 1%） |
| 资源 | `capture_metrics.py` | 连接 4/100、空闲长事务 0、磁盘 71.20%（< 75%）、Redis 62.40% |
| 备份 / 定时任务 | `capture_metrics.py` | 备份成功 374 s；48 个任务 0 失败 |

关键口径读数（与 `docs/sample-record.md` 一一对应）：

- D01：前一日新增 8 家，缺信用代码 3、格式非法 1 → 异常，ISSUE-20261213-01
- D02：在册 49 条，缺失 0、格式错误 2 → 异常，ISSUE-20261213-02
- D03：重复组 1、涉及 3 条、可合并 2（基线 ≤5）→ 正常
- D04：contacts 0.0%、feedback +14.3%、member_companies 0.0%、opportunities −14.3%，合计 0.0% → 正常
- Q01：昨日 7 条 vs 前日 6 条，+16.7% → 正常；Q02 未定级 4 → 异常（ISSUE-20261213-03）；Q03 超时未响应 1 → 异常（ISSUE-20261213-04）；Q04 闭环率 85.0% → 正常

## 5. 证据索引

| 文件 | 内容 |
| --- | --- |
| `evidence/check-sql.log` | 5 条 SQL 的实跑输出（含 session READ ONLY 与逐条规则校验） |
| `evidence/check-sql.png` | 上述日志逐字渲染的终端画面 |
| `evidence/smoke.log` | 六条链路返回码、耗时与关键字段 |
| `evidence/metrics.log` | 附录 A 的 9 项读数 |
| `evidence/verify.log` | 11 项文档断言的逐项结论 |

## 6. 目录结构

```text
docs/    巡检表（md/csv）、异常处置说明、填写示例
sql/     5 条只读巡检 SQL
scripts/ 建数、断言、冒烟、读数、渲染
evidence/ 实跑日志与渲染图
```

## 7. 落地到你的环境

1. 表名/字段名换成你们 CRM 的（本文约定：`member_companies`、`contacts`、`opportunities`、`feedback`、`issue_tickets`、`auth_deleted_log`、`request_log`、`server_metrics`），业务表统一软删除 `deleted_at`、时间 `created_at`、金额一律「分」存整数。
2. 阈值（P95 < 800 ms、5xx < 1%、磁盘 < 75%、连接 < 70%、Redis < 70%）集中在 `docs/inspection-checklist.md` 第 1.1 节，改一处即可。
3. 巡检账号建议只给 `CONNECT` + `SELECT`；`verify_sql.py` 还会把会话设为 READ ONLY 兜底。
4. 面板已接入时，P 类直接读面板；面板故障或演练环境用附录 A 的同口径 SQL，两者读数应一致。
