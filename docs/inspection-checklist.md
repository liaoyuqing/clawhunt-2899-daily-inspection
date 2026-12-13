# 试运行每日巡检表（模板）

> 适用阶段：Stage iv 联调、试运行与上线 · 试运行第 1–4 周
> 执行人：当班值班员（每日 09:30 开始，单次上限 30 分钟）
> 模板规模：**22 项**，分四类；示例记录见 `docs/sample-record.md`，可导入表格版见 `docs/inspection-checklist.csv`

## 1. 使用说明

1. 按 **D 类 SQL → F 类功能链路 → P 类性能资源 → Q 类反馈问题** 的顺序执行：先把 5 条只读 SQL 一次跑完（约 5 分钟），避免来回切面板。
2. 每项只有「正常」才记通过；**任何异常都必须当场登记问题单**，编号规则与分级见 `docs/exception-handling.md`（`ISSUE-YYYYMMDD-NN`）。
3. 结果与证据写进当日巡检记录（参照 `docs/sample-record.md`）：证据可以是 SQL 输出、接口返回码与耗时、监控面板读数、问题单编号。
4. 全部业务表查询遵守软删除约定：`deleted_at IS NULL`。唯一例外是 D04——它统计的正是软删除行为本身，因此按 `auth_deleted_log.deleted_at` 的日期聚合。
5. 巡检只读：除「活动报名」需提交一次报名（用虚构巡检会员，当日活动名额单独预留）外，其余均为只读操作，不改业务数据。

### 1.1 阈值红线（当日必须逐项对照）

| 指标 | 红线 | 依据 |
| --- | --- | --- |
| 接口 P95 响应时间 | **P95 < 800 ms** | P01 |
| 接口 5xx 错误率 | **5xx 错误率 < 1%** | P02 |
| 服务器磁盘使用率 | **磁盘使用率 < 75%** | P04 |
| 数据库连接使用率 | < 70% max_connections，空闲长事务 0 | P03 |
| Redis 内存占用 | < 70% maxmemory | P05 |
| 前一日备份 | 必须成功且校验通过 | P06 |

### 1.2 单次耗时预算

| 类别 | 项数 | 合计（分钟） |
| --- | --- | --- |
| ① 功能抽检 | 6 | 13.5 |
| ② 数据质量 | 5 | 5.5 |
| ③ 性能与资源 | 7 | 3.5 |
| ④ 反馈与问题 | 4 | 3.0 |
| 汇总与交接（填记录、登记问题单） | — | 3.0 |
| **合计** | **22** | **28.5（≤ 30 分钟上限）** |

## 2. 巡检表

| 编号 | 巡检项 | 数据来源 / 执行方式 | 正常范围 | 异常处置动作（登记问题单并按分级标准定级） | 耗时(min) |
| --- | --- | --- | --- | --- | --- |
| F01 | 登录链路 | 工作台登录页，虚构巡检账号 `inspect01` 登录；记录 HTTP 返回码与耗时（网关 `POST /api/v1/auth/login`） | 返回 200 且下发 token，能进入工作台首页，耗时 ≤ 2 s | 立即复测一次；仍失败按 **P1** 登记（值班无法进入系统），排查网关与 auth 服务、账号状态 | 2 |
| F02 | 会员搜索 | 工作台「会员管理 → 搜索」，关键词「演练」+ 行业筛选；核对分页与 org_id 隔离 | 首屏 ≤ 2 s，命中 ≥ 1 条，翻页结果一致，无跨 org 数据 | 按 **P2** 登记；核对检索索引与权限过滤条件，必要时回滚当次发布 | 2 |
| F03 | 活动报名 | 小程序「活动详情 → 报名」，或 `POST /api/v1/activities/{id}/registrations`；同一会员连续提交两次 | 首次 200 且名额 −1；重复提交 409 且不重复扣减；耗时 ≤ 2 s | 按 **P1** 登记（存在超卖风险）；核对幂等键与事务边界，冻结该活动名额并人工核对名单 | 3 |
| F04 | 商机状态流转 | 工作台「商机」看板：新建 → 跟进 → 洽谈 → 成交逐步推进，再尝试回退 | 4 步均 200，终态不可回退，`stage_history` 逐条可查 | 按 **P1** 登记；核对状态机配置与审计日志，必要时按备份回滚数据 | 3 |
| F05 | 小程序首页加载 | 微信小程序会员端首页：真机冷启动一次 + 开发者工具一次 | 首屏 ≤ 3 s，5 个模块齐全，无白屏与报错 | 按 **P2** 登记；查 CDN、首页接口聚合与小程序版本回滚 | 2 |
| F06 | 驾驶舱 KPI | 管理驾驶舱首页 6 张 KPI 卡；与昨日快照比对 | ≤ 3 s，6 张卡数值非空，与昨日差异 < 5% | 按 **P2** 登记；核对离线聚合任务与统计口径 | 1.5 |
| D01 | 新增会员企业缺统一社会信用代码 | SQL：`sql/q1_member_credit_code.sql`（前一日新增） | 缺失 0、格式非法 0 | 按 **P2** 登记并通知招商补录；连续 2 日无改善升级 **P1** | 1 |
| D02 | 联系人手机号格式错误数 | SQL：`sql/q2_contact_phone.sql`（全量在册） | 格式错误 0、缺失 0 | 按 **P2** 登记；导出待修清单交责任团队，3 个工作日内清零并复检 | 1 |
| D03 | 疑似重复联系人数 | SQL：`sql/q3_duplicate_contacts.sql`（同 org 同手机号） | ≤ 5 条（试运行基线 3 条） | 按 **P3** 登记；人工判定后合并，保留主记录与合并审计 | 1.5 |
| D04 | 软删除记录数日环比 | SQL：`sql/q4_soft_delete_delta.sql`（按实体表 + 合计行） | 每张实体表环比绝对值 ≤ 20% | 按 **P1** 登记（疑似误删或越权操作）；核对操作日志与权限，必要时按备份恢复 | 1 |
| D05 | 商机金额字段异常 | 附录 A-3 查询（`deleted_at IS NULL`） | 金额为空或为负 = 0 | 按 **P2** 登记；核对导入脚本与金额单位（一律以「分」存整数） | 1 |
| P01 | 接口 P95 响应时间 | 监控面板「API 概览」近 24 h；演练/离线复核用附录 A-1 | **P95 < 800 ms** | 连续 2 日超阈按 **P1** 登记；定位慢接口与连接池，评估扩容 | 0.5 |
| P02 | 5xx 错误率 | 同 P01，近 24 h 汇总 | **5xx 错误率 < 1%** | 超阈按 **P1** 登记；拉取 Top 路由与异常堆栈，必要时回滚 | 0.5 |
| P03 | 数据库连接数 | 附录 A-2：`pg_stat_activity` 对比 `max_connections`，含空闲长事务 | 使用率 < 70%，空闲长事务 0 | 按 **P1** 登记；查连接泄漏与慢事务，必要时终止空闲事务 | 0.5 |
| P04 | 磁盘使用率 | 云监控「磁盘」面板；离线复核用附录 A-4 | **磁盘使用率 < 75%** | 达 75% 即按 **P1** 登记并清理日志/归档；≥ 85% 立即扩容并升 **P0** | 0.5 |
| P05 | Redis 内存占用 | 附录 A-4（`server_metrics`）+ Redis 面板 | < 70% maxmemory | 按 **P2** 登记；查大 key 与过期策略，评估扩容 | 0.5 |
| P06 | 前一日备份任务 | 备份控制台；离线复核用附录 A-4 | 成功且校验通过，耗时可接受 | 失败按 **P0** 登记（无可用备份），立即重跑并保留现场 | 0.5 |
| P07 | 定时任务成功率 | 调度平台成功率；离线复核用附录 A-4 | 失败任务 0 | 按 **P1** 登记；查失败任务与上游依赖，当日补跑 | 0.5 |
| Q01 | 新增反馈数 | SQL：`sql/q5_feedback_issue.sql` 的 `feedback_new_yesterday` 行（前一日新增，`feedback_new_2d_ago` 行用于环比） | 环比波动 ≤ 50% | 按 **P3** 登记；结合发布与故障记录判断异常来源 | 0.5 |
| Q02 | 未定级反馈数 | 同 q5 的 `feedback_unclassified` 行（`severity IS NULL` 且未闭环） | 0（当日 2 小时内完成定级） | 按 **P2** 登记；值班员 2 小时内定级并回填 | 0.5 |
| Q03 | 超时未响应 P0/P1 数 | 同 q5 的 `issue_overdue_p0_p1` 行（P0 超 15 min、P1 超 30 min 未首次响应） | 0 | 立即按 **P0** 升级值班经理与业务负责人，15 分钟内响应 | 1 |
| Q04 | 问题单闭环率 | 同 q5 的 `issue_close_rate_7d` 行（近 7 日创建的问题单） | ≥ 80% | 按 **P2** 登记；每日站会清理积压，超 3 日未闭环升级 | 1 |

## 3. 判定与记录规则

- **正常**：实测值落在「正常范围」内，记 `正常` + 实测值 + 证据路径。
- **异常**：超出正常范围，记 `异常` + 实测值 + 证据路径 + **问题单编号**；问题单必须当天开出，不允许「先记下、明天补单」。
- 同一异常连续 2 日未闭环，值班员在交接时升级一级（见 `docs/exception-handling.md` 第 3 节）。
- 巡检记录当天归档到值班目录，命名 `inspection-YYYYMMDD.md`；交接班时由接班人在记录末尾签字确认。

## 附录 A：性能与资源项的离线复核 SQL

监控面板未接入时（演练环境或面板故障），用下列只读查询取同口径数值，读数与面板应一致。

### A-1 接口 P95 与 5xx 错误率（前一日）

```sql
SELECT round(percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms))::int AS p95_ms,
       count(*)                                                             AS requests,
       count(*) FILTER (WHERE status_code >= 500)                            AS err5xx,
       round(100.0 * count(*) FILTER (WHERE status_code >= 500) / count(*), 2) AS err5xx_pct
FROM request_log
WHERE created_at >= current_date - 1
  AND created_at <  current_date;
```

### A-2 数据库连接数与空闲长事务

```sql
SELECT count(*)                                                       AS backends,
       count(*) FILTER (WHERE state = 'idle in transaction'
                          AND now() - state_change > interval '5 minutes') AS idle_in_tx_over_5m,
       current_setting('max_connections')::int                       AS max_connections,
       round(100.0 * count(*) / current_setting('max_connections')::int, 1) AS used_pct
FROM pg_stat_activity
WHERE datname = current_database();
```

### A-3 商机金额字段异常（D05）

```sql
SELECT count(*)                                                       AS opp_total,
       count(*) FILTER (WHERE amount_cents IS NULL OR amount_cents < 0) AS amount_invalid
FROM opportunities
WHERE deleted_at IS NULL;
```

### A-4 资源、备份与定时任务（P04–P07）

```sql
SELECT metric_date, disk_used_pct, redis_mem_pct, db_conn_pct,
       backup_ok, backup_at, backup_duration_sec, jobs_total, jobs_failed
FROM server_metrics
WHERE metric_date = current_date - 1;
```

## 附录 B：交接口径

| 时点 | 动作 |
| --- | --- |
| 09:30 | 接班，确认上一班遗留问题单状态 |
| 09:30–09:55 | 按第 2 节逐项执行，异常当场开单 |
| 09:55–10:00 | 汇总：填 `inspection-YYYYMMDD.md`，统计异常项与问题单编号，交接下一班 |
| 当日 18:00 | 白班未闭环的 P0/P1 在站会同步，超时升级 |
